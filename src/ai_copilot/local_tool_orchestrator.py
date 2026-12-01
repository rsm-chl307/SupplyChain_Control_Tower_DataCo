"""Offline mock AI-to-Tool orchestration; never calls a real provider."""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
import json
import re

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, SCENARIOS, validate_local_tool_call,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.synthetic_context import SyntheticContext, SyntheticHarness


@dataclass(frozen=True)
class LocalToolAnswer:
    summary: str
    executions: tuple[LocalToolExecution, ...]
    facts: tuple[dict, ...]


class ScriptedOfflineFunctionProvider:
    """Test-only selector that returns Responses-style output items, never executes."""

    def __init__(self, output_items: tuple[dict, ...], *,
                 explanation: dict | None = None) -> None:
        if type(output_items) is not tuple or (explanation is not None and type(explanation) is not dict):
            raise LocalToolRejected("MOCK_PROVIDER_INVALID")
        self._items = output_items
        self._explanation = deepcopy(explanation)
        self.calls = 0

    def select(self, question: str) -> tuple[dict, ...]:
        if self.calls:
            raise LocalToolRejected("MOCK_RETRY_FORBIDDEN")
        self.calls += 1
        return self._items

    def explain(self) -> dict | None:
        return deepcopy(self._explanation)


class LocalToolOrchestrator:
    """Bind a scripted offline selection to a read-only local gateway."""

    def __init__(self, gateway: LocalPlanningToolGateway,
                 provider: ScriptedOfflineFunctionProvider) -> None:
        if (type(gateway) is not LocalPlanningToolGateway
                or type(provider) is not ScriptedOfflineFunctionProvider):
            raise LocalToolRejected("ORCHESTRATOR_INVALID")
        self._gateway = gateway
        self._provider = provider

    def run(self, question: str) -> LocalToolAnswer:
        if type(question) is not str or not 1 <= len(question.strip()) <= 500:
            raise LocalToolRejected("QUESTION_INVALID")
        output = self._provider.select(question)
        if len(output) > 2:
            raise LocalToolRejected("TOO_MANY_TOOL_CALLS")
        executions = []
        seen = set()
        for item in output:
            if type(item) is not dict or item.get("call_id") in seen:
                raise LocalToolRejected("CALL_INVALID")
            seen.add(item.get("call_id"))
            executions.append(self._gateway.execute(item))
        return validate_tool_explanation(tuple(executions), self._provider.explain())


_NUMBER_TOKEN = re.compile(r"[A-Za-z0-9._%/-]*[0-9][A-Za-z0-9._%/-]*")


def _number_tokens(text: str) -> set[str]:
    """ASCII tokens that contain a digit, without surrounding sentence punctuation."""
    return {token.strip(".-/") for token in _NUMBER_TOKEN.findall(text)} - {""}


def verifiable_number_tokens(executions: tuple[LocalToolExecution, ...],
                             question: str | None = None) -> set[str]:
    """Digit-bearing tokens a summary may use (Owner decision 2026-12-01, option B).

    Allowed: tokens that appear verbatim in the verified tool result (string values
    such as identifiers and dates, numeric values in their exact JSON form or the
    integer form of an integer-valued float, source references, scenario IDs,
    what-if inputs) and tokens the user wrote in the question. Rounded or
    converted numbers are not allowed.
    """
    allowed: set[str] = set()
    for execution in executions:
        result = execution.result
        texts = [execution.tool_name, str(result.get("scenario_id", ""))]
        values = [v for record in result["records"] for v in record["values"].values()]
        texts += [record["source_ref"] for record in result["records"]]
        inputs = result.get("simulation_inputs")
        if isinstance(inputs, dict):
            values += list(inputs.values())
        for value in values:
            if isinstance(value, str):
                texts.append(value)
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                allowed.add(json.dumps(value))
                if float(value).is_integer():
                    allowed.add(str(int(value)))
        for text in texts:
            allowed |= _number_tokens(text)
    if isinstance(question, str):
        allowed |= _number_tokens(question)
    return allowed


def summary_numbers_verifiable(summary: str, executions: tuple[LocalToolExecution, ...],
                               question: str | None = None) -> bool:
    """True when every number in the summary is traceable to the tool result or question."""
    if any(char.isdigit() and char not in "0123456789" for char in summary):
        return False  # Full-width or other non-ASCII digits cannot be verified.
    return _number_tokens(summary) <= verifiable_number_tokens(executions, question)


