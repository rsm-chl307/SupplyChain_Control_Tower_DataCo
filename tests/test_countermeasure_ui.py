"""Planner/Buyer SCOPE WP-2 UI: countermeasure set, fifth scenario, live panel and the Materials "Add" button."""
from __future__ import annotations

import os
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dashboard import countermeasure_views as cm
from dashboard import enterprise_views
from dashboard.ui_shell import scenario_label
from tests import ui_nav

BASE_CONFIG = {"scenarios": [
    {"Scenario": "Baseline", "Demand_Multiplier": 1.0, "Capacity_Multiplier": 1.0, "Disruption_Plants": ["P1"],
     "Disruption_Weeks": None, "Lost_Sales_Pct": 0},
    {"Scenario": "Combined_Stress", "Demand_Multiplier": 1.1, "Capacity_Multiplier": 0.8, "Disruption_Plants": ["P1"],
     "Disruption_Weeks": None, "Lost_Sales_Pct": 0},
]}


class CountermeasureSetTests(unittest.TestCase):
    def test_add_replace_remove_and_attach(self):
        state: dict = {}
        cm.add_lever(state, "Combined_Stress", "Priority_Changes", {"Product_ID": "1003", "Planning_Priority": 1})
        cm.add_lever(state, "Combined_Stress", "Priority_Changes", {"Product_ID": "1003", "Planning_Priority": 3})
        cm.add_lever(state, "Baseline", "PO_Arrival_Changes", {"PO_ID": "PO-1", "New_Week": "2017-01-08"})
        current = cm.current_set(state)
        self.assertEqual(current["base"], "Combined_Stress")            # the first lever fixes the base (D5)
        self.assertEqual(current["levers"]["Priority_Changes"], [{"Product_ID": "1003", "Planning_Priority": 3}])
        config = cm.attach(BASE_CONFIG, current)
        added = config["scenarios"][-1]
        self.assertEqual(added["Scenario"], "Combined_Stress_Countermeasures")
        self.assertEqual(added["Demand_Multiplier"], 1.1)
        self.assertEqual(set(added["Countermeasures"]), {"Base_Scenario", "Priority_Changes", "PO_Arrival_Changes"})
        self.assertEqual(len(cm.attach(config, current)["scenarios"]), 3)  # replaced, never duplicated
        cm.remove_lever(state, "Priority_Changes", 0)
        cm.remove_lever(state, "PO_Arrival_Changes", 0)
        self.assertEqual(len(cm.attach(config, cm.current_set(state))["scenarios"]), 2)

    def test_live_panel_keeps_the_countermeasure_scenario(self):
        config = cm.attach(BASE_CONFIG, {"base": "Combined_Stress",
                                         "levers": {"Priority_Changes": [{"Product_ID": "1", "Planning_Priority": 2}]}})
        source = {"base_config": BASE_CONFIG, "config": config, "inputs_dir": "x"}
        self.assertEqual(enterprise_views.current_settings(source)["demand_pct"], 10.0)
        rebuilt = enterprise_views.build_live_config(source, 20.0, -30.0, 10.0)
        added = rebuilt["scenarios"][-1]
        self.assertEqual(added["Scenario"], "Combined_Stress_Countermeasures")
        self.assertAlmostEqual(added["Demand_Multiplier"], 1.2)
        self.assertAlmostEqual(added["Capacity_Multiplier"], 0.7)
        self.assertEqual(added["Lost_Sales_Pct"], 10.0)
        self.assertIn("Countermeasures", added)

    def test_scenario_label(self):
        self.assertEqual(scenario_label("Combined_Stress_Countermeasures", "en"), "Demand & Capacity Change + countermeasures")
        self.assertEqual(scenario_label("Combined_Stress_Countermeasures", "zh-TW"), "需求及產能變動 + 對策")
        self.assertIsNone(cm.base_of("Combined_Stress"))


class CountermeasureAppTests(unittest.TestCase):
    def setUp(self):
        for target, value in (("dashboard.i18n.DEFAULT_LOCALE", "en"),):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        env = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.app = AppTest.from_file("dashboard/scenario_planning_app.py", default_timeout=300)
        self.app.session_state["ui_locale"] = "en"
        self.app.run()

    def text(self) -> str:
        return " ".join(str(item.value) for item in [*self.app.markdown, *self.app.caption, *self.app.error, *self.app.info])

    def test_line_hours_limit_run_compare_and_reset(self):
        app = self.app
        ui_nav.go(app, "scenarios")
        self.assertFalse(app.exception)
        self.assertIn("Countermeasure simulation", self.text())
        app.selectbox(key="cm_line").set_value("P1-FW1").run()
        app.multiselect(key="cm_line_weeks").select(app.multiselect(key="cm_line_weeks").options[3]).run()
        app.number_input(key="cm_hours").set_value(168.0).run()
        app.button(key="cm_add_line").click().run()
        self.assertIn("at most", self.text())                        # D2: refused with the reason
        self.assertEqual(cm.lever_count(app.session_state[cm.STATE] if cm.STATE in app.session_state else None), 0)
        app.number_input(key="cm_hours").set_value(16.0).run()
        app.button(key="cm_add_line").click().run()
        app.selectbox(key="cm_product").set_value("1003").run()
        app.button(key="cm_add_priority").click().run()
        self.assertEqual(cm.lever_count(app.session_state[cm.STATE]), 2)
        app.button(key="cm_run").click().run()
        self.assertFalse(app.exception)
        performance = app.session_state["sequential_scenario"]
        self.assertEqual(performance, "Combined_Stress_Countermeasures")
        tables = [frame.value for frame in app.dataframe]
        result = next(frame for frame in tables if "With countermeasures" in frame.columns)
        self.assertIn("Demand fulfillment rate", set(result["Measure"]))
        self.assertTrue(any("of which" in value for value in result["Measure"]))
        ui_nav.go(app, "overview")
        self.assertFalse(app.exception)
        self.assertIn("countermeasures", " ".join(map(str, app.button_group(key="sequential_scenario").options)))
        ui_nav.go(app, "scenarios")
        app.button(key="cm_reset").click().run()
        self.assertFalse(app.exception)
        self.assertNotIn(cm.STATE, app.session_state)
        ui_nav.go(app, "overview")
        self.assertNotIn("countermeasures", " ".join(map(str, app.button_group(key="sequential_scenario").options)))

    def test_materials_add_to_countermeasures(self):
        app = self.app
        ui_nav.go(app, "materials")
        app.button(key="buy_cm_add").click().run()
        self.assertFalse(app.exception)
        current = app.session_state[cm.STATE]
        self.assertEqual(len(current["levers"]["PO_Arrival_Changes"]), 1)
        self.assertTrue(current["levers"]["PO_Arrival_Changes"][0]["PO_ID"].startswith("PO-"))
        ui_nav.go(app, "scenarios")
        self.assertIn("arrives in week", self.text())


if __name__ == "__main__":
    unittest.main()
