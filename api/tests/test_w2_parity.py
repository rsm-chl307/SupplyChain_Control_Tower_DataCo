"""Option A parity for W2: the This week, Risks and Materials logic copied into api/views matches the dashboard.

Runs only where Streamlit is installed (the Streamlit venv); the web API venv skips it. Like
test_copilot_parity.py, this is one of the files under api/ allowed to import the dashboard (test_isolation.py).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

try:
    from dashboard import action_views, buyer_views, enterprise_views
    from dashboard import scenario_planning_app as app
    from dashboard.i18n import t
except ModuleNotFoundError:
    raise unittest.SkipTest("streamlit is not installed")

from api.plan import run_demo
from api.views import materials, risks, thisweek

SCENARIOS = ("Baseline", "Combined_Stress")


class W2Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.TemporaryDirectory()
        cls.plan = run_demo(Path(cls.root.name))

    @classmethod
    def tearDownClass(cls):
        cls.root.cleanup()

    def _cause_text(self, cause: dict) -> str:
        """How the web app words a cause code (same locale keys, default locale)."""
        if cause["cause"] in thisweek.LINE_CAUSES:
            return t(f"reason.{cause['cause']}", detail=cause["detail"])
        return t(f"cause.{cause['cause']}")

    def test_action_list(self):
        for scenario in SCENARIOS:
            for window in thisweek.WINDOW_CHOICES:
                original = action_views.action_list(self.plan.outputs, self.plan.extra, scenario, window)
                copied = thisweek.action_groups(self.plan, scenario, window)
                self.assertEqual(list(original), list(copied))
                for group, frame in original.items():
                    rows = copied[group]
                    self.assertEqual(len(frame), len(rows), (scenario, window, group))
                    for expected, row in zip(frame.to_dict(orient="records"), rows):
                        for column, value in expected.items():
                            if column == "Cause":
                                self.assertEqual(value, self._cause_text(row["Cause"]), (scenario, group))
                            elif isinstance(value, float):
                                self.assertAlmostEqual(value, row[column], places=6)
                            else:
                                self.assertEqual(str(value), str(row[column]), (group, column))

    def test_buyer_rules(self):
        extra = self.plan.extra
        results = extra["material_results"]
        pos = materials.open_purchase_orders(results, self.plan.source)
        pd.testing.assert_frame_equal(pos, buyer_views.open_purchase_orders(results, self.plan.source))
        for scenario in SCENARIOS:
            suggestions = materials.expedite_suggestions(results, pos, scenario)
            pd.testing.assert_frame_equal(suggestions, buyer_views.expedite_suggestions(results, pos, scenario))
            pd.testing.assert_frame_equal(materials.coverage_weeks(results, scenario),
                                          buyer_views.coverage_weeks(results, scenario))
            first = pd.to_datetime(self.plan.outputs["allocation"].Order_Date).min()
            pd.testing.assert_frame_equal(materials.supplier_summary(extra, suggestions, scenario, first),
                                          buyer_views.supplier_summary(extra, suggestions, scenario, first))

    def test_risk_helpers(self):
        allocation = self.plan.outputs["allocation"]
        for scenario in SCENARIOS:
            source = allocation[allocation.Scenario.eq(scenario)]
            for plant in sorted(source.Plant_ID.unique()):
                pd.testing.assert_frame_equal(risks._plant_products(allocation, scenario, plant),
                                              app._plant_products(allocation, scenario, plant))
                original = app._resolve_investigation_entry(source, {"plant": plant})
                copied = risks.resolve_entry(source, {"plant": plant})
                self.assertEqual({k.replace("investigation_", ""): v for k, v in original.items()}, copied)
            for product in sorted(source["Product Card Id"].unique())[:8]:
                original = app._resolve_investigation_entry(source, {"product": product})
                copied = risks.resolve_entry(source, {"product": product})
                self.assertEqual({k.replace("investigation_", ""): v for k, v in original.items()}, copied)
                self.assertEqual(risks.first_problem_week(allocation, scenario, product),
                                 app._first_problem_week(allocation, scenario, product))
                weekly = risks._product_weekly(self.plan.outputs, scenario, product)
                pd.testing.assert_frame_equal(weekly, app._product_weekly(self.plan.outputs, scenario, product))


if __name__ == "__main__":
    unittest.main()
