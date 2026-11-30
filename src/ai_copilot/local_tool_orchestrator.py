"""Offline mock AI-to-Tool orchestration; never calls a real provider."""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
import re

from src.ai_brief.contract import canonical_bytes
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution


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
        facts = []
        for execution in executions:
            result = execution.result
            for record in result["records"]:
                for field, value in record["values"].items():
                    facts.append({"tool_name": execution.tool_name,
                                  "scenario_id": result["scenario_id"],
                                  "source_ref": record["source_ref"],
                                  "field": field, "value": value})
        proposed = self._provider.explain()
        if proposed is None:
            summary = ("Verified synthetic Planning evidence was retrieved."
                       if executions else "No Planning data lookup was required.")
            selected = facts
        else:
            if (set(proposed) != {"summary", "facts"}
                    or type(proposed["summary"]) is not str
                    or not 1 <= len(proposed["summary"].strip()) <= 500
                    or re.search(r"\d", proposed["summary"])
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
        # Every structured fact is copied from the verified tool result.
        return LocalToolAnswer(summary, tuple(executions), tuple(selected))
