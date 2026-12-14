"""SCOPE WP-B/WP-G (2026-12-14): the live panel recalculates the four scenarios in place,
the KPI tiles follow, and the Materials page renders. No network; demo v2 autoloads."""
import os
import socket
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"


def _scenario_value(app, column: str, scenario: str) -> float:
    perf = pd.read_csv(os.path.join(app.session_state["sequential_run_dir"], "performance_result.csv"))
    row = perf[(perf.Aggregation_Level == "Scenario") & (perf.Scenario == scenario)]
    return float(row[column].iloc[0])


class LivePanelTests(unittest.TestCase):
    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        autoload = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1"})
        autoload.start()
        self.addCleanup(autoload.stop)
        self.app = AppTest.from_file(APP, default_timeout=240).run()

    def test_change_each_value_and_recalculate(self):
        app = self.app
        self.assertFalse(app.exception)
        before_dir = app.session_state["sequential_run_dir"]
        surge_before = _scenario_value(app, "Demand_Fulfillment_Rate", "Demand_Surge")
        capacity_before = _scenario_value(app, "Demand_Fulfillment_Rate", "Capacity_Disruption")
        app.number_input(key="live_demand_pct").set_value(40.0)
        app.number_input(key="live_capacity_pct").set_value(-40.0)
        app.number_input(key="live_lost_pct").set_value(50.0)
        app.button(key="live_recalculate").click().run()
        self.assertFalse(app.exception)
        self.assertNotEqual(app.session_state["sequential_run_dir"], before_dir)  # new published run, no re-upload
        self.assertLess(_scenario_value(app, "Demand_Fulfillment_Rate", "Demand_Surge"), surge_before)
        self.assertLess(_scenario_value(app, "Demand_Fulfillment_Rate", "Capacity_Disruption"), capacity_before)
        self.assertGreater(_scenario_value(app, "Lost_Sales_Qty", "Baseline"), 0)  # 50% loss applies
        # The panel keeps the chosen values after the rerun.
        self.assertEqual(app.number_input(key="live_demand_pct").value, 40.0)
        self.assertEqual(app.number_input(key="live_lost_pct").value, 50.0)

    def test_materials_page_renders(self):
        app = self.app
        ui_nav.go(app, "materials")
        self.assertFalse(app.exception)
        text = " ".join(str(m.value) for m in app.markdown)
        self.assertIn("MEMBRANE", " ".join(str(df.value) for df in app.dataframe) + text)


if __name__ == "__main__":
    unittest.main()
