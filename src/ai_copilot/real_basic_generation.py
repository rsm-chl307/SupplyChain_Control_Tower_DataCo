"""One-shot local basic text validation; independent of locked P5 dispatch."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import http.client
import json
import re
import socket

from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.decision_controls import (
    BASIC_TEXT_OUTPUT_TOKENS, MAX_INPUT_TOKENS, PreparedEnvelope,
    validated_count_wire,
)
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, PreparationRejected
from src.ai_copilot.real_token_count import (
    RealAPITokenCountEvidence, _safe_error_field, _safe_error_metadata,
    verify_real_count_evidence,
)


GENERATION_ENDPOINT = "/v1/responses"
MAX_GENERATION_RESPONSE_BYTES = 262_144


class RealGenerationRejected(RuntimeError):
    """Safe failure metadata without request, response body or credential."""

    def __init__(self, code: str, *, http_status: int | None = None,
                 request_id: str | None = None, error_type: str | None = None,
                 error_code: str | None = None, error_param: str | None = None,
                 validation_diagnostic: dict[str, str] | None = None) -> None:
        self.code = code
        self.http_status = http_status
        self.request_id = request_id
        self.error_type = error_type
        self.error_code = error_code
        self.error_param = error_param
        self.validation_diagnostic = validation_diagnostic
        super().__init__(code)


@dataclass(frozen=True)
class GenerationHTTPResponse:
    status_code: int
    body: bytes
    request_id: str | None


class HTTPSGenerationTransport:
    """Fixed host/path; one POST with no retry, redirect or production dispatch."""

    def generate(self, payload: bytes, *, api_key: str,
                 timeout_seconds: float = 90.0) -> GenerationHTTPResponse:
        connection = http.client.HTTPSConnection("api.openai.com", timeout=timeout_seconds)
        try:
            connection.request("POST", GENERATION_ENDPOINT, body=payload,
                               headers={"Authorization": "Bearer " + api_key,
                                        "Content-Type": "application/json"})
            response = connection.getresponse()
            body = response.read(MAX_GENERATION_RESPONSE_BYTES + 1)
            return GenerationHTTPResponse(response.status, body,
                                          response.getheader("x-request-id"))
        finally:
            connection.close()


@dataclass(frozen=True)
class RealAPIGenerationEvidence:
    source: str
    model_id: str
    context_id: str
    full_request_sha256: str
    count_projection_sha256: str
    count_request_id: str
    counted_input_tokens: int
    api_request_id: str
    response_id: str
    response_sha256: str
    output_text_sha256: str
    output_text_length: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cached_input_tokens: int | None
    cache_write_input_tokens: int | None
    reasoning_output_tokens: int | None
    http_status: int
    response_status: str
    generated_at_utc: str


def verify_real_generation_evidence(envelope: PreparedEnvelope,
                                    count: RealAPITokenCountEvidence,
                                    evidence: RealAPIGenerationEvidence) -> None:
    """Reject mock or stale evidence; bind actual usage to exact request/response."""
    verify_real_count_evidence(envelope, count)
    if (type(evidence) is not RealAPIGenerationEvidence
            or evidence.source != "REAL_API_GENERATION"
            or evidence.model_id != FIXED_MODEL_ID
            or evidence.context_id != envelope.context_id
            or evidence.full_request_sha256 != envelope.wire_sha256
            or evidence.count_projection_sha256 != envelope.count_wire_sha256
            or evidence.count_request_id != count.api_request_id
            or evidence.counted_input_tokens != count.input_tokens
            or evidence.http_status != 200 or evidence.response_status != "completed"
            or not isinstance(evidence.api_request_id, str)
            or not re.fullmatch(r"req_[A-Za-z0-9_-]{1,124}", evidence.api_request_id)
            or not isinstance(evidence.response_id, str)
            or not re.fullmatch(r"resp_[A-Za-z0-9_-]{1,124}", evidence.response_id)
            or not re.fullmatch(r"[a-f0-9]{64}", evidence.response_sha256)
            or not re.fullmatch(r"[a-f0-9]{64}", evidence.output_text_sha256)
            or type(evidence.output_text_length) is not int or evidence.output_text_length <= 0
            or type(evidence.input_tokens) is not int
            or not 0 < evidence.input_tokens <= MAX_INPUT_TOKENS
            or type(evidence.output_tokens) is not int
            or not 0 < evidence.output_tokens <= envelope.max_output_tokens
            or type(evidence.total_tokens) is not int
            or evidence.total_tokens != evidence.input_tokens + evidence.output_tokens):
        raise PreparationRejected("Real Generation evidence invalid or stale")


def _nonnegative_int(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _parse_response(response: GenerationHTTPResponse, envelope: PreparedEnvelope,
                    count: RealAPITokenCountEvidence) -> RealAPIGenerationEvidence:
    if response.status_code != 200:
        error_type, error_code, error_param = _safe_error_metadata(response.body)
        raise RealGenerationRejected("GENERATION_HTTP_ERROR", http_status=response.status_code,
            request_id=_safe_error_field(response.request_id), error_type=error_type,
            error_code=error_code, error_param=error_param)
    if len(response.body) > MAX_GENERATION_RESPONSE_BYTES:
        raise RealGenerationRejected("GENERATION_RESPONSE_TOO_LARGE", http_status=200,
                                     request_id=_safe_error_field(response.request_id))
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate")
                result[key] = value
            return result
        data = json.loads(response.body, object_pairs_hook=unique)
    except (UnicodeDecodeError, ValueError):
        raise RealGenerationRejected("GENERATION_RESPONSE_INVALID", http_status=200,
                                     request_id=_safe_error_field(response.request_id)) from None
    if (type(data) is not dict or data.get("object") != "response"
            or data.get("status") != "completed" or data.get("model") != FIXED_MODEL_ID
            or not isinstance(data.get("id"), str)
            or not re.fullmatch(r"resp_[A-Za-z0-9_-]{1,124}", data["id"])
            or not isinstance(response.request_id, str)
            or not re.fullmatch(r"req_[A-Za-z0-9_-]{1,124}", response.request_id)):
        raise RealGenerationRejected("GENERATION_RESPONSE_INVALID", http_status=200,
                                     request_id=_safe_error_field(response.request_id))
    output = data.get("output")
    if type(output) is not list:
        raise RealGenerationRejected("GENERATION_OUTPUT_INVALID", http_status=200,
                                     request_id=response.request_id)
    texts = []
    for item in output:
        if type(item) is not dict:
            raise RealGenerationRejected("GENERATION_OUTPUT_INVALID", http_status=200,
                                         request_id=response.request_id)
        if item.get("type") == "reasoning":
            continue
        if (item.get("type") != "message" or item.get("role") != "assistant"
                or item.get("status") != "completed" or type(item.get("content")) is not list):
            raise RealGenerationRejected("GENERATION_OUTPUT_INVALID", http_status=200,
                                         request_id=response.request_id)
        for part in item["content"]:
            if type(part) is not dict or part.get("type") != "output_text" or type(part.get("text")) is not str:
                raise RealGenerationRejected("GENERATION_OUTPUT_INVALID", http_status=200,
                                             request_id=response.request_id)
            texts.append(part["text"])
    output_text = "\n".join(texts).strip()
    if not output_text:
        raise RealGenerationRejected("GENERATION_OUTPUT_EMPTY", http_status=200,
                                     request_id=response.request_id)
    usage = data.get("usage")
    if type(usage) is not dict:
        raise RealGenerationRejected("GENERATION_USAGE_INVALID", http_status=200,
                                     request_id=response.request_id)
    input_tokens = _nonnegative_int(usage.get("input_tokens"))
    output_tokens = _nonnegative_int(usage.get("output_tokens"))
    total_tokens = _nonnegative_int(usage.get("total_tokens"))
    if (input_tokens is None or output_tokens is None or total_tokens is None
            or total_tokens != input_tokens + output_tokens):
        raise RealGenerationRejected("GENERATION_USAGE_INVALID", http_status=200,
                                     request_id=response.request_id)
    input_details = usage.get("input_tokens_details")
    output_details = usage.get("output_tokens_details")
    if input_details is not None and type(input_details) is not dict:
        raise RealGenerationRejected("GENERATION_USAGE_INVALID", http_status=200,
                                     request_id=response.request_id)
    if output_details is not None and type(output_details) is not dict:
        raise RealGenerationRejected("GENERATION_USAGE_INVALID", http_status=200,
                                     request_id=response.request_id)
    def detail(source, name, ceiling):
        if source is None or source.get(name) is None:
            return None
        value = _nonnegative_int(source[name])
        if value is None or value > ceiling:
            raise RealGenerationRejected("GENERATION_USAGE_INVALID", http_status=200,
                                         request_id=response.request_id)
        return value
    evidence = RealAPIGenerationEvidence(
        "REAL_API_GENERATION", FIXED_MODEL_ID, envelope.context_id,
        envelope.wire_sha256, envelope.count_wire_sha256,
        count.api_request_id, count.input_tokens, response.request_id, data["id"],
        hashlib.sha256(response.body).hexdigest(),
        hashlib.sha256(output_text.encode("utf-8")).hexdigest(), len(output_text),
        input_tokens, output_tokens, total_tokens,
        detail(input_details, "cached_tokens", input_tokens),
        detail(input_details, "cache_write_tokens", input_tokens),
        detail(output_details, "reasoning_tokens", output_tokens),
        200, "completed", datetime.now(timezone.utc).isoformat())
    try:
        verify_real_generation_evidence(envelope, count, evidence)
    except PreparationRejected:
        raise RealGenerationRejected("GENERATION_EVIDENCE_INVALID", http_status=200,
                                     request_id=response.request_id) from None
    return evidence


def generate_basic_text(envelope: PreparedEnvelope, count: RealAPITokenCountEvidence,
                        credential: LocalValidationFileCredential, *,
                        transport: HTTPSGenerationTransport | None = None) -> RealAPIGenerationEvidence:
    """Send one authenticated request after exact REAL_API Count verification."""
    if type(credential) is not LocalValidationFileCredential:
        raise RealGenerationRejected("LOCAL_CREDENTIAL_REQUIRED")
    validated_count_wire(envelope)
    if envelope.max_output_tokens != BASIC_TEXT_OUTPUT_TOKENS:
        raise RealGenerationRejected("BASIC_TEXT_PROFILE_REQUIRED")
    counted = verify_real_count_evidence(envelope, count)
    if counted > MAX_INPUT_TOKENS:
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
    return _parse_response(response, envelope, count)
