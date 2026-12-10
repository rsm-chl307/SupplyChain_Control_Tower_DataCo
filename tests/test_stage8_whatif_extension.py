"""Stage 8 Phase 2 (P2-1): what-if decision records come from the Planning Engine run."""
from io import BytesIO
import json
import unittest

import pandas as pd

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.synthetic_context import SyntheticHarness


def whatif(gateway, dm, cm):
    return gateway.execute({"type": "function_call", "name": "simulate_synthetic_what_if",
                            "call_id": "call_wi", "arguments": json.dumps(
                                {"plant_id": "P1", "demand_multiplier": dm, "capacity_multiplier": cm})}).result


class WhatIfExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.context = cls.harness.issue("Baseline")
        cls.review = prepare_brief(cls.harness, cls.context).review
        cls.gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        snapshot = dict(cls.harness.snapshot(cls.context))
        cls.performance = pd.read_csv(BytesIO(snapshot["performance_result"]))

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def published(self, scenario):
        p = self.performance
        return p[(p.Scenario == scenario) & (p.Aggregation_Level == "Scenario")].iloc[0]

    def records(self, result):
        return {record["kind"]: record["values"] for record in result["records"]}

    def test_record_layout(self):
        result = whatif(self.gateway, 1.1, 0.8)
        self.assertEqual([(r["kind"], r["source_ref"]) for r in result["records"]],
                         [("SIMULATED_SCENARIO_KPI", "s1"), ("BASELINE_KPI", "s2"), ("KPI_DELTA", "s3"),
                          ("PLANT_WEEK_CONSTRAINT", "s4"), ("PRODUCT_IMPACT", "s5")])
        self.assertLess(len(canonical_bytes(result)), 4_000)

    def test_baseline_kpis_equal_the_published_baseline(self):
        values = self.records(whatif(self.gateway, 1.1, 0.8))["BASELINE_KPI"]
        row = self.published("Baseline")
        for field in ("Scenario_Qualified_Demand", "Demand_Fulfillment_Rate",
                      "Capacity_Utilization", "Ending_Backlog"):
            self.assertAlmostEqual(values[field], float(row[field]), places=9)
        self.assertNotIn("Scenario", values)  # Kind identifies Baseline (Run 3 fix)

    def test_engine_deltas_equal_simulated_minus_baseline(self):
        records = self.records(whatif(self.gateway, 1.1, 0.8))
        for field in ("Demand_Fulfillment_Rate", "Capacity_Utilization", "Ending_Backlog"):
            self.assertAlmostEqual(records["KPI_DELTA"][field + "_Change"],
                                   records["SIMULATED_SCENARIO_KPI"][field] - records["BASELINE_KPI"][field],
                                   places=9)
        # 1.1 / 0.8 equals the published Combined_Stress scenario.
        row = self.published("Combined_Stress")
        self.assertAlmostEqual(records["KPI_DELTA"]["Ending_Backlog_Change"],
                               float(row["Ending_Backlog_Change"]), places=9)

    def test_constraint_matches_capacity_pools_and_brief_aliases(self):
        records = self.records(whatif(self.gateway, 1.0, 1.0))
        constraint = records["PLANT_WEEK_CONSTRAINT"]
        pool = next(r for r in self.review.verify()["capacity_analysis"]["records"] if r["kind"] == "pool")["values"]
        # Baseline run: the binding plant-week is the published Baseline pool record.
        for field in ("Plant_ID", "Order_Date", "Unmet_Workload", "Available_Workload_Capacity",
                      "Allocated_Workload", "Baseline_Workload_Capacity"):
            self.assertEqual(constraint[field], pool[field], field)
        self.assertTrue(constraint["Workload_Shortage"])
        product = records["PRODUCT_IMPACT"]
        self.assertRegex(product["Product Card Id"], r"^P-[0-9]+$")
        self.assertAlmostEqual(product["Ending_Backlog_Change"],
                               product["WhatIf_Ending_Backlog"] - product["Baseline_Ending_Backlog"], places=9)

    def test_no_change_gives_zero_deltas(self):
        records = self.records(whatif(self.gateway, 1.0, 1.0))
        self.assertEqual(set(records["KPI_DELTA"].values()), {0.0})
        self.assertEqual(records["PRODUCT_IMPACT"]["Ending_Backlog_Change"], 0.0)
        self.assertEqual(records["SIMULATED_SCENARIO_KPI"],
                         records["BASELINE_KPI"])

    def test_deterministic_and_does_not_modify_the_published_run(self):
        before = dict(self.harness.snapshot(self.context))
        first = canonical_bytes(whatif(self.gateway, 1.2, 0.8))
        second = canonical_bytes(whatif(self.gateway, 1.2, 0.8))
        self.assertEqual(first, second)
        self.assertEqual(before, dict(self.harness.snapshot(self.context)))

    def test_capacity_cut_shows_more_unmet_workload_than_baseline(self):
        cut = self.records(whatif(self.gateway, 1.0, 0.8))["PLANT_WEEK_CONSTRAINT"]
        base = self.records(whatif(self.gateway, 1.0, 1.0))["PLANT_WEEK_CONSTRAINT"]
        self.assertLess(cut["Available_Workload_Capacity"], base["Available_Workload_Capacity"])
        self.assertGreater(cut["Unmet_Workload"], base["Unmet_Workload"])


