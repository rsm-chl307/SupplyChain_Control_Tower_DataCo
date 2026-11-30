"""Stage 4.2 offline execution and orchestration over issued synthetic evidence."""
import json
import time
import unittest
from unittest.mock import patch

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    LocalToolOrchestrator, ScriptedOfflineFunctionProvider,
)
from src.synthetic_context import SyntheticHarness


def call(name, arguments, call_id="call_one"):
    return {"type": "function_call", "name": name,
            "arguments": json.dumps(arguments), "call_id": call_id}


class LocalToolGatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def gateway(self, role="PLANNER", harness=True, timeout=20.0):
        return LocalPlanningToolGateway(self.review, role=role,
            harness=self.harness if harness else None, timeout_seconds=timeout)

    def test_read_authoritative_demand_values(self):
        execution = self.gateway().execute(call("read_planning_section",
            {"section": "planning_summary"}))
        result = execution.result
        expected = self.review.verify()["planning_summary"]["records"]
        self.assertEqual(result["run_id"], self.review.verify()["run_context"]["Run_ID"])
        self.assertEqual([r["values"] for r in result["records"]],
                         [r["values"] for r in expected])
        self.assertTrue(any("Scenario_Qualified_Demand" in r["values"] for r in result["records"]))
        self.assertEqual(len(execution.request_sha256), 64)
        self.assertEqual(len(execution.result_sha256), 64)
        response_item = execution.as_response_item()
        self.assertEqual(response_item["type"], "function_call_output")
        self.assertEqual(response_item["call_id"], "call_one")
        self.assertEqual(json.loads(response_item["output"]), result)

    def test_scenario_uses_existing_published_synthetic_results(self):
        result = self.gateway().execute(call("inspect_synthetic_scenario",
            {"scenario": "Demand_Surge", "section": "service_analysis"})).result
        direct = prepare_brief(self.harness, self.harness.issue("Demand_Surge"))
        self.assertEqual(result["run_id"], direct.review.verify()["run_context"]["Run_ID"])
        self.assertEqual(result["scenario_id"], "Demand_Surge")
        self.assertEqual([r["values"] for r in result["records"]],
                         [r["values"] for r in direct.review.verify()["service_analysis"]["records"]])

    def test_buyer_role_and_unknown_names_denied(self):
        buyer = self.gateway("BUYER")
        for item, code in (
            (call("inspect_synthetic_scenario", {"scenario": "Baseline", "section": "service_analysis"}), "ROLE_FORBIDDEN"),
            (call("read_planning_section", {"section": "capacity_analysis"}), "ROLE_FORBIDDEN"),
            (call("run_shell", {}), "TOOL_UNKNOWN"),
            (call("read_planning_section", {}), "ARGUMENTS_SCHEMA_INVALID"),
        ):
            with self.subTest(code=code):
                with self.assertRaises(LocalToolRejected) as caught:
                    buyer.execute(item)
                self.assertEqual(caught.exception.code, code)

    def test_missing_scenario_source_rejected(self):
        with self.assertRaises(LocalToolRejected) as caught:
            self.gateway(harness=False).execute(call("inspect_synthetic_scenario",
                {"scenario": "Demand_Surge", "section": "service_analysis"}))
        self.assertEqual(caught.exception.code, "SCENARIO_SOURCE_UNAVAILABLE")

    def test_timeout_and_error_are_sanitized(self):
        gateway = self.gateway(timeout=0.001)
        with patch.object(gateway, "_perform", side_effect=lambda *a: time.sleep(0.03)):
            with self.assertRaises(LocalToolRejected) as caught:
                gateway.execute(call("read_planning_section", {"section": "planning_summary"}))
            self.assertEqual(caught.exception.code, "TOOL_TIMEOUT")
        gateway = self.gateway()
        with patch.object(gateway, "_perform", side_effect=RuntimeError("sensitive source")):
            with self.assertRaises(LocalToolRejected) as caught:
                gateway.execute(call("read_planning_section", {"section": "planning_summary"}))
            self.assertEqual(caught.exception.code, "TOOL_EXECUTION_ERROR")
            self.assertNotIn("sensitive source", str(caught.exception))

    def test_malformed_result_rejected(self):
        gateway = self.gateway()
        with patch.object(gateway, "_perform", return_value={"wrong": "value"}):
            with self.assertRaises(LocalToolRejected) as caught:
                gateway.execute(call("read_planning_section", {"section": "planning_summary"}))
            self.assertEqual(caught.exception.code, "RESULT_INVALID")

    def test_orchestrator_multi_tool_and_no_tool(self):
        items = (call("read_planning_section", {"section": "planning_summary"}, "call_a"),
                 call("read_planning_section", {"section": "service_analysis"}, "call_b"))
        provider = ScriptedOfflineFunctionProvider(items)
        answer = LocalToolOrchestrator(self.gateway(), provider).run("Compare demand and service")
        self.assertEqual(len(answer.executions), 2)
        self.assertTrue(answer.facts)
        for fact in answer.facts:
            matching = [r for e in answer.executions for r in e.result["records"]
                        if r["source_ref"] == fact["source_ref"] and fact["field"] in r["values"]]
            self.assertTrue(any(r["values"][fact["field"]] == fact["value"] for r in matching))
        with self.assertRaises(LocalToolRejected):
            LocalToolOrchestrator(self.gateway(), provider).run("Try again")
        no_tool = LocalToolOrchestrator(self.gateway(), ScriptedOfflineFunctionProvider(())).run("Hello")
        self.assertEqual(no_tool.executions, ())
        self.assertEqual(no_tool.facts, ())

    def test_more_than_two_calls_rejected(self):
        item = call("read_planning_section", {"section": "planning_summary"})
        with self.assertRaises(LocalToolRejected) as caught:
            LocalToolOrchestrator(self.gateway(), ScriptedOfflineFunctionProvider((item, item, item))).run("Query")
        self.assertEqual(caught.exception.code, "TOO_MANY_TOOL_CALLS")


if __name__ == "__main__":
    unittest.main()
