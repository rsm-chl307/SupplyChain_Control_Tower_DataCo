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
import threading
import weakref

from src.ai_brief.contract import PROFILE_DATA_MODES, canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.decision_prep import build_context
from src.ai_brief.builder import COPILOT_SECTION_RECORDS
from src.ai_copilot.local_tool_contracts import (
    _SORT_FIELD, MAX_READ_ROWS, TOOL_RESULT_MAX_BYTES, LocalToolRejected, LocalToolSpec, tool_filters,
    tool_selection,
    validate_local_tool_call, validate_local_tool_result,
)
from src.synthetic_context import SyntheticHarness
from src.ai_copilot.local_whatif import simulate_local_whatif

# Validated Briefs of other scenarios, per harness (live evaluation 2026-12-10, RB05.3): building a full
# Copilot Brief takes seconds, so a comparison could hit the tool timeout. A Brief is immutable and is still
# re-verified (review.verify) on every read; the key includes the Run. A build that outlives the timeout still
# fills the cache, so the next question about that scenario is fast.
_SCENARIO_REVIEWS: "weakref.WeakKeyDictionary[SyntheticHarness, dict]" = weakref.WeakKeyDictionary()
_SCENARIO_LOCK = threading.Lock()


def _scenario_review(harness: SyntheticHarness, scenario: str, profile: str, run_id: str) -> ValidatedBrief:
    key = (scenario, profile, run_id)
    with _SCENARIO_LOCK:
        cached = _SCENARIO_REVIEWS.get(harness, {}).get(key)
    if cached is not None:
        return cached
    outcome = prepare_brief(harness, harness.issue(scenario), profile=profile)
    if outcome.status != "VALIDATED" or outcome.review is None:
        raise LocalToolRejected("SCENARIO_SOURCE_UNAVAILABLE")
    with _SCENARIO_LOCK:
        _SCENARIO_REVIEWS.setdefault(harness, {})[key] = outcome.review
    return outcome.review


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


_PRODUCT_CODE = re.compile(r"PRD-[1-9][0-9]*")


def _product_code(brief: dict, product: str) -> str | None:
    """A product code, or the code whose Product_Name matches exactly (case and outer spaces ignored)."""
    if _PRODUCT_CODE.fullmatch(product):
        return product
    wanted = product.strip().casefold()
    codes = {record["values"].get("Product Card Id") for section in brief.values()
             if isinstance(section, dict) and isinstance(section.get("records"), list)
             for record in section["records"]
             if isinstance(record.get("values", {}).get("Product_Name"), str)
             and record["values"]["Product_Name"].strip().casefold() == wanted}
    codes.discard(None)
    return next(iter(codes)) if len(codes) == 1 else None


def section_filters(brief: dict, section: str, arguments: dict) -> dict:
    """The filters that apply to ``section``. Statements about the whole plan (limitations, data quality) have no
    product, plant or week; a filter would only hide them (regression 2026-12-27, S55.1), so none is applied."""
    fields = {"Product Card Id", "Plant_ID", "Order_Date"}
    bound = any(fields & set(record["values"]) for record in brief[section]["records"])
    return tool_filters(arguments) if bound else {}


def filtered_records(brief: dict, section: str, filters: dict) -> list[dict]:
    """Coverage redesign Q4: the section's records that match every given filter (backend, deterministic).

    Records without the filtered field are left out. Raises ``NO_MATCHING_RECORDS`` when nothing matches.
    """
    records = brief[section]["records"]
    if not filters:
        return records
    expected = {}
    if "product_id" in filters:
        code = _product_code(brief, filters["product_id"])
        if code is None:
            raise LocalToolRejected("NO_MATCHING_RECORDS")
        expected["Product Card Id"] = code
    if "plant_id" in filters:
        expected["Plant_ID"] = filters["plant_id"]
    if "week" in filters:
        expected["Order_Date"] = filters["week"]
    kept = [record for record in records
            if all(record["values"].get(field) == value for field, value in expected.items())]
    if not kept:
        raise LocalToolRejected("NO_MATCHING_RECORDS")
    return kept


def _sort_key(value):
    """Numbers and dates sort by value; anything else cannot be ranked."""
    if type(value) in (int, float):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value
    return None


