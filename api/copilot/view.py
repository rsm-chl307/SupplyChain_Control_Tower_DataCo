"""Copilot answer and refusal view logic, copied from dashboard/copilot_view.py (option A).

Pure functions (no Streamlit, no I/O). The Streamlit originals render with ``st``; here the same decisions
produce JSON for the React front end. Locale is passed explicitly instead of read from Streamlit state.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace
from typing import Any

from src.ai_brief.builder import alias_display_labels
from src.ai_copilot.metric_catalog import METRICS

from api.copilot.texts import _REASON_GROUPS, _REFUSAL_TIPS, _SUGGESTIONS, label

_REPHRASE_CODES = frozenset({'TOOL_SELECTION_REJECTED', 'TOOL_REJECTED', 'ANSWER_REJECTED'})
# Refusals before any AI request (pacing, limits, access, configuration): shown once, not kept as chat turns.
NOT_SENT_CODES = frozenset({'DUPLICATE_OR_TOO_FAST', 'RATE_LIMIT_EXCEEDED', 'PROVIDER_RATE_LIMIT',
                            'USAGE_BUDGET_EXCEEDED', 'MONTHLY_BUDGET_REACHED', 'ACCESS_DENIED', 'CONTEXT_INVALID',
                            'CONFIGURATION_UNAVAILABLE', 'MISSING_API_KEY', 'INVALID_CONFIGURATION',
                            'AUTHENTICATION_FAILURE'})
# Stands for the answer in the history when none was shown; holds no value and no rejected text.
NO_ANSWER_SUMMARY = '[No answer was given to this question.]'
_HISTORY_ANSWER_CHARS = 400  # Matches stage6_local_validation.MAX_HISTORY_ANSWER_CHARS.


def suggestions(role: str, locale: str) -> list[str]:
    return list(_SUGGESTIONS.get(role, ((), ()))[1 if locale == 'zh-TW' else 0])


# -- aliases and number display ------------------------------------------------------------------

_ALIAS_TOKEN = re.compile(r'(?<![A-Za-z0-9_-])(?:PRD|PLT)-[1-9][0-9]*(?![A-Za-z0-9_])')


def alias_labels(review) -> dict:
    """Display names for Copilot-profile aliases; empty for the compact profile."""
    try:
        return alias_display_labels(review._draft._bundle, review._draft.profile)
    except Exception:  # noqa: BLE001
        return {}


def resolve_aliases(text: str, labels: dict) -> str:
    return _ALIAS_TOKEN.sub(lambda match: labels.get(match.group(0), match.group(0)), text) if labels else text


_LONG_DECIMAL = re.compile(r"(?<![\w.\-/])(-?[0-9]+\.[0-9]{3,})(?![\w\-/]|\.[0-9A-Za-z])")


def two_decimals(text: str) -> str:
    """Round bare numbers with three or more decimals to two decimals, keeping the rest of the text."""
    return _LONG_DECIMAL.sub(lambda m: f"{float(m.group(1)):.2f}", text)


_ROW_KEYS = ('Product Card Id', 'Product_Name', 'Plant_ID', 'Order_Date', 'Check_ID', 'Metric_ID', 'Cohort_ID')


def _fact_value(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return f"{value:.2f}".rstrip('0').rstrip('.') if isinstance(value, float) else str(value)


def source_groups(answer, labels: dict | None = None, field_name=None) -> list[tuple[str, list[str]]]:
    """Cited numbers grouped by Brief section, in answer order, each as one readable line."""
    labels = labels or {}
    records: dict[tuple[str, str], tuple[str, dict, str]] = {}
    for execution in answer.executions:
        result = execution.result
        section = 'simulation' if result.get('simulation_inputs') is not None else result.get('section', '')
        for record in result.get('records', ()):
            records[(execution.tool_name, record['source_ref'])] = (section, record['values'], result['scenario_id'])
    scenarios = {result_scenario for _, _, result_scenario in records.values()}
    groups: dict[str, list[str]] = {}
    for fact in answer.facts:
        section, values, scenario = records.get((fact.get('tool_name'), fact.get('source_ref')), ('', {}, ''))
        row = [resolve_aliases(str(values[key]), labels) for key in _ROW_KEYS
               if values.get(key) not in (None, '') and not (key == 'Product_Name' and 'Product Card Id' in values)]
        if len(scenarios) > 1 and scenario:
            row.insert(0, scenario)
        line = (f"[{fact.get('id')}] " + (' · '.join(row) + ' · ' if row else '')
                + f"{field_name(fact.get('field')) if field_name else fact.get('field')}: "
                + _fact_value(fact.get('value')))
        groups.setdefault(section, []).append(line)
    return list(groups.items())


def repair_note_keys(repairs: set) -> list[str]:
    """Label keys of the notes for code repairs, in display order."""
    missing = frozenset(repairs & {'INSIGHT_MISSING', 'RECOMMENDATION_MISSING'})
    depth_key = {frozenset({'INSIGHT_MISSING'}): 'ai_repair_no_insight',
                 frozenset({'RECOMMENDATION_MISSING'}): 'ai_repair_no_recommendation'}.get(missing, 'ai_repair_depth')
    return [key for key, codes in (
        ('ai_repair_dropped', {'SEGMENTS_DROPPED'}),
        ('ai_repair_shortened', {'ANSWER_SHORTENED'}),
        (depth_key, {'INSIGHT_MISSING', 'RECOMMENDATION_MISSING'}),
        ('ai_repair_tool_limit', {'TOOL_LIMIT_REACHED'})) if repairs & codes]


def answer_payload(tool_answer, review) -> dict[str, Any]:
    """One verified AI answer as JSON (the Streamlit ``_render_tool_answer`` decisions).

    Text is plain: the front end renders it as text, never as markdown or HTML.
    """
    answer = tool_answer.answer
    labels = alias_labels(review)
    repairs = set(getattr(answer, 'repairs', ()) or ())
    notes = repair_note_keys(repairs)
    status_note = None
    if answer.answer_status == 'PARTIAL' and not notes:
        status_note = 'ai_status_partial'
    elif answer.answer_status == 'UNAVAILABLE':
        status_note = 'ai_status_unavailable'
    parts, recommendations = [], []
    for segment in answer.segments or ():
        text = resolve_aliases(two_decimals(segment['text']), labels)
        if segment['type'] == 'RECOMMENDATION':
            recommendations.append(text)
        else:
            parts.append({'type': segment['type'], 'text': text})
    whatif = []
    for execution in answer.executions:
        inputs = execution.result.get('simulation_inputs')
        if isinstance(inputs, dict):
            whatif.append({'plant': resolve_aliases(str(inputs['plant_id']), labels),
                           'demand': inputs['demand_multiplier'], 'capacity': inputs['capacity_multiplier']})
    return {
        'status': answer.answer_status,
        'notes': notes,
        'status_note': status_note,
        'structured': bool(answer.segments),
        'summary': None if answer.segments else resolve_aliases(answer.summary, labels),
        'parts': parts,
        'recommendations': recommendations,
        'whatif': whatif,
        'has_data': bool(answer.executions),
        'fact_count': len(answer.facts),
        'sources': [{'section': section, 'lines': lines} for section, lines in source_groups(answer, labels)]
        if answer.executions else [],
        'derivations': list(answer.derivations or ()),
        'technical': [execution.tool_name + ' · Run ' + execution.result['run_id'] + ' · Scenario '
                      + execution.result['scenario_id'] + ' · Context ' + execution.result['context_id']
                      + ' · section ' + execution.result['section'] for execution in answer.executions],
    }


def history_summary(answer) -> str:
    """Q8: a short answer text for the next question's history (FACT and INSIGHT text only, no facts)."""
    if answer.segments:
        text = ' '.join(s['text'] for s in answer.segments if s['type'] in ('FACT', 'INSIGHT'))
    else:
        text = answer.summary
    text = ' '.join(text.split())
    inputs = [e.result['simulation_inputs'] for e in getattr(answer, 'executions', ())
              if isinstance(e.result.get('simulation_inputs'), dict)]
    if inputs:
        prefix = ' '.join(f"[What-if run: plant_id {i['plant_id']}, demand_multiplier {i['demand_multiplier']}, "
                          f"capacity_multiplier {i['capacity_multiplier']}]" for i in inputs[-2:])
        text = prefix + ' ' + text
    return text if len(text) <= _HISTORY_ANSWER_CHARS else text[:_HISTORY_ANSWER_CHARS - 1].rstrip() + '…'


