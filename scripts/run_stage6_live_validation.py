"""Owner-authorized local Stage 6 live validation tranche; no production dispatch path.

Each run executes exactly one named tranche under limits supplied explicitly
from a fresh Owner authorization; no limit is inherited from an earlier one.
The metadata checkpoint contains no key, prompt, tool-result body or model
output. Never restart after a partial or uncertain dispatch: a new run needs a
new authorization and a new output file.

Usage (from the repository root, only after a fresh Owner authorization):

    .venv312/bin/python -B -m scripts.run_stage6_live_validation \\
        --tranche planner_tool_calling --max-count 4 --max-generation 4 \\
        --usd-limit 0.10 --out <new metadata json path>
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import socket

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import LocalValidationFileCredential
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.real_basic_generation import HTTPSGenerationTransport
from src.ai_copilot.real_token_count import HTTPSCountTransport, _safe_error_field, _safe_error_metadata
from src.ai_copilot.stage6_live_budget import (
    PER_GENERATION_RESERVE, Stage6BudgetRejected, Stage6LiveBudget,
)
from src.ai_copilot.stage6_local_validation import (
    EXPLANATION_REJECTION_REASONS, MAX_INPUT_TOKENS, PreparedToolRequest, Stage6Rejected,
    parse_explanation, parse_selection, prepare_explanation_request,
    prepare_selection_request, verify_tool_request,
)
from src.synthetic_context import SyntheticHarness


@dataclass(frozen=True)
class LiveCase:
    name: str
    role: str
    question: str
    selection_mode: str
    expected_tool: str
    expected_section: str | None


_PLANNER_READ_QUESTION = ("For the active Baseline, what is the verified service-level risk? "
                          "Use source-backed Planning evidence.")

# Cases run in order and the tranche stops at the first failure. In the Planner
# tranche the forced case runs first: if a forced call fails, autonomous
# selection would not be meaningful. A forced PASS never substitutes for the
# autonomous case.
TRANCHES: dict[str, tuple[LiveCase, ...]] = {
    "planner_tool_calling": (
        LiveCase("planner_read_forced", "PLANNER", _PLANNER_READ_QUESTION, "forced_read",
                 "read_planning_section", "service_analysis"),
        LiveCase("planner_read_auto", "PLANNER", _PLANNER_READ_QUESTION, "auto",
                 "read_planning_section", "service_analysis"),
    ),
    # Autonomous case alone, for a rerun after the forced case already passed.
    "planner_autonomous": (
        LiveCase("planner_read_auto", "PLANNER", _PLANNER_READ_QUESTION, "auto",
                 "read_planning_section", "service_analysis"),
    ),
    # Separate, later acceptance items; each needs its own authorization.
    "buyer_and_whatif": (
        LiveCase("buyer_inventory", "BUYER",
                 "For the active Baseline, what inventory shortage needs Buyer attention? "
                 "Use source-backed inventory evidence.",
                 "auto", "read_planning_section", "inventory_analysis"),
        LiveCase("planner_whatif", "PLANNER",
                 "For P1, simulate demand multiplier 1.1 and capacity multiplier 0.8. "
                 "What is the Planning impact?",
                 "auto", "simulate_synthetic_what_if", None),
    ),
}
_WHATIF_EXPECTED_ARGS = {"plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}
_SAFE_ITEM_TYPES = ("reasoning", "message", "function_call")


@dataclass(frozen=True)
class LiveAuthorization:
    """Limits from one specific Owner authorization."""

    tranche: str
    max_count_requests: int
    max_generation_requests: int
    limit_usd: Decimal
    out: Path

    def validate(self) -> tuple[LiveCase, ...]:
        """Fail closed before any credential access if the limits cannot finish the tranche."""
        cases = TRANCHES.get(self.tranche)
        if cases is None:
            raise LiveStop("AUTHORIZATION_TRANCHE_UNKNOWN")
        needed = 2 * len(cases)  # Selection + explanation turn per case.
        if (type(self.max_count_requests) is not int or type(self.max_generation_requests) is not int
                or self.max_count_requests < needed or self.max_generation_requests < needed
                or type(self.limit_usd) is not Decimal
                or self.limit_usd < needed * PER_GENERATION_RESERVE):
            raise LiveStop("AUTHORIZATION_INSUFFICIENT_FOR_TRANCHE")
        if not isinstance(self.out, Path) or self.out.suffix != ".json":
            raise LiveStop("AUTHORIZATION_OUTPUT_INVALID")
        if self.out.exists():
            raise LiveStop("PRIOR_TRIAL_METADATA_EXISTS")
        if not self.out.parent.is_dir():
            raise LiveStop("AUTHORIZATION_OUTPUT_INVALID")
        return cases


class LiveStop(RuntimeError):
    def __init__(self, code: str, **metadata: object) -> None:
        self.code = code
        self.metadata = metadata
        super().__init__(code)


def checkpoint(record: dict, out: Path) -> None:
    # The run refused to start if this file existed; one process owns it.
    out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _safe_item_types(data: dict) -> list[str]:
    """Allowlisted output item types only; never content, names or arguments."""
    output = data.get("output")
    if type(output) is not list:
        return ["other"]
    return [item.get("type") if type(item) is dict and item.get("type") in _SAFE_ITEM_TYPES
            else "other" for item in output]


def _usage(response) -> tuple[dict, int]:
    if response.status_code != 200:
        kind, code, param = _safe_error_metadata(response.body)
        raise LiveStop("GENERATION_HTTP_ERROR", http_status=response.status_code,
                       request_id=_safe_error_field(response.request_id),
                       error_type=kind, error_code=code, error_param=param)
    try:
        data = json.loads(response.body)
        usage = data["usage"]
        details = usage["input_tokens_details"]
        cached = details["cached_tokens"]
        if (type(usage["input_tokens"]) is not int or type(usage["output_tokens"]) is not int
                or type(usage["total_tokens"]) is not int or type(cached) is not int
                or usage["total_tokens"] != usage["input_tokens"] + usage["output_tokens"]):
            raise ValueError
        return data, cached
    except (ValueError, TypeError, KeyError, UnicodeDecodeError):
        raise LiveStop("USAGE_UNAVAILABLE") from None


def live_turn(request: PreparedToolRequest, *, key: str, budget: Stage6LiveBudget,
              record: dict, case: LiveCase, out: Path) -> tuple[object, dict]:
    verify_tool_request(request)
    budget.before_count()  # Official POST /responses/input_tokens charge: USD 0.
    event = {"case": case.name, "selection_mode": case.selection_mode, "phase": request.phase,
             "model": "gpt-6-luna",
             "processing_tier_requested": "default", "request_sha256": request.wire_sha256,
             "count_projection_sha256": request.count_sha256, "count_cost_usd": "0",
             "count_status": "DISPATCHING", "generation_status": "NOT_SENT"}
    record["turns"].append(event)
    checkpoint(record, out)
    try:
        count_response = HTTPSCountTransport().count(request.count_wire, api_key=key,
                                                    timeout_seconds=20.0)
    except (TimeoutError, socket.timeout, OSError):
        raise LiveStop("COUNT_NETWORK_OR_TIMEOUT") from None
    except Exception:
        raise LiveStop("COUNT_TRANSPORT_ERROR") from None
    event["count_http_status"] = count_response.status_code
    event["count_request_id"] = _safe_error_field(count_response.request_id)
    if count_response.status_code != 200:
        kind, code, param = _safe_error_metadata(count_response.body)
        raise LiveStop("COUNT_HTTP_ERROR", http_status=count_response.status_code,
                       request_id=event["count_request_id"], error_type=kind,
                       error_code=code, error_param=param)
    try:
        counted = json.loads(count_response.body)
        if (counted.get("object") != "response.input_tokens"
                or type(counted.get("input_tokens")) is not int
                or not 0 < counted["input_tokens"] <= MAX_INPUT_TOKENS
                or event["count_request_id"] is None):
            raise ValueError
        input_tokens = counted["input_tokens"]
    except (ValueError, TypeError, UnicodeDecodeError):
        raise LiveStop("COUNT_RESULT_OR_CAP_INVALID") from None
    event.update(count_status="PASS", counted_input_tokens=input_tokens)
    checkpoint(record, out)
    budget.before_generation(input_tokens)
    event.update(generation_status="DISPATCHING", reserved_usd=str(PER_GENERATION_RESERVE))
    checkpoint(record, out)
    try:
        generation = HTTPSGenerationTransport().generate(request.wire, api_key=key,
                                                        timeout_seconds=90.0)
    except (TimeoutError, socket.timeout, OSError):
        raise LiveStop("GENERATION_NETWORK_OR_TIMEOUT") from None
    except Exception:
        raise LiveStop("GENERATION_TRANSPORT_ERROR") from None
    event["generation_http_status"] = generation.status_code
    event["generation_request_id"] = _safe_error_field(generation.request_id)
    data, cached = _usage(generation)
    # Recorded before any parsing so a rejected response still leaves a safe summary.
    event["output_item_types"] = _safe_item_types(data)
    actual = budget.reconcile(input_tokens=data["usage"]["input_tokens"],
        output_tokens=data["usage"]["output_tokens"], cached_input_tokens=cached,
        service_tier=data.get("service_tier"))
    if data["usage"]["input_tokens"] != input_tokens:
        raise LiveStop("COUNT_USAGE_MISMATCH")
    event.update(generation_status="COMPLETED_HTTP", response_id=_safe_error_field(data.get("id")),
        response_sha256=hashlib.sha256(generation.body).hexdigest(),
        processing_tier_actual=data.get("service_tier"), actual_usage={
            k: data["usage"][k] for k in ("input_tokens", "output_tokens", "total_tokens")},
        cached_input_tokens=cached, estimated_actual_usd=str(actual))
    checkpoint(record, out)
    return generation, event


def _run_case(case: LiveCase, *, review, harness, key: str, budget: Stage6LiveBudget,
              record: dict, out: Path) -> None:
    request = prepare_selection_request(review, role=case.role, question=case.question,
                                        selection_mode=case.selection_mode)
    gateway = LocalPlanningToolGateway(review, role=case.role, harness=harness)
    if gateway.context_id != request.context_id:
        raise LiveStop("CONTEXT_MISMATCH")
    response, first = live_turn(request, key=key, budget=budget, record=record,
                                case=case, out=out)
    try:
        selection = parse_selection(response, request)
    except Stage6Rejected as exc:
        if exc.code in ("ARGUMENTS_INVALID", "ARGUMENTS_SCHEMA_INVALID"):
            raise LiveStop("INVALID_TOOL_ARGUMENTS") from None
        raise
    call = selection.function_call
    if call is None:
        raise LiveStop("MISSING_TOOL_CALL")
    # parse_selection already validated this as a registered, role-allowed tool;
    # the name is safe metadata (argument values are never persisted).
    first["selected_tool_name"] = call.get("name")
    if call.get("name") != case.expected_tool:
        raise LiveStop("UNEXPECTED_TOOL_NAME")
    args = json.loads(call["arguments"])
    if case.expected_section is not None and args.get("section") != case.expected_section:
        raise LiveStop("INVALID_TOOL_ARGUMENTS")
    if case.expected_tool == "simulate_synthetic_what_if" and args != _WHATIF_EXPECTED_ARGS:
        raise LiveStop("UNEXPECTED_WHATIF_ARGUMENTS")
    try:
        execution = gateway.execute(call)
    except LocalToolRejected as exc:
        if exc.code.startswith("RESULT_") or exc.code in (
                "SOURCE_EMPTY_OR_OVERSIZED", "SOURCE_MISMATCH"):
            raise LiveStop("TOOL_RESULT_INVALID") from None
        raise
    first.update(tool_name=execution.tool_name,
                 tool_request_sha256=execution.request_sha256,
                 tool_result_sha256=execution.result_sha256,
                 validated_tool_arguments_sha256=hashlib.sha256(
                     canonical_bytes(args)).hexdigest(),
                 tool_result_status=execution.result.get("data_status", "PUBLISHED_SYNTHETIC"))
    checkpoint(record, out)
    second_request = prepare_explanation_request(request, selection, execution)
    second_response, second = live_turn(second_request, key=key, budget=budget,
                                        record=record, case=case, out=out)
    answer = parse_explanation(second_response, second_request, execution)
    second.update(generation_status="VALIDATED", final_summary_sha256=hashlib.sha256(
        answer.summary.encode()).hexdigest(), fact_count=len(answer.facts),
        final_facts_sha256=hashlib.sha256(canonical_bytes(list(answer.facts))).hexdigest())
    record["completed_cases"].append(case.name)
    checkpoint(record, out)


def run(authorization: LiveAuthorization) -> dict:
    cases = authorization.validate()
    out = authorization.out
    budget = Stage6LiveBudget(max_count_requests=authorization.max_count_requests,
                              max_generation_requests=authorization.max_generation_requests,
                              limit_usd=authorization.limit_usd)
    record = {"status": "STARTED", "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "tranche": authorization.tranche, "planned_cases": [c.name for c in cases],
              "authorized_max_count_requests": authorization.max_count_requests,
              "authorized_max_generation_requests": authorization.max_generation_requests,
              "authorized_budget_usd": str(authorization.limit_usd),
              "model": "gpt-6-luna", "turns": [], "completed_cases": [],
              "real_count_requests": 0, "real_generation_requests": 0}
    key = None
    try:
        with SyntheticHarness() as harness:
            context = harness.issue("Baseline")
            outcome = prepare_brief(harness, context)
            if outcome.status != "VALIDATED" or outcome.review is None:
                raise LiveStop("SYNTHETIC_CONTEXT_UNAVAILABLE")
            # Credential is loaded only after authorization limits and the
            # synthetic context have passed their offline checks.
            key = LocalValidationFileCredential().get_api_key()
            for case in cases:
                _run_case(case, review=outcome.review, harness=harness, key=key,
                          budget=budget, record=record, out=out)
        record["status"] = "PASS"
    except Exception as exc:
        record["status"] = "BLOCKED"
        record["stop_code"] = (exc.code if isinstance(exc, (LiveStop, Stage6Rejected))
                               else str(exc) if isinstance(exc, Stage6BudgetRejected)
                               else type(exc).__name__)
        if isinstance(exc, LiveStop):
            record["safe_error_metadata"] = exc.metadata
        elif isinstance(exc, Stage6Rejected) and exc.reasons:
            # Allowlisted rule identifiers only; never model text or values.
            record["safe_error_metadata"] = {"rejection_reasons": [
                reason for reason in exc.reasons if reason in EXPLANATION_REJECTION_REASONS]}
    finally:
        del key
        record.update(real_count_requests=budget.count_requests,
                      real_generation_requests=budget.generation_requests,
                      reserved_total_usd=str(budget.reserved_usd),
                      estimated_actual_total_usd=str(budget.estimated_actual_usd),
                      remaining_reserved_budget_usd=str(budget.remaining_reserved_budget),
                      completed_at_utc=datetime.now(timezone.utc).isoformat())
        checkpoint(record, out)
    return record


def _parse_args(argv: list[str] | None = None) -> LiveAuthorization:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tranche", required=True, choices=sorted(TRANCHES))
    parser.add_argument("--max-count", required=True, type=int)
    parser.add_argument("--max-generation", required=True, type=int)
    parser.add_argument("--usd-limit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        limit = Decimal(args.usd_limit)
    except InvalidOperation:
        parser.error("--usd-limit must be a decimal amount")
    return LiveAuthorization(args.tranche, args.max_count, args.max_generation, limit, args.out)


if __name__ == "__main__":
    result = run(_parse_args())
    print(json.dumps({k: result.get(k) for k in (
        "status", "stop_code", "tranche", "completed_cases", "real_count_requests",
        "real_generation_requests", "reserved_total_usd", "remaining_reserved_budget_usd")},
        sort_keys=True))
