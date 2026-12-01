"""Dependency-free HTTP response record and safe error-field helpers.

Extracted (Stage 7 WP7.2) from ``real_token_count`` / ``real_basic_generation``
so the Cloud tool-calling path can reuse the Stage 6 request/parse logic
without importing local-validation transports or the local key-file loader.
The original modules re-export these names; behaviour is unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re


ERROR_METADATA_MAX_BYTES = 16_384  # Same bound the Count runner always used.


@dataclass(frozen=True)
class GenerationHTTPResponse:
    status_code: int
    body: bytes
    request_id: str | None


def safe_error_field(value: object, *, max_length: int = 128) -> str | None:
    """Admit only short machine-readable identifiers, never provider prose."""
    if (type(value) is str and len(value) <= max_length
            and re.fullmatch(r"[A-Za-z0-9_.\[\]-]+", value)):
        return value
    return None


def safe_error_metadata(body: bytes, *, max_bytes: int = ERROR_METADATA_MAX_BYTES
                        ) -> tuple[str | None, str | None, str | None]:
    """Parse the three allowlisted OpenAI error fields; discard the body."""
    if len(body) > max_bytes:
        return None, None, None
    try:
        data = json.loads(body)
    except (UnicodeDecodeError, ValueError):
        return None, None, None
    error = data.get("error") if type(data) is dict else None
    if type(error) is not dict:
        return None, None, None
    return (safe_error_field(error.get("type")),
            safe_error_field(error.get("code")),
            safe_error_field(error.get("param")))
