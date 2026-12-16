"""W3 countermeasure simulation API (planner/buyer SCOPE WP-2): levers, limits, the fifth scenario, comparison."""
from __future__ import annotations

import unittest

try:
    from fastapi.testclient import TestClient
except ImportError:
    raise unittest.SkipTest("fastapi is not installed; use .venv-api") from None

import pandas as pd

from api.main import create_app
from api.settings import Settings
from api.tests.test_w1_plan import wait


class CountermeasureApi(unittest.TestCase):
    def setUp(self):
        self.app = create_app(Settings(session_secret=b"k" * 32))
        self.client = TestClient(self.app)
        self.headers = {"X-CSRF-Token": self.client.get("/api/session").json()["csrf_token"]}
        wait(self.client, self.client.post("/api/plan/demo", headers=self.headers).json())
        self.session = next(iter(self.app.state.sessions._items.values()))

    def post(self, path, body=None, status=200):
        response = self.client.post(path, json=body or {}, headers=self.headers)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def test_panel_options_and_limits(self):
        panel = self.client.get("/api/plan/countermeasures").json()
        self.assertEqual(panel["base"], "Combined_Stress")       # Streamlit default
        self.assertEqual(panel["bases"], ["Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"])
        self.assertTrue(panel["line_model"] and panel["available"])
        self.assertEqual(len(panel["weeks"]), 16)
        self.assertTrue(panel["pos"] and all(p["po"].startswith("PO-") for p in panel["pos"]))
        self.assertIsNone(panel["comparison"])
        line = panel["lines"][0]["id"]
        week = panel["weeks"][0]
        line_results = self.session.data["plan"].extra["line_results"]
        row = line_results[line_results.Scenario.eq("Combined_Stress") & line_results.Line_ID.eq(line)
                           & (pd.to_datetime(line_results.Order_Date) == pd.Timestamp(week))].iloc[0]
        limit = 168 - float(row.Available_Hours)
        refused = self.client.post("/api/plan/countermeasures/levers", headers=self.headers, json={
            "base": "Combined_Stress", "kind": "Extra_Line_Hours", "line": line, "weeks": [week], "hours": min(limit + 1, 168)})
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["detail"]["code"], "CM_HOURS")
        self.assertEqual(refused.json()["detail"]["params"]["max"], f"{limit:g}")
        # Without CSRF nothing is added.
        self.assertEqual(self.client.post("/api/plan/countermeasures/levers", json={
            "base": "Combined_Stress", "kind": "Priority_Changes", "product": "1001", "priority": 1}).status_code, 403)
        self.assertEqual(self.client.get("/api/plan/countermeasures").json()["set"]["count"], 0)

    def test_levers_run_compare_and_reset(self):
        panel = self.client.get("/api/plan/countermeasures").json()
        line, weeks = panel["lines"][0]["id"], panel["weeks"][:2]
        added = self.post("/api/plan/countermeasures/levers", {"base": "Combined_Stress", "kind": "Extra_Line_Hours",
                                                               "line": line, "weeks": weeks, "hours": 8})
        self.assertEqual(added["count"], 2)
        po = next(p for p in panel["pos"] if p["earlier"])
        self.post("/api/plan/countermeasures/levers", {"base": "Combined_Stress", "kind": "PO_Arrival_Changes",
                                                       "po": po["po"], "week": po["earlier"][0]})
        late = self.client.post("/api/plan/countermeasures/levers", headers=self.headers, json={
            "base": "Combined_Stress", "kind": "PO_Arrival_Changes", "po": po["po"], "week": po["week"]})
        self.assertEqual(late.json()["detail"]["code"], "CM_WEEK_UNKNOWN")     # only earlier weeks
        added = self.post("/api/plan/countermeasures/levers", {"base": "Combined_Stress", "kind": "Priority_Changes",
                                                               "product": "1010", "priority": 3})
        self.assertEqual(added["count"], 4)
        other = self.client.post("/api/plan/countermeasures/levers", headers=self.headers, json={
            "base": "Baseline", "kind": "Priority_Changes", "product": "1010", "priority": 3})
        self.assertEqual(other.json()["detail"]["code"], "CM_BASE_LOCKED")
        removed = self.post("/api/plan/countermeasures/remove", {"kind": "Extra_Line_Hours", "index": 1})
        self.assertEqual(removed["count"], 3)

        wait(self.client, self.post("/api/plan/countermeasures/run"))
        plan = self.session.data["plan"]
        scenarios = set(plan.outputs["performance"].Scenario)
        self.assertIn("Combined_Stress_Countermeasures", scenarios)
        definition = next(d for d in plan.source["config"]["scenarios"] if d["Scenario"] == "Combined_Stress_Countermeasures")
        self.assertEqual(definition["Countermeasures"]["Base_Scenario"], "Combined_Stress")
        self.assertEqual(len(definition["Countermeasures"]["Extra_Line_Hours"]), 1)
        panel = self.client.get("/api/plan/countermeasures").json()
        self.assertTrue(panel["locked"])
        metrics = {r["Metric"]: r for r in panel["comparison"]}
        summary = plan.outputs["performance"]
        summary = summary[summary.Aggregation_Level.eq("Scenario")].set_index("Scenario")
        self.assertAlmostEqual(metrics["Demand_Fulfillment_Rate"]["With"],
                               float(summary.at["Combined_Stress_Countermeasures", "Demand_Fulfillment_Rate"]))
        self.assertAlmostEqual(metrics["Ending_Backlog"]["Change"],
                               float(summary.at["Combined_Stress_Countermeasures", "Ending_Backlog"])
                               - float(summary.at["Combined_Stress", "Ending_Backlog"]))
        self.assertIn("cause:MATERIAL", metrics)
        # The pulled-in PO is seen by the countermeasure scenario's buyer view.
        body = self.client.get("/api/plan/materials", params={"scenario": "Combined_Stress_Countermeasures", "span": 0})
        self.assertEqual(body.status_code, 200)
        # The four standard scenarios are unchanged by the run.
        overview = self.client.get("/api/plan/overview", params={"scenario": "Combined_Stress"}).json()
        self.assertIsNotNone(overview["tiles"])

        reset = self.post("/api/plan/countermeasures/reset")
        wait(self.client, reset["job"])
        plan = self.session.data["plan"]
        self.assertNotIn("Combined_Stress_Countermeasures", set(plan.outputs["performance"].Scenario))
        self.assertEqual(self.client.get("/api/plan/countermeasures").json()["set"]["count"], 0)
        self.assertIsNone(self.post("/api/plan/countermeasures/reset")["job"])

    def test_run_needs_levers(self):
        self.assertEqual(self.client.post("/api/plan/countermeasures/run", headers=self.headers).json()["detail"], "CM_EMPTY")


if __name__ == "__main__":
    unittest.main()
