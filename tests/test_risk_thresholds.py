"""User-adjustable product risk criteria and demand decrease (Owner requests, 2026-12-04)."""
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.planning_risk import DEFAULT_RISK_THRESHOLDS, RiskThresholds, product_risk_ranking
from src.run_planning import run_csv_planning
from tests.test_planning_risk import allocation_fixture

DEMO = Path("examples/planning/synthetic_demo")


class RiskThresholdTests(unittest.TestCase):
    def test_defaults_reproduce_original_rules(self):
        allocation = allocation_fixture()
        pd.testing.assert_frame_equal(product_risk_ranking(allocation),
                                      product_risk_ranking(allocation, DEFAULT_RISK_THRESHOLDS))
        self.assertTrue(RiskThresholds().is_default)
        self.assertEqual(DEFAULT_RISK_THRESHOLDS, RiskThresholds(1.0, 0.0, 0.0, 0.0, 1.0, 0.0))

    def test_relaxed_criteria_only_relabel(self):
        allocation = allocation_fixture()
        default = product_risk_ranking(allocation)
        relaxed = product_risk_ranking(allocation, RiskThresholds(
            at_risk_fulfillment_below=0.0, at_risk_unfulfilled_above=1e9, at_risk_ending_backlog_above=1e9,
            at_risk_lost_sales_above=1e9, watch_coverage_below=0.0, watch_ending_inventory_at_or_below=0.0))
        self.assertTrue(default.Risk_Category.eq("At Risk").any())
        self.assertFalse(relaxed.Risk_Category.eq("At Risk").any())
        keys = ["Scenario", "Product Card Id"]
        metrics = ["Qualified_Demand", "Demand_Fulfillment_Rate", "Ending_Backlog", "Lost_Sales_Qty"]
        merged = default.merge(relaxed, on=keys, suffixes=("", "_r"))
        for column in metrics:
            pd.testing.assert_series_equal(merged[column], merged[f"{column}_r"], check_names=False)

    def test_stricter_inventory_level_adds_watch(self):
        allocation = allocation_fixture()
        default = product_risk_ranking(allocation)
        strict = product_risk_ranking(allocation, RiskThresholds(watch_ending_inventory_at_or_below=1e9))
        self.assertGreaterEqual(strict.Risk_Category.ne("Healthy").sum(), default.Risk_Category.ne("Healthy").sum())
        # Every product with demand now meets the Watch inventory condition unless already At Risk.
        self.assertFalse(strict[strict.Risk_Category.eq("Healthy")].Qualified_Demand.gt(0).any())

    def test_invalid_thresholds_rejected(self):
        for bad in ({"at_risk_fulfillment_below": 1.5}, {"watch_coverage_below": -0.1},
                    {"at_risk_lost_sales_above": -1}, {"at_risk_ending_backlog_above": float("nan")},
                    {"at_risk_unfulfilled_above": True}):
            with self.assertRaises(ValueError):
                RiskThresholds(**bad)


class DemandDecreaseTests(unittest.TestCase):
    def _run(self, multiplier: float) -> pd.DataFrame:
        config = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
        for definition in config["scenarios"]:
            if definition["Scenario"] in ("Demand_Surge", "Combined_Stress"):
                definition["Demand_Multiplier"] = multiplier
        with tempfile.TemporaryDirectory() as out:
            paths = run_csv_planning(config, inputs_dir=DEMO, output_root=out)
            return pd.read_csv(paths["allocation_result"])

    def test_decreased_and_zero_demand_plan_deterministically(self):
        for multiplier in (0.7, 0.0):
            first, second = self._run(multiplier), self._run(multiplier)
            pd.testing.assert_frame_equal(first.drop(columns="Run_ID"), second.drop(columns="Run_ID"))
            demand = first.groupby("Scenario").Scenario_Qualified_Demand.sum()
            self.assertAlmostEqual(demand["Demand_Surge"], demand["Baseline"] * multiplier, places=6)
            if multiplier == 0.0:
                self.assertEqual(first[first.Scenario.eq("Demand_Surge")].Internal_Production_Qty.sum(), 0)


if __name__ == "__main__":
    unittest.main()
