"""End-to-end checks for the user-defined lost-sales percentage (Owner decision 2026-12-14, Q7)."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.run_planning import run_csv_planning

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/planning/synthetic_realistic"


def _run(config: dict, out: str) -> pd.DataFrame:
    paths = run_csv_planning(config, inputs_dir=DEMO, output_root=out)
    return pd.read_csv(paths["allocation_result"])


class LostSalesPercentPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
        cls.tmp = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def config(self, **scenario_fields):
        config = copy.deepcopy(self.base)
        for definition in config["scenarios"]:
            definition.pop("Backlog_Policy", None)
            definition.update(scenario_fields)
        return config

    def test_zero_percent_equals_carry_forward(self):
        legacy = _run(copy.deepcopy(self.base), self.tmp.name)
        zero = _run(self.config(Lost_Sales_Pct=0), self.tmp.name)
        columns = ["Scenario", "Plant_ID", "Product Card Id", "Order_Date", "Internal_Production_Qty",
                   "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty"]
        pd.testing.assert_frame_equal(legacy[columns], zero[columns])
        self.assertTrue(zero.Backlog_Policy.eq("CARRY_FORWARD").all())

    def test_partial_percent_runs_validates_and_conserves(self):
        result = _run(self.config(Lost_Sales_Pct=30), self.tmp.name)  # validator raises on any failure
        self.assertTrue(result.Backlog_Policy.eq("PARTIAL_LOST_SALES").all())
        self.assertGreater(result.Lost_Sales_Qty.sum(), 0)
        self.assertGreater(result.Ending_Backlog.sum(), 0)
        outstanding = (result.Beginning_Backlog - result.Fulfilled_Backlog_Qty + result.Current_Unfulfilled_Qty)
        pd.testing.assert_series_equal(result.Lost_Sales_Qty, outstanding * 0.3, check_names=False, rtol=1e-9)

    def test_full_loss_accepts_demo_opening_backlog(self):
        result = _run(self.config(Lost_Sales_Pct=100), self.tmp.name)
        self.assertTrue(result.Ending_Backlog.abs().le(1e-9).all())
        self.assertTrue(result.Backlog_Policy.eq("LOST_SALES").all())


if __name__ == "__main__":
    unittest.main()
