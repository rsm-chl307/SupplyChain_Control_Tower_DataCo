"""Stage 2 local validation rehearsal; no network or real dispatch route.

The runner accepts only its exact offline mock provider and OFFLINE_MOCK count
evidence. It prepares the six requested stages without unlocking P5.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.decision_controls import (
    OfflineBudgetGate, PreparedEnvelope, TokenCountEvidence,
    prepare_envelope, verify_count_for_offline_accounting,
)
from src.ai_copilot.decision_prep import (
    FIXED_MODEL_ID, PreparationRejected, build_context, validate_response,
)
from src.ai_copilot.provider_base import ProviderResult


@dataclass(frozen=True)
class PreparedTrial:
    review: ValidatedBrief
    context: dict
    question: str
    envelope: PreparedEnvelope


@dataclass(frozen=True)
class TrialResult:
    role: str
    context_id: str
    request_sha256: str
    reservation_id: str
    provider_status: str
    usage_state: str
    response: dict


class OfflineMockGenerationProvider:
    """One-shot fake provider; sees a fake key but never stores or logs it."""

    def __init__(self, result: ProviderResult) -> None:
        self._result = result
        self.calls = 0
        self.received_credential = False

    def execute(self, envelope: PreparedEnvelope, *, api_key: str) -> ProviderResult:
        if self.calls:
            raise PreparationRejected("Mock provider cannot retry")
        if (type(envelope) is not PreparedEnvelope or not isinstance(api_key, str)
                or not api_key.startswith("sk-") or len(api_key) < 20):
            raise PreparationRejected("Mock provider credential unavailable")
        self.calls += 1
        self.received_credential = True
        return self._result


class LocalValidationRunner:
    """Bind synthetic trial, local credential, mock Count, mock budget and response."""

    def __init__(self, credential: LocalValidationFileCredential,
                 budget: OfflineBudgetGate) -> None:
        if type(credential) is not LocalValidationFileCredential or type(budget) is not OfflineBudgetGate:
            raise PreparationRejected("Explicit local credential and offline budget required")
        self._credential = credential
        self._budget = budget

    def prepare(self, review: ValidatedBrief, *, role: str, question: str,
                now: datetime) -> PreparedTrial:
        context = build_context(review, role=role, now=now)
        envelope = prepare_envelope(context, question, review=review)
        if envelope.model_id != FIXED_MODEL_ID:
            raise PreparationRejected("Fixed model changed")
        return PreparedTrial(review, context, question, envelope)

    def run_mock(self, trial: PreparedTrial, evidence: TokenCountEvidence,
                 provider: OfflineMockGenerationProvider, *,
                 task_id: str, session_id: str) -> TrialResult:
        if type(trial) is not PreparedTrial or type(provider) is not OfflineMockGenerationProvider:
            raise PreparationRejected("Only prepared trial and offline mock provider are allowed")
        current = prepare_envelope(trial.context, trial.question, review=trial.review)
        if current != trial.envelope:
            raise PreparationRejected("Trial request changed")
        count = verify_count_for_offline_accounting(current, evidence)
        # Authentication/basic request is a local file read and mock handoff only.
        # Missing key stops before any usage reservation or provider call.
        key = self._credential.get_api_key()
        if not isinstance(key, str) or not key.startswith("sk-"):
            raise PreparationRejected("Local validation credential unavailable")
        reservation = self._budget.reserve_mock(current, evidence,
                                                task_id=task_id, session_id=session_id)
        try:
            result = provider.execute(current, api_key=key)
        except Exception:
            self._budget.reconcile_mock(reservation, input_tokens=None,
                                        output_tokens=None)
            raise PreparationRejected("Mock provider execution failed") from None
        if (type(result) is not ProviderResult or result.status != "SUCCEEDED"
                or result.returned_model_id != FIXED_MODEL_ID):
            self._budget.reconcile_mock(reservation, input_tokens=None,
                                        output_tokens=None)
            raise PreparationRejected("Mock provider outcome invalid")
        usage = result.usage
        if (type(usage) is not dict or type(usage.get("input_tokens")) is not int
                or type(usage.get("output_tokens")) is not int):
            self._budget.reconcile_mock(reservation, input_tokens=None,
                                        output_tokens=None)
            raise PreparationRejected("Mock provider usage unavailable")
        state = self._budget.reconcile_mock(reservation,
                                            input_tokens=usage["input_tokens"],
                                            output_tokens=usage["output_tokens"])
        if state != "RECONCILED" or usage["input_tokens"] != count:
            raise PreparationRejected("Count and Generation usage differ or exceed limits")
        if type(result.raw_response) is not bytes:
            raise PreparationRejected("Mock structured response unavailable")
        response = validate_response(result.raw_response, trial.context, review=trial.review)
        return TrialResult(trial.context["role"], trial.context["context_id"],
                           current.wire_sha256, reservation, result.status, state, response)
