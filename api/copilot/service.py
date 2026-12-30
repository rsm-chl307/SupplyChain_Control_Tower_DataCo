"""Copilot session logic for the web API, copied from dashboard/copilot_view.py (option A).

The Streamlit app keeps this state in ``st.session_state``; here it lives in the server-side session
(``session.data['copilot']``). Number checks, budgets, the lockout and the tool loop are the unchanged
``src.ai_copilot`` modules: this file only calls them.

Differences from the Streamlit page (UI plumbing only):
- The trusted Context expires after 300 s (src/synthetic_context.py). Streamlit then asks the user to load the
  demo data again; the API rebuilds it before the next question, so the chat is keyed by plan run and role instead
  of the Context signature. The conversation goes on when the user asks about another scenario (N2, 2026-12-30).
- A refused question stays in the history of the next questions, without any answer text (Owner decision
  2026-12-27). The Streamlit page is frozen and forgets it.
- The simulated-AI preview and the rejected-draft debug view are not part of the web app.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from threading import Timer
from typing import Any, Mapping, MutableMapping

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.clarification import ambiguous_term, clarified_question, term as clarify_term
from src.ai_copilot.cloud_access import (
    AccessConfigurationError, ai_access_authorized, authenticate_ai_access,
)
from src.ai_copilot.cloud_ai_service import CloudAIRejected
from src.synthetic_context import SyntheticHarness

from api.copilot import navigation, refusal, view

MAX_CHAT_TURNS = 10  # Owner decision 2026-12-11: Demo conversations hold 10 questions to save tokens.
ROLES = ('PLANNER', 'BUYER')
CONTEXT_MIN_SECONDS_LEFT = 90.0  # A question can take about a minute; rebuild a Context close to expiry.
_GRANT_KEYS = ('_ai_access_grant', '_ai_access_nonce', '_ai_access_until')
_STRING_SETTINGS = ('AI_ACCESS_SALT_HEX', 'AI_ACCESS_SCRYPT_HEX', 'AI_MODEL_ID', 'AI_PRICE_MODEL_ID',
                    'AI_PRICE_INPUT_USD_PER_MILLION', 'AI_PRICE_OUTPUT_USD_PER_MILLION',
                    'AI_SESSION_ESTIMATED_USD_LIMIT', 'OPENAI_API_KEY')


class CopilotError(RuntimeError):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


def env_settings() -> dict[str, object]:
    """Copilot settings from environment variables (Secret Manager on Cloud Run).

    Same names as the Streamlit Secrets, but the web app's service has its own values (approval A5): its own
    password verifier, OpenAI key and spend cap. Values are read on each call and never cached or logged.
    """
    settings: dict[str, object] = {name: os.environ[name] for name in _STRING_SETTINGS if os.environ.get(name)}
    settings['AI_REAL_PROVIDER_ENABLED'] = os.environ.get('AI_REAL_PROVIDER_ENABLED', '').lower() in ('1', 'true')
    daily = os.environ.get('AI_PROCESS_DAILY_QUESTION_LIMIT')
    if daily:
        settings['AI_PROCESS_DAILY_QUESTION_LIMIT'] = int(daily) if daily.isdigit() else daily
    return settings


def state(session_data: MutableMapping[str, Any]) -> dict[str, Any]:
    """The Copilot part of a session; the AI access grant keys live in it as in ``st.session_state``."""
    return session_data.setdefault('copilot', {'lock': threading.Lock(), 'chat': {}, 'history': {},
                                               'choices': {}})


def configured(settings: Mapping[str, object]) -> bool:
    return bool(settings.get('AI_ACCESS_SALT_HEX') and settings.get('AI_ACCESS_SCRYPT_HEX'))


def close_context(copilot: dict[str, Any]) -> None:
    ctx = copilot.pop('ctx', None)
    if ctx is None:
        return
    ctx['timer'].cancel()
    try:
        ctx['harness'].close()
    except (OSError, ValueError):
        pass


def clear_expired(copilot: dict[str, Any]) -> None:
    """Remove prior advisory state when authentication is no longer valid (Streamlit
    ``_clear_expired_ai_context``)."""
    close_context(copilot)
    copilot['chat'].clear()
    copilot['history'].clear()
    copilot['choices'].clear()
    for key in _GRANT_KEYS:
        copilot.pop(key, None)


def access(copilot: dict[str, Any], settings: Mapping[str, object], now: float | None = None) -> dict[str, Any]:
    """Unlock state; clears the Copilot data when an earlier grant has expired."""
    now = time.time() if now is None else now
    if '_ai_access_grant' in copilot and ai_access_authorized(copilot, settings, now=now):
        return {'unlocked': True, 'until': copilot['_ai_access_until']}
    if '_ai_access_grant' in copilot or copilot.get('ctx') is not None:
        clear_expired(copilot)
    locked = copilot.get('_ai_access_locked_until', 0) > now
    return {'unlocked': False, 'locked': locked}


def unlock(copilot: dict[str, Any], settings: Mapping[str, object], password: str,
           now: float | None = None) -> None:
    """Verify the password with the shared lockout (5 wrong → about 15 minutes). The password is not kept."""
    now = time.time() if now is None else now
    try:
        allowed = authenticate_ai_access(password, settings, copilot, now=now)
    except AccessConfigurationError:
        raise CopilotError('ai_unconfigured', 503) from None
    if not allowed:
        locked = copilot.get('_ai_access_locked_until', 0) > now
        raise CopilotError('ai_locked' if locked else 'ai_denied', 423 if locked else 401)


def lock(copilot: dict[str, Any]) -> None:
    clear_expired(copilot)


def chat_key(plan, role: str) -> tuple[str, str]:
    return (plan.run_id, role)


def chat(copilot: dict[str, Any], key) -> list[dict]:
    return copilot['chat'].get(key, [])


def new_conversation(copilot: dict[str, Any], key) -> None:
    """Start over: clears this conversation's log, the AI history and the chosen term meanings."""
    copilot['chat'].pop(key, None)
    copilot['history'].pop(key, None)
    copilot['choices'].pop(key, None)