def selected_records(section: str, records: list[dict], selection: dict) -> tuple[list[dict], dict]:
    """C1 (Owner decision 2026-12-10): a bounded, optionally code-sorted subset of the matching records.

    Without sort_by the records keep the Brief order (problem rows first, option B). With sort_by only the
    detail rows are ranked: the most common record kind that has the field with a rankable value (summary rows
    such as the scenario total are left out; ranked rows per plant are added at the end). Ties keep the Brief order. Raises SORT_FIELD_UNAVAILABLE when no
    row can be ranked by that field.
    """
    sort_by, order, limit = selection.get("sort_by"), selection.get("sort_order"), selection.get("limit")
    if sort_by is not None and not _SORT_FIELD.fullmatch(sort_by):
        raise LocalToolRejected("SORT_FIELD_UNAVAILABLE")
    default = min(COPILOT_SECTION_RECORDS.get(section, MAX_READ_ROWS), MAX_READ_ROWS)
    limit = min(limit, MAX_READ_ROWS) if type(limit) is int and limit >= 1 else default
    pool = records
    if sort_by is not None:
        counts: dict[str, int] = {}
        for record in records:
            if _sort_key(record["values"].get(sort_by)) is not None:
                counts[record["kind"]] = counts.get(record["kind"], 0) + 1
        if not counts:
            raise LocalToolRejected("SORT_FIELD_UNAVAILABLE")
        kind = max(sorted(counts), key=lambda name: counts[name])
        pool = [r for r in records if r["kind"] == kind and _sort_key(r["values"].get(sort_by)) is not None]
        # The rows per plant follow the ranked rows: a question about plants sorted by a rate lost them (S12.1).
        plants = [r for r in records if r["kind"] == "service_plant" != kind
                  and _sort_key(r["values"].get(sort_by)) is not None]
        pool, plants = (sorted(rows, key=lambda r: _sort_key(r["values"][sort_by]), reverse=order != "asc")
                        for rows in (pool, plants))
        pool += plants
    return pool[:limit], {"matched_rows": len(pool), "sort_by": sort_by,
                          "sort_order": (order or "desc") if sort_by is not None else None}


def _projection(spec_name: str, context: dict, section: str, filters: dict, records: list[dict],
                selection: dict | None = None) -> dict:
    """The tool result. With ``selection`` (Copilot profile, C1) rows are bounded and the result reports how;
    trailing rows are dropped until the result fits TOOL_RESULT_MAX_BYTES (deterministic)."""
    meta = None
    if selection is not None:
        records, meta = selected_records(section, records, selection)
    result = {"tool_name": spec_name, "run_id": context["planning_run_id"],
              "scenario_id": context["scenario_id"], "context_id": context["context_id"],
              "section": section, "records": [{"kind": item["kind"], "source_ref": item["source_ref"],
                                               "values": item["values"]} for item in records]}
    if filters:
        result["filters"] = dict(filters)
    if meta is not None:
        while len(result["records"]) > 1 and len(canonical_bytes(
                {**result, "selection": {**meta, "returned_rows": len(result["records"])}})) > TOOL_RESULT_MAX_BYTES:
            result["records"].pop()
        result["selection"] = {"matched_rows": meta["matched_rows"], "returned_rows": len(result["records"]),
                               "sort_by": meta["sort_by"], "sort_order": meta["sort_order"]}
    return result


@dataclass(frozen=True)
class _SourceResult:
    review: ValidatedBrief
    result: dict


class LocalPlanningToolGateway:
    """Use verified Brief records only; select already-published synthetic scenarios."""

    def __init__(self, review: ValidatedBrief, *, role: str,
                 harness: SyntheticHarness | None = None, timeout_seconds: float = 20.0,
                 copilot: bool = False) -> None:
        if (type(review) is not ValidatedBrief or role not in ("PLANNER", "BUYER")
                or (harness is not None and type(harness) is not SyntheticHarness)
                or type(timeout_seconds) not in (int, float)
                or not 0.001 <= timeout_seconds <= 20 or type(copilot) is not bool):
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
        # Coverage redesign Q4: the v2 Cloud path reads every section and may filter rows.
        self._copilot = copilot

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
            review = _scenario_review(self._harness, arguments["scenario"], review._draft.profile,
                                      self._context["planning_run_id"])
        brief = review.verify()
        if (brief["data_scope"]["Data_Mode"] not in PROFILE_DATA_MODES[review._draft.profile]
                or brief["run_context"]["Run_ID"] != self._context["planning_run_id"]):
            raise LocalToolRejected("SOURCE_MISMATCH")
        context = build_context(review, role=self._role, now=datetime.now(timezone.utc))
        section = arguments["section"]
        records = brief[section]["records"]
        # Compact profile: at most 4 records. Copilot profile (C1, 2026-12-10): every row; the read is bounded.
        copilot_profile = review._draft.profile == "copilot"
        if not records or (not copilot_profile and len(records) > 4):
            raise LocalToolRejected("SOURCE_EMPTY_OR_OVERSIZED")
        filters = section_filters(brief, section, arguments) if copilot_profile else tool_filters(arguments)
        result = _projection(spec.name, context, section, filters, filtered_records(brief, section, filters),
                             tool_selection(arguments) if copilot_profile else None)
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
            filters = (section_filters(brief, arguments["section"], arguments)
                       if review._draft.profile == "copilot" else tool_filters(arguments))
            expected = _projection(spec.name, context, arguments["section"], filters,
                                   filtered_records(brief, arguments["section"], filters),
                                   tool_selection(arguments) if review._draft.profile == "copilot" else None)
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
                                                   role=self._role, plants=plants, copilot=self._copilot)
        request = canonical_bytes({"call_id": call["call_id"], "name": spec.name,
                                   "arguments": arguments, "context_id": self.context_id})
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            future = pool.submit(self._perform, spec, arguments)
            try:
                try:
                    source_result = future.result(timeout=self._timeout)
                except FutureTimeout:
                    # The first read of another scenario builds its Brief (about 10 s locally, longer on a small
                    # server; V2 S02.1 failed on this). The same work gets one more waiting period.
                    if spec.name != "inspect_synthetic_scenario":
                        raise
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
