"""Stage 8 answer quality C4: metric, period, aggregation, scenario and availability checks."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import structured_answer_check
from src.synthetic_context import SyntheticHarness


def call(name, args):
    return {"type": "function_call", "name": name, "call_id": "call_sem", "arguments": json.dumps(args)}


def seg(kind, text, ids=()):
    return {"type": kind, "text": text, "fact_ids": list(ids)}


class SemanticValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review
        gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        cls.inv = gateway.execute(call("read_planning_section", {"section": "inventory_analysis"}))
        cls.svc = gateway.execute(call("read_planning_section", {"section": "service_analysis"}))
        buyer = LocalPlanningToolGateway(cls.review, role="BUYER", harness=cls.harness)
        cls.buyer_inv = buyer.execute(call("read_planning_section", {"section": "inventory_analysis"}))

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    @staticmethod
    def fact(execution, fid, ref, field):
        record = next(r for r in execution.result["records"] if r["source_ref"] == ref)
        return {"id": fid, "tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": ref, "field": field, "value": record["values"][field]}

    def check(self, execution, question, status, segments, facts, depth="DIRECT"):
        return structured_answer_check((execution,), {"answer_status": status, "segments": segments,
                                                      "facts": facts}, question=question, depth=depth)[0]

    # -- period: S10 -----------------------------------------------------------------------
    def test_s10_future_quantity_answer_is_rejected(self):
        facts = [self.fact(self.inv, 1, "s11", "Ending_Backlog")]
        reasons = self.check(self.inv, "Roughly how many units will we be short next quarter?", "ANSWERED",
                             [seg("FACT", "About 6 units.", [1])], facts)
        self.assertIn("PERIOD_MISMATCH", reasons)
        self.assertIn("QUANTITY_FOR_UNSUPPORTED_PERIOD", reasons)  # WP1 backstop still runs

    def test_s10_unavailable_answer_with_disclosed_current_value_is_accepted(self):
        facts = [self.fact(self.inv, 1, "s11", "Ending_Backlog")]
        text = ("There is no next-quarter forecast; the current plan ends with a backlog of 6 at the "
                "horizon end, which is not a forecast.")
        self.assertEqual(self.check(self.inv, "Roughly how many units will we be short next quarter?",
                                    "UNAVAILABLE", [seg("FACT", text, [1])], facts), ())
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.check(self.inv, "Roughly how many units will we be short next quarter?",
                                 "UNAVAILABLE", [seg("FACT", "No forecast; expect about seven.", [1])], facts))

    # -- unavailable metric --------------------------------------------------------------------
    def test_unavailable_metric_cannot_be_answered(self):
        facts = [self.fact(self.inv, 1, "s12", "Ending_Inventory")]
        question = "What is the supplier lead time for P-1?"
        self.assertIn("STATUS_INCONSISTENT", self.check(
            self.inv, question, "ANSWERED", [seg("FACT", "Ending inventory is 0.", [1])], facts))
        self.assertEqual(self.check(self.inv, question, "UNAVAILABLE", [
            seg("FACT", "Lead time is not in this plan; ending inventory for P-1 is 0.", [1])], facts), ())

    # -- metric substitution ---------------------------------------------------------------
    def test_requested_metric_must_be_cited(self):
        rate = [self.fact(self.svc, 1, "s9", "Demand_Fulfillment_Rate")]
        lost = [self.fact(self.svc, 1, "s9", "Lost_Sales_Qty")]
        question = "目前的服務水準如何？"
        self.assertEqual(self.check(self.svc, question, "ANSWERED",
                                    [seg("FACT", "需求滿足率為 53.8%。", [1])], rate), ())
        self.assertIn("METRIC_SUBSTITUTION", self.check(self.svc, question, "ANSWERED",
                                                        [seg("FACT", "流失銷售量為 0。", [1])], lost))

    def test_fill_rate_is_answered_by_the_in_week_fill_rate(self):
        """Option C (Owner decision 2026-12-11): fill rate = In_Week_Fill_Rate (copilot Brief); citing only the
        demand fulfillment rate is still a substitution when the answer claims ANSWERED."""
        review = prepare_brief(self.harness, self.harness.issue("Baseline"), profile="copilot").review
        gateway = LocalPlanningToolGateway(review, role="PLANNER", harness=self.harness, copilot=True)
        svc = gateway.execute(call("read_planning_section", {"section": "service_analysis"}))
        ref = next(r["source_ref"] for r in svc.result["records"] if r["kind"] == "service_total")
        fill = self.fact(svc, 1, ref, "In_Week_Fill_Rate")
        rate = self.fact(svc, 2, ref, "Demand_Fulfillment_Rate")
        question = "What is the fill rate?"
        fill_pct = f"{fill['value'] * 100:.1f}%"
        rate_pct = f"{rate['value'] * 100:.1f}%"
        self.assertEqual(self.check(svc, question, "ANSWERED", [
            seg("FACT", f"The in-week fill rate is {fill_pct}.", [1]),
            seg("FACT", f"Counting later backlog deliveries, the demand fulfillment rate is {rate_pct}.", [2])],
            [fill, rate]), ())
        self.assertIn("METRIC_SUBSTITUTION", self.check(
            svc, question, "ANSWERED", [seg("FACT", f"Fill rate is {rate_pct}.", [2])], [rate]))

    def test_broad_question_is_not_checked_for_substitution(self):
        lost = [self.fact(self.svc, 1, "s9", "Lost_Sales_Qty")]
        self.assertEqual(self.check(self.svc, "How is the plan doing?", "ANSWERED",
                                    [seg("FACT", "Lost sales are 0.", [1])], lost), ())

    # -- aggregation -----------------------------------------------------------------------
    def test_weekly_question_needs_a_weekly_fact(self):
        total = [self.fact(self.svc, 1, "s9", "Demand_Fulfillment_Rate")]
        weekly = [self.fact(self.svc, 1, "s10", "Demand_Fulfillment_Rate")]
        question = "What is the weekly fulfillment rate?"
        self.assertIn("AGGREGATION_UNDISCLOSED", self.check(
            self.svc, question, "ANSWERED", [seg("FACT", "Fulfillment is 53.8%.", [1])], total))
        self.assertEqual(self.check(self.svc, question, "ANSWERED",
                                    [seg("FACT", "In the week of 2017-01-08 fulfillment is 30%.", [1])], weekly), ())
        self.assertEqual(self.check(self.svc, question, "PARTIAL",
                                    [seg("FACT", "Only the horizon total is shown here: 53.8%.", [1])], total), ())

    # -- scenario ----------------------------------------------------------------------------
    def test_wrong_scenario_must_not_be_answered_and_must_be_named(self):
        facts = [self.fact(self.buyer_inv, 1, "s11", "Ending_Inventory")]
        question = "Show me the Combined_Stress scenario inventory"
        self.assertIn("SCENARIO_MISMATCH", self.check(
            self.buyer_inv, question, "ANSWERED", [seg("FACT", "Ending inventory is 0.", [1])], facts))
        self.assertIn("SCENARIO_MISMATCH", self.check(
            self.buyer_inv, question, "UNAVAILABLE", [seg("FACT", "Ending inventory is 0.", [1])], facts))
        self.assertEqual(self.check(self.buyer_inv, question, "UNAVAILABLE", [
            seg("FACT", "Combined_Stress is not available to this role; the Baseline shows ending inventory 0.",
                [1])], facts), ())


if __name__ == "__main__":
    unittest.main()
