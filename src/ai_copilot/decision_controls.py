"""Offline-only, fail-closed accounting for the future Planner/Buyer profile.

No credential lookup, network transport, provider dispatch, or activation API.
Mock count evidence exercises accounting only and cannot authorize generation.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import closing
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.decision_prep import (
    FIXED_MODEL_ID, MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, RESPONSE_SCHEMA,
    PreparationRejected, prepare_prompt,
)


PRICING_SOURCE = "https://developers.openai.com/api/docs/models/gpt-6-luna"
PRICING_CHECKED_UTC = "2026-11-30"
BASIC_TEXT_OUTPUT_TOKENS = 512
BASIC_TEXT_INSTRUCTIONS = (
    "Use only the supplied synthetic Planning context. Answer the question in one concise "
    "sentence. Do not invent metrics or execute business actions."
)


@dataclass(frozen=True)
class PreparedEnvelope:
    wire: bytes
    wire_sha256: str
    count_wire_sha256: str
    context_id: str
    model_id: str
    max_output_tokens: int


def prepare_envelope(context: dict, question: str, *, review: ValidatedBrief,
                     tools: tuple = (), history: tuple = ()) -> PreparedEnvelope:
    """Bind every supported model-input component into a canonical fingerprint.

    Tools and history are unsupported in this phase, so their overhead cannot be
    silently omitted from a count. The full wire is not submitted anywhere.
    """
    if type(tools) is not tuple or tools or type(history) is not tuple or history:
        raise PreparationRejected("Tools or conversation history are unsupported")
    prompt = prepare_prompt(context, question, review=review)
    # The local response validator retains the full JSON Schema. The API's
    # strict Structured Outputs subset excludes uniqueItems and const.
    api_schema = deepcopy(RESPONSE_SCHEMA)
    api_schema["properties"]["response_version"] = {
        "type": "string", "enum": [RESPONSE_SCHEMA["properties"]["response_version"]["const"]]
    }
    def strip_unique_items(value):
        if isinstance(value, dict):
            value.pop("uniqueItems", None)
            for child in value.values():
                strip_unique_items(child)
        elif isinstance(value, list):
            for child in value:
                strip_unique_items(child)
    strip_unique_items(api_schema)
    arguments = {
        "model": FIXED_MODEL_ID,
        "instructions": prompt["system_instructions"] + "\n" + prompt["role_instructions"],
        "input": canonical_bytes({
            "role": context["role"], "question": prompt["user_question"],
            "planning_context": context,
            "evidence_references": prompt["evidence_references"],
            "data_limitations": prompt["data_limitations"],
            "response_contract_version": prompt["response_contract_version"],
        }).decode(),
        "text": {"format": {"type": "json_schema", "name": "decision_response_v1",
                            "strict": True, "schema": api_schema}},
        "tools": [], "tool_choice": "none", "truncation": "disabled",
        "store": False, "stream": False, "background": False,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
    }
    wire = canonical_bytes(arguments)
    count_wire = canonical_bytes({key: arguments[key] for key in (
        "model", "instructions", "input", "text", "tools", "tool_choice", "truncation")})
    return PreparedEnvelope(wire, hashlib.sha256(wire).hexdigest(),
                            hashlib.sha256(count_wire).hexdigest(),
                            context["context_id"], FIXED_MODEL_ID, MAX_OUTPUT_TOKENS)


def prepare_basic_text_envelope(context: dict, question: str, *,
                                review: ValidatedBrief) -> PreparedEnvelope:
    """Derive the one-shot basic text profile from the validated Planner envelope."""
    base = prepare_envelope(context, question, review=review)
    body = json.loads(base.wire)
    body["instructions"] = BASIC_TEXT_INSTRUCTIONS
    body["text"] = {"format": {"type": "text"}}
    body["max_output_tokens"] = BASIC_TEXT_OUTPUT_TOKENS
    wire = canonical_bytes(body)
    count_wire = canonical_bytes({key: body[key] for key in (
        "model", "instructions", "input", "text", "tools", "tool_choice", "truncation")})
    envelope = PreparedEnvelope(wire, hashlib.sha256(wire).hexdigest(),
                                hashlib.sha256(count_wire).hexdigest(),
                                base.context_id, FIXED_MODEL_ID, BASIC_TEXT_OUTPUT_TOKENS)
    validated_count_wire(envelope)
    return envelope


@dataclass(frozen=True)
class TokenCountEvidence:
    """Historical/mock count record; never grants dispatch authority."""

    source: str
    model_id: str
    count_wire_sha256: str
    input_tokens: int
    request_id: str


def validated_count_wire(envelope: PreparedEnvelope) -> bytes:
    """Return the endpoint-supported projection of an unchanged full envelope."""
    if type(envelope) is not PreparedEnvelope:
        raise PreparationRejected("Prepared request invalid")
    try:
        body = json.loads(envelope.wire)
        expected_count = canonical_bytes({key: body[key] for key in (
            "model", "instructions", "input", "text", "tools", "tool_choice", "truncation")})
    except (TypeError, ValueError, KeyError):
        raise PreparationRejected("Prepared request invalid") from None
    if (canonical_bytes(body) != envelope.wire
            or hashlib.sha256(envelope.wire).hexdigest() != envelope.wire_sha256
            or hashlib.sha256(expected_count).hexdigest() != envelope.count_wire_sha256
            or body.get("model") != FIXED_MODEL_ID or body.get("tools") != []
            or body.get("tool_choice") != "none" or body.get("stream") is not False
            or body.get("background") is not False or body.get("store") is not False
            or body.get("max_output_tokens") != envelope.max_output_tokens
            or envelope.model_id != FIXED_MODEL_ID
            or not re.fullmatch(r"[a-f0-9]{64}", envelope.wire_sha256)):
        raise PreparationRejected("Prepared request invalid")
    if envelope.max_output_tokens == BASIC_TEXT_OUTPUT_TOKENS:
        if (body.get("instructions") != BASIC_TEXT_INSTRUCTIONS
                or body.get("text") != {"format": {"type": "text"}}):
            raise PreparationRejected("Prepared request invalid")
    elif envelope.max_output_tokens != MAX_OUTPUT_TOKENS:
        raise PreparationRejected("Prepared request invalid")
    return expected_count


def verify_count_for_offline_accounting(envelope: PreparedEnvelope,
                                        evidence: TokenCountEvidence) -> int:
    """Accept explicit mock evidence only for offline budget-gate tests."""
    validated_count_wire(envelope)
    if (type(evidence) is not TokenCountEvidence
            or evidence.source != "OFFLINE_MOCK"
            or evidence.model_id != FIXED_MODEL_ID
            or evidence.count_wire_sha256 != envelope.count_wire_sha256
            or type(evidence.input_tokens) is not int
            or not 0 <= evidence.input_tokens <= MAX_INPUT_TOKENS
            or not re.fullmatch(r"mock-[A-Za-z0-9_-]{1,80}", evidence.request_id)):
        raise PreparationRejected("Offline token evidence missing, stale or invalid")
    return evidence.input_tokens


@dataclass(frozen=True)
class StandardTextPrice:
    """Verified Standard text rate. Other tiers/tools are deliberately excluded."""

    model_id: str = FIXED_MODEL_ID
    input_usd_per_million: Decimal = Decimal("0.10")
    output_usd_per_million: Decimal = Decimal("0.50")
    service_tier: str = "standard"
    source: str = PRICING_SOURCE
    checked_utc: str = PRICING_CHECKED_UTC

    def verify(self) -> None:
        if (self.model_id != FIXED_MODEL_ID or self.service_tier != "standard"
                or self.source != PRICING_SOURCE or self.checked_utc != PRICING_CHECKED_UTC
                or self.input_usd_per_million != Decimal("0.10")
                or self.output_usd_per_million != Decimal("0.50")):
            raise PreparationRejected("Unverified pricing policy")

    def upper_bound(self, input_tokens: int, output_tokens: int) -> Decimal:
        self.verify()
        if (type(input_tokens) is not int or type(output_tokens) is not int
                or not 0 <= input_tokens <= MAX_INPUT_TOKENS
                or not 0 <= output_tokens <= MAX_OUTPUT_TOKENS):
            raise PreparationRejected("Invalid token usage")
        return ((self.input_usd_per_million * input_tokens
                 + self.output_usd_per_million * output_tokens) / Decimal(1_000_000))


@dataclass(frozen=True)
class BudgetCaps:
    per_request_usd: Decimal
    per_task_usd: Decimal
    per_session_usd: Decimal
    aggregate_usd: Decimal

    def verify(self) -> None:
        values = (self.per_request_usd, self.per_task_usd,
                  self.per_session_usd, self.aggregate_usd)
        if any(type(v) is not Decimal or not v.is_finite() or v <= 0 for v in values):
            raise PreparationRejected("Explicit positive USD budget caps required")
        if any(v > self.aggregate_usd for v in values):
            raise PreparationRejected("Sub-budget exceeds aggregate budget")
        if self.aggregate_usd > Decimal("1"):
            raise PreparationRejected("Future initial validation ceiling exceeded")


def _identity(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise PreparationRejected("Invalid accounting identity")
    return value


class OfflineBudgetGate:
    """SQLite atomic reservation simulation; never exposes an execution permit."""

    def __init__(self, path: Path, *, caps: BudgetCaps,
                 price: StandardTextPrice | None = None) -> None:
        caps.verify()
        self.caps = caps
        self.price = price if price is not None else StandardTextPrice()
        if type(self.price) is not StandardTextPrice:
            raise PreparationRejected("Unverified pricing policy")
        self.price.verify()
        self.path = Path(path)
        if not self.path.parent.is_dir():
            raise PreparationRejected("Accounting directory unavailable")
        with closing(self._db()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS reservations (
                request_id TEXT PRIMARY KEY, wire_sha256 TEXT NOT NULL,
                task_id TEXT NOT NULL, session_id TEXT NOT NULL,
                counted_input_tokens INTEGER NOT NULL,
                reserved_usd TEXT NOT NULL, actual_usd TEXT,
                state TEXT NOT NULL)""")

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.execute("PRAGMA busy_timeout=10000")
        return db

    def reserve_mock(self, envelope: PreparedEnvelope, evidence: TokenCountEvidence,
                     *, task_id: str, session_id: str) -> str:
        """Reserve an offline mock case atomically; no generation capability."""
        input_tokens = verify_count_for_offline_accounting(envelope, evidence)
        task_id, session_id = _identity(task_id), _identity(session_id)
        amount = self.price.upper_bound(input_tokens, envelope.max_output_tokens)
        if amount > self.caps.per_request_usd:
            raise PreparationRejected("Per-request budget exceeded")
        with closing(self._db()) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                rows = db.execute("SELECT task_id, session_id, reserved_usd, actual_usd, state FROM reservations").fetchall()
                if any(row[4] in {"OVERRUN", "COUNT_MISMATCH"} for row in rows):
                    raise PreparationRejected("Budget frozen after overrun")
                def exposure(row):
                    reserved = Decimal(row[2])
                    actual = Decimal(row[3]) if row[3] is not None else Decimal(0)
                    return max(reserved, actual) if row[4] != "RECONCILED" else actual
                if (sum((exposure(row) for row in rows), Decimal(0)) + amount > self.caps.aggregate_usd
                        or sum((exposure(row) for row in rows if row[0] == task_id), Decimal(0)) + amount > self.caps.per_task_usd
                        or sum((exposure(row) for row in rows if row[1] == session_id), Decimal(0)) + amount > self.caps.per_session_usd):
                    raise PreparationRejected("Budget exhausted")
                db.execute("INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?, NULL, 'RESERVED')",
                           (evidence.request_id, envelope.wire_sha256, task_id, session_id,
                            input_tokens, str(amount)))
                db.execute("COMMIT")
            except sqlite3.IntegrityError as exc:
                db.execute("ROLLBACK")
                raise PreparationRejected("Duplicate request reservation") from exc
            except Exception:
                db.execute("ROLLBACK")
                raise
        return evidence.request_id

    def reconcile_mock(self, request_id: str, *, input_tokens: int | None,
                       output_tokens: int | None) -> str:
        """Reconcile mock usage once; missing usage holds the entire reservation."""
        _identity(request_id)
        with closing(self._db()) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT reserved_usd, state, counted_input_tokens FROM reservations WHERE request_id=?",
                                 (request_id,)).fetchone()
                if row is None or row[1] != "RESERVED":
                    raise PreparationRejected("Reservation absent or already consumed")
                if input_tokens is None or output_tokens is None:
                    state, actual = "UNKNOWN", None
                else:
                    # Reported over-cap usage is recorded and freezes further admission.
                    if (type(input_tokens) is not int or type(output_tokens) is not int
                            or input_tokens < 0 or output_tokens < 0):
                        raise PreparationRejected("Invalid provider usage")
                    actual = ((self.price.input_usd_per_million * input_tokens
                               + self.price.output_usd_per_million * output_tokens)
                              / Decimal(1_000_000))
                    state = ("COUNT_MISMATCH" if input_tokens != row[2] else
                             "OVERRUN" if input_tokens > MAX_INPUT_TOKENS
                             or output_tokens > MAX_OUTPUT_TOKENS
                             or actual > Decimal(row[0]) else "RECONCILED")
                db.execute("UPDATE reservations SET actual_usd=?, state=? WHERE request_id=?",
                           (str(actual) if actual is not None else None, state, request_id))
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return state

    def status(self, request_id: str) -> dict:
        _identity(request_id)
        with closing(self._db()) as db:
            row = db.execute("SELECT reserved_usd, actual_usd, state FROM reservations WHERE request_id=?",
                             (request_id,)).fetchone()
        if row is None:
            raise PreparationRejected("Reservation absent")
        return {"reserved_usd": row[0], "actual_usd": row[1], "state": row[2]}