def validate_tool_explanation(executions: tuple[LocalToolExecution, ...],
                              proposed: dict | None, *,
                              question: str | None = None) -> LocalToolAnswer:
    """Allow only exact source-backed facts in an offline or later model explanation."""
    if type(executions) is not tuple or any(type(x) is not LocalToolExecution for x in executions):
        raise LocalToolRejected("EXPLANATION_INVALID")
    facts = []
    for execution in executions:
        result = execution.result
        for record in result["records"]:
            for field, value in record["values"].items():
                facts.append({"tool_name": execution.tool_name,
                              "scenario_id": result["scenario_id"],
                              "source_ref": record["source_ref"],
                              "field": field, "value": value})
    if proposed is None:
        summary = ("Verified synthetic Planning evidence was retrieved."
                   if executions else "No Planning data lookup was required.")
        selected = facts
    else:
        if (type(proposed) is not dict or set(proposed) != {"summary", "facts"}
                or type(proposed["summary"]) is not str
                or not 1 <= len(proposed["summary"].strip()) <= 500
                or not summary_numbers_verifiable(proposed["summary"], executions, question)
                or type(proposed["facts"]) is not list
                or len(proposed["facts"]) > 20
                or (executions and not proposed["facts"])
                or (not executions and proposed["facts"])):
            raise LocalToolRejected("EXPLANATION_INVALID")
        available = {canonical_bytes(fact) for fact in facts}
        selected = []
        seen = set()
        for fact in proposed["facts"]:
            if type(fact) is not dict or set(fact) != {
                "tool_name", "scenario_id", "source_ref", "field", "value"}:
                raise LocalToolRejected("EXPLANATION_INVALID")
            try:
                identity = canonical_bytes(fact)
            except (TypeError, ValueError):
                raise LocalToolRejected("EXPLANATION_INVALID") from None
            if identity not in available or identity in seen:
                raise LocalToolRejected("EXPLANATION_FACT_MISMATCH")
            seen.add(identity)
            selected.append(fact)
        summary = proposed["summary"].strip()
    return LocalToolAnswer(summary, executions, tuple(selected))


_TOPIC_TERMS = (
    ("planning_summary", ("demand", "forecast", "需求", "預測")),
    ("inventory_analysis", ("inventory", "shortage", "replenish", "庫存", "短缺", "補貨")),
    ("capacity_analysis", ("capacity", "bottleneck", "產能", "瓶頸")),
    ("service_analysis", ("service", "backlog", "unmet", "服務", "積壓", "未滿足")),
    ("risk_analysis", ("risk", "風險")),
)


def select_offline_tool_calls(question: str, *, role: str, scenario: str) -> tuple[dict, ...]:
    """Deterministic, closed intent preview; this is not model tool selection."""
    if (type(question) is not str or not 1 <= len(question.strip()) <= 500
            or role not in ("PLANNER", "BUYER") or scenario not in SCENARIOS):
        raise LocalToolRejected("QUESTION_INVALID")
    lowered = question.casefold()
    sections = [section for section, words in _TOPIC_TERMS
                if any(word in lowered for word in words)]
    if role == "BUYER" and ("capacity_analysis" in sections
                             or "scenario" in lowered or "情境" in lowered):
        raise LocalToolRejected("ROLE_FORBIDDEN")
    if len(sections) > 2:
        raise LocalToolRejected("QUESTION_UNSUPPORTED")
    if ("scenario" in lowered or "情境" in lowered) and role == "PLANNER":
        if len(sections) > 1:
            raise LocalToolRejected("QUESTION_UNSUPPORTED")
        sections = sections or ["service_analysis"]
        names_and_args = [("inspect_synthetic_scenario",
                           {"scenario": scenario, "section": sections[0]})]
    else:
        names_and_args = [("read_planning_section", {"section": section})
                          for section in sections]
    calls = []
    for index, (name, arguments) in enumerate(names_and_args, start=1):
        encoded = json.dumps(arguments, sort_keys=True)
        validate_local_tool_call(name, encoded, role=role)
        calls.append({"type": "function_call", "name": name,
                      "arguments": encoded, "call_id": f"call_{index}"})
    return tuple(calls)


def run_offline_product_question(harness: SyntheticHarness, context: SyntheticContext,
                                 review: ValidatedBrief, question: str,
                                 *, role: str) -> LocalToolAnswer:
    """Reuse Stage 4's gateway after checking the active signed synthetic Context."""
    if (type(harness) is not SyntheticHarness or type(context) is not SyntheticContext
            or type(review) is not ValidatedBrief):
        raise LocalToolRejected("CONTEXT_INVALID")
    try:
        harness.verify(context)
        if review.verify()["run_context"]["Scenario"] != context.scenario:
            raise LocalToolRejected("CONTEXT_INVALID")
    except LocalToolRejected:
        raise
    except (OSError, ValueError, TypeError, KeyError):
        raise LocalToolRejected("CONTEXT_INVALID") from None
    calls = select_offline_tool_calls(question, role=role, scenario=context.scenario)
    gateway = LocalPlanningToolGateway(review, role=role, harness=harness)
    return LocalToolOrchestrator(
        gateway, ScriptedOfflineFunctionProvider(calls)).run(question)
