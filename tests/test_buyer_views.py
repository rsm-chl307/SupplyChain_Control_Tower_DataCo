"""Planner/buyer SCOPE WP-4: expedite suggestions (D7), coverage weeks (D8), supplier grouping (D9).

Hand-computed fixtures; the Materials page renders the buyer sections on demo v2.
"""
import os
import socket
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import buyer_views
from tests import ui_nav

W = pd.to_datetime(["2017-01-08", "2017-01-15", "2017-01-22", "2017-01-29"])


def materials(rows):
    """rows: (plant, material, week index, beginning, open receipts, requirement, shortage)."""
    return pd.DataFrame([{"Scenario": "S", "Plant_ID": p, "Material_ID": m, "Order_Date": W[w], "Beginning_Stock": b,
                          "Open_PO_Receipts": o, "Requirement_Qty": r, "Shortage_Qty": s}
                         for p, m, w, b, o, r, s in rows])


class ExpediteRuleTests(unittest.TestCase):
    def setUp(self):
        self.results = materials([
            ("P1", "A", 0, 100, 0, 80, 0), ("P1", "A", 1, 20, 0, 50, 30), ("P1", "A", 2, 0, 40, 60, 20),
            ("P1", "A", 3, 0, 200, 50, 0),
            ("P1", "B", 0, 10, 0, 30, 20), ("P1", "B", 1, 0, 0, 0, 0), ("P1", "B", 2, 0, 0, 0, 0), ("P1", "B", 3, 0, 0, 0, 0),
        ])
        self.pos = pd.DataFrame({"PO_ID": ["PO-1", "PO-2", "PO-9"], "Plant_ID": ["P1", "P1", "P2"],
                                 "Material_ID": ["A", "A", "B"], "Arrival_Week": [W[2], W[3], W[3]],
                                 "PO_Qty": [40.0, 200.0, 500.0]})

    def test_rule_d7(self):
        result = buyer_views.expedite_suggestions(self.results, self.pos, "S")
        self.assertEqual(len(result), 3)
        week1, week2, emergency = (result.iloc[i] for i in range(3))
        # A short 30 in week 2: earliest later PO is PO-1 (week 3, 40) -> pull in min(40, 30) = 30, 1 week earlier.
        self.assertEqual((week1.Action, week1.PO_ID, week1.Suggested_Qty, week1.Weeks_Earlier), ("PULL_IN", "PO-1", 30.0, 1))
        # A short 20 in week 3: PO-1 arrives that week (not after) -> PO-2 (week 4, 200) -> min(200, 20) = 20.
        self.assertEqual((week2.Action, week2.PO_ID, week2.Suggested_Qty), ("PULL_IN", "PO-2", 20.0))
        # B short 20 in week 1: the only B PO is at another plant -> emergency order of the shortfall.
        self.assertEqual((emergency.Action, emergency.PO_ID, emergency.Suggested_Qty), ("EMERGENCY", "", 20.0))

    def test_each_open_po_is_suggested_once(self):
        # Owner decision 2026-12-14: two shortage weeks before one PO -> the PO goes to the earlier week only.
        results = materials([("P1", "A", 0, 0, 0, 10, 10), ("P1", "A", 1, 0, 0, 5, 5), ("P1", "A", 2, 0, 0, 0, 0)])
        pos = pd.DataFrame({"PO_ID": ["PO-1"], "Plant_ID": ["P1"], "Material_ID": ["A"], "Arrival_Week": [W[2]],
                            "PO_Qty": [100.0]})
        result = buyer_views.expedite_suggestions(results, pos, "S")
        self.assertEqual(list(result.Action), ["PULL_IN", "EMERGENCY"])
        self.assertEqual(list(result.PO_ID), ["PO-1", ""])
        self.assertEqual(result.PO_ID[result.PO_ID.ne("")].duplicated().sum(), 0)

    def test_rule_d8_coverage(self):
        coverage = buyer_views.coverage_weeks(self.results, "S").set_index("Material_ID")
        # A: 100 -80 = 20; -50 = -30 < 0 in week 2 -> 1 week covered; first uncovered week is week 2.
        self.assertEqual(coverage.loc["A", "Coverage_Weeks"], 1)
        self.assertEqual(coverage.loc["A", "First_Uncovered_Week"], W[1])
        # B: 10 - 30 < 0 already in week 1 -> 0 weeks.
        self.assertEqual(coverage.loc["B", "Coverage_Weeks"], 0)

    def test_coverage_counts_open_pos_but_not_planned_pos(self):
        results = materials([("P1", "C", 0, 10, 0, 10, 0), ("P1", "C", 1, 0, 50, 20, 0),
                             ("P1", "C", 2, 0, 0, 20, 0), ("P1", "C", 3, 0, 0, 20, 0)])
        results["Planned_PO_Receipts"] = 1000.0     # never counted
        coverage = buyer_views.coverage_weeks(results, "S").iloc[0]
        # 10-10=0; +50-20=30; -20=10; -20=-10 -> 3 weeks covered.
        self.assertEqual(coverage.Coverage_Weeks, 3)

    def test_fully_covered_material(self):
        results = materials([("P1", "D", w, 500 if w == 0 else 0, 0, 10, 0) for w in range(4)])
        coverage = buyer_views.coverage_weeks(results, "S").iloc[0]
        self.assertEqual(coverage.Coverage_Weeks, 4)
        self.assertTrue(pd.isna(coverage.First_Uncovered_Week))

    def test_fallback_open_pos_from_published_receipts(self):
        pos = buyer_views.open_purchase_orders(self.results, None)
        self.assertEqual(pos.Arrival_Week.tolist(), [W[2], W[3]])
        self.assertEqual(set(pos.PO_ID), {"—"})

    def test_rule_d9_supplier_summary(self):
        extra = {"material_master": pd.DataFrame({"Material_ID": ["A", "B"], "Supplier": ["Sup 1", "Sup 2"]}),
                 "material_results": self.results,
                 "planned_purchase_orders": pd.DataFrame({"Scenario": ["S", "S", "S"], "Supplier": ["Sup 2", "Sup 2", "Sup 1"],
                                                          "Release_Week": [W[0], W[0], W[2]]})}
        suggestions = buyer_views.expedite_suggestions(self.results, self.pos, "S")
        summary = buyer_views.supplier_summary(extra, suggestions, "S", W[0]).set_index("Supplier")
        self.assertEqual(summary.loc["Sup 1"].tolist(), [1, 2, 0, 2])   # materials, shortage weeks, POs this week, suggestions
        self.assertEqual(summary.loc["Sup 2"].tolist(), [1, 1, 2, 1])


class MaterialsPageBuyerTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("dashboard.i18n.DEFAULT_LOCALE", "en")
        patcher.start()
        self.addCleanup(patcher.stop)
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        env = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.app = AppTest.from_file("dashboard/scenario_planning_app.py", default_timeout=240)
        self.app.session_state["ui_locale"] = "en"
        self.app.run()

    def test_buyer_sections_and_supplier_filter(self):
        app = self.app
        ui_nav.go(app, "materials")
        self.assertFalse(app.exception)
        text = " ".join(str(item.value) for item in app.markdown)
        for title in ("Suppliers", "Expedite suggestions", "Coverage weeks"):
            self.assertIn(title, text)
        frames = [frame.value for frame in app.dataframe]
        expedite = next(frame for frame in frames if "Suggestion" in frame.columns)
        self.assertTrue(expedite["Suggestion"].str.contains("PO-").any())   # PO numbers come from the inputs
        app.selectbox(key="risk_supplier_filter").set_value("Membrane Supplier A").run()
        self.assertFalse(app.exception)
        frames = [frame.value for frame in app.dataframe]
        expedite = next(frame for frame in frames if "Suggestion" in frame.columns)
        self.assertEqual(set(expedite["Supplier"]), {"Membrane Supplier A"})
        summary = next(frame for frame in frames if "POs to release this week" in frame.columns)
        self.assertEqual(summary["Supplier"].tolist(), ["Membrane Supplier A"])


if __name__ == "__main__":
    unittest.main()
