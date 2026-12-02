"""Stage 8 option B: summary numbers must be traceable to the tool result or the question."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    summary_numbers_verifiable, validate_tool_explanation,
)
from src.synthetic_context import SyntheticHarness


def call(name, args):
    return {"type": "function_call", "name": name, "call_id": "call_rule",
            "arguments": json.dumps(args), "status": "completed"}


class SummaryNumberRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review
        gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        cls.inventory = (gateway.execute(call("read_planning_section", {"section": "inventory_analysis"})),)
        cls.service = (gateway.execute(call("read_planning_section", {"section": "service_analysis"})),)
        cls.whatif = (gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.2, "capacity_multiplier": 0.8})),)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def ok(self, summary, executions, question=None):
        return summary_numbers_verifiable(summary, executions, question)

    def test_identifiers_dates_and_exact_values_from_the_result_are_allowed(self):
        self.assertTrue(self.ok("Plant P-3 carries backlog for product P-1.", self.inventory))
        self.assertTrue(self.ok("The order week starting 2017-01-08 ends with backlog.", self.inventory))
        self.assertTrue(self.ok("Ending backlog is 6.0 units, i.e. 6 units.", self.inventory))
        self.assertTrue(self.ok("工廠 P-3 的期末積壓需要追蹤。", self.inventory))
        self.assertTrue(self.ok("No numbers at all.", self.inventory))

    def test_unverified_rounded_or_converted_numbers_are_rejected(self):
        self.assertFalse(self.ok("Backlog is 7 units.", self.inventory))
        self.assertFalse(self.ok("Fulfillment is about 0.54.", self.service))
        # 53.8% is now a verified percentage (see test_stage8_verified_percentage); 53.9% is not.
        self.assertFalse(self.ok("Fulfillment is 53.9%.", self.service))
        self.assertFalse(self.ok("Plant P-9 is short.", self.inventory))

    def test_numbers_written_by_the_user_may_be_echoed(self):
        question = "What if demand rises 20% and capacity drops 20% at P1?"
        self.assertTrue(self.ok("A 20% demand rise at P1 lowers fulfillment.", self.whatif, question))
        self.assertFalse(self.ok("A 25% demand rise lowers fulfillment.", self.whatif, question))
        self.assertFalse(self.ok("A 20% demand rise lowers fulfillment.", self.inventory))

    def test_verified_what_if_inputs_are_allowed(self):
        self.assertTrue(self.ok("At P1 with demand 1.2 and capacity 0.8 the plan tightens.", self.whatif))

    def test_non_ascii_digits_are_always_rejected(self):
        self.assertFalse(self.ok("Backlog is ６ units.", self.inventory))
        self.assertFalse(self.ok("Backlog is ٦ units.", self.inventory))

    def test_validator_applies_the_rule_and_still_requires_exact_facts(self):
        execution = self.inventory[0]
        record = execution.result["records"][0]
        field, value = next(iter(record["values"].items()))
        fact = {"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": field, "value": value}
        answer = validate_tool_explanation(self.inventory, {
            "summary": "Plant P-3 has open backlog.", "facts": [fact]})
        self.assertEqual(answer.summary, "Plant P-3 has open backlog.")
        with self.assertRaisesRegex(LocalToolRejected, "EXPLANATION_INVALID"):
            validate_tool_explanation(self.inventory, {"summary": "Backlog is 7 units.", "facts": [fact]})
        with self.assertRaisesRegex(LocalToolRejected, "EXPLANATION_FACT_MISMATCH"):
            validate_tool_explanation(self.inventory, {
                "summary": "Plant P-3 has open backlog.", "facts": [{**fact, "value": "made up"}]})

    def test_no_tool_answers_may_only_echo_the_question(self):
        q = "Simulate P1 with demand multiplier 1.5 and capacity 0.9."
        validate_tool_explanation((), {"summary": "A 1.5 demand multiplier is outside the supported range.",
                                       "facts": []}, question=q)
        with self.assertRaisesRegex(LocalToolRejected, "EXPLANATION_INVALID"):
            validate_tool_explanation((), {"summary": "Fill rate is about 90%.", "facts": []}, question=q)


if __name__ == "__main__":
    unittest.main()
