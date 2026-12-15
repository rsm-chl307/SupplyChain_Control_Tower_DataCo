"""W1 plan API tests: demo load, Overview/Scenarios view models and number parity with engine outputs."""
from __future__ import annotations

import time
import unittest

try:
    from fastapi.testclient import TestClient
except ImportError:
    raise unittest.SkipTest("fastapi is not installed; use .venv-api") from None

import pandas as pd

from api.main import create_app
from api.settings import Settings
from src.planning_risk import plant_bottleneck_summary, product_risk_ranking


def wait(client, job, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        body = client.get(f"/api/jobs/{job['id']}").json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.1)
    raise AssertionError("job timeout")


class PlanApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(Settings(session_secret=b"k" * 32))
        cls.client = TestClient(cls.app)
        cls.headers = {"X-CSRF-Token": cls.client.get("/api/session").json()["csrf_token"]}
        cls.assert_status = wait(cls.client, cls.client.post("/api/plan/demo", headers=cls.headers).json())
        session = next(iter(cls.app.state.sessions._items.values()))
        cls.plan = session.data["plan"]

    def test_demo_loaded(self):
        self.assertEqual(self.assert_status["status"], "done")
        body = self.client.get("/api/plan").json()
        self.assertTrue(body["loaded"])
        self.assertEqual(body["scenarios"], ["Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"])
        self.assertEqual(body["horizon"], ["2017-01-08", "2017-04-23"])
        self.assertEqual(body["live"], {"demand_pct": 10.0, "capacity_pct": -20.0, "lost_pct": 0.0})
        self.assertEqual(body["planning_model"], "LINES_AND_MATERIALS")

    def test_overview_matches_engine_outputs(self):
        perf = self.plan.outputs["performance"]
        for scenario in ("Baseline", "Combined_Stress"):
            body = self.client.get("/api/plan/overview", params={"scenario": scenario}).json()
            row = perf[perf.Aggregation_Level.eq("Scenario") & perf.Scenario.eq(scenario)].iloc[0]
            for tile in body["tiles"]:
                self.assertAlmostEqual(tile["value"], float(row[tile["metric"]]), places=9)
                change = row.get(tile["metric"] + "_Change")
                if scenario == "Baseline" or change is None:
                    self.assertIsNone(tile["change"])   # no engine change column → no delta (as in Streamlit)
                else:
                    self.assertAlmostEqual(tile["change"], float(change), places=9)
            ranking = product_risk_ranking(self.plan.outputs["allocation"])
            current = ranking[ranking.Scenario.eq(scenario)]
            at_risk = current[current.Risk_Category.eq("At Risk")]
            self.assertEqual(body["alert"]["n"], len(at_risk))
            self.assertAlmostEqual(body["alert"]["units"], float(at_risk.Current_Demand_Unfulfilled_Qty.sum()), places=6)
            plants = plant_bottleneck_summary(self.plan.outputs["pools"])
            plants = plants[plants.Scenario.eq(scenario)].sort_values("Plant_ID")
            self.assertEqual([p["weeks"] for p in body["plants"]], plants.Bottleneck_Weeks.astype(int).tolist())
            heat = perf[perf.Aggregation_Level.eq("Scenario × Plant × Week") & perf.Scenario.eq(scenario)]
            self.assertEqual(len(body["heatmap"]), len(heat))
            self.assertAlmostEqual(sum(c["Capacity_Utilization"] or 0 for c in body["heatmap"]),
                                   float(heat.Capacity_Utilization.fillna(0).sum()), places=6)
            self.assertEqual([r["name"] for r in body["top_risks"]],
                             current[current.Risk_Category.isin(["At Risk", "Watch"])].head(5).Product_Name.tolist())

    def test_main_causes_shares(self):
        body = self.client.get("/api/plan/overview", params={"scenario": "Baseline"}).json()["causes"]
        alloc = self.plan.outputs["allocation"]
        short = alloc[alloc.Scenario.eq("Baseline") & (alloc.Unmet_Production_Qty > 1e-6)]
        self.assertAlmostEqual(body["total"], float(short.Unmet_Production_Qty.sum()), places=6)
        self.assertAlmostEqual(sum(s["share"] for s in body["split"]), 1.0, places=9)
        self.assertEqual(body["lead"]["cause"], "LINE_CAPACITY")
        self.assertEqual(body["materials"][0]["item"], "MEMBRANE")

    def test_unknown_scenario_and_no_plan(self):
        self.assertEqual(self.client.get("/api/plan/overview", params={"scenario": "Nope"}).status_code, 404)
        other = TestClient(self.app)
        other.get("/api/session")
        self.assertEqual(other.get("/api/plan/overview", params={"scenario": "Baseline"}).status_code, 409)
        self.assertEqual(other.get("/api/plan").json(), {"loaded": False})

    def test_scenarios_view(self):
        body = self.client.get("/api/plan/scenarios").json()
        perf = self.plan.outputs["performance"]
        summary = perf[perf.Aggregation_Level.eq("Scenario")].sort_values("Scenario")
        self.assertEqual([r["Scenario"] for r in body["comparison"]], summary.Scenario.tolist())
        for record, (_, row) in zip(body["comparison"], summary.iterrows()):
            self.assertAlmostEqual(record["Ending_Backlog"], float(row.Ending_Backlog), places=9)
        self.assertNotIn("Order_Date", body["all_columns"])   # empty for every scenario row

    def test_tradeoff_and_csv(self):
        pair = {"reference": "Baseline", "candidate": "Demand_Surge", "priorities": [1]}
        body = self.client.post("/api/plan/tradeoff", headers=self.headers, json=pair).json()
        self.assertEqual(body["context"]["policy_comparison"], "SAME_POLICY")
        self.assertEqual(body["kpis"][0]["Metric_ID"], "Horizon_Service_Level")
        perf = self.plan.outputs["performance"]
        rates = perf[perf.Aggregation_Level.eq("Scenario")].set_index("Scenario").Demand_Fulfillment_Rate
        self.assertAlmostEqual(body["kpis"][0]["Reference_Value"], float(rates["Baseline"]), places=9)
        self.assertAlmostEqual(body["kpis"][0]["Candidate_Value"], float(rates["Demand_Surge"]), places=9)
        csv = self.client.get("/api/plan/tradeoff/context.csv", params=pair)
        self.assertEqual(csv.status_code, 200)
        self.assertIn("Comparison_ID", csv.text.splitlines()[0])
        bad = self.client.post("/api/plan/tradeoff", headers=self.headers,
                               json={"reference": "Baseline", "candidate": "Baseline"})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.client.get("/api/plan/tradeoff/x.csv", params=pair).status_code, 422)

    def test_recalculate_validates_and_needs_csrf(self):
        self.assertEqual(self.client.post("/api/plan/recalculate", json={"demand_pct": 5, "capacity_pct": 0,
                                                                         "lost_pct": 0}).status_code, 403)
        bad = self.client.post("/api/plan/recalculate", headers=self.headers,
                               json={"demand_pct": 500, "capacity_pct": 0, "lost_pct": 0})
        self.assertEqual(bad.status_code, 422)


class Recalculate(unittest.TestCase):
    def test_recalculate_changes_settings_and_numbers(self):
        app = create_app(Settings(session_secret=b"k" * 32))
        client = TestClient(app)
        headers = {"X-CSRF-Token": client.get("/api/session").json()["csrf_token"]}
        wait(client, client.post("/api/plan/demo", headers=headers).json())
        before = client.get("/api/plan/overview", params={"scenario": "Demand_Surge"}).json()["tiles"][0]["value"]
        job = wait(client, client.post("/api/plan/recalculate", headers=headers,
                                       json={"demand_pct": 30, "capacity_pct": -20, "lost_pct": 0}).json())
        self.assertEqual(job["status"], "done")
        self.assertEqual(client.get("/api/plan").json()["live"]["demand_pct"], 30.0)
        after = client.get("/api/plan/overview", params={"scenario": "Demand_Surge"}).json()["tiles"][0]["value"]
        self.assertLess(after, before)
        base = client.get("/api/plan/overview", params={"scenario": "Baseline"}).json()["tiles"][0]["value"]
        self.assertAlmostEqual(base, 0.9772033470748044, places=9)   # Baseline is unchanged by stress settings


if __name__ == "__main__":
    unittest.main()
