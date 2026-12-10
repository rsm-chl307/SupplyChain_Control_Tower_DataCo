"""Deterministic product bridge tests; Stage 4 gateway stays authoritative."""
from dataclasses import replace
import socket
import unittest
from unittest.mock import patch

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_orchestrator import (
    run_offline_product_question, select_offline_tool_calls,
)
from src.synthetic_context import SyntheticHarness


class Stage5OfflineToolBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.context = cls.harness.issue("Baseline")
        outcome = prepare_brief(cls.harness, cls.context)
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)

    def test_planner_two_tools_are_source_backed(self):
        answer = run_offline_product_question(
            self.harness, self.context, self.review,
            "Compare capacity and service", role="PLANNER")
        self.assertEqual(len(answer.executions), 2)
        self.assertEqual({x.result["section"] for x in answer.executions},
                         {"capacity_analysis", "service_analysis"})
        source = self.review.verify()
        for execution in answer.executions:
            self.assertEqual(execution.result["records"], [
                {"kind": item["kind"], "source_ref": item["source_ref"],
                 "values": item["values"]}
                for item in source[execution.result["section"]]["records"]])

    def test_buyer_inventory_and_role_boundary(self):
        answer = run_offline_product_question(
            self.harness, self.context, self.review,
            "Which inventory shortage needs attention?", role="BUYER")
        self.assertEqual(answer.executions[0].result["section"], "inventory_analysis")
        # Q12 option A (Owner, 2026-12-10): the Buyer has the Planner's data and tools on the Copilot path.
        capacity = run_offline_product_question(self.harness, self.context, self.review,
                                                "Capacity bottleneck", role="BUYER")
        self.assertEqual(capacity.executions[0].result["section"], "capacity_analysis")
        self.assertEqual(select_offline_tool_calls("Compare scenarios", role="BUYER", scenario="Baseline")[0]["name"],
                         "inspect_synthetic_scenario")

    def test_planner_published_scenario_and_no_tool_question(self):
        answer = run_offline_product_question(
            self.harness, self.context, self.review,
            "Inspect this scenario service", role="PLANNER")
        self.assertEqual(answer.executions[0].tool_name, "inspect_synthetic_scenario")
        self.assertEqual(answer.executions[0].result["scenario_id"], "Baseline")
        empty = run_offline_product_question(
            self.harness, self.context, self.review,
            "Hello", role="PLANNER")
        self.assertEqual(empty.executions, ())
        self.assertEqual(empty.facts, ())

    def test_unsupported_and_invalid_question_fail_closed(self):
        for question in ("", "x" * 501):
            with self.assertRaisesRegex(LocalToolRejected, "QUESTION_INVALID"):
                select_offline_tool_calls(question, role="PLANNER", scenario="Baseline")
        with self.assertRaisesRegex(LocalToolRejected, "QUESTION_UNSUPPORTED"):
            select_offline_tool_calls("Demand inventory capacity service",
                                      role="PLANNER", scenario="Baseline")
        with self.assertRaisesRegex(LocalToolRejected, "QUESTION_UNSUPPORTED"):
            select_offline_tool_calls("Compare scenario capacity and service",
                                      role="PLANNER", scenario="Baseline")

    def test_context_signature_and_scenario_fail_closed(self):
        changed = replace(self.context, signature="0" * 64)
        with self.assertRaisesRegex(LocalToolRejected, "CONTEXT_INVALID"):
            run_offline_product_question(self.harness, changed, self.review,
                                         "Inventory", role="BUYER")
        other = self.harness.issue("Demand_Surge")
        with self.assertRaisesRegex(LocalToolRejected, "CONTEXT_INVALID"):
            run_offline_product_question(self.harness, other, self.review,
                                         "Demand", role="PLANNER")


if __name__ == "__main__":
    unittest.main()
