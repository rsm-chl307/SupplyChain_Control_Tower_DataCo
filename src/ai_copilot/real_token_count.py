"""One-shot OpenAI Responses input-token Count; no Generation endpoint or retry."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import http.client
import json
import re
import socket

from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.decision_controls import PreparedEnvelope, validated_count_wire
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, PreparationRejected


COUNT_ENDPOINT = "/v1/responses/input_tokens"
MAX_COUNT_RESPONSE_BYTES = 16_384


class RealCountRejected(RuntimeError):
    """Safe Count failure; never includes a key, payload or response body."""

    def __init__(self, code: str, *, http_status: int | None = None,
                 request_id: str | None = None, error_type: str | None = None,
                 error_code: str | None = None, error_param: str | None = None) -> None:
        self.code = code
        self.http_status = http_status
        self.request_id = request_id
        self.error_type = error_type
        self.error_code = error_code
        self.error_param = error_param
        super().__init__(code)


def _safe_error_field(value: object, *, max_length: int = 128) -> str | None:
    """Admit only short machine-readable identifiers, never provider prose."""
    if (type(value) is str and len(value) <= max_length
            and re.fullmatch(r"[A-Za-z0-9_.\[\]-]+", value)):
        return value
    return None


def _safe_error_metadata(body: bytes) -> tuple[str | None, str | None, str | None]:
    """Parse the three allowlisted OpenAI error fields; discard the body."""
    if len(body) > MAX_COUNT_RESPONSE_BYTES:
        return None, None, None
    try:
        data = json.loads(body)
    except (UnicodeDecodeError, ValueError):
        return None, None, None
    error = data.get("error") if type(data) is dict else None
    if type(error) is not dict:
        return None, None, None
    return (_safe_error_field(error.get("type")),
            _safe_error_field(error.get("code")),
            _safe_error_field(error.get("param")))


@dataclass(frozen=True)
class CountHTTPResponse:
    status_code: int
    body: bytes
    request_id: str | None


class HTTPSCountTransport:
    """Fixed host/path, bounded response, one request, no redirect or retry."""

    def count(self, payload: bytes, *, api_key: str,
              timeout_seconds: float = 20.0) -> CountHTTPResponse:
        connection = http.client.HTTPSConnection("api.openai.com", timeout=timeout_seconds)
        try:
            connection.request("POST", COUNT_ENDPOINT, body=payload,
                               headers={"Authorization": "Bearer " + api_key,
                                        "Content-Type": "application/json"})
            response = connection.getresponse()
            body = response.read(MAX_COUNT_RESPONSE_BYTES + 1)
            return CountHTTPResponse(response.status, body,
                                     response.getheader("x-request-id"))
        finally:
            connection.close()


@dataclass(frozen=True)
class RealAPITokenCountEvidence:
    source: str
    model_id: str
    context_id: str
    full_request_sha256: str
    count_projection_sha256: str
    input_tokens: int
    api_request_id: str
    counted_at_utc: str
    http_status: int


def verify_real_count_evidence(envelope: PreparedEnvelope,
                               evidence: RealAPITokenCountEvidence) -> int:
    """Bind a REAL_API observation to the exact prepared Generation envelope."""
    validated_count_wire(envelope)
    if (type(evidence) is not RealAPITokenCountEvidence
            or evidence.source != "REAL_API"
            or evidence.model_id != FIXED_MODEL_ID
            or evidence.context_id != envelope.context_id
            or evidence.full_request_sha256 != envelope.wire_sha256
            or evidence.count_projection_sha256 != envelope.count_wire_sha256
            or type(evidence.input_tokens) is not int or evidence.input_tokens <= 0
            or evidence.http_status != 200
            or not isinstance(evidence.api_request_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", evidence.api_request_id)):
        raise PreparationRejected("Real Count evidence does not match request")
    return evidence.input_tokens


def count_real_input_tokens(envelope: PreparedEnvelope,
                            credential: LocalValidationFileCredential, *,
                            transport: HTTPSCountTransport | None = None) -> RealAPITokenCountEvidence:
    """Call Count once; no Generation, no key logging, no fallback to mock."""
    if type(credential) is not LocalValidationFileCredential:
        raise RealCountRejected("LOCAL_CREDENTIAL_REQUIRED")
    payload = validated_count_wire(envelope)
    key = credential.get_api_key()
    sender = HTTPSCountTransport() if transport is None else transport
    try:
        response = sender.count(payload, api_key=key, timeout_seconds=20.0)
    except (TimeoutError, socket.timeout, OSError):
        raise RealCountRejected("COUNT_NETWORK_OR_TIMEOUT") from None
    except Exception:
        raise RealCountRejected("COUNT_TRANSPORT_ERROR") from None
    finally:
        del key
    if type(response) is not CountHTTPResponse:
        raise RealCountRejected("COUNT_RESPONSE_INVALID")
    if response.status_code != 200:
        error_type, error_code, error_param = _safe_error_metadata(response.body)
        raise RealCountRejected("COUNT_HTTP_ERROR", http_status=response.status_code,
                                request_id=_safe_error_field(response.request_id),
                                error_type=error_type, error_code=error_code,
                                error_param=error_param)
    if len(response.body) > MAX_COUNT_RESPONSE_BYTES:
        raise RealCountRejected("COUNT_RESPONSE_TOO_LARGE", http_status=200,
                                request_id=response.request_id)
    try:
        data = json.loads(response.body)
    except (UnicodeDecodeError, ValueError):
        raise RealCountRejected("COUNT_RESPONSE_INVALID", http_status=200,
                                request_id=response.request_id) from None
    if (type(data) is not dict or data.get("object") != "response.input_tokens"
            or type(data.get("input_tokens")) is not int
            or data["input_tokens"] <= 0):
        raise RealCountRejected("COUNT_RESPONSE_INVALID", http_status=200,
                                request_id=response.request_id)
    evidence = RealAPITokenCountEvidence(
        "REAL_API", FIXED_MODEL_ID, envelope.context_id, envelope.wire_sha256,
        envelope.count_wire_sha256, data["input_tokens"], response.request_id or "",
        datetime.now(timezone.utc).isoformat(), 200)
    try:
        verify_real_count_evidence(envelope, evidence)
    except PreparationRejected:
        raise RealCountRejected("COUNT_EVIDENCE_INVALID", http_status=200,
                                request_id=response.request_id) from None
    return evidence
