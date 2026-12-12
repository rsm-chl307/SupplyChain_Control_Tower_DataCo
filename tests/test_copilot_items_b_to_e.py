"""Owner decisions 2026-12-12 after the RB03/RB05 re-run: item 1 (negation against a cited shortfall), B (what-if
product shortfalls), C (product shortfall / zero-stock timeline), E (decisive recommendations) and the partial-answer
note (item 5)."""
import json
import unittest

import pandas as pd

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import TOOL_RESULT_MAX_BYTES
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.ai_copilot.local_tool_orchestrator import (
    STRUCTURED_REJECTION_REASONS, negation_contradiction_reasons, structured_answer_check,
)
from src.planning_risk import product_stock_timeline
from src.synthetic_context import SyntheticHarness


def call(name, args, n=[0]):
    n[0] += 1
    return {"type": "function_call", "name": name, "call_id": f"call_b{n[0]}", "arguments": json.dumps(args)}


class NegationContradictionTests(unittest.TestCase):
    """Item 1, eval RB05.1: "none of these items runs out" while citing Sports Cap's in-week shortfall of 9.6."""
    short = [{"field": "Current_Demand_Unfulfilled_Qty", "value": 9.600000000000016},
             {"field": "Ending_Inventory", "value": 11.0}]

    def test_denial_of_a_cited_shortfall_is_rejected(self):
        for text in ("Under both meanings, none of these items runs out in Demand_Surge.",
                     "在兩種定義下，這些商品在 Demand_Surge 都沒有缺貨。",
                     "Sports Cap will not run out.", "Sports Cap 不會缺貨。", "No item is short."):
            self.assertEqual(negation_contradiction_reasons(text, self.short), ["NEGATION_CONTRADICTS_FACT"], text)

    def test_claims_that_are_not_denials_pass(self):
        for text in ("Sports Cap has 9.6 units not delivered in its week; no other item is short.",
                     "Sports Cap 有 9.6 件需求沒有在當週交貨，其他商品沒有缺貨。",
                     "Sports Cap 有部分需求沒有在當週交貨。",
                     "Sports Cap has no inventory at the end.", "Sports Cap 期末沒有庫存。",
                     "There are no lost sales; undelivered demand is kept as backlog.",
                     "沒有流失銷售，未交需求會保留為積壓。", "因此沒有任何流失的銷售。",
                     "Sports Cap's ending inventory is 11."):
            self.assertEqual(negation_contradiction_reasons(text, self.short), [], text)

    def test_lost_sales_denial_is_checked_against_lost_sales(self):
        self.assertEqual(negation_contradiction_reasons("No lost sales.", [{"field": "Lost_Sales_Qty", "value": 5.0}]),
                         ["NEGATION_CONTRADICTS_FACT"])
        self.assertEqual(negation_contradiction_reasons("No backlog remains.",
                                                        [{"field": "Ending_Backlog", "value": 0.0}]), [])

    def test_whole_answer_is_rejected_with_the_new_reason(self):
        result = {"tool_name": "read_planning_section", "scenario_id": "Demand_Surge", "section": "risk_analysis",
                  "records": [{"kind": "risk_detail", "source_ref": "r1", "values": {
                      "Product Card Id": "PRD-21", "Product_Name": "Sports Cap",
                      "Current_Demand_Unfulfilled_Qty": 9.6, "Ending_Inventory": 11.0}}]}
        execution = LocalToolExecution("call_x", "read_planning_section", "0" * 64, "0" * 64, result)
        fact = {"id": 1, "tool_name": "read_planning_section", "scenario_id": "Demand_Surge", "source_ref": "r1"}
        proposed = {"answer_status": "ANSWERED", "facts": [{**fact, "field": "Current_Demand_Unfulfilled_Qty",
                                                             "value": 9.6},
                                                            {**fact, "id": 2, "field": "Ending_Inventory", "value": 11.0}],
                    "segments": [{"type": "FACT", "text": "Sports Cap ends with 11 units and never runs out.",
                                  "fact_ids": [1, 2]}]}
        reasons, answer = structured_answer_check((execution,), proposed, question="Does Sports Cap run out?",
                                                  depth="DIRECT")
        self.assertIsNone(answer)
        self.assertIn("NEGATION_CONTRADICTS_FACT", reasons)
        self.assertIn("NEGATION_CONTRADICTS_FACT", STRUCTURED_REJECTION_REASONS)

    def test_retry_hint_and_ui_text_exist(self):
        from src.ai_copilot.stage6_local_validation import RETRY_HINTS, retry_feedback
        self.assertIn("NEGATION_CONTRADICTS_FACT", RETRY_HINTS)
        self.assertIn("Do not deny a shortfall", retry_feedback(("NEGATION_CONTRADICTS_FACT",), (2,)))
        from dashboard import copilot_view
        text = copilot_view._reason_explanation("EX_NEGATION_CONTRADICTS_FACT")
        self.assertTrue("no shortfall" in text or "沒有缺口" in text, text)


