"""Owner-authorized one-shot local Stage 6 trial; no production dispatch path.

This file is run once. Its metadata checkpoint contains no key, prompt, tool
result body or model output. Never restart after a partial/uncertain dispatch.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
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
from src.ai_copilot.stage6_live_budget import Stage6LiveBudget, Stage6BudgetRejected
from src.ai_copilot.stage6_local_validation import (
    MAX_INPUT_TOKENS, PreparedToolRequest, Stage6Rejected,
    parse_explanation, parse_selection, prepare_explanation_request,
    prepare_selection_request, verify_tool_request,
)
from src.synthetic_context import SyntheticHarness


OUT = Path("tmp/stage_6/STAGE6_LIVE_EXECUTION_METADATA.json")
CASES = (
    ("planner_read", "PLANNER", "For the active Baseline, what is the verified service-level risk? Use source-backed Planning evidence.",
     "read_planning_section", "service_analysis"),
    ("buyer_inventory", "BUYER", "For the active Baseline, what inventory shortage needs Buyer attention? Use source-backed inventory evidence.",
     "read_planning_section", "inventory_analysis"),
    ("planner_whatif", "PLANNER", "For P1, simulate demand multiplier 1.1 and capacity multiplier 0.8. What is the Planning impact?",
     "simulate_synthetic_what_if", None),
)


class LiveStop(RuntimeError):
    def __init__(self, code: str, **metadata: object) -> None:
        self.code = code
        self.metadata = metadata
        super().__init__(code)


def checkpoint(record: dict) -> None:
    # Refuse to overwrite an earlier trial; one process owns this new file.
    OUT.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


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
              record: dict, case: str) -> tuple[object, dict]:
    verify_tool_request(request)
    budget.before_count()  # Official POST /responses/input_tokens charge: USD 0.
    event = {"case": case, "phase": request.phase, "model": "gpt-6-luna",
             "processing_tier_requested": "default", "request_sha256": request.wire_sha256,
             "count_projection_sha256": request.count_sha256, "count_cost_usd": "0",
             "count_status": "DISPATCHING", "generation_status": "NOT_SENT"}
    record["turns"].append(event)
    checkpoint(record)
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
    checkpoint(record)
    budget.before_generation(input_tokens)
    event.update(generation_status="DISPATCHING", reserved_usd="0.01")
    checkpoint(record)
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
    checkpoint(record)
    return generation, event


def run() -> dict:
    if OUT.exists():
        raise LiveStop("PRIOR_TRIAL_METADATA_EXISTS")
    budget = Stage6LiveBudget()
    record = {"status": "STARTED", "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "authorized_budget_usd": "0.25", "model": "gpt-6-luna", "turns": [],
              "completed_cases": [], "real_count_requests": 0,
              "real_generation_requests": 0}
    key = None
    try:
        # Credential is loaded only once after static pricing and Count-billing checks.
        key = LocalValidationFileCredential().get_api_key()
        with SyntheticHarness() as harness:
            context = harness.issue("Baseline")
            outcome = prepare_brief(harness, context)
            if outcome.status != "VALIDATED" or outcome.review is None:
                raise LiveStop("SYNTHETIC_CONTEXT_UNAVAILABLE")
            review = outcome.review
            for name, role, question, expected_tool, expected_section in CASES:
                request = prepare_selection_request(review, role=role, question=question)
                gateway = LocalPlanningToolGateway(review, role=role, harness=harness)
                if gateway.context_id != request.context_id:
                    raise LiveStop("CONTEXT_MISMATCH")
                response, first = live_turn(request, key=key, budget=budget, record=record, case=name)
                try:
                    selection = parse_selection(response, request)
                except Stage6Rejected as exc:
                    if exc.code in ("ARGUMENTS_INVALID", "ARGUMENTS_SCHEMA_INVALID"):
                        raise LiveStop("INVALID_TOOL_ARGUMENTS") from None
                    raise
                first["output_item_types"] = [item.get("type") if item.get("type") in
                    ("reasoning", "message", "function_call") else "other"
                    for item in selection.output_items]
                call = selection.function_call
                if call is None:
                    raise LiveStop("MISSING_TOOL_CALL")
                if call.get("name") != expected_tool:
                    raise LiveStop("UNEXPECTED_TOOL_NAME")
                args = json.loads(call["arguments"])
                if (expected_section is not None and args.get("section") != expected_section):
                    raise LiveStop("INVALID_TOOL_ARGUMENTS")
                if name == "planner_whatif" and args != {
                    "plant_id": "P1", "demand_multiplier": 1.1,
                    "capacity_multiplier": 0.8}:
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
                checkpoint(record)
                second_request = prepare_explanation_request(request, selection, execution)
                second_response, second = live_turn(second_request, key=key, budget=budget,
                                                     record=record, case=name)
                answer = parse_explanation(second_response, second_request, execution)
                second.update(generation_status="VALIDATED", final_summary_sha256=hashlib.sha256(
                    answer.summary.encode()).hexdigest(), fact_count=len(answer.facts),
                    final_facts_sha256=hashlib.sha256(canonical_bytes(list(answer.facts))).hexdigest())
                record["completed_cases"].append(name)
                checkpoint(record)
        record["status"] = "PASS"
    except Exception as exc:
        record["status"] = "BLOCKED"
        record["stop_code"] = (exc.code if isinstance(exc, (LiveStop, Stage6Rejected))
                               else type(exc).__name__)
        if isinstance(exc, LiveStop):
            record["safe_error_metadata"] = exc.metadata
    finally:
        del key
        record.update(real_count_requests=budget.count_requests,
                      real_generation_requests=budget.generation_requests,
                      reserved_total_usd=str(budget.reserved_usd),
                      estimated_actual_total_usd=str(budget.estimated_actual_usd),
                      remaining_reserved_budget_usd=str(budget.remaining_reserved_budget),
                      completed_at_utc=datetime.now(timezone.utc).isoformat())
        checkpoint(record)
    return record


if __name__ == "__main__":
    result = run()
    print(json.dumps({k: result[k] for k in (
        "status", "real_count_requests", "real_generation_requests",
        "reserved_total_usd", "remaining_reserved_budget_usd")}, sort_keys=True))
