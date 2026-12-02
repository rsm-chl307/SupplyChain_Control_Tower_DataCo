"""Stage 8 batch 3 (Owner decision 2026-12-02): verified percentages and reply language."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import stage6_local_validation as s6
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    _verified_percentage, summary_numbers_verifiable, validate_tool_explanation,
)
from src.synthetic_context import SyntheticHarness


def call(name, args, n=0):
    return {"type": "function_call", "name": name, "call_id": f"call_pct{n}",
            "arguments": json.dumps(args), "status": "completed"}


class VerifiedPercentageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review
        gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        cls.service = (gateway.execute(call("read_planning_section", {"section": "service_analysis"}, 1)),)
        cls.inventory = (gateway.execute(call("read_planning_section", {"section": "inventory_analysis"}, 2)),)
        cls.capacity = (gateway.execute(call("read_planning_section", {"section": "capacity_analysis"}, 3)),)
        cls.whatif = (gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.2, "capacity_multiplier": 0.8}, 4)),)
        rates = [v for r in cls.service[0].result["records"] for k, v in r["values"].items()
                 if k == "Demand_Fulfillment_Rate"]
        cls.rate = rates[0]

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def ok(self, summary, executions, question=None):
        return summary_numbers_verifiable(summary, executions, question)

    def test_rounding_rule(self):
        r = [0.5384615384615384]
        for token in ("54%", "53.8%", "53.85%"):
            self.assertTrue(_verified_percentage(token, r), token)
        for token in ("53.9%", "50%", "53.846%", "53.8", "５4%", "-53.8%"):
            self.assertFalse(_verified_percentage(token, r), token)

    def test_verified_rate_may_be_shown_as_percentage(self):
        pct = f"{round(self.rate * 100, 1)}%"
        self.assertTrue(self.ok(f"Demand fulfillment is {pct}.", self.service))
        self.assertTrue(self.ok(f"需求履約率為{pct}。", self.service))
        self.assertTrue(self.ok(f"需求履約率為{pct[:-1]}％。", self.service))  # full-width percent sign
        self.assertFalse(self.ok(f"Demand fulfillment is {round(self.rate * 100, 1) + 0.3:.1f}%.", self.service))

    def test_utilization_and_whatif_multipliers(self):
        self.assertTrue(self.ok("Capacity utilization is 100%.", self.capacity))
        self.assertTrue(self.ok("Demand at 120% and capacity at 80% of plan.", self.whatif))
        self.assertFalse(self.ok("Demand at 130% of plan.", self.whatif))

    def test_quantities_cannot_become_percentages(self):
        backlog = [v for r in self.inventory[0].result["records"] for k, v in r["values"].items()
                   if k == "Ending_Backlog"][0]
        self.assertFalse(self.ok(f"Backlog is {int(backlog * 100)}%.", self.inventory))

    def test_no_tool_answers_get_no_conversion(self):
        self.assertFalse(self.ok("Fulfillment is 53.8%.", ()))

    def test_validator_accepts_percentage_and_still_checks_facts(self):
        execution = self.service[0]
        record = next(r for r in execution.result["records"] if "Demand_Fulfillment_Rate" in r["values"])
        fact = {"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": "Demand_Fulfillment_Rate",
                "value": record["values"]["Demand_Fulfillment_Rate"]}
        pct = f"{round(fact['value'] * 100, 1)}%"
        answer = validate_tool_explanation(self.service, {"summary": f"Fulfillment is {pct}.", "facts": [fact]})
        self.assertIn(pct, answer.summary)
        with self.assertRaisesRegex(LocalToolRejected, "EXPLANATION_FACT_MISMATCH"):
            validate_tool_explanation(self.service, {"summary": f"Fulfillment is {pct}.",
                                                     "facts": [{**fact, "value": 0.5}]})

    def test_instructions_describe_the_exception_and_keep_option_b(self):
        text = s6.EXPLANATION_INSTRUCTIONS
        self.assertIn("copied exactly from the tool result", text)
        self.assertIn("percentage rounded to at most two decimals", text)


class ReplyLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def test_language_detection(self):
        self.assertEqual(s6.reply_language("What is the supplier lead time for P-1?"), "en")
        self.assertEqual(s6.reply_language("P-1 的交期是多少？"), "zh-TW")
        self.assertEqual(s6.reply_language("Is 交期 available?"), "zh-TW")

    def test_request_carries_reply_language_for_both_roles(self):
        for role, question, expected in (("PLANNER", "What is the supplier lead time for P-1?", "en"),
                                         ("BUYER", "產能是否限制了供應？", "zh-TW")):
            request = s6.prepare_selection_request(self.review, role=role, question=question)
            payload = json.loads(json.loads(request.wire)["input"][0]["content"])
            self.assertEqual(payload["reply_language"], expected)
            s6.verify_tool_request(request)

    def test_tampered_reply_language_is_rejected(self):
        request = s6.prepare_selection_request(self.review, role="PLANNER", question="How is service?")
        body = json.loads(request.wire)
        payload = json.loads(body["input"][0]["content"])
        payload["reply_language"] = "zh-TW"
        body["input"][0]["content"] = json.dumps(payload)
        with self.assertRaises(s6.Stage6Rejected):  # rejected while the request is built
            s6._request(body, context_id=request.context_id, role=request.role, phase="SELECTION")

    def test_all_instructions_use_reply_language(self):
        for text in (s6.SELECTION_INSTRUCTIONS, s6.PLANNER_ROUTING_INSTRUCTIONS, s6.EXPLANATION_INSTRUCTIONS):
            self.assertIn("reply_language", text)
            self.assertIn("Traditional Chinese (zh-TW)", text)


if __name__ == "__main__":
    unittest.main()
