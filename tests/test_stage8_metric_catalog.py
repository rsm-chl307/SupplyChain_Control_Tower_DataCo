"""Stage 8 answer quality P1-1/P1-3: metric catalog, question frame, depth and glossary."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import SECTIONS
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.metric_catalog import (
    DEPTH_BUDGETS, FORMULA_FIELDS, METRICS, UNIT_TEXT, _FORMULAS, answer_depth, effective_depth,
    formula, glossary, metric_group, parse_requested_frame, simplified_characters, static_number_text,
)
from src.synthetic_context import SyntheticHarness


def call(name, args):
    return {"type": "function_call", "name": name, "call_id": "call_cat", "arguments": json.dumps(args)}


class CatalogCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def test_every_numeric_tool_field_has_a_catalog_entry(self):
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        results = [gateway.execute(call("inspect_synthetic_scenario", {"scenario": scenario, "section": section})).result
                   for scenario in ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")
                   for section in SECTIONS]
        results.append(gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8})).result)
        numeric = set()
        for result in results:
            for record in result["records"]:
                numeric |= {field for field, value in record["values"].items()
                            if type(value) in (int, float)}
            numeric |= {field for field, value in result.get("simulation_inputs", {}).items()
                        if type(value) in (int, float)}
        self.assertTrue(numeric)
        self.assertEqual(sorted(numeric - set(METRICS)), [])

    def test_ratio_units_agree_with_the_percentage_rule(self):
        for field, spec in METRICS.items():
            if field.endswith("_Rate") or field.endswith("Utilization"):
                self.assertEqual(spec.unit, "RATIO", field)

    def test_glossary_digits_are_only_the_static_percentage_constant(self):
        import re
        for spec in METRICS.values():
            self.assertFalse(any(c.isdigit() for c in spec.definition_en + spec.definition_zh))
        for pair in UNIT_TEXT.values():
            self.assertTrue(set(re.findall(r"\d+", " ".join(pair))) <= {"100"})
        for question, language in (("What is the fill rate and backlog?", "en"),
                                   ("什麼是期末積壓與服務水準？", "zh-TW"),
                                   ("What is capacity utilization and remaining capacity?", "en")):
            text = json.dumps(glossary(question, language), ensure_ascii=False)
            self.assertTrue(set(re.findall(r"\d+", text)) <= {"100"}, text)
            self.assertTrue(glossary(question, language)["metrics"])
        self.assertIn("100", static_number_text("What is the service level?", "en"))
        self.assertEqual(static_number_text("What is the ending backlog?", "en").count("100"), 0)

    def test_glossary_carries_formula_and_unit(self):
        entry = glossary("什麼是服務水準？", "zh-TW")["metrics"]["Demand_Fulfillment_Rate"]
        self.assertIn("公式：需求滿足率 = 已滿足需求 ÷ 滿足率分母", entry)
        self.assertIn("單位：比率；乘以 100 即為百分比", entry)
        entry = glossary("What is the ending backlog?", "en")["metrics"]["Ending_Backlog"]
        self.assertIn("Formula: ending backlog = ending opening backlog + ending horizon backlog", entry)
        self.assertIn("Unit: units (each)", entry)
        # Metrics without an engine-verified formula get a unit only.
        entry = glossary("What is lost sales?", "en")["metrics"]["Lost_Sales_Qty"]
        self.assertNotIn("Formula", entry)
        self.assertIn("Unit:", entry)
        self.assertIsNone(formula("Demand_Fulfillment_Numerator", "en"))
        self.assertEqual(set(UNIT_TEXT), {spec.unit for spec in METRICS.values()})


class FormulaEngineTests(unittest.TestCase):
    """Every offered formula must hold on Planning Engine output (all scenarios and rows)."""

    def test_formulas_hold_on_engine_output(self):
        from io import BytesIO
        import pandas as pd
        harness = SyntheticHarness()
        try:
            context = harness.issue("Baseline")
            snapshot = dict(harness.snapshot(context))
            gateway = LocalPlanningToolGateway(prepare_brief(harness, context).review,
                                               role="PLANNER", harness=harness)
            multiplier = {}
            for scenario in ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"):
                result = gateway.execute(call("inspect_synthetic_scenario", {
                    "scenario": scenario, "section": "planning_summary"})).result
                multiplier[scenario] = next(r["values"]["Demand_Multiplier"] for r in result["records"]
                                            if "Demand_Multiplier" in r["values"])
        finally:
            harness.close()
        from src.planning_risk import service_fill_detail
        perf = service_fill_detail(pd.read_csv(BytesIO(snapshot["performance_result"])))
        self.assertEqual(FORMULA_FIELDS, {
            "Demand_Fulfillment_Rate", "Capacity_Utilization", "Production_Coverage_Rate",
            "Remaining_Workload_Capacity", "Ending_Backlog", "Scenario_Qualified_Demand", "In_Week_Fill_Rate"})
        ops = {"÷": lambda a, b: a / b, "−": lambda a, b: a - b, "+": lambda a, b: a + b}
        for field, (left, op, right) in _FORMULAS.items():
            if field == "Scenario_Qualified_Demand":
                expected = perf["Qualified_Demand"] * perf["Scenario"].map(multiplier)
            else:
                expected = ops[op](perf[left], perf[right])
            close = ((perf[field] - expected).abs() < 1e-9) | (perf[field].isna() & expected.isna())
            self.assertTrue(close.all(), field)

    def test_glossary_gives_both_fill_rates(self):
        """Option C (2026-12-11): in-week fill rate, the demand fulfillment rate and a note on the difference."""
        metrics = glossary("What is the fill rate?", "en")["metrics"]
        self.assertEqual(list(metrics), ["In_Week_Fill_Rate", "Demand_Fulfillment_Rate", "note"])


class FrameTests(unittest.TestCase):
    def test_frames(self):
        cases = {
            # "short" alone is not mapped: "short summary" (B15) must not be read as a shortage.
            "Roughly how many units will we be short next quarter?": {"period": "FUTURE", "metric": "UNSPECIFIED"},
            "Short summary from a purchasing view": {"metric": "UNSPECIFIED"},
            "What is the supplier lead time for P-1?": {"metric": "UNAVAILABLE"},
            "What is the fill rate?": {"metric": "FILL_RATE"},
            "目前的服務水準如何？": {"metric": "SERVICE_LEVEL"},
            "What is the weekly backlog?": {"metric": "BACKLOG", "aggregation": "WEEK"},
            "Show me the Combined_Stress scenario inventory": {"scenario": "Combined_Stress"},
            "給我看 Demand_Surge 情境的服務水準": {"scenario": "Demand_Surge", "metric": "SERVICE_LEVEL"},
            "Which product has the highest backlog?": {"aggregation": "PRODUCT"},
            "下個月的缺貨量是多少？": {"period": "FUTURE", "metric": "SHORTAGE"},
        }
        for question, expected in cases.items():
            frame = parse_requested_frame(question)
            for key, value in expected.items():
                self.assertEqual(frame[key], value, (question, key))

    def test_broad_questions_stay_unspecified(self):
        frame = parse_requested_frame("Compare backlog and utilization across scenarios")
        self.assertEqual(frame["metric"], "UNSPECIFIED")
        self.assertEqual(parse_requested_frame("Give me a short summary"),
                         {"metric": "UNSPECIFIED", "period": "UNSPECIFIED",
                          "aggregation": "UNSPECIFIED", "scenario": "UNSPECIFIED"})

    def test_metric_groups(self):
        self.assertEqual(metric_group("FILL_RATE"), ("EQUIVALENT", frozenset({"In_Week_Fill_Rate"})))
        self.assertEqual(parse_requested_frame("訂單滿足率是多少")["metric"], "FILL_RATE")
        self.assertEqual(parse_requested_frame("需求滿足率是多少")["metric"], "SERVICE_LEVEL")
        self.assertIn("Demand_Fulfillment_Rate", metric_group("SERVICE_LEVEL")[1])
        self.assertIsNone(metric_group("UNSPECIFIED"))
        self.assertIsNone(metric_group("UNAVAILABLE"))


class DepthTests(unittest.TestCase):
    def test_question_depth(self):
        self.assertEqual(answer_depth("What is the ending backlog?"), "DIRECT")
        self.assertEqual(answer_depth("Why is P-3 a bottleneck?"), "ANALYTICAL")
        self.assertEqual(answer_depth("為什麼服務水準偏低？"), "ANALYTICAL")
        self.assertEqual(answer_depth("Which plant should get extra capacity?"), "DECISION")
        self.assertEqual(answer_depth("如果需求增加一成會怎樣？"), "DECISION")

    def test_tool_raises_depth(self):
        self.assertEqual(effective_depth("DIRECT", "simulate_synthetic_what_if", "simulated_scenario"), "DECISION")
        self.assertEqual(effective_depth("DIRECT", "read_planning_section", "risk_analysis"), "ANALYTICAL")
        self.assertEqual(effective_depth("DIRECT", "inspect_synthetic_scenario", "service_analysis"), "ANALYTICAL")
        self.assertEqual(effective_depth("DECISION", "read_planning_section", "service_analysis"), "DECISION")
        self.assertEqual(effective_depth("DIRECT", "read_planning_section", "service_analysis"), "DIRECT")
        self.assertEqual(dict(DEPTH_BUDGETS), {"DIRECT": 1400, "ANALYTICAL": 3600, "DECISION": 6000})

    def test_simplified_characters(self):
        self.assertEqual(simplified_characters("服務水準為 53.8%，產能已滿。"), ())
        self.assertEqual(simplified_characters("这个计划的产能"), ("个", "产", "划", "计", "这"))


if __name__ == "__main__":
    unittest.main()
