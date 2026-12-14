"""Overview control tower (Owner requests, 2026-12-04): automatic demo loading, risk alert,
scenario stress strip with Baseline changes, and the heat-map hand-off to Root Cause Investigation.
No network; values come from the engine's published outputs."""
import json
import os
import socket
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"


V1_DEMO = "examples/planning/synthetic_realistic"


class OverviewControlTowerTests(unittest.TestCase):
    """The figures below are those of the v1 extended demo (single capacity pool per plant).
    Since 2026-12-14 the app autoloads demo v2 (lines and materials); tests that check v1
    figures load a published v1 run first, which keeps the single-pool path covered."""

    @classmethod
    def setUpClass(cls):
        from src.run_planning import run_csv_planning
        allowed_root = os.path.join("tmp", "planning_source_runs")  # approved published-run location
        os.makedirs(allowed_root, exist_ok=True)
        cls._v1_out = tempfile.TemporaryDirectory(dir=allowed_root)
        config = json.loads(open(os.path.join(V1_DEMO, "config.json"), encoding="utf-8").read())
        paths = run_csv_planning(config, inputs_dir=V1_DEMO, output_root=cls._v1_out.name)
        cls.v1_run_dir = str(paths["run_manifest"].parent)

    @classmethod
    def tearDownClass(cls):
        cls._v1_out.cleanup()

    def use_v1(self, page: str = "overview"):
        ui_nav.load_run(self.app, self.v1_run_dir, page=page)
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.session_state["sequential_run_dir"], self.v1_run_dir)
        return self.app

    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        autoload = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1"})
        autoload.start()
        self.addCleanup(autoload.stop)
        self.app = AppTest.from_file(APP, default_timeout=180).run()

    def test_first_open_loads_extended_demo_and_states_the_problem(self):
        app = self.app
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["ui_demo_autoloaded"])
        self.assertNotIn("ui_load_demo", [button.key for button in app.button])  # no empty state
        alert = [item.value for item in app.error]
        self.assertTrue(any("14" in text and "P1" in text for text in alert), alert)
        # Only once per session: a rerun does not plan again.
        run_dir = app.session_state["sequential_run_dir"]
        app.run()
        self.assertEqual(app.session_state["sequential_run_dir"], run_dir)

    def test_stress_strip_shows_baseline_change_and_switches_scenario(self):
        app = self.use_v1()
        markdown = [str(item.value) for item in app.markdown]
        self.assertTrue(any("-14.4 pp" in text for text in markdown), markdown)  # Combined Stress vs Baseline
        app.button(key="ui_overview_strip_Combined_Stress").click().run()
        self.assertEqual(app.session_state["sequential_scenario"], "Combined_Stress")
        self.assertTrue(any("17" in item.value for item in app.error))
        self.assertFalse(app.exception)

    def test_heat_map_entry_opens_plant_week_investigation(self):
        app = self.app
        run_id = app.session_state["ui_handoff"][0] if "ui_handoff" in app.session_state else None
        self.assertIsNone(run_id)
        run_id = pd.read_csv(os.path.join(app.session_state["sequential_run_dir"], "allocation_result.csv"),
                             usecols=["Run_ID"]).Run_ID.iloc[0]
        # Same state the heat-map click callback writes (_plant_week_investigation_entry).
        app.session_state["sequential_scenario"] = "Baseline"
        app.session_state["investigation_scope"] = (run_id, "Baseline")
        app.session_state["investigation_entry"] = {"plant": "P1", "product": None, "week": "2017-03-05"}
        app.session_state["ui_handoff"] = (run_id, "Baseline", "P1 · 2017-03-05")
        ui_nav.go(app, "risks")
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="investigation_plant").value, "P1")
        # The most affected product in that plant-week is chosen (largest engine Unmet_Workload).
        allocation = pd.read_csv(os.path.join(app.session_state["sequential_run_dir"], "allocation_result.csv"))
        week_rows = allocation[allocation.Scenario.eq("Baseline") & allocation.Plant_ID.eq("P1")
                               & allocation.Order_Date.eq("2017-03-05")]
        top = week_rows.sort_values(["Unmet_Workload", "Current_Unfulfilled_Qty", "Allocation_Order"],
                                    ascending=[False, False, True], kind="mergesort")["Product Card Id"].iloc[0]
        self.assertEqual(str(app.selectbox(key="investigation_product").value), str(top))
        self.assertEqual(pd.Timestamp(app.selectbox(key="investigation_week").value), pd.Timestamp("2017-03-05"))
        self.assertTrue(any("P1 · 2017-03-05" in item.value for item in app.info))

    def test_investigate_product_opens_first_problem_week(self):
        app = self.use_v1("risks")
        app.selectbox(key="risk_product_Baseline").set_value("1006").run()
        app.button(key="investigate_product").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["risk_tabs"], "根因調查")
        self.assertEqual(app.selectbox(key="investigation_plant").value, "P1")
        self.assertEqual(str(app.selectbox(key="investigation_product").value), "1006")
        # 1006 first misses demand in its own week on 2017-02-05 (engine Current_Unfulfilled_Qty).
        self.assertEqual(pd.Timestamp(app.selectbox(key="investigation_week").value), pd.Timestamp("2017-02-05"))

    def test_product_dashboard_shows_weekly_trend_and_scenarios(self):
        app = self.use_v1("risks")
        app.selectbox(key="risk_product_Baseline").set_value("1006").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("1006" in str(item.value) and "產品儀表板" in str(item.value) for item in app.markdown))
        captions = [str(item.value) for item in app.caption]
        self.assertTrue(any("2017-02-05" in text for text in captions), captions)  # first problem week
        tables = [frame.value for frame in app.dataframe]
        scenario_table = [frame for frame in tables if "Risk_Reason" in frame and "Scenario" in frame
                          and len(frame) == 4]
        self.assertEqual(len(scenario_table), 1)  # this product in each of the four scenarios
        weekly = [frame for frame in tables if "Current_Unfulfilled_Qty" in frame and "Capacity_Utilization" in frame]
        self.assertEqual(len(weekly), 1)
        self.assertEqual(len(weekly[0]), 16)
        # Under a stress scenario the cards show the engine's change against Baseline.
        app.session_state["sequential_scenario"] = "Combined_Stress"
        app.run()
        app.selectbox(key="risk_product_Combined_Stress").set_value("1006").run()
        self.assertFalse(app.exception)
        self.assertTrue(any(metric.delta for metric in app.metric))


    def _baseline_tables(self):
        run_dir = self.app.session_state["sequential_run_dir"]
        allocation = pd.read_csv(os.path.join(run_dir, "allocation_result.csv"))
        pools = pd.read_csv(os.path.join(run_dir, "capacity_pools.csv"))
        return allocation[allocation.Scenario.eq("Baseline")], pools[pools.Scenario.eq("Baseline")]

    def test_plant_bottlenecks_lead_to_product_root_cause(self):
        """Owner request 2026-12-06: plant level first, then one product's root cause, evidence on request."""
        app = self.use_v1("risks")
        allocation, pools = self._baseline_tables()
        self.assertEqual(app.button_group(key="risk_plant_Baseline").value, "P1")  # most constrained plant
        captions = [str(item.value) for item in app.caption]
        self.assertTrue(any("13/16 週產能不足" in text for text in captions), captions)
        p1 = allocation[allocation.Plant_ID.eq("P1")]
        unmet = p1.groupby("Product Card Id").Unmet_Workload.sum().sort_values(ascending=False, kind="mergesort")
        top = str(unmet.index[0])
        products = [frame.value for frame in app.dataframe if "Problem_Weeks" in frame.value]
        self.assertEqual(len(products), 1)
        self.assertEqual(str(products[0]["Product Card Id"].iloc[0]), top)
        self.assertEqual(app.selectbox(key="risk_plant_product_Baseline_P1").value, top)

        app.button(key="investigate_plant").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["risk_tabs"], "根因調查")
        self.assertEqual(app.selectbox(key="investigation_plant").value, "P1")
        self.assertEqual(str(app.selectbox(key="investigation_product").value), top)
        mine = p1[p1["Product Card Id"].astype(str).eq(top) & p1.Current_Unfulfilled_Qty.gt(1e-9)]
        first = pd.to_datetime(mine.Order_Date).min()
        self.assertEqual(pd.Timestamp(app.selectbox(key="investigation_week").value), first)
        pool = pools[pools.Plant_ID.eq("P1") & pd.to_datetime(pools.Order_Date).eq(first)].iloc[0]
        self.assertGreater(pool.Unmet_Workload, 0)
        peers = p1[pd.to_datetime(p1.Order_Date).eq(first)]
        self.assertTrue(any("工廠 P1 本週產能已用滿" in item.value and f"/{len(peers)}" in item.value
                            for item in app.error), [item.value for item in app.error])
        label = "下載 selected_week 調查佐證"
        self.assertNotIn(label, [item.label for item in app.get("download_button")])
        app.toggle(key="investigation_show_evidence").set_value(True).run()
        self.assertIn(label, [item.label for item in app.get("download_button")])

        app.selectbox(key="investigation_week").select_index(0).run()   # 2017-01-08: demand met
        self.assertFalse(app.exception)
        self.assertTrue(any("已在當週滿足" in item.value for item in app.success))

    def test_choosing_another_plant_updates_weeks_and_products(self):
        app = self.app
        ui_nav.go(app, "risks")
        app.button_group(key="risk_plant_Baseline").set_value("P3").run()
        self.assertFalse(app.exception)
        markdown = [str(item.value) for item in app.markdown]
        self.assertTrue(any("P3 受影響的產品" in text for text in markdown))
        allocation, _ = self._baseline_tables()
        expected = set(allocation[allocation.Plant_ID.eq("P3")]["Product Card Id"].astype(str))
        options = app.selectbox(key="risk_plant_product_Baseline_P3").options   # "Name (ID)" labels
        self.assertEqual({option.rsplit("(", 1)[1].rstrip(")") for option in options}, expected)


if __name__ == "__main__":
    unittest.main()