class TimelineTests(unittest.TestCase):
    """Item C (eval RB09.2/RB09.3): which items hit zero or run short first, and whether they recover."""

    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review
        cls.brief = cls.review.verify()
        cls.gateway = LocalPlanningToolGateway(cls.review, role="BUYER", harness=cls.harness, copilot=True)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def test_unit_rules(self):
        rows = pd.DataFrame({
            "Scenario": ["S"] * 8, "Product Card Id": [1, 1, 1, 1, 2, 2, 2, 2],
            "Order_Date": ["2017-01-01", "2017-01-08", "2017-01-15", "2017-01-22"] * 2,
            "Current_Unfulfilled_Qty": [0, 3, 0, 2, 0, 0, 0, 0],
            "Ending_Inventory": [5, 0, 0, 4, 1, 1, 1, 1]})
        out = product_stock_timeline(rows).set_index("Product Card Id")
        self.assertEqual(out.loc[1, "First_Shortfall_Week"], "2017-01-08")
        self.assertEqual(out.loc[1, "Last_Shortfall_Week"], "2017-01-22")
        self.assertEqual(out.loc[1, "First_Shortfall_Qty"], 3.0)
        self.assertEqual(out.loc[1, "Shortfall_Weeks"], 2)
        self.assertEqual(out.loc[1, "First_Zero_Inventory_Week"], "2017-01-08")
        self.assertEqual(out.loc[1, "Zero_Inventory_Weeks"], 2)
        self.assertEqual(out.loc[1, "Inventory_Recovery_Week"], "2017-01-22")
        self.assertIsNone(out.loc[2, "First_Shortfall_Week"])
        self.assertIsNone(out.loc[2, "First_Zero_Inventory_Week"])
        self.assertIsNone(out.loc[2, "Inventory_Recovery_Week"])
        self.assertEqual((out.loc[2, "Shortfall_Weeks"], out.loc[2, "First_Shortfall_Qty"]), (0, 0.0))
        self.assertTrue(product_stock_timeline(rows).equals(product_stock_timeline(rows)))  # deterministic

    def test_risk_rows_match_the_weekly_rows(self):
        risk = {r["values"]["Product Card Id"]: r["values"] for r in self.brief["risk_analysis"]["records"]
                if r["kind"] == "risk_detail"}
        weeks = [r["values"] for r in self.brief["inventory_analysis"]["records"] if r["kind"] == "product_week"]
        frame = pd.DataFrame(weeks).groupby(["Product Card Id", "Order_Date"])[
            ["Current_Unfulfilled_Qty", "Ending_Inventory"]].sum().reset_index()
        self.assertEqual(len(risk), 24)
        for product, v in risk.items():
            rows = frame[frame["Product Card Id"].eq(product)].sort_values("Order_Date")
            short = rows[rows.Current_Unfulfilled_Qty > 1e-9]
            self.assertEqual(v["Shortfall_Weeks"], len(short), product)
            self.assertEqual(v["First_Shortfall_Week"], short.Order_Date.iloc[0] if len(short) else None)
            self.assertEqual(v["Last_Shortfall_Week"], short.Order_Date.iloc[-1] if len(short) else None)
            self.assertEqual(v["Zero_Inventory_Weeks"], int((rows.Ending_Inventory <= 1e-9).sum()), product)
        shirt = next(v for v in risk.values() if v["Product_Name"] == "Performance T-Shirt")
        self.assertEqual((shirt["First_Shortfall_Week"], shirt["First_Shortfall_Qty"], shirt["Shortfall_Weeks"]),
                         ("2017-02-05", 4.0, 4))
        self.assertIsNone(shirt["Inventory_Recovery_Week"])

    def test_timeline_fields_are_described_in_the_data_map(self):
        from src.ai_copilot.local_tool_contracts import _COPILOT_SECTION_NOTE
        for field in ("First_Shortfall_Week", "Inventory_Recovery_Week", "Zero_Inventory_Weeks"):
            self.assertIn(field, _COPILOT_SECTION_NOTE)

    def test_what_if_lists_product_shortfalls(self):
        """Item B (eval RB06.2): "which products run short first, and by how much" in a +15 % demand what-if."""
        result = self.gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "PLT-1", "demand_multiplier": 1.15, "capacity_multiplier": 1.0})).result
        self.assertLessEqual(len(json.dumps(result).encode()), TOOL_RESULT_MAX_BYTES)
        refs = [r["source_ref"] for r in result["records"]]
        self.assertEqual(len(refs), len(set(refs)))
        short = [r["values"] for r in result["records"] if r["kind"] == "PRODUCT_SHORTFALL"]
        self.assertGreater(len(short), 0)
        weeks = [v["First_Shortfall_Week"] or "9999" for v in short]
        self.assertEqual(weeks, sorted(weeks))  # earliest first
        self.assertEqual(short[0]["First_Shortfall_Week"], "2017-01-22")
        # Baseline values equal the published Baseline plan's product rows.
        risk = {r["values"]["Product Card Id"]: r["values"] for r in self.brief["risk_analysis"]["records"]
                if r["kind"] == "risk_detail"}
        for v in short:
            base = risk[v["Product Card Id"]]
            self.assertEqual(v["Product_Name"], base["Product_Name"])
            self.assertAlmostEqual(v["Baseline_Current_Demand_Unfulfilled_Qty"],
                                   base["Current_Demand_Unfulfilled_Qty"], places=6)
            self.assertEqual(v["Baseline_First_Shortfall_Week"], base["First_Shortfall_Week"])
            self.assertEqual(v["Baseline_Shortfall_Weeks"], base["Shortfall_Weeks"])
            self.assertGreater(v["Current_Demand_Unfulfilled_Qty"] + v["Baseline_Current_Demand_Unfulfilled_Qty"], 0)
        # Products with no shortfall in either run are left out; every Baseline-short product is listed.
        listed = {v["Product Card Id"] for v in short}
        self.assertTrue(all(risk[p]["Current_Demand_Unfulfilled_Qty"] <= 1e-9 for p in set(risk) - listed))
        # Same arguments, same result (deterministic).
        again = self.gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "PLT-1", "demand_multiplier": 1.15, "capacity_multiplier": 1.0})).result
        self.assertEqual([r for r in again["records"] if r["kind"] == "PRODUCT_SHORTFALL"],
                         [r for r in result["records"] if r["kind"] == "PRODUCT_SHORTFALL"])

    def test_unchanged_what_if_matches_baseline(self):
        result = self.gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "PLT-2", "demand_multiplier": 1.0, "capacity_multiplier": 1.0})).result
        for v in (r["values"] for r in result["records"] if r["kind"] == "PRODUCT_SHORTFALL"):
            self.assertAlmostEqual(v["Current_Demand_Unfulfilled_Qty"], v["Baseline_Current_Demand_Unfulfilled_Qty"])
            self.assertEqual(v["First_Shortfall_Week"], v["Baseline_First_Shortfall_Week"])

    def test_zero_demand_and_empty_input(self):
        rows = pd.DataFrame({"Scenario": ["S"] * 2, "Product Card Id": [1, 1],
                             "Order_Date": ["2017-01-01", "2017-01-08"],
                             "Current_Unfulfilled_Qty": [0.0, 0.0], "Ending_Inventory": [0.0, 0.0]})
        out = product_stock_timeline(rows).iloc[0]
        self.assertIsNone(out["First_Shortfall_Week"])
        self.assertEqual((out["Shortfall_Weeks"], out["Zero_Inventory_Weeks"]), (0, 2))
        self.assertTrue(product_stock_timeline(rows.iloc[0:0]).empty)