def remember(history: list, question: str, answer=None) -> list:
    """The history after a sent question: the last three questions, answered or not.

    A refused question is kept (Owner decision 2026-12-27), so that a follow-up still knows which scenario, plant
    or product was meant. Questions that were not sent (``NOT_SENT_CODES``) must not be passed here.
    """
    summary = history_summary(answer) if answer is not None else ''
    return history[-2:] + [{'question': question, 'summary': summary or NO_ANSWER_SUMMARY}]


# -- refusals ------------------------------------------------------------------------------------

def _reason_code(ref: str) -> str:
    return ref.split('_', 1)[1] if ref.split('_', 1)[0] in {'SEL', 'NT', 'TL', 'EX'} else ref


def _reason_group(ref: str | None) -> str | None:
    if not ref:
        return None
    reason = _reason_code(ref)
    return next((key for key, (codes, _) in _REASON_GROUPS.items() if reason in codes), None)


def _reason_explanation(ref: str | None, locale: str) -> str | None:
    group = _reason_group(ref)
    return _REASON_GROUPS[group][1][1 if locale == 'zh-TW' else 0] if group else None


def refusal_kind(code: str, ref: str | None) -> str | None:
    """Cause class of a refused question, or None when the failure is not a refusal (budget, access, ...)."""
    if code not in _REPHRASE_CODES:
        return None
    group = _reason_group(ref)
    if group in ('number', 'contradiction'):
        return 'ai_check'
    if group is not None:
        return group
    return 'ai_check' if ref and ref.split('_', 1)[0] in {'EX', 'NT', 'SEL'} else 'generic'