class WhatIfFactScenarioTests(WhatIfExtensionTests):
    """Run 3 fix (Owner-approved 2026-12-02): Baseline facts use the result's scenario_id."""

    def test_baseline_fact_cites_the_result_scenario_id(self):
        from src.ai_copilot.local_tool_orchestrator import structured_answer_check
        execution = self.gateway.execute({"type": "function_call", "name": "simulate_synthetic_what_if",
                                          "call_id": "call_wi2", "arguments": json.dumps(
                                              {"plant_id": "P1", "demand_multiplier": 1.1,
                                               "capacity_multiplier": 0.8})})
        value = self.records(execution.result)["BASELINE_KPI"]["Ending_Backlog"]

        def check(scenario_id):
            fact = {"id": 1, "tool_name": "simulate_synthetic_what_if", "scenario_id": scenario_id,
                    "source_ref": "s2", "field": "Ending_Backlog", "value": value}
            segments = [{"type": "FACT", "text": "Baseline ending backlog is 6.0.", "fact_ids": [1]},
                        {"type": "INSIGHT", "text": "This suggests capacity is the constraint.", "fact_ids": []},
                        {"type": "RECOMMENDATION", "text": "Review P-3 capacity.", "fact_ids": []}]
            return structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                          "facts": [fact]},
                                           question="Simulate P1 with demand 1.1", depth="DECISION")[0]

        self.assertEqual(check("Stage6_WhatIf"), ())
        self.assertIn("FACT_SOURCE_NOT_FOUND", check("Baseline"))  # Validation unchanged

    def test_instructions_state_scenario_and_multiplier_rules(self):
        from src.ai_copilot.stage6_local_validation import EXPLANATION_V2_INSTRUCTIONS as text
        # Coverage redesign Q5 (2026-12-08): code fills scenario_id, so the instruction now names the record kind.
        self.assertIn("The record kind (for example BASELINE_KPI or KPI_DELTA) identifies Baseline values", text)
        self.assertIn("never write values into facts", text)
        self.assertIn("never '1.1x'", text)
        self.assertIn("simulation_inputs are not records: never list them in facts", text)

    def test_simulation_inputs_may_be_quoted_without_a_fact(self):
        from src.ai_copilot.local_tool_orchestrator import structured_answer_check
        execution = self.gateway.execute({"type": "function_call", "name": "simulate_synthetic_what_if",
                                          "call_id": "call_wi3", "arguments": json.dumps(
                                              {"plant_id": "P1", "demand_multiplier": 1.2,
                                               "capacity_multiplier": 0.8})})
        value = self.records(execution.result)["SIMULATED_SCENARIO_KPI"]["Ending_Backlog"]
        fact = {"id": 1, "tool_name": "simulate_synthetic_what_if", "scenario_id": "Stage6_WhatIf",
                "source_ref": "s1", "field": "Ending_Backlog", "value": value}
        segments = [{"type": "FACT", "text": f"With demand multiplier 1.2 and capacity multiplier 0.8 at P1, "
                                             f"ending backlog is {value}.", "fact_ids": [1]},
                    {"type": "INSIGHT", "text": "This suggests capacity is the constraint.", "fact_ids": []},
                    {"type": "RECOMMENDATION", "text": "Review P-3 capacity.", "fact_ids": []}]
        reasons = structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                         "facts": [fact]},
                                          question="What if demand rises 20% and capacity drops 20% at P1?",
                                          depth="DECISION")[0]
        self.assertEqual(reasons, ())


if __name__ == "__main__":
    unittest.main()