class RecommendationAndNoteTests(unittest.TestCase):
    def test_instructions_ask_for_decisive_recommendations(self):
        """Item E (eval RP12, RB11)."""
        from src.ai_copilot.stage6_local_validation import EXPLANATION_V2_INSTRUCTIONS
        self.assertIn("Recommendations must be concrete and decisive", EXPLANATION_V2_INSTRUCTIONS)
        self.assertIn("always give at least one recommendation", EXPLANATION_V2_INSTRUCTIONS)

    def test_partial_note_names_what_is_missing(self):
        """Item 5 (eval RB06.2/RB06.3): the note said the interpretation was missing when only the recommendation
        was."""
        from dashboard import copilot_view
        keys = copilot_view._repair_note_keys
        self.assertEqual(keys({"RECOMMENDATION_MISSING"}), ["ai_repair_no_recommendation"])
        self.assertEqual(keys({"INSIGHT_MISSING"}), ["ai_repair_no_insight"])
        self.assertEqual(keys({"INSIGHT_MISSING", "RECOMMENDATION_MISSING"}), ["ai_repair_depth"])
        self.assertEqual(keys({"SEGMENTS_DROPPED", "RECOMMENDATION_MISSING"}),
                         ["ai_repair_dropped", "ai_repair_no_recommendation"])
        self.assertEqual(keys(set()), [])


if __name__ == "__main__":
    unittest.main()
