"""Overview control tower (Owner requests, 2026-12-04): automatic demo loading, risk alert,
scenario stress strip with Baseline changes, and the heat-map hand-off to Root Cause Investigation.
No network; values come from the engine's published outputs."""
import os
import socket
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"


class OverviewControlTowerTests(unittest.TestCase):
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
        app = self.app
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
        app.session_state["investigation_entry"] = ("Plant → Week → Product", "P1", "2017-03-05")
        app.session_state["ui_handoff"] = (run_id, "Baseline", "P1 · 2017-03-05")
        ui_nav.go(app, "risks")
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="investigation_path").value, "Plant → Week → Product")
        self.assertEqual(app.selectbox(key="investigation_plant").value, "P1")
        self.assertEqual(pd.Timestamp(app.selectbox(key="investigation_week").value), pd.Timestamp("2017-03-05"))
        self.assertTrue(any("P1 · 2017-03-05" in item.value for item in app.info))

    def test_investigate_product_opens_first_problem_week(self):
        app = self.app
        ui_nav.go(app, "risks")
        app.selectbox(key="risk_product_Baseline").set_value("1006").run()
        app.button(key="investigate_product").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["risk_tabs"], "根因調查")
        self.assertEqual(app.selectbox(key="investigation_path").value, "Product → Plant → Week")
        self.assertEqual(str(app.selectbox(key="investigation_product").value), "1006")
        # 1006 first misses demand in its own week on 2017-02-05 (engine Current_Unfulfilled_Qty).
        self.assertEqual(pd.Timestamp(app.selectbox(key="investigation_week").value), pd.Timestamp("2017-02-05"))

    def test_product_dashboard_shows_weekly_trend_and_scenarios(self):
        app = self.app
        ui_nav.go(app, "risks")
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


if __name__ == "__main__":
    unittest.main()