def _planning_period(review) -> tuple[str, str] | None:
    try:
        horizon = json.loads(review.canonical_json)['data_scope']['Planning_Horizon']
        return (str(horizon[0]), str(horizon[1])) if len(horizon) == 2 else None
    except Exception:  # noqa: BLE001
        return None


def refusal_suggestions(executions, facts, labels: dict, *, zh: bool, role: str, question: str,
                        limit: int = 3) -> list[str]:
    """Option C: up to ``limit`` narrower questions built by code (no AI call)."""
    records = {}
    for execution in executions:
        for record in execution.result.get('records', ()):
            records[(execution.tool_name, record['source_ref'])] = record['values']
    out: list[str] = []
    for fact in facts:
        metric = METRICS.get(fact.get('field'))
        if metric is None or metric.period == 'CONFIG' or fact['field'].endswith(('_Numerator', '_Denominator')):
            continue
        values = records.get((fact.get('tool_name'), fact.get('source_ref')), {})
        entity = ' '.join(resolve_aliases(str(values[key]), labels) for key in ('Product_Name', 'Product Card Id',
                                                                                 'Plant_ID', 'Order_Date')
                          if values.get(key) not in (None, '')
                          and not (key == 'Product Card Id' and values.get('Product_Name')))
        name = metric.zh if zh else metric.en
        if zh:
            text = f"{entity} 的{name}是多少？" if entity else f"{name}是多少？"
        else:
            text = f"What is the {name} for {entity}?" if entity else f"What is the {name}?"
        if text not in out and text.strip() != question.strip():
            out.append(text)
        if len(out) >= 2:
            break
    for text in _SUGGESTIONS.get(role, ((), ()))[1 if zh else 0]:
        if len(out) >= limit:
            break
        if text not in out and text.strip() != question.strip():
            out.append(text)
    return out[:limit]


def refusal_details(exc, *, locale: str, review=None, role: str = 'PLANNER', question: str = '',
                    labels: dict | None = None, scenario: str | None = None) -> dict | None:
    """Options A+B+C for one refused question; only code-copied plan numbers, never the refused AI text."""
    kind = refusal_kind(exc.code, getattr(exc, 'ref', None))
    if kind is None:
        return None
    zh = locale == 'zh-TW'
    labels = labels or {}
    context = []
    if kind == 'future' and review is not None:
        period = _planning_period(review)
        if period:
            context.append(label('ai_period', locale).format(start=period[0], end=period[1]))
    if kind == 'scenario' and scenario:
        context.append(label('ai_active_scenario', locale).format(scenario=scenario))
    facts = tuple(fact for fact in getattr(exc, 'verified_facts', ()) or () if fact.get('field') in METRICS)
    executions = tuple(getattr(exc, 'executions', ()) or ())

    def field_name(field):
        metric = METRICS.get(field)
        return (metric.zh if zh else metric.en) if metric else field
    groups = (source_groups(SimpleNamespace(executions=executions, facts=facts), labels, field_name)
              if facts else [])
    return {'kind': kind, 'tips': list(_REFUSAL_TIPS[kind][1 if zh else 0]), 'context': context,
            'ref': getattr(exc, 'ref', None),
            'fact_groups': [{'section': section, 'lines': lines} for section, lines in groups],
            'suggestions': refusal_suggestions(executions, facts, labels, zh=zh, role=role, question=question)}


def _failure_label(code: str) -> str:
    if code in {'DUPLICATE_OR_TOO_FAST', 'RATE_LIMIT_EXCEEDED', 'PROVIDER_RATE_LIMIT'}:
        return 'ai_rate_limited'
    if code == 'USAGE_BUDGET_EXCEEDED':
        return 'ai_budget_limited'
    if code == 'ACCESS_DENIED':
        return 'ai_denied'
    if code == 'MONTHLY_BUDGET_REACHED':
        return 'ai_monthly_budget'
    if code in _REPHRASE_CODES:
        return 'ai_rephrase'
    if code == 'INPUT_LIMIT_EXCEEDED':
        return 'ai_input_limit'
    if code == 'OUTPUT_LIMIT_EXCEEDED':
        return 'ai_output_limit'
    if code in {'CONFIGURATION_UNAVAILABLE', 'MISSING_API_KEY', 'INVALID_CONFIGURATION',
                'AUTHENTICATION_FAILURE'}:
        return 'ai_config_error'
    if code == 'CONTEXT_INVALID':
        return 'ai_query_invalid'
    return 'ai_provider_failed'


def failure_message(exc, locale: str) -> str:
    """User-facing failure text (never content): the cause sentence by class, plus the retry note."""
    kind = refusal_kind(exc.code, getattr(exc, 'ref', None))
    if kind is None:
        return label(_failure_label(exc.code), locale)
    if kind == 'ai_check':
        message = label('ai_check_failed', locale)
    else:
        message = _reason_explanation(getattr(exc, 'ref', None), locale) or label('ai_rephrase', locale)
    if getattr(exc, 'retried', False):
        message += ' ' + label('ai_retried', locale)
    return message
