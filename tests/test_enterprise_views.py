"""Live adjustment configuration and enterprise artifact loading (SCOPE WP-B/WP-G); no Streamlit run."""

import json
import tempfile
import unittest
from pathlib import Path

from dashboard import enterprise_views as views
from src.run_planning import run_csv_planning

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/planning/synthetic_enterprise"


class LiveConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
        self.state = {}
        views.remember_run_source(self.state, self.config, DEMO)
        self.source = self.state[views.SOURCE_KEY]

    def by_name(self, config):
        return {d["Scenario"]: d for d in config["scenarios"]}

    def test_current_settings_from_demo(self):
        self.assertEqual(views.current_settings(self.source), {"demand_pct": 10.0, "capacity_pct": -20.0, "lost_pct": 0.0})

    def test_build_applies_roles_and_keeps_baseline(self):
        config = self.by_name(views.build_live_config(self.source, 25, -40, 30))
        self.assertEqual((config["Baseline"]["Demand_Multiplier"], config["Baseline"]["Capacity_Multiplier"]), (1.0, 1.0))
        self.assertEqual(config["Demand_Surge"]["Demand_Multiplier"], 1.25)
        self.assertEqual(config["Demand_Surge"]["Capacity_Multiplier"], 1.0)
        self.assertEqual(config["Capacity_Disruption"]["Capacity_Multiplier"], 0.6)
        self.assertEqual(config["Capacity_Disruption"]["Demand_Multiplier"], 1.0)
        self.assertEqual((config["Combined_Stress"]["Demand_Multiplier"], config["Combined_Stress"]["Capacity_Multiplier"]), (1.25, 0.6))
        self.assertTrue(all(d["Lost_Sales_Pct"] == 30 and "Backlog_Policy" not in d for d in config.values()))

    def test_zero_change_keeps_scenario_roles_for_the_next_change(self):
        zero = views.build_live_config(self.source, 0, 0, 0)
        views.remember_run_source(self.state, zero, DEMO)
        again = self.by_name(views.build_live_config(self.state[views.SOURCE_KEY], 15, -10, 0))
        self.assertEqual(again["Demand_Surge"]["Demand_Multiplier"], 1.15)
        self.assertEqual(again["Capacity_Disruption"]["Capacity_Multiplier"], 0.9)
        self.assertEqual(views.current_settings(self.state[views.SOURCE_KEY])["demand_pct"], 0.0)

    def test_out_of_range_rejected(self):
        for values in [(150, 0, 0), (0, 10, 0), (0, 0, 120), (-60, 0, 0)]:
            with self.assertRaises(ValueError):
                views.build_live_config(self.source, *values)

    def test_recalculated_config_runs_and_loads(self):
        with tempfile.TemporaryDirectory() as out:
            paths = run_csv_planning(views.build_live_config(self.source, 20, -30, 40), inputs_dir=DEMO, output_root=out)
            run_dir = paths["run_manifest"].parent
            manifest = json.loads(paths["run_manifest"].read_text())
            extra = views.load_enterprise_outputs(run_dir, manifest)
            self.assertEqual(set(extra), set(views.ARTIFACTS))
            self.assertEqual(manifest["Planning_Model"], "LINES_AND_MATERIALS")
            text = views.reason_text("MATERIAL", "MEMBRANE", extra, locale="en")
            self.assertEqual(text, "Material shortage: Waterproof breathable membrane")
            # Material names are data values and stay as supplied (like product names).
            self.assertEqual(views.reason_text("MATERIAL", "MEMBRANE", extra, locale="zh-TW"), "原料不足：Waterproof breathable membrane")


if __name__ == "__main__":
    unittest.main()


class CopilotCompatibilityTests(unittest.TestCase):
    """SCOPE WP-H: the Copilot keeps working on finished-good results of a line/material run."""

    def test_copilot_admits_v2_run_and_still_rejects_unknown_artifacts(self):
        import hashlib
        from src.synthetic_context import ContextRejected, SyntheticHarness
        config = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as out:
            paths = run_csv_planning(config, inputs_dir=DEMO, output_root=out)
            run_dir = paths["run_manifest"].parent
            with SyntheticHarness(fixture_id="published_run", run_dir=run_dir) as harness:
                self.assertEqual(harness._scenarios, ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"))
            manifest = json.loads(paths["run_manifest"].read_text())
            (run_dir / "unexpected.csv").write_text("Run_ID\nx\n")
            manifest["Artifacts"]["unexpected"] = {"Path": "unexpected.csv", "Rows": 1,
                                                   "SHA256": hashlib.sha256(b"Run_ID\nx\n").hexdigest()}
            paths["run_manifest"].write_text(json.dumps(manifest))
            with self.assertRaises(ContextRejected):
                SyntheticHarness(fixture_id="published_run", run_dir=run_dir)
