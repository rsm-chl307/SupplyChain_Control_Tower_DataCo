"""One-shot local strict JSON validation using the existing Planner contract."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
import socket

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.decision_controls import MAX_INPUT_TOKENS, PreparedEnvelope, validated_count_wire
from src.ai_copilot.decision_prep import (
    FIXED_MODEL_ID, MAX_OUTPUT_TOKENS, RESPONSE_SCHEMA, PreparationRejected,
    ResponseValidationRejected,
    validate_response,
)
from src.ai_copilot.real_basic_generation import (
    GenerationHTTPResponse, HTTPSGenerationTransport, RealAPIGenerationEvidence,
    RealGenerationRejected, _parse_response, verify_real_generation_evidence,
)
from src.ai_copilot.real_token_count import (
    RealAPITokenCountEvidence, _safe_error_field, verify_real_count_evidence,
)


@dataclass(frozen=True)
class RealAPIStructuredEvidence:
    source: str
    generation: RealAPIGenerationEvidence
    schema_validation: str
    local_schema_sha256: str
    structured_json_sha256: str
    required_field_count: int
    validated_at_utc: str


def verify_real_structured_evidence(envelope: PreparedEnvelope,
                                    count: RealAPITokenCountEvidence,
                                    evidence: RealAPIStructuredEvidence) -> None:
    """Reject mock, basic-text and stale records before accepting structured proof."""
    _verify_structured_request(envelope)
    if type(evidence) is not RealAPIStructuredEvidence:
        raise PreparationRejected("Structured Evidence type invalid")
    verify_real_generation_evidence(envelope, count, evidence.generation)
    if (evidence.source != "REAL_API_STRUCTURED_GENERATION"
            or evidence.schema_validation != "PASS"
            or evidence.local_schema_sha256 != hashlib.sha256(canonical_bytes(RESPONSE_SCHEMA)).hexdigest()
            or not isinstance(evidence.structured_json_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", evidence.structured_json_sha256)
            or evidence.required_field_count != len(RESPONSE_SCHEMA["required"])):
        raise PreparationRejected("Structured Evidence invalid or stale")


def _verify_structured_request(envelope: PreparedEnvelope) -> None:
    validated_count_wire(envelope)
    body = json.loads(envelope.wire)
    fmt = body.get("text", {}).get("format", {})
    if (envelope.model_id != FIXED_MODEL_ID
            or envelope.max_output_tokens != MAX_OUTPUT_TOKENS
            or fmt.get("type") != "json_schema" or fmt.get("strict") is not True
            or fmt.get("name") != "decision_response_v1"
            or type(fmt.get("schema")) is not dict
            or '"uniqueItems"' in json.dumps(fmt["schema"])
            or '"const"' in json.dumps(fmt["schema"])):
        raise PreparationRejected("Strict structured request invalid")


def _extract_structured_text(response: GenerationHTTPResponse) -> str:
    """Classify refusal/incomplete/empty/invalid output without exposing content."""
    try:
        data = json.loads(response.body)
    except (UnicodeDecodeError, ValueError):
        raise RealGenerationRejected("STRUCTURED_RESPONSE_INVALID", http_status=response.status_code,
                                     request_id=_safe_error_field(response.request_id)) from None
    if type(data) is not dict:
        raise RealGenerationRejected("STRUCTURED_RESPONSE_INVALID", http_status=response.status_code,
                                     request_id=_safe_error_field(response.request_id))
    if data.get("status") == "incomplete":
        raise RealGenerationRejected("STRUCTURED_INCOMPLETE", http_status=response.status_code,
                                     request_id=_safe_error_field(response.request_id))
    output = data.get("output")
    if type(output) is not list:
        raise RealGenerationRejected("STRUCTURED_RESPONSE_INVALID", http_status=response.status_code,
                                     request_id=_safe_error_field(response.request_id))
    texts = []
    for item in output:
        if type(item) is not dict:
            continue
        for part in item.get("content", []) if type(item.get("content")) is list else []:
            if type(part) is dict and part.get("type") == "refusal":
                raise RealGenerationRejected("STRUCTURED_REFUSAL", http_status=response.status_code,
                                             request_id=_safe_error_field(response.request_id))
            if type(part) is dict and part.get("type") == "output_text":
                texts.append(part.get("text"))
    if len(texts) != 1 or type(texts[0]) is not str or not texts[0].strip():
        raise RealGenerationRejected("STRUCTURED_OUTPUT_EMPTY_OR_AMBIGUOUS",
                                     http_status=response.status_code,
                                     request_id=_safe_error_field(response.request_id))
    return texts[0].strip()


def generate_structured(envelope: PreparedEnvelope, count: RealAPITokenCountEvidence,
                        context: dict, review: ValidatedBrief,
                        credential: LocalValidationFileCredential, *,
                        transport: HTTPSGenerationTransport | None = None) -> RealAPIStructuredEvidence:
    """Count-gated single POST; validate full local schema before Evidence exists."""
    _verify_structured_request(envelope)
    if type(credential) is not LocalValidationFileCredential:
        raise RealGenerationRejected("LOCAL_CREDENTIAL_REQUIRED")
    if verify_real_count_evidence(envelope, count) > MAX_INPUT_TOKENS:
        raise RealGenerationRejected("INPUT_TOKEN_CAP_EXCEEDED")
    key = credential.get_api_key()
    sender = HTTPSGenerationTransport() if transport is None else transport
    try:
        response = sender.generate(envelope.wire, api_key=key, timeout_seconds=90.0)
    except (TimeoutError, socket.timeout, OSError):
        raise RealGenerationRejected("GENERATION_NETWORK_OR_TIMEOUT") from None
    except Exception:
        raise RealGenerationRejected("GENERATION_TRANSPORT_ERROR") from None
    finally:
        del key
    if type(response) is not GenerationHTTPResponse:
        raise RealGenerationRejected("GENERATION_RESPONSE_INVALID")
    if response.status_code != 200:
        # Shared parser preserves allowlisted HTTP error fields only.
        _parse_response(response, envelope, count)
    text = _extract_structured_text(response)
    base = _parse_response(response, envelope, count)
    try:
        parsed = json.loads(text)
    except ValueError:
        raise RealGenerationRejected("STRUCTURED_JSON_INVALID", http_status=200,
                                     request_id=_safe_error_field(response.request_id)) from None
    if type(parsed) is not dict:
        raise RealGenerationRejected("STRUCTURED_JSON_INVALID", http_status=200,
                                     request_id=_safe_error_field(response.request_id))
    try:
        validated = validate_response(text.encode("utf-8"), context, review=review)
    except ResponseValidationRejected as error:
        raise RealGenerationRejected("STRUCTURED_LOCAL_VALIDATION_FAILED", http_status=200,
                                     request_id=_safe_error_field(response.request_id),
                                     validation_diagnostic=error.safe_metadata()) from None
    except PreparationRejected:
        raise RealGenerationRejected("STRUCTURED_LOCAL_VALIDATION_FAILED", http_status=200,
                                     request_id=_safe_error_field(response.request_id)) from None
    evidence = RealAPIStructuredEvidence(
        "REAL_API_STRUCTURED_GENERATION", base, "PASS",
        hashlib.sha256(canonical_bytes(RESPONSE_SCHEMA)).hexdigest(),
        hashlib.sha256(canonical_bytes(validated)).hexdigest(),
        len(RESPONSE_SCHEMA["required"]), datetime.now(timezone.utc).isoformat())
    verify_real_structured_evidence(envelope, count, evidence)
    return evidence
