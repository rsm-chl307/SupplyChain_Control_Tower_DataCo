"""Planner/buyer SCOPE WP-3 (This week) and WP-9 (main causes of shortage).

Display only: counts and sums must equal the published artifacts.
"""
import json
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import action_views, enterprise_views
from dashboard.cloud_paths import load_packaged_config
from dashboard.scenario_planning_app import load_sequential_outputs
from src.run_planning import run_csv_planning, run_sequential_planning
from tests import ui_nav

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "dashboard" / "scenario_planning_app.py")
SMALL = "examples/planning/synthetic_demo/config.json"
DEMO_V2 = "examples/planning/synthetic_enterprise/config.json"


def _run(config: str, output_root: Path) -> dict:
    path, configuration = load_packaged_config(config, ROOT)
    if "data_mode" in configuration:
        paths = run_csv_planning(configuration, inputs_dir=path.parent, output_root=output_root)
    else:
        paths = run_sequential_planning(ROOT / "data", configuration, inputs_dir=path.parent, output_root=output_root)
    run_dir = paths["run_manifest"].parent
    manifest = json.loads((run_dir / "run_manifest.json").read_text())
    return {"run_dir": run_dir, "manifest": manifest, "outputs": load_sequential_outputs(run_dir, include_evidence=True),
            "extra": enterprise_views.load_enterprise_outputs(run_dir, manifest)}


class ActionAndCauseLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.v2 = _run(DEMO_V2, Path(cls.tmp.name))
        cls.small = _run(SMALL, Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_action_groups_match_artifacts(self):
        run, extra = self.v2, self.v2["extra"]
        for scenario in ("Baseline", "Combined_Stress"):
            weeks = action_views.planning_weeks(run["outputs"]["allocation"], scenario)
            groups = action_views.action_list(run["outputs"], extra, scenario, 4)
            self.assertEqual(list(groups), ["release", "expedite", "short", "bottleneck"])
            planned = extra["planned_purchase_orders"]
            self.assertEqual(len(groups["release"]),
                             int((planned.Scenario.eq(scenario) & (planned.Release_Week <= weeks[0])).sum()))
            past = extra["past_due_releases"]
            self.assertEqual(len(groups["expedite"]), int(past.Scenario.eq(scenario).sum()))
            lines = extra["line_results"]
            self.assertEqual(len(groups["bottleneck"]), int((lines.Scenario.eq(scenario) & lines.Line_Constrained
                                                            & lines.Order_Date.isin(weeks[:4])).sum()))
            allocation = run["outputs"]["allocation"]
            window = allocation[allocation.Scenario.eq(scenario) & pd.to_datetime(allocation.Order_Date).isin(weeks[:4])
                                & allocation.Current_Unfulfilled_Qty.gt(1e-6)]
            self.assertEqual(len(groups["short"]), len(window[["Plant_ID", "Product Card Id"]].drop_duplicates()))
            self.assertAlmostEqual(groups["short"].Quantity.sum(), window.Current_Unfulfilled_Qty.sum(), delta=len(window))

    def test_window_widens_the_lists(self):
        run = self.v2
        two = action_views.action_list(run["outputs"], run["extra"], "Combined_Stress", 2)
        eight = action_views.action_list(run["outputs"], run["extra"], "Combined_Stress", 8)
        self.assertLessEqual(len(two["bottleneck"]), len(eight["bottleneck"]))
        self.assertLessEqual(len(two["short"]), len(eight["short"]))
        self.assertEqual(len(two["release"]), len(eight["release"]))   # release is always week 1

    def test_single_pool_lists_products_only(self):
        groups = action_views.action_list(self.small["outputs"], self.small["extra"], "Baseline", 4)
        self.assertEqual(list(groups), ["short"])

    def test_cause_split_matches_engine_kpis(self):
        run = self.v2
        kpis = run["extra"]["line_material_kpis"]
        for scenario in kpis.Scenario.dropna().unique():
            breakdown = action_views.cause_breakdown(run["outputs"]["allocation"], run["outputs"]["pools"], run["extra"], scenario)
            split = breakdown["split"].set_index("Cause").Unmet_Production_Qty
            row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == scenario)].iloc[0]
            for cause, column in (("MATERIAL", "Unmet_Material_Qty"), ("LINE_CAPACITY", "Unmet_Line_Capacity_Qty"),
                                  ("CHANGEOVER", "Unmet_Changeover_Qty"), ("DEMAND_EXCEEDS_AVAILABLE", "Unmet_Other_Qty")):
                self.assertAlmostEqual(split[cause], row[column], delta=1e-3)
            self.assertLessEqual(len(breakdown["materials"]), 3)
            self.assertLessEqual(len(breakdown["lines"]), 3)

    def test_conclusion_names_the_main_item(self):
        run = self.v2
        breakdown = action_views.cause_breakdown(run["outputs"]["allocation"], run["outputs"]["pools"], run["extra"], "Baseline")
        text = action_views.conclusion(breakdown, run["extra"], locale="en")
        self.assertIn("Line capacity", text)
        self.assertIn(breakdown["lines"].iloc[0].Name, text)

    def test_single_pool_has_two_groups_summing_to_the_shortfall(self):
        run = self.small
        allocation = run["outputs"]["allocation"]
        for scenario in allocation.Scenario.unique():
            breakdown = action_views.cause_breakdown(allocation, run["outputs"]["pools"], None, scenario)
            self.assertEqual(breakdown["split"].Cause.tolist(), ["PLANT_CAPACITY", "OTHER"])
            expected = allocation[allocation.Scenario.eq(scenario) & allocation.Unmet_Production_Qty.gt(1e-6)].Unmet_Production_Qty.sum()
            self.assertAlmostEqual(breakdown["total"], expected, places=6)

    def test_done_marks_and_export(self):
        groups = action_views.action_list(self.v2["outputs"], self.v2["extra"], "Baseline", 4)
        scope = ("run", "Baseline")
        base = groups["release"]
        done = action_views.apply_done_edits(set(), base, {0: {"Done": True}, 1: {"Done": True}}, scope)
        done = action_views.apply_done_edits(done, base, {1: {"Done": False}}, scope)
        self.assertEqual(done, {(*scope, str(base.Item_ID.iloc[0]))})
        data = action_views.export_csv(groups, done, scope, locale="zh-TW")
        self.assertTrue(data.startswith("﻿".encode("utf-8")))     # Excel reads the BOM as UTF-8
        table = pd.read_csv(pd.io.common.BytesIO(data), encoding="utf-8-sig")
        self.assertEqual(table.columns[0], "類別")
        self.assertEqual(table.columns[-1], "完成")
        self.assertEqual(int(table["完成"].sum()), 1)
        self.assertEqual(len(table), sum(len(frame) for frame in groups.values()))


class ActionPagesAppTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("dashboard.i18n.DEFAULT_LOCALE", "en")
        patcher.start()
        self.addCleanup(patcher.stop)
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)

    def _app(self, autoload: bool) -> AppTest:
        env = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1" if autoload else "0"})
        env.start()
        self.addCleanup(env.stop)
        app = AppTest.from_file(APP, default_timeout=240)
        app.session_state["ui_locale"] = "en"
        return app.run()

    def _texts(self, app) -> str:
        return " ".join(str(item.value) for kind in ("markdown", "caption", "info", "success") for item in getattr(app, kind))

    def test_demo_v2_overview_card_and_this_week_page(self):
        app = self._app(autoload=True)
        self.assertFalse(app.exception)
        text = self._texts(app)
        self.assertIn("Main causes of shortage", text)
        self.assertIn("of the production shortfall comes from", text)
        material = next(button for button in app.button if button.key == "cause_material_0")
        material.click().run()
        self.assertFalse(app.exception)
        self.assertEqual(ui_nav.current_page(app), "materials")
        self.assertIsInstance(app.session_state["risk_material_choice"], tuple)

        ui_nav.go(app, "thisweek")
        self.assertFalse(app.exception)
        text = self._texts(app)
        for title in ("Purchase orders to release this week", "Gaps that need expediting",
                      "Products short in the next weeks", "Bottleneck lines in the next weeks"):
            self.assertIn(title, text)
        self.assertIn("This week = planning week 1 (2017-01-08)", text)
        self.assertIn("Export the list", [button.label for button in app.get("download_button")][0])

        ui_nav.go(app, "overview")
        line = next(button for button in app.button if button.key == "cause_line_0")
        line.click().run()
        self.assertFalse(app.exception)
        self.assertEqual(ui_nav.current_page(app), "risks")
        self.assertEqual(app.session_state["risk_tabs"], "Plant Bottlenecks")

    def test_single_pool_run(self):
        app = self._app(autoload=False)
        app.button(key="ui_load_demo").click().run()
        self.assertFalse(app.exception)
        text = self._texts(app)
        self.assertIn("Main causes of shortage", text)
        self.assertIn("Upload production lines and materials on the Data page to see which material", text)
        ui_nav.go(app, "thisweek")
        self.assertFalse(app.exception)
        text = self._texts(app)
        self.assertIn("only products about to run short are listed", text)
        self.assertIn("Products short in the next weeks", text)
        self.assertNotIn("Gaps that need expediting", text)


if __name__ == "__main__":
    unittest.main()
