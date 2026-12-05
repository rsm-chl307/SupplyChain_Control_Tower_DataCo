"""Offline-only read gateway over issued synthetic Planning results.

No real provider, network client, production data path or write tool is imported.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re

from src.ai_brief.contract import PROFILE_DATA_MODES, canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.decision_prep import build_context
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, LocalToolSpec, validate_local_tool_call,
    validate_local_tool_result,
)
from src.synthetic_context import SyntheticHarness
from src.ai_copilot.local_whatif import simulate_local_whatif


@dataclass(frozen=True)
class LocalToolExecution:
    call_id: str
    tool_name: str
    request_sha256: str
    result_sha256: str
    result: dict

    def as_response_item(self) -> dict:
        """Prepare a Responses-compatible local tool result; never submit it."""
        return {"type": "function_call_output", "call_id": self.call_id,
                "output": canonical_bytes(self.result).decode("utf-8")}


@dataclass(frozen=True)
class _SourceResult:
    review: ValidatedBrief
    result: dict


class LocalPlanningToolGateway:
    """Use verified Brief records only; select already-published synthetic scenarios."""

    def __init__(self, review: ValidatedBrief, *, role: str,
                 harness: SyntheticHarness | None = None, timeout_seconds: float = 20.0) -> None:
        if (type(review) is not ValidatedBrief or role not in ("PLANNER", "BUYER")
                or (harness is not None and type(harness) is not SyntheticHarness)
                or type(timeout_seconds) not in (int, float)
                or not 0.001 <= timeout_seconds <= 20):
            raise LocalToolRejected("SESSION_INVALID")
        try:
            brief = review.verify()
            if brief["data_scope"]["Data_Mode"] not in PROFILE_DATA_MODES[review._draft.profile]:
                raise LocalToolRejected("SYNTHETIC_ONLY")
            context = build_context(review, role=role, now=datetime.now(timezone.utc))
        except LocalToolRejected:
            raise
        except Exception:
            raise LocalToolRejected("SESSION_INVALID") from None
        self._review = review
        self._context = context
        self._role = role
        self._harness = harness
        self._timeout = float(timeout_seconds)

    @property
    def context_id(self) -> str:
        return self._context["context_id"]

    def _perform(self, spec: LocalToolSpec, arguments: dict) -> _SourceResult:
        review = self._review
        if spec.name == "simulate_synthetic_what_if":
            if self._harness is None or self._context["scenario_id"] != "Baseline":
                raise LocalToolRejected("SCENARIO_SOURCE_UNAVAILABLE")
            context = self._harness.issue("Baseline")
            return _SourceResult(review, simulate_local_whatif(
                self._harness, context, arguments, context_id=self.context_id,
                planning_run_id=self._context["planning_run_id"], profile=review._draft.profile))
        if spec.name == "inspect_synthetic_scenario":
            if self._harness is None:
                raise LocalToolRejected("SCENARIO_SOURCE_UNAVAILABLE")
            outcome = prepare_brief(self._harness, self._harness.issue(arguments["scenario"]),
                                    profile=review._draft.profile)
            if outcome.status != "VALIDATED" or outcome.review is None:
                raise LocalToolRejected("SCENARIO_SOURCE_UNAVAILABLE")
            review = outcome.review
        brief = review.verify()
        if (brief["data_scope"]["Data_Mode"] not in PROFILE_DATA_MODES[review._draft.profile]
                or brief["run_context"]["Run_ID"] != self._context["planning_run_id"]):
            raise LocalToolRejected("SOURCE_MISMATCH")
        context = build_context(review, role=self._role, now=datetime.now(timezone.utc))
        section = arguments["section"]
        records = brief[section]["records"]
        # Compact profile: at most 4 records; Copilot profile (Owner decision 2026-12-05): one full section.
        if not records or len(records) > (4 if review._draft.profile == "compact" else 64):
            raise LocalToolRejected("SOURCE_EMPTY_OR_OVERSIZED")
        projected = [{"kind": item["kind"], "source_ref": item["source_ref"],
                      "values": item["values"]} for item in records]
        result = {"tool_name": spec.name, "run_id": context["planning_run_id"],
                  "scenario_id": context["scenario_id"], "context_id": context["context_id"],
                  "section": section, "records": projected}
        return _SourceResult(review, json.loads(canonical_bytes(result)))

    def _verify_source_result(self, spec: LocalToolSpec, arguments: dict,
                              source_result: object) -> dict:
        """Independently recheck handler output against its issued Planning Brief."""
        if type(source_result) is not _SourceResult or type(source_result.review) is not ValidatedBrief:
            raise LocalToolRejected("RESULT_INVALID")
        try:
            result = validate_local_tool_result(spec, source_result.result)
        except LocalToolRejected:
            raise
        except Exception:
            raise LocalToolRejected("RESULT_INVALID") from None
        try:
            review = source_result.review
            brief = review.verify()
            context = build_context(review, role=self._role, now=datetime.now(timezone.utc))
            if spec.name == "simulate_synthetic_what_if":
                if (review is not self._review or self._harness is None
                        or self._context["scenario_id"] != "Baseline"
                        or context["planning_run_id"] != self._context["planning_run_id"]):
                    raise LocalToolRejected("RESULT_PROVENANCE_INVALID")
                issued = self._harness.issue("Baseline")
                expected = simulate_local_whatif(self._harness, issued, arguments,
                                                 context_id=self.context_id,
                                                 planning_run_id=self._context["planning_run_id"],
                                                 profile=review._draft.profile)
                if canonical_bytes(result) != canonical_bytes(expected):
                    raise LocalToolRejected("RESULT_PROVENANCE_INVALID")
                return result
            if (brief["data_scope"]["Data_Mode"] not in PROFILE_DATA_MODES[review._draft.profile]
                    or context["planning_run_id"] != self._context["planning_run_id"]
                    or (spec.name == "read_planning_section" and review is not self._review)
                    or (spec.name == "inspect_synthetic_scenario"
                        and context["scenario_id"] != arguments["scenario"])):
                raise LocalToolRejected("RESULT_PROVENANCE_INVALID")
            records = brief[arguments["section"]]["records"]
            expected = {"tool_name": spec.name, "run_id": context["planning_run_id"],
                        "scenario_id": context["scenario_id"], "context_id": context["context_id"],
                        "section": arguments["section"],
                        "records": [{"kind": item["kind"], "source_ref": item["source_ref"],
                                     "values": item["values"]} for item in records]}
            if canonical_bytes(result) != canonical_bytes(expected):
                raise LocalToolRejected("RESULT_PROVENANCE_INVALID")
        except LocalToolRejected:
            raise
        except Exception:
            raise LocalToolRejected("RESULT_PROVENANCE_INVALID") from None
        return result

    def execute(self, call: object) -> LocalToolExecution:
        if (type(call) is not dict or call.get("type") != "function_call"
                or not re.fullmatch(r"call_[A-Za-z0-9_-]{1,120}", str(call.get("call_id")))):
            raise LocalToolRejected("CALL_INVALID")
        from src.ai_brief.builder import whatif_plants
        plants = whatif_plants(self._review._draft._bundle, self._review._draft.profile)
        spec, arguments = validate_local_tool_call(call.get("name"), call.get("arguments"),
                                                   role=self._role, plants=plants)
        request = canonical_bytes({"call_id": call["call_id"], "name": spec.name,
                                   "arguments": arguments, "context_id": self.context_id})
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            future = pool.submit(self._perform, spec, arguments)
            try:
                source_result = future.result(timeout=self._timeout)
            except FutureTimeout:
                future.cancel()
                raise LocalToolRejected("TOOL_TIMEOUT") from None
            except LocalToolRejected:
                raise
            except Exception:
                raise LocalToolRejected("TOOL_EXECUTION_ERROR") from None
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        result = self._verify_source_result(spec, arguments, source_result)
        return LocalToolExecution(call["call_id"], spec.name,
                                  hashlib.sha256(request).hexdigest(),
                                  hashlib.sha256(canonical_bytes(result)).hexdigest(), result)
