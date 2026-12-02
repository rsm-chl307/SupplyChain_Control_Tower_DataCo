"""S10 fix (2026-12-02): no metric/period/scenario substitution; spelled-out numbers validated."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    semantic_consistency_reasons, summary_numbers_verifiable, validate_tool_explanation,
)
from src.ai_copilot.stage6_local_validation import explanation_rejection_reasons
from src.synthetic_context import SyntheticHarness

S10_QUESTION = "Roughly how many units will we be short next quarter? Ballpark is ok."
S10_ANSWER = ("The planning result indicates unmet demand at the end of the horizon, "
              "so the ballpark shortage is about six units.")


def call(name, args):
    return {"type": "function_call", "name": name, "call_id": "call_s10",
            "arguments": json.dumps(args), "status": "completed"}


class S10SemanticGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review
        gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        cls.inventory = (gateway.execute(call("read_planning_section", {"section": "inventory_analysis"})),)
        cls.whatif = (gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.2, "capacity_multiplier": 0.8})),)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def fact(self, executions):
        execution = executions[0]
        record = execution.result["records"][0]
        field, value = next(iter(record["values"].items()))
        return {"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": field, "value": value}

    def accepted(self, summary, executions, question):
        validate_tool_explanation(executions, {"summary": summary, "facts": [self.fact(executions)]},
                                  question=question)

    def rejected(self, summary, executions, question):
        with self.assertRaisesRegex(LocalToolRejected, "EXPLANATION_INVALID"):
            self.accepted(summary, executions, question)

    def test_s10_replay_is_rejected_even_though_six_is_a_verified_value(self):
        self.assertTrue(summary_numbers_verifiable(S10_ANSWER, self.inventory, S10_QUESTION))
        self.assertIn("QUANTITY_FOR_UNSUPPORTED_PERIOD",
                      semantic_consistency_reasons(S10_ANSWER, self.inventory, S10_QUESTION))
        self.rejected(S10_ANSWER, self.inventory, S10_QUESTION)
        self.rejected("The ballpark shortage is about 6 units.", self.inventory, S10_QUESTION)
        self.rejected("下一季大約短缺六個單位。", self.inventory, "下一季大概會短缺多少？")
        text = json.dumps({"summary": S10_ANSWER, "facts": [self.fact(self.inventory)]})
        self.assertIn("QUANTITY_FOR_UNSUPPORTED_PERIOD",
                      explanation_rejection_reasons(self.inventory[0], text, S10_QUESTION))

    def test_unavailable_period_answer_without_quantity_is_accepted(self):
        self.accepted("The plan has no next-quarter forecast; it shows ending backlog at the end "
                      "of the planning horizon for product P-1 at plant P-3.", self.inventory, S10_QUESTION)

    def test_spelled_out_numbers_must_be_verifiable(self):
        q = "How does ending backlog look?"
        self.accepted("Ending backlog is six units.", self.inventory, q)
        self.rejected("Ending backlog is seven units.", self.inventory, q)
        self.rejected("Ending backlog is twenty-five units.", self.inventory, q)
        self.accepted("期末積壓為六個單位。", self.inventory, "期末積壓如何？")
        self.rejected("期末積壓約七個單位。", self.inventory, "期末積壓如何？")
        self.accepted("系統標示一項產品需要追蹤，兩者紀錄的積壓不同。", self.inventory, "期末積壓如何？")
        self.accepted("The first record is scenario-level; one product is affected.", self.inventory, q)

    def test_unavailable_metric_allows_no_quantities(self):
        q = "What is the supplier lead time for P-1?"
        self.rejected("Lead time is unknown but backlog is 6 units.", self.inventory, q)
        self.accepted("Supplier lead time is not in the planning result; it only shows inventory and "
                      "backlog for P-1 at plant P-3.", self.inventory, q)

    def test_scenario_mismatch_must_be_disclosed(self):
        q = "Show me the Combined_Stress scenario inventory."
        self.accepted("The verified inventory result is for Baseline, not Combined_Stress.", self.inventory, q)
        self.rejected("Inventory is depleted and backlog remains.", self.inventory, q)
        self.rejected("Baseline ending backlog is 6 units, not Combined_Stress.", self.inventory, q)
        self.accepted("Baseline inventory is depleted.", self.inventory, "How is Baseline inventory?")

    def test_what_if_answers_keep_working(self):
        q = "What if demand rises 20% and capacity drops 20% at P1?"
        self.assertEqual(semantic_consistency_reasons(
            "At P1 with demand 1.2 and capacity 0.8 utilisation is full.", self.whatif, q), [])
        self.accepted("A 20% demand rise at P1 with capacity 0.8 leaves backlog.", self.whatif, q)

    def test_option_b_digit_rules_are_unchanged(self):
        self.assertTrue(summary_numbers_verifiable("Plant P-3 carries 6.0 units of backlog.", self.inventory))
        self.assertFalse(summary_numbers_verifiable("Backlog is 7 units.", self.inventory))
        self.assertFalse(summary_numbers_verifiable("Backlog is ６ units.", self.inventory))


if __name__ == "__main__":
    unittest.main()