def clarification(copilot: dict[str, Any], key, question: str, choice: dict | None,
                  locale: str) -> tuple[str | None, dict | None]:
    """Item A: ask which meaning an ambiguous term has before the AI is called (no AI call).

    Returns ``(question_to_send, None)`` or ``(None, clarify_prompt)``. A term answered once is not asked
    again in the same conversation.
    """
    zh = locale == 'zh-TW'
    choices = copilot['choices'].setdefault(key, {})
    if choice:
        try:
            item = clarify_term(choice['term_id'])
        except KeyError:
            raise CopilotError('CLARIFY_INVALID', 422) from None
        if choice['option_id'] not in {o.option_id for o in item.options}:
            raise CopilotError('CLARIFY_INVALID', 422)
        choices[item.term_id] = choice['option_id']
    unclear = ambiguous_term(question, frozenset(choices))
    if unclear is not None:
        return None, {'term_id': unclear.term_id, 'prompt': unclear.prompt_zh if zh else unclear.prompt_en,
                      'options': [{'id': o.option_id, 'label': o.label_zh if zh else o.label_en}
                                  for o in unclear.options],
                      'default': unclear.options[-1].option_id}
    used = {term_id: option_id for term_id, option_id in choices.items()
            if clarify_term(term_id).pattern.search(question)}
    return clarified_question(question.strip(), used, zh), None


def _new_context(run_dir: Path, scenario: str, cleanup_after_seconds: float = 305.0) -> dict[str, Any]:
    """Own a copy of the published Run for one scenario; expire and remove it (``create_temporary_context``)."""
    harness = SyntheticHarness(fixture_id='published_run', run_dir=Path(run_dir))
    try:
        context = harness.issue(scenario)
        outcome = prepare_brief(harness, context, profile='copilot')
        if outcome.status != 'VALIDATED' or outcome.review is None:
            raise CopilotError('CONTEXT_INVALID', 409)
        brief = outcome.review.verify()
        if brief['run_context']['Scenario'] != context.scenario:
            raise CopilotError('CONTEXT_INVALID', 409)
        timer = Timer(cleanup_after_seconds, harness.close)
        timer.daemon = True
        timer.start()
        return {'harness': harness, 'context': context, 'review': outcome.review, 'timer': timer}
    except BaseException:
        harness.close()
        raise


