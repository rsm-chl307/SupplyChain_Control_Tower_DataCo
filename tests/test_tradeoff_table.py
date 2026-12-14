"""Planner/buyer SCOPE WP-5: the trade-off comparison context is a labelled, rounded table.

The raw JSON is kept only inside a collapsed "Details" expander.
"""
import os
import re
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"


class TradeoffTableTests(unittest.TestCase):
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
        self.app = AppTest.from_file(APP, default_timeout=240)
        self.app.session_state["ui_locale"] = "en"
        self.app.run()

    def test_context_is_a_rounded_table_and_json_is_collapsed(self):
        app = self.app
        ui_nav.go(app, "scenarios")
        app.button(key="ui_quick_pair_Combined_Stress").click().run()
        self.assertFalse(app.exception)
        frames = [frame.value for frame in app.dataframe]
        context = next(frame for frame in frames if "Item" in frame.columns and "Value" in frame.columns)
        self.assertIn("Scenarios compared", context["Item"].tolist())
        kpis = next(frame for frame in frames if {"Metric", "Reference", "Candidate", "Change"} <= set(frame.columns))
        self.assertGreaterEqual(len(kpis), 5)
        for column in ("Reference", "Candidate", "Change"):
            for value in kpis[column]:
                # At most one decimal place in every number shown.
                self.assertIsNone(re.search(r"\d\.\d{2,}", value), value)
        details = [expander for expander in app.expander if expander.label.startswith("Details")]
        self.assertEqual(len(details), 1)
        self.assertEqual(len(details[0].get("json")), 1)          # the raw JSON lives only in the expander
        self.assertEqual(len(app.get("json")), 1)


if __name__ == "__main__":
    unittest.main()
