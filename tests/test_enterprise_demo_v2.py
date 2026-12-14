"""Demo v2 calibration and storyline acceptance (SCOPE §5, WP-E/WP-F)."""

import filecmp
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.run_planning import run_csv_planning

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/planning/synthetic_enterprise"
SHARED_LINES = ["P1-FW1", "P1-FW2", "P1-KN", "P1-WV", "P2-SW", "P2-MT", "P2-AS", "P3-BG"]
PROMO = {9, 10, 11}


class EnterpriseDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        config = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
        paths = run_csv_planning(config, inputs_dir=DEMO, output_root=cls.tmp.name)  # validators raise on failure
        cls.paths = paths
        states = pd.read_csv(paths["allocation_result"], dtype={"Product Card Id": str})
        states["Week"] = pd.to_datetime(states.Order_Date).rank(method="dense").astype(int)
        cls.states = states
        lines = pd.read_csv(paths["line_results"])
        lines["Week"] = pd.to_datetime(lines.Order_Date).rank(method="dense").astype(int)
        cls.lines = lines
        cls.planned = pd.read_csv(paths["planned_purchase_orders"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def shortage_weeks(self, scenario, product, reason, detail=None):
        rows = self.states[(self.states.Scenario == scenario) & (self.states["Product Name"] == product)
                           & (self.states.Binding_Constraint == reason) & (self.states.Unmet_Production_Qty > 1e-6)]
        if detail:
            rows = rows[rows.Binding_Detail == detail]
        return set(rows.Week)

    def test_storyline_1_membrane_boot_yields_to_rain_jacket(self):
        self.assertEqual(self.shortage_weeks("Baseline", "Hiking Boot", "MATERIAL", "MEMBRANE"), {4, 5, 6, 7})
        self.assertEqual(self.shortage_weeks("Baseline", "Rain Jacket", "MATERIAL"), set())

    def test_storyline_2_led_module_short_in_promotion_only_and_unfixable_by_orders(self):
        weeks = self.shortage_weeks("Baseline", "Headlamp", "MATERIAL", "LED_MODULE")
        self.assertTrue(weeks)
        self.assertTrue(weeks <= PROMO)
        led = self.planned[self.planned.Material_ID == "LED_MODULE"]
        self.assertTrue((pd.to_datetime(led.Arrival_Week) >= pd.Timestamp("2017-04-02")).all())  # week 13 or later

    def test_storyline_3_zipper_tight_only_under_demand_increase(self):
        baseline = self.states[(self.states.Scenario == "Baseline") & (self.states.Binding_Detail == "ZIPPER")]
        self.assertTrue(baseline.empty)
        for scenario in ["Demand_Surge", "Combined_Stress"]:
            self.assertFalse(self.states[(self.states.Scenario == scenario) & (self.states.Binding_Detail == "ZIPPER")].empty)

    def test_storyline_4_capacity_bottlenecks_in_promotion_weeks(self):
        baseline = self.lines[self.lines.Scenario == "Baseline"].set_index(["Line_ID", "Week"])
        for line in ["P1-FW1", "P1-KN"]:
            self.assertTrue(all(baseline.loc[(line, week)].Line_Constrained for week in PROMO), line)
        self.assertGreater(self.lines[self.lines.Scenario == "Baseline"].Changeover_Hours.sum(), 0)

    def test_calibration_and_maintenance(self):
        baseline = self.lines[(self.lines.Scenario == "Baseline") & self.lines.Line_ID.isin(SHARED_LINES)]
        per_line = baseline.groupby("Line_ID").apply(
            lambda g: (g.Production_Hours.sum() + g.Changeover_Hours.sum()) / g.Available_Hours.sum(), include_groups=False)
        self.assertGreaterEqual(per_line.mean(), 0.85)
        self.assertLessEqual(per_line.mean(), 0.95)
        bg = self.lines[(self.lines.Scenario == "Baseline") & (self.lines.Line_ID == "P3-BG")].set_index("Week")
        self.assertEqual(bg.loc[12].Available_Hours, 40)
        self.assertEqual(bg.loc[11].Available_Hours, 80)

    def test_footwear_and_apparel_never_share_a_line(self):
        products = pd.read_csv(DEMO / "products.csv", dtype=str).set_index("Product_ID").Product_Family
        lines = pd.read_csv(DEMO / "lines.csv").set_index("Line_ID").Workshop
        eligibility = pd.read_csv(DEMO / "line_products.csv", dtype={"Product_ID": str})
        for row in eligibility.itertuples(index=False):
            family = products[row.Product_ID]
            workshop = lines[row.Line_ID]
            if family == "Footwear":
                self.assertEqual(workshop, "Footwear")
            if family == "Apparel":
                self.assertEqual(workshop, "Sewing")

    def test_every_shortfall_has_a_reason_and_artifacts_exist(self):
        short = self.states[self.states.Unmet_Production_Qty > 1e-6]
        self.assertTrue(short.Binding_Constraint.notna().all())
        for name in ["line_results", "material_results", "planned_purchase_orders", "past_due_releases", "line_material_kpis", "validation_result"]:
            self.assertTrue(Path(self.paths[name]).exists(), name)

    def test_generator_is_deterministic_and_matches_committed_files(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import generate_synthetic_enterprise as generator
        with tempfile.TemporaryDirectory() as out:
            generator.generate(Path(out))
            names = sorted(p.name for p in DEMO.iterdir())
            match, mismatch, errors = filecmp.cmpfiles(DEMO, out, names, shallow=False)
            self.assertEqual((mismatch, errors), ([], []))


if __name__ == "__main__":
    unittest.main()
