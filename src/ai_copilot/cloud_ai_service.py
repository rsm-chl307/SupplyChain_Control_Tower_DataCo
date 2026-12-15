"""Backend-only safety gate for the existing Streamlit Cloud AI path.

All counters are process-local and deliberately conservative. This module does
not provide a durable global quota, provider-side spend cap, or real dispatch.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from threading import Lock
import hashlib
import json
import logging
import re
import time
from typing import Callable, Mapping

from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.cloud_access import ai_access_authorized
from src.ai_copilot.cloud_question import (
    CloudQuestionRequest, _issue_service_ticket, cloud_response_arguments, prepare_cloud_question,
)
from src.ai_copilot.cloud_question import CloudProviderFailure
from src.ai_brief.contract import canonical_bytes
from src.ai_copilot.provider_base import ProviderBlocked, ProviderResult
from src.ai_copilot.response_contract import ResponseOutcome, classify_response
from src.ai_copilot.cloud_question import (
    CloudHTTPResponse, CloudResponsesTransport, HTTPSResponsesTransport, MAX_HTTP_RESPONSE_BYTES,
)
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_prep import FIXED_MODEL_ID
from src.ai_copilot.http_safety import GenerationHTTPResponse, safe_error_metadata
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    LocalToolAnswer, SAFETY_REASONS, namespace_execution, no_tool_rejection_reasons, real_data_claim,
    rejection_diagnostics, salvage_structured_answer, validate_tool_explanation, verified_cited_facts,
    _segment_failures,
)
from src.ai_copilot.stage6_local_validation import (
    MAX_OUTPUT_TOKENS as TOOL_MAX_OUTPUT_TOKENS, MAX_TOOL_CALLS, MAX_TOOL_ROUNDS, NOT_AVAILABLE_REASONS,
    ParsedTurn, PreparedToolRequest, Stage6Rejected, _request_payload, evaluate_explanation_v2,
    not_available_output, parse_tool_turn, prepare_explanation_retry_request, prepare_selection_request,
    prepare_selection_retry_request, prepare_tool_round_request, reply_language, v2_depths,
)
from src.ai_copilot.metric_catalog import static_number_text


_LOG = logging.getLogger(__name__)


MAX_INPUT_BYTES = 60_000  # Full request byte proxy; not an exact provider token count.
MAX_OUTPUT_TOKENS = 500
MAX_OUTPUT_BYTES = 16_000
SESSION_REQUEST_LIMIT = 8
SESSION_INPUT_BYTES_LIMIT = 480_000
PROCESS_DAILY_REQUEST_LIMIT = 30  # Default when the Secrets override is absent.
# Owner-approved temporary override for the Stage 8 evaluation (2026-12-01):
# Secrets AI_PROCESS_DAILY_QUESTION_LIMIT, an integer 1..500. Remove it to return to 30.
MAX_PROCESS_DAILY_REQUEST_LIMIT = 500
MIN_REQUEST_INTERVAL_SECONDS = 1.0
WINDOW_SECONDS = 60.0
WINDOW_REQUEST_LIMIT = 3

# Coverage redesign Q7 (Owner decision 2026-12-08): the model decides how many functions to call, within
# MAX_TOOL_ROUNDS (4) rounds and TOOL_MAX_RESULT_BYTES (128 KB) of tool results per question. Worst case per
# question: 4 tool rounds + 1 answer turn + 1 retry. Every turn is reserved from its real request size.
TOOL_MAX_MODEL_TURNS = MAX_TOOL_ROUNDS + 2
TOOL_MAX_RESULT_BYTES = 131_072
# One request must hold 128 KB of results plus instructions, tools, question, history and carried calls
# (Q7; Owner decision 2026-12-05 was 64,000 for one result).
TOOL_MAX_INPUT_BYTES = 192_000
# Owner decision 2026-12-05: the estimated reserve for one tool question may not exceed US$0.04.
TOOL_QUESTION_RESERVE_USD_CAP = Decimal("0.04")
TOOL_TIMEOUT_SECONDS = 60.0
SPEND_LIMIT_ERROR_CODES = frozenset({
    "project_spend_limit_exceeded", "organization_spend_limit_exceeded",
    "organization_usage_limit_exceeded", "credit_balance_exhausted",
})


def daily_question_limit(settings: Mapping[str, object]) -> int:
    """Per-process daily cap: Secrets override (1..500) or the default; invalid fails closed."""
    try:
        value = settings.get("AI_PROCESS_DAILY_QUESTION_LIMIT")
    except Exception:
        raise CloudAIRejected("CONFIGURATION_UNAVAILABLE") from None
    if value is None:
        return PROCESS_DAILY_REQUEST_LIMIT
    if type(value) is not int or not 1 <= value <= MAX_PROCESS_DAILY_REQUEST_LIMIT:
        raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
    return value


_SAFE_REF = re.compile(r"[A-Z][A-Z0-9_]{2,47}")


# D1 (Stage 8, 2026-12-02): refs carry the failing phase so Buyer and other failures
# can be located without server logs. SEL_ selection, NT_ answer without a tool,
# TL_ tool execution, EX_ explanation.
PHASE_PREFIXES = ("SEL_", "NT_", "TL_", "EX_")


def phase_ref(prefix: str, code: object) -> str | None:
    """Prefix a rule identifier with its phase; None when it is not a safe identifier."""
    if prefix not in PHASE_PREFIXES or not isinstance(code, str):
        return None
    ref = (prefix + code)[:48]
    return ref if _SAFE_REF.fullmatch(ref) else None


class CloudAIRejected(RuntimeError):
    """Safe reason code; never includes question, response, password or key.

    ``ref`` is an optional diagnostic rule identifier (for example
    ``ROLE_FORBIDDEN`` or ``SUMMARY_UNVERIFIED_NUMBER``) shown to the user so a
    fail-closed answer can be diagnosed without server logs. Only fixed
    upper-case identifiers are kept; anything else is dropped.
    """

    def __init__(self, code: str, ref: str | None = None) -> None:
        self.code = code
        self.ref = ref if isinstance(ref, str) and _SAFE_REF.fullmatch(ref) else None
        # Rejected-draft diagnostics (Owner request 2026-12-11): kept in memory for the debug view only;
        # never logged, never part of the message.
        self.diagnostics: tuple[dict, ...] = ()
        # Refusal feedback (Owner decision 2026-12-15, phase 1 A+B+C): whether an automatic retry was made, and
        # for a non-safety answer refusal the plan numbers the draft cited, copied by code from the tool results.
        self.retried = False
        self.verified_facts: tuple[dict, ...] = ()
        self.executions: tuple = ()
        super().__init__(code)


@dataclass(frozen=True)
class PricePolicy:
    model: str
    input_usd_per_million: Decimal
    output_usd_per_million: Decimal
    session_estimated_usd_limit: Decimal

    @classmethod
    def from_settings(cls, settings: Mapping[str, object]) -> "PricePolicy | None":
        names = ("AI_PRICE_MODEL_ID", "AI_PRICE_INPUT_USD_PER_MILLION",
                 "AI_PRICE_OUTPUT_USD_PER_MILLION", "AI_SESSION_ESTIMATED_USD_LIMIT")
        try:
            values = [settings.get(name) for name in names]
        except Exception:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE") from None
        if all(value is None for value in values):
            return None
        try:
            if (any(value is None for value in values) or not isinstance(values[0], str)
                    or not values[0] or len(values[0]) > 120):
                raise ValueError
            prices = tuple(Decimal(str(value)) for value in values[1:])
            if any(not value.is_finite() or value <= 0 for value in prices):
                raise ValueError
            return cls(values[0], *prices)
        except (InvalidOperation, ValueError, TypeError):
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE") from None

    def reserved_cost(self, input_bytes: int, output_tokens: int) -> Decimal:
        return ((self.input_usd_per_million * input_bytes
                 + self.output_usd_per_million * output_tokens) / Decimal(1_000_000))


@dataclass
class _SessionUse:
    timestamps: list[float] = field(default_factory=list)
    digests: set[str] = field(default_factory=set)
    input_bytes: int = 0
    output_reserved: int = 0
    estimated_usd_reserved: Decimal = Decimal(0)


@dataclass(frozen=True)
class CloudAIAnswer:
    outcome: ResponseOutcome
    request_digest: str
    input_bytes: int
    output_token_cap: int
    provider_usage: dict | None
    estimated_usd_reserved: Decimal | None
    model_id: str
    provider_request_id: str | None


@dataclass(frozen=True)
class CloudToolAnswer:
    """Source-verified answer from the real-model tool loop (no prompt or raw text kept)."""

    answer: LocalToolAnswer
    role: str
    tool_name: str | None
    provider_usage: dict
    estimated_usd_reserved: Decimal
    model_id: str
    provider_request_ids: tuple[str, ...]
    # Coverage redesign Q2c (2026-12-08): True when the answer came from the one automatic retry
    # or was salvaged after it.
    retried: bool = False
    # Coverage redesign Q7 (2026-12-08): every function executed, the number of tool rounds, and whether a
    # ceiling (rounds, calls, result bytes or the per-question cost cap) stopped further reads.
    tool_names: tuple[str, ...] = ()
    rounds: int = 0
    limit_reached: bool = False


class CloudAIService:
    """One backend contract for Fake/Mock now and a separately authorized provider later."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._sessions: dict[str, _SessionUse] = {}
        self._daily_day: int | None = None
        self._daily_requests = 0
        # Set when the provider reports a spend/credit limit; AI stays off in this
        # process until the UTC month changes. The provider hard limit is the guarantee.
        self._budget_exhausted_month: tuple[int, int] | None = None

    def _reserve(self, nonce: str, digest: str, input_bytes: int, output_tokens: int,
                 reserve: Decimal | None, price: "PricePolicy | None", timestamp: float, *,
                 input_limit: int, output_limit: int, daily_limit: int) -> None:
        """Apply the shared process/session limits and reserve before any dispatch."""
        with self._lock:
            day = int(timestamp // 86_400)
            if self._daily_day != day:
                self._daily_day, self._daily_requests = day, 0
                self._sessions = {key: value for key, value in self._sessions.items()
                                  if value.timestamps and timestamp - value.timestamps[-1] < 1800}
            if self._daily_requests >= daily_limit:
                raise CloudAIRejected("RATE_LIMIT_EXCEEDED")
            usage = self._sessions.setdefault(nonce, _SessionUse())
            recent = [when for when in usage.timestamps if timestamp - when < WINDOW_SECONDS]
            if (digest in usage.digests
                    or (usage.timestamps and timestamp - usage.timestamps[-1] < MIN_REQUEST_INTERVAL_SECONDS)):
                raise CloudAIRejected("DUPLICATE_OR_TOO_FAST")
            if len(recent) >= WINDOW_REQUEST_LIMIT or len(usage.timestamps) >= SESSION_REQUEST_LIMIT:
                raise CloudAIRejected("RATE_LIMIT_EXCEEDED")
            if (usage.input_bytes + input_bytes > input_limit
                    or usage.output_reserved + output_tokens > output_limit):
                raise CloudAIRejected("USAGE_BUDGET_EXCEEDED")
            if (price is not None and usage.estimated_usd_reserved + reserve
                    > price.session_estimated_usd_limit):
                raise CloudAIRejected("USAGE_BUDGET_EXCEEDED")
            # Reserve before external code. Never refund uncertain executions.
            usage.timestamps.append(timestamp)
            usage.digests.add(digest)
            usage.input_bytes += input_bytes
            usage.output_reserved += output_tokens
            if reserve is not None:
                usage.estimated_usd_reserved += reserve
            self._daily_requests += 1

    def _reserve_turn(self, nonce: str, cost: Decimal, input_bytes: int, price: "PricePolicy",
                      question_cost: Decimal, timestamp: float, *, daily_limit: int,
                      count_daily: bool) -> bool:
        """Reserve one more model turn of a tool question from its real request size (Q7).

        The per-question cap includes every turn and the retry. ``count_daily`` marks the one automatic
        retry, which counts toward the daily quota (Q2c). Returns False, without reserving, when a limit
        would be exceeded; the caller then answers from what it has, salvages, or refuses.
        """
        with self._lock:
            day = int(timestamp // 86_400)
            usage = self._sessions.get(nonce)
            if (usage is None or question_cost + cost > TOOL_QUESTION_RESERVE_USD_CAP
                    or usage.estimated_usd_reserved + cost > price.session_estimated_usd_limit
                    or (count_daily and (self._daily_day != day or self._daily_requests >= daily_limit))):
                return False
            usage.input_bytes += input_bytes
            usage.output_reserved += TOOL_MAX_OUTPUT_TOKENS
            usage.estimated_usd_reserved += cost
            if count_daily:
                self._daily_requests += 1
            return True

    def _settle(self, nonce: str, reserved: Decimal, actual: Decimal) -> None:
        """Lower a completed turn's reservation to the provider-reported usage (never raised, never below)."""
        with self._lock:
            usage = self._sessions.get(nonce)
            if usage is not None and Decimal(0) <= actual < reserved:
                usage.estimated_usd_reserved -= reserved - actual

    def ask(self, session: Mapping[str, object], settings: Mapping[str, object],
            review: ValidatedBrief, question: str,
            execute: Callable[[CloudQuestionRequest], ProviderResult], *,
            prior_turns: tuple[tuple[str, str], ...] = (),
            now: float | None = None) -> CloudAIAnswer:
        """Authenticate, reserve conservative limits, dispatch once, validate.

        The callable is invoked at most once. A timeout or uncertain result
        consumes the reservation and is never retried here.
        """
        timestamp = time.time() if now is None else now
        if not ai_access_authorized(session, settings, now=timestamp):
            raise CloudAIRejected("ACCESS_DENIED")
        nonce = session.get("_ai_access_nonce")
        if not isinstance(nonce, str):
            raise CloudAIRejected("ACCESS_DENIED")
        if not callable(execute):
            raise CloudAIRejected("PROVIDER_UNAVAILABLE")
        try:
            enabled = settings.get("AI_REAL_PROVIDER_ENABLED", False)
            model = settings.get("AI_MODEL_ID", "offline-fixture-only")
        except Exception:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE") from None
        if type(enabled) is not bool or not isinstance(model, str) or not model:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        if enabled and model == "offline-fixture-only":
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        daily_limit = daily_question_limit(settings)
        try:
            bound = prepare_cloud_question(review, question, prior_turns=prior_turns,
                                           model_snapshot=model)
            arguments = cloud_response_arguments(bound)
        except (ProviderBlocked, ValueError, TypeError, KeyError, OSError, UnicodeError):
            raise CloudAIRejected("CONTEXT_INVALID") from None
        # Include instructions, output schema and metadata as well as Brief.
        try:
            wire_body = canonical_bytes(arguments)
            input_bytes = len(wire_body)
        except (TypeError, ValueError, UnicodeError):
            raise CloudAIRejected("CONTEXT_INVALID") from None
        if input_bytes > MAX_INPUT_BYTES or bound.provider_request.max_output_tokens > MAX_OUTPUT_TOKENS:
            raise CloudAIRejected("INPUT_LIMIT_EXCEEDED")
        price = PricePolicy.from_settings(settings)
        if enabled and price is None:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        if price is not None and price.model != arguments["model"]:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        reserve = price.reserved_cost(input_bytes, MAX_OUTPUT_TOKENS) if price else None
        bound = replace(bound, wire_body=wire_body,
                        wire_digest=hashlib.sha256(wire_body).hexdigest())

        self._reserve(nonce, bound.request_digest, input_bytes, MAX_OUTPUT_TOKENS, reserve, price,
                      timestamp, input_limit=SESSION_INPUT_BYTES_LIMIT,
                      output_limit=SESSION_REQUEST_LIMIT * MAX_OUTPUT_TOKENS,
                      daily_limit=daily_limit)

        try:
            if enabled:
                bound = replace(bound, service_ticket=_issue_service_ticket(
                    bound.request_digest, bound.wire_digest))
            result = execute(bound)
        except CloudProviderFailure as exc:
            _LOG.warning("Cloud AI provider failure category=%s", exc.code)
            raise CloudAIRejected(exc.code) from None
        except (TimeoutError, ConnectionError):
            _LOG.warning("Cloud AI provider outcome uncertain")
            raise CloudAIRejected("PROVIDER_OUTCOME_UNKNOWN") from None
        except Exception:
            _LOG.warning("Cloud AI provider execution failed")
            raise CloudAIRejected("PROVIDER_ERROR") from None
        if type(result) is not ProviderResult:
            raise CloudAIRejected("INVALID_RESPONSE")
        if result.status == "INCOMPLETE":
            raise CloudAIRejected("OUTPUT_LIMIT_EXCEEDED")
        if result.status == "UNKNOWN_OUTCOME":
            raise CloudAIRejected("PROVIDER_OUTCOME_UNKNOWN")
        if result.status in {"DEFINITIVE_ERROR", "REFUSED"}:
            raise CloudAIRejected("PROVIDER_ERROR")
        if result.status != "SUCCEEDED" or not isinstance(result.raw_response, bytes):
            raise CloudAIRejected("INVALID_RESPONSE")
        if len(result.raw_response) > MAX_OUTPUT_BYTES:
            raise CloudAIRejected("OUTPUT_LIMIT_EXCEEDED")
        provider_usage = result.usage
        if provider_usage is not None:
            if (not isinstance(provider_usage, dict)
                    or type(provider_usage.get("input_tokens")) is not int
                    or type(provider_usage.get("output_tokens")) is not int
                    or provider_usage["input_tokens"] < 0 or provider_usage["output_tokens"] < 0):
                raise CloudAIRejected("INVALID_RESPONSE")
            if (provider_usage["input_tokens"] > MAX_INPUT_BYTES
                    or provider_usage["output_tokens"] > MAX_OUTPUT_TOKENS):
                raise CloudAIRejected("USAGE_BUDGET_EXCEEDED")
            provider_usage = {key: provider_usage[key] for key in ("input_tokens", "output_tokens")}
        try:
            outcome = classify_response(result.raw_response, review, provider_status=result.status)
        except Exception:
            _LOG.warning("Cloud AI response validation failed")
            raise CloudAIRejected("INVALID_RESPONSE") from None
        if outcome.status != "VALIDATED":
            raise CloudAIRejected("INVALID_RESPONSE")
        return CloudAIAnswer(outcome, bound.request_digest, input_bytes,
                             MAX_OUTPUT_TOKENS, provider_usage, reserve,
                             bound.provider_request.model_snapshot, result.provider_request_id)

    @staticmethod
    def _utc_month(timestamp: float) -> tuple[int, int]:
        moment = time.gmtime(timestamp)
        return moment.tm_year, moment.tm_mon

    def _dispatch_tool_turn(self, request: PreparedToolRequest, *, key: str,
                            transport: CloudResponsesTransport, timestamp: float) -> GenerationHTTPResponse:
        """One HTTPS call for one prepared turn; never retried."""
        if len(request.wire) > TOOL_MAX_INPUT_BYTES:
            raise CloudAIRejected("INPUT_LIMIT_EXCEEDED")
        try:
            response = transport.create(request.wire, api_key=key, timeout_seconds=TOOL_TIMEOUT_SECONDS)
        except (TimeoutError, ConnectionError, OSError):
            _LOG.warning("Cloud AI tool turn outcome uncertain phase=%s", request.phase)
            raise CloudAIRejected("PROVIDER_OUTCOME_UNKNOWN") from None
        except Exception:
            _LOG.warning("Cloud AI tool turn transport failed phase=%s", request.phase)
            raise CloudAIRejected("PROVIDER_ERROR") from None
        if type(response) is not CloudHTTPResponse or not isinstance(response.body, bytes):
            raise CloudAIRejected("PROVIDER_OUTCOME_UNKNOWN")
        if response.status_code in (401, 403):
            raise CloudAIRejected("AUTHENTICATION_FAILURE")
        if response.status_code == 429:
            _, code, _ = safe_error_metadata(response.body)
            if code in SPEND_LIMIT_ERROR_CODES:
                with self._lock:
                    self._budget_exhausted_month = self._utc_month(timestamp)
                _LOG.warning("Cloud AI provider spend limit reached code=%s", code)
                raise CloudAIRejected("MONTHLY_BUDGET_REACHED")
            raise CloudAIRejected("PROVIDER_RATE_LIMIT")
        if not 200 <= response.status_code < 300:
            _LOG.warning("Cloud AI tool turn HTTP status=%s phase=%s", response.status_code, request.phase)
            raise CloudAIRejected("PROVIDER_ERROR")
        if len(response.body) > MAX_HTTP_RESPONSE_BYTES:
            raise CloudAIRejected("OUTPUT_LIMIT_EXCEEDED")
        return GenerationHTTPResponse(response.status_code, response.body, response.request_id)

    def ask_with_tools(self, session: Mapping[str, object], settings: Mapping[str, object],
                       review: ValidatedBrief, harness, role: str, question: str, *,
                       transport: CloudResponsesTransport | None = None,
                       now: float | None = None,
                       prior_turns: tuple[tuple[str, str], ...] = ()) -> CloudToolAnswer:
        """Password-gated, budgeted tool loop with the real model (coverage redesign P2).

        Selection (auto, role-filtered tools, parallel calls) -> local contract/role validation ->
        Gateway execution on the synthetic Planning Run -> results fed back; the model may call more
        functions (Q7, at most 4 rounds, 8 calls and 128 KB of results) or answer. The answer is
        validated fact-by-fact against every tool result; one automatic retry, then salvage (Q2c/Q9).
        ``prior_turns`` (Q8) are the last three questions with a short answer, for references only.
        Transport and provider errors are never retried.
        """
        timestamp = time.time() if now is None else now
        if not ai_access_authorized(session, settings, now=timestamp):
            raise CloudAIRejected("ACCESS_DENIED")
        nonce = session.get("_ai_access_nonce")
        if not isinstance(nonce, str):
            raise CloudAIRejected("ACCESS_DENIED")
        try:
            enabled = settings.get("AI_REAL_PROVIDER_ENABLED", False)
            model = settings.get("AI_MODEL_ID")
        except Exception:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE") from None
        if enabled is not True or model != FIXED_MODEL_ID:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        price = PricePolicy.from_settings(settings)
        if price is None or price.model != FIXED_MODEL_ID:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        daily_limit = daily_question_limit(settings)
        with self._lock:
            if self._budget_exhausted_month == self._utc_month(timestamp):
                raise CloudAIRejected("MONTHLY_BUDGET_REACHED")
        if role not in ("PLANNER", "BUYER") or harness is None:
            raise CloudAIRejected("CONTEXT_INVALID")
        try:
            selection_request = prepare_selection_request(
                review, role=role, question=question, selection_mode="auto",
                answer_format="v2", prior_turns=prior_turns)
            gateway = LocalPlanningToolGateway(review, role=role, harness=harness, copilot=True)
        except (Stage6Rejected, LocalToolRejected, ValueError, TypeError, KeyError):
            raise CloudAIRejected("CONTEXT_INVALID") from None
        if gateway.context_id != selection_request.context_id:
            raise CloudAIRejected("CONTEXT_INVALID")
        if len(selection_request.wire) > TOOL_MAX_INPUT_BYTES:
            raise CloudAIRejected("INPUT_LIMIT_EXCEEDED")
        # Q7: reserve from the real request size; the first turn must leave room for a worst-case answer turn.
        worst_turn = price.reserved_cost(TOOL_MAX_INPUT_BYTES, TOOL_MAX_OUTPUT_TOKENS)
        first_cost = price.reserved_cost(len(selection_request.wire), TOOL_MAX_OUTPUT_TOKENS)
        if first_cost + worst_turn > TOOL_QUESTION_RESERVE_USD_CAP:
            raise CloudAIRejected("CONFIGURATION_UNAVAILABLE")
        self._reserve(nonce, selection_request.wire_sha256, len(selection_request.wire),
                      TOOL_MAX_OUTPUT_TOKENS, first_cost, price, timestamp,
                      input_limit=SESSION_REQUEST_LIMIT * TOOL_MAX_MODEL_TURNS * TOOL_MAX_INPUT_BYTES,
                      output_limit=SESSION_REQUEST_LIMIT * TOOL_MAX_MODEL_TURNS * TOOL_MAX_OUTPUT_TOKENS,
                      daily_limit=daily_limit)
        try:
            key = credential_provider("streamlit_cloud", secrets=settings).get_api_key()
        except CredentialUnavailable:
            raise CloudAIRejected("MISSING_API_KEY") from None
        transport = transport if transport is not None else HTTPSResponsesTransport()
        loop = _ToolLoop(self, nonce, price, timestamp, daily_limit, key, transport, gateway, question)
        try:
            return loop.run(selection_request, first_cost, role)
        except CloudAIRejected as exc:
            exc.retried = loop.retried  # The refusal message must not say "nothing was retried" when it was.
            raise


class _ToolLoop:
    """State of one tool question (Q7): turns, budget, executions and ceilings."""

    def __init__(self, service: CloudAIService, nonce: str, price: PricePolicy, timestamp: float,
                 daily_limit: int, key: str, transport, gateway: LocalPlanningToolGateway,
                 question: str) -> None:
        self.service, self.nonce, self.price, self.timestamp = service, nonce, price, timestamp
        self.daily_limit, self.key, self.transport, self.gateway = daily_limit, key, transport, gateway
        self.question = question
        self.cost = Decimal(0)
        self.request_ids: list[str] = []
        self.usage = {"input_tokens": 0, "output_tokens": 0}
        self.executions: list = []
        self.groups: list = []
        self.seen_calls: set[bytes] = set()
        self.calls_used = 0
        self.result_bytes = 0
        self.rounds = 0
        self.limit_reached = False
        self.retried = False
        self.not_available: list[str] = []

    # -- budget and dispatch ----------------------------------------------------------------------

    def _turn_cost(self, request: PreparedToolRequest) -> Decimal:
        return self.price.reserved_cost(len(request.wire), TOOL_MAX_OUTPUT_TOKENS)

    def reserve(self, request: PreparedToolRequest, *, count_daily: bool = False) -> bool:
        if len(request.wire) > TOOL_MAX_INPUT_BYTES:
            raise CloudAIRejected("INPUT_LIMIT_EXCEEDED")
        cost = self._turn_cost(request)
        if not self.service._reserve_turn(self.nonce, cost, len(request.wire), self.price, self.cost,
                                          self.timestamp, daily_limit=self.daily_limit,
                                          count_daily=count_daily):
            return False
        self.cost += cost
        return True

    def dispatch(self, request: PreparedToolRequest) -> GenerationHTTPResponse:
        """Send one reserved turn; settle the reservation to the reported usage afterwards."""
        response = self.service._dispatch_tool_turn(request, key=self.key, transport=self.transport,
                                                    timestamp=self.timestamp)
        try:
            usage = json.loads(response.body)["usage"]
            used = {name: usage[name] for name in ("input_tokens", "output_tokens")}
            if any(type(v) is not int or v < 0 for v in used.values()):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise CloudAIRejected("INVALID_RESPONSE") from None
        if isinstance(response.request_id, str):
            self.request_ids.append(response.request_id)
        for name in self.usage:
            self.usage[name] += used[name]
        reserved = self._turn_cost(request)
        actual = self.price.reserved_cost(used["input_tokens"], used["output_tokens"])
        if actual < reserved:
            self.service._settle(self.nonce, reserved, actual)
            self.cost -= reserved - actual
        return response

    # -- tool execution ---------------------------------------------------------------------------

    def execute_round(self, turn: ParsedTurn) -> tuple[dict, ...]:
        """Execute one round of calls; a call that returns no verified data gets a code-built output."""
        outputs = []
        for call in turn.calls:
            identity = canonical_bytes({"name": call.get("name"), "arguments": call.get("arguments")})
            reason = None
            if identity in self.seen_calls:
                reason = "DUPLICATE_CALL"
            elif self.calls_used >= MAX_TOOL_CALLS:
                reason = "TOOL_CALL_LIMIT_REACHED"
            if reason is None:
                self.seen_calls.add(identity)
                self.calls_used += 1
                try:
                    execution = self.gateway.execute(call)
                except LocalToolRejected as exc:
                    if exc.code not in NOT_AVAILABLE_REASONS:
                        _LOG.warning("Cloud AI tool execution rejected code=%s", exc.code)
                        raise CloudAIRejected("TOOL_REJECTED", phase_ref("TL_", exc.code)) from None
                    reason = exc.code
                else:
                    execution, self.groups = namespace_execution(execution, self.groups)
                    size = len(canonical_bytes(execution.result))
                    if self.result_bytes + size > TOOL_MAX_RESULT_BYTES:
                        reason = "TOOL_RESULT_LIMIT_REACHED"
                    else:
                        self.result_bytes += size
                        self.executions.append(execution)
                        outputs.append(execution.as_response_item())
                        continue
            if reason in ("TOOL_CALL_LIMIT_REACHED", "TOOL_RESULT_LIMIT_REACHED"):
                self.limit_reached = True
            self.not_available.append(reason)
            outputs.append(not_available_output(call["call_id"], reason))
        return tuple(outputs)

    def next_request(self, previous: PreparedToolRequest, turn: ParsedTurn,
                     outputs: tuple[dict, ...]) -> tuple[PreparedToolRequest, bool]:
        """Build and reserve the next turn; offer more tools only while every ceiling leaves room (Q7)."""
        try:
            more = (self.rounds < MAX_TOOL_ROUNDS and self.calls_used < MAX_TOOL_CALLS
                    and self.result_bytes < TOOL_MAX_RESULT_BYTES)
            if more:
                request = prepare_tool_round_request(previous, turn, outputs, offer_tools=True)
                # A tool turn is optional: it must leave room for a worst-case answer turn.
                room = (self.cost + self._turn_cost(request)
                        + self.price.reserved_cost(TOOL_MAX_INPUT_BYTES, TOOL_MAX_OUTPUT_TOKENS))
                if len(request.wire) <= TOOL_MAX_INPUT_BYTES and room <= TOOL_QUESTION_RESERVE_USD_CAP:
                    if self.reserve(request):
                        return request, True
            # A ceiling stops further reads; the model answers from what it has (marked PARTIAL).
            self.limit_reached = True
            request = prepare_tool_round_request(previous, turn, outputs, offer_tools=False)
        except Stage6Rejected as exc:
            raise CloudAIRejected("TOOL_REJECTED", phase_ref("TL_", exc.code)) from None
        if not self.executions:
            # Nothing verified to explain: refuse with the first reason (for example NO_MATCHING_RECORDS).
            raise CloudAIRejected("TOOL_REJECTED", phase_ref("TL_", self.not_available[0]
                                                             if self.not_available else "RESULT_INVALID"))
        if not self.reserve(request):
            raise CloudAIRejected("USAGE_BUDGET_EXCEEDED")
        return request, False

    # -- the loop ---------------------------------------------------------------------------------

    def parse(self, response: GenerationHTTPResponse, request: PreparedToolRequest) -> ParsedTurn:
        try:
            return parse_tool_turn(response, request)
        except Stage6Rejected as exc:
            phase = "SEL_" if request.phase.startswith("SELECTION") else "EX_"
            code = "TOOL_SELECTION_REJECTED" if phase == "SEL_" else "ANSWER_REJECTED"
            _LOG.warning("Cloud AI turn rejected phase=%s code=%s", request.phase, exc.code)
            raise CloudAIRejected(code, phase_ref(phase, exc.code)) from None

    def no_tool_answer(self, text: str):
        """(answer, reasons) for a reply without a function call."""
        # Concept answers may repeat static glossary constants (formulas, units),
        # never Planning values (Owner decision 2026-12-02).
        static = static_number_text(self.question, reply_language(self.question))
        try:
            answer = validate_tool_explanation((), {"summary": text, "facts": []},
                                               question=self.question, static_text=static)
        except LocalToolRejected:
            return None, no_tool_rejection_reasons(text, self.question, static) or ("SHAPE_INVALID",)
        if real_data_claim(answer.summary):
            # Owner decision Q2a (2026-12-08): the synthetic plan is never presented as real data.
            return None, ("REAL_DATA_CLAIM",)
        return answer, ()

    def run(self, selection_request: PreparedToolRequest, first_cost: Decimal, role: str) -> CloudToolAnswer:
        self.cost = first_cost
        request = selection_request
        turn = self.parse(self.dispatch(request), request)
        if not turn.calls:
            answer, reasons = self.no_tool_answer(turn.text or "")
            if answer is None:
                # P2 (P1 point 4): one retry for the reply without a function call; tools stay available.
                _LOG.warning("Cloud AI no-tool answer rejected reasons=%s; retrying", ",".join(reasons))
                retry = prepare_selection_retry_request(selection_request, reasons)
                if not self.reserve(retry, count_daily=True):
                    raise CloudAIRejected("ANSWER_REJECTED", phase_ref("NT_", reasons[0]))
                self.retried = True
                request = retry
                turn = self.parse(self.dispatch(request), request)
                if not turn.calls:
                    answer, reasons = self.no_tool_answer(turn.text or "")
                    if answer is None:
                        _LOG.warning("Cloud AI no-tool answer refused reasons=%s", ",".join(reasons))
                        raise CloudAIRejected("ANSWER_REJECTED", phase_ref("NT_", reasons[0]))
            if answer is not None:
                _LOG.info("Cloud AI tool loop completed tool=none usage=%s retried=%s", self.usage, self.retried)
                return CloudToolAnswer(answer, role, None, dict(self.usage), self.cost, FIXED_MODEL_ID,
                                       tuple(self.request_ids), self.retried)
        while True:
            self.rounds += 1
            outputs = self.execute_round(turn)
            request, offered = self.next_request(request, turn, outputs)
            response = self.dispatch(request)
            if offered:
                turn = self.parse(response, request)
                if turn.calls:
                    continue
            break
        answer = self.explain(response, request)
        if self.limit_reached and answer.answer_status == "ANSWERED":
            answer = replace(answer, answer_status="PARTIAL")
        if self.limit_reached:
            answer = replace(answer, repairs=tuple(dict.fromkeys(answer.repairs + ("TOOL_LIMIT_REACHED",))))
        if answer.warnings:
            # Owner decision 2026-12-02: Simplified Chinese is recorded, not blocked.
            _LOG.info("Cloud AI answer warnings=%s", ",".join(answer.warnings))
        if answer.repairs:
            _LOG.info("Cloud AI answer repairs=%s", ",".join(answer.repairs))
        names = tuple(dict.fromkeys(e.tool_name for e in self.executions))
        _LOG.info("Cloud AI tool loop completed tools=%s rounds=%s usage=%s retried=%s",
                  ",".join(names), self.rounds, self.usage, self.retried)
        return CloudToolAnswer(answer, role, self.executions[0].tool_name, dict(self.usage), self.cost,
                               FIXED_MODEL_ID, tuple(self.request_ids), self.retried, names, self.rounds,
                               self.limit_reached)

    def evaluate(self, response: GenerationHTTPResponse, request: PreparedToolRequest):
        try:
            return evaluate_explanation_v2(response, request, tuple(self.executions))
        except Stage6Rejected as exc:
            _LOG.warning("Cloud AI explanation output rejected code=%s", exc.code)
            raise CloudAIRejected("ANSWER_REJECTED", phase_ref("EX_", exc.code)) from None

    def explain(self, response: GenerationHTTPResponse, request: PreparedToolRequest) -> LocalToolAnswer:
        """Validate the answer; Q2c one automatic retry, then Q9 salvage; safety violations refuse."""
        executions = tuple(self.executions)
        evaluation = self.evaluate(response, request)
        answer = evaluation.answer
        if answer is not None:
            return answer
        _LOG.warning("Cloud AI explanation rejected reasons=%s; retrying", ",".join(evaluation.reasons))
        payload = _request_payload(request)
        depth, _ = v2_depths(payload, executions)
        question_text = payload.get("question")
        language = payload.get("reply_language")
        candidates = [evaluation]
        failing = ()
        if evaluation.salvageable:
            failing = tuple(i + 1 for i in _segment_failures(executions, evaluation.proposed, question_text)[0])
        try:
            retry_request = prepare_explanation_retry_request(request, evaluation.reasons, failing)
        except Stage6Rejected as exc:
            raise CloudAIRejected("TOOL_REJECTED", phase_ref("TL_", exc.code)) from None
        if self.reserve(retry_request, count_daily=True):
            self.retried = True
            second = self.evaluate(self.dispatch(retry_request), retry_request)
            answer = second.answer
            candidates.insert(0, second)
        # A safety violation in either attempt refuses the question; nothing is salvaged then.
        unsafe = any(set(candidate.reasons) & SAFETY_REASONS for candidate in candidates)
        for candidate in candidates if answer is None and not unsafe else ():
            answer = salvage_structured_answer(executions, candidate, question=question_text,
                                               depth=depth, reply_language=language)
            if answer is not None:
                break
        if answer is None:
            final = candidates[0].reasons or ("SHAPE_INVALID",)
            safety = [reason for candidate in candidates for reason in candidate.reasons
                      if reason in SAFETY_REASONS]
            _LOG.warning("Cloud AI explanation refused reasons=%s retried=%s", ",".join(final), self.retried)
            refused = CloudAIRejected("ANSWER_REJECTED", phase_ref("EX_", (safety or final)[0]))
            try:  # Attempts in order (first, then the retry); diagnostics never block the refusal.
                refused.diagnostics = tuple(rejection_diagnostics(executions, candidate, question_text)
                                            for candidate in reversed(candidates))
            except Exception:  # noqa: BLE001
                refused.diagnostics = ()
            if not safety:
                # Owner decision 2026-12-15 (B): the cited plan numbers, values copied from the tool results.
                try:
                    refused.verified_facts = verified_cited_facts(executions, tuple(candidates))
                    refused.executions = executions if refused.verified_facts else ()
                except Exception:  # noqa: BLE001
                    refused.verified_facts, refused.executions = (), ()
            raise refused
        return answer