def ensure_context(copilot: dict[str, Any], plan, scenario: str) -> dict[str, Any]:
    """The trusted Context and validated Brief for the plan on screen and ``scenario``."""
    ctx = copilot.get('ctx')
    if ctx is not None and ctx['key'] == (plan.run_id, scenario):
        try:
            ctx['harness'].verify(ctx['context'])
            if ctx['context'].expires_at - time.monotonic() > CONTEXT_MIN_SECONDS_LEFT:
                return ctx
        except (OSError, ValueError, KeyError, TypeError):
            pass
    close_context(copilot)
    try:
        ctx = _new_context(plan.run_dir, scenario)
    except CopilotError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise CopilotError('CONTEXT_INVALID', 409) from None
    ctx['key'] = (plan.run_id, scenario)
    copilot['ctx'] = ctx
    return ctx


def prepare(copilot: dict[str, Any], plan, scenario: str) -> dict[str, Any]:
    """Build the trusted Context before the question arrives; it takes several seconds and calls no AI."""
    with copilot['lock']:
        ensure_context(copilot, plan, scenario)
    return {'ready': True}


def ask(copilot: dict[str, Any], service, settings: Mapping[str, object], plan, *, scenario: str, role: str,
        question: str, sent: str, locale: str, transport=None) -> dict[str, Any]:
    """Run one question through the unchanged tool loop; returns the new chat entry or a not-sent message."""
    key = chat_key(plan, role)
    with copilot['lock']:
        ctx = ensure_context(copilot, plan, scenario)
        history = tuple((item['question'], item['summary']) for item in copilot['history'].get(key, []))[-3:]
        question = question.strip()[:500]
        labels = view.alias_labels(ctx['review'])
        previous = next((turn['view_target'] for turn in reversed(chat(copilot, key)) if turn.get('view_target')), None)
        answer_text, cited, whatif = '', [], False
        try:
            answer = service.ask_with_tools(copilot, settings, ctx['review'], ctx['harness'], role, sent,
                                            prior_turns=history, transport=transport)
        except CloudAIRejected as exc:
            if exc.code in view.NOT_SENT_CODES:
                return {'kind': 'not_sent', 'code': exc.code, 'message': view.failure_message(exc, locale)}
            try:
                details = view.refusal_details(exc, locale=locale, review=ctx['review'], role=role,
                                               question=question, labels=labels, scenario=scenario)
                # Owner decision 2026-12-16 (O1-O3, O6, O7): cause type, the system's reading, specifics.
                details = refusal.explain(details, exc, question=question, locale=locale, scenario=scenario,
                                          horizon=view._planning_period(ctx['review']))
            except Exception:  # noqa: BLE001  The plain message is still shown.
                details = None
            entry = {'question': question, 'error': view.failure_message(exc, locale), 'refusal': details}
            shown = None
        else:
            entry = {'question': question, 'answer': view.answer_payload(answer, ctx['review'])}
            shown = answer.answer
            answer_text = ' '.join(p['text'] for p in entry['answer']['parts'] if p['type'] == 'FACT')
            cited, whatif = navigation.cited_rows(shown, labels), bool(entry['answer']['whatif'])
        entry['scenario'] = scenario
        entry['view_target'] = navigation.view_target(question, answer_text, cited, whatif=whatif, active=scenario,
                                                      previous=previous, **navigation.plan_catalog(plan))
        copilot['history'][key] = view.remember(copilot['history'].get(key, []), question, shown)
        copilot['chat'][key] = (chat(copilot, key) + [entry])[-MAX_CHAT_TURNS:]
        return {'kind': 'turn', 'entry': entry}
