"""W2 page API tests: This week, Risks and Materials view models against the engine outputs."""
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
from src.planning_risk import RiskThresholds, product_risk_ranking

THRESHOLD_DEFAULTS = {"at_risk_fulfillment_below": 100, "at_risk_unfulfilled_above": 0,
                      "at_risk_ending_backlog_above": 0, "at_risk_lost_sales_above": 0,
                      "watch_coverage_below": 100, "watch_ending_inventory_at_or_below": 0}


class PagesApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(Settings(session_secret=b"k" * 32))
        cls.client = TestClient(cls.app)
        cls.headers = {"X-CSRF-Token": cls.client.get("/api/session").json()["csrf_token"]}
        wait(cls.client, cls.client.post("/api/plan/demo", headers=cls.headers).json())
        cls.session = next(iter(cls.app.state.sessions._items.values()))
        cls.plan = cls.session.data["plan"]

    def get(self, path, **params):
        response = self.client.get(path, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    # ------------------------------------------------------------ This week

    def test_this_week_groups_match_engine_outputs(self):
        body = self.get("/api/plan/thisweek", scenario="Combined_Stress", window=4)
        self.assertEqual(body["first_week"], "2017-01-08")
        groups = {g["group"]: g for g in body["groups"]}
        self.assertEqual(list(groups), ["release", "expedite", "short", "bottleneck"])
        planned = self.plan.extra["planned_purchase_orders"]
        expected = planned[planned.Scenario.eq("Combined_Stress") & (planned.Release_Week <= "2017-01-08")]
        self.assertEqual(groups["release"]["count"], len(expected))
        past = self.plan.extra["past_due_releases"]
        self.assertEqual(groups["expedite"]["count"], int(past.Scenario.eq("Combined_Stress").sum()))
        allocation = self.plan.outputs["allocation"]
        rows = allocation[allocation.Scenario.eq("Combined_Stress")]
        weeks = sorted(pd.to_datetime(rows.Order_Date).unique())[:4]
        short = rows[pd.to_datetime(rows.Order_Date).isin(weeks) & (rows.Current_Unfulfilled_Qty > 1e-6)]
        self.assertEqual(groups["short"]["count"], short.groupby(["Plant_ID", "Product Card Id"]).ngroups)
        self.assertAlmostEqual(sum(r["Quantity"] for r in groups["short"]["rows"]),
                               sum(round(v) for v in short.groupby(["Plant_ID", "Product Card Id"]).Current_Unfulfilled_Qty.sum()))
        for row in groups["short"]["rows"]:
            self.assertIn(row["Cause"]["cause"], {"MATERIAL", "LINE_CAPACITY", "CHANGEOVER", "DEMAND_EXCEEDS_AVAILABLE",
                                                  "none_in_window"})

    def test_window_changes_and_validation(self):
        two = {g["group"]: g["count"] for g in self.get("/api/plan/thisweek", scenario="Baseline", window=2)["groups"]}
        eight = {g["group"]: g["count"] for g in self.get("/api/plan/thisweek", scenario="Baseline", window=8)["groups"]}
        self.assertLessEqual(two["short"], eight["short"])
        self.assertEqual(two["release"], eight["release"])   # release = week 1 or earlier, independent of the window
        self.assertEqual(self.client.get("/api/plan/thisweek", params={"scenario": "Baseline", "window": 3}).status_code, 422)
        self.assertEqual(self.client.get("/api/plan/thisweek", params={"scenario": "X"}).status_code, 404)

    def test_done_marks_are_session_only_and_need_csrf(self):
        body = self.get("/api/plan/thisweek", scenario="Baseline", window=4)
        group = next(g for g in body["groups"] if g["rows"])
        item = group["rows"][0]["Item_ID"]
        mark = {"scenario": "Baseline", "group": group["group"], "item": item, "done": True}
        self.assertEqual(self.client.post("/api/plan/thisweek/done", json=mark).status_code, 403)
        self.client.post("/api/plan/thisweek/done", json=mark, headers=self.headers)
        after = next(g for g in self.get("/api/plan/thisweek", scenario="Baseline", window=4)["groups"]
                     if g["group"] == group["group"])
        self.assertTrue(after["rows"][0]["Done"])
        self.assertEqual(after["open"], group["open"] - 1)
        other = next(g for g in self.get("/api/plan/thisweek", scenario="Demand_Surge", window=4)["groups"]
                     if g["group"] == group["group"])
        self.assertFalse(any(r["Done"] and r["Item_ID"] == item for r in other["rows"]))   # scoped to the scenario
        self.client.post("/api/plan/thisweek/done", json={**mark, "done": False}, headers=self.headers)
        self.assertFalse(next(g for g in self.get("/api/plan/thisweek", scenario="Baseline", window=4)["groups"]
                              if g["group"] == group["group"])["rows"][0]["Done"])

    # ------------------------------------------------------------ Risks

    def test_product_risk_list_matches_engine(self):
        body = self.get("/api/plan/risks", scenario="Combined_Stress")
        ranking = product_risk_ranking(self.plan.outputs["allocation"])
        current = ranking[ranking.Scenario.eq("Combined_Stress")]
        self.assertEqual([r["Product Card Id"] for r in body["products"]], current["Product Card Id"].astype(str).tolist())
        self.assertEqual([r["Risk_Category"] for r in body["products"]], current.Risk_Category.tolist())
        self.assertIn("product_changes", body["scenario_risk"])
        self.assertTrue(body["thresholds"]["is_default"])
        self.assertNotIn("product_changes", self.get("/api/plan/risks", scenario="Baseline")["scenario_risk"])

    def test_custom_thresholds_change_classification_only(self):
        values = {**THRESHOLD_DEFAULTS, "at_risk_fulfillment_below": 90, "at_risk_unfulfilled_above": 1e9,
                  "at_risk_ending_backlog_above": 1e9}
        self.assertEqual(self.client.post("/api/plan/risk-thresholds", json={"values": values},
                                          headers=self.headers).status_code, 200)
        try:
            body = self.get("/api/plan/risks", scenario="Combined_Stress")
            self.assertFalse(body["thresholds"]["is_default"])
            expected = product_risk_ranking(self.plan.outputs["allocation"], RiskThresholds(
                at_risk_fulfillment_below=0.9, at_risk_unfulfilled_above=1e9, at_risk_ending_backlog_above=1e9))
            current = expected[expected.Scenario.eq("Combined_Stress")]
            self.assertEqual([r["Risk_Category"] for r in body["products"]], current.Risk_Category.tolist())
            self.assertTrue(self.get("/api/plan/overview", scenario="Combined_Stress")["custom_thresholds"])
            bad = {**THRESHOLD_DEFAULTS, "watch_coverage_below": 150}
            self.assertEqual(self.client.post("/api/plan/risk-thresholds", json={"values": bad},
                                              headers=self.headers).status_code, 422)
        finally:
            self.client.post("/api/plan/risk-thresholds", json={"reset": True}, headers=self.headers)
        self.assertTrue(self.get("/api/plan/risks", scenario="Combined_Stress")["thresholds"]["is_default"])

    def test_product_dashboard(self):
        body = self.get("/api/plan/risks/product", scenario="Combined_Stress", product="1002")
        allocation = self.plan.outputs["allocation"]
        rows = allocation[allocation.Scenario.eq("Combined_Stress") & allocation["Product Card Id"].astype(str).eq("1002")]
        self.assertAlmostEqual(sum(r["Scenario_Qualified_Demand"] for r in body["series"]),
                               float(rows.Scenario_Qualified_Demand.sum()), places=6)
        backlog = next(c for c in body["cards"] if c["metric"] == "Ending_Backlog")
        self.assertIsNotNone(backlog["change"])
        self.assertEqual(len(body["scenarios"]), 4)
        self.assertEqual(self.client.get("/api/plan/risks/product",
                                         params={"scenario": "Baseline", "product": "nope"}).status_code, 404)

    def test_plant_view_and_lines(self):
        body = self.get("/api/plan/risks/plant", scenario="Baseline", plant="P1")
        pools = self.plan.outputs["pools"]
        rows = pools[pools.Scenario.eq("Baseline") & pools.Plant_ID.astype(str).eq("P1")]
        self.assertEqual(body["short"]["n"], int((rows.Unmet_Workload > 1e-9).sum()))
        self.assertIsNotNone(body["lines"])
        lines = self.plan.extra["line_results"]
        p1 = lines[lines.Scenario.eq("Baseline") & lines.Plant_ID.eq("P1")]
        self.assertAlmostEqual(sum(r["Production_Hours"] for r in body["lines"]["summary"]),
                               float(p1.Production_Hours.sum()), places=6)
        self.assertEqual(len(body["lines"]["weekly"]), len(p1))

    def test_investigation_entry_resolution_and_evidence(self):
        default = self.get("/api/plan/investigation", scenario="Baseline")
        self.assertEqual(default["selection"]["plant"], "P1")   # most constrained plant first
        by_product = self.get("/api/plan/investigation", scenario="Baseline", product="1001")
        self.assertEqual(by_product["selection"]["product"], "1001")
        self.assertEqual(by_product["selection"]["week"], "2017-02-05")   # its first problem week
        self.assertTrue(next(w for w in by_product["options"]["weeks"] if w["week"] == "2017-02-05")["problem"])
        self.assertTrue(by_product["verdict"]["messages"])
        sel = default["selection"]
        full = self.get("/api/plan/investigation", scenario="Baseline", plant=sel["plant"], product=sel["product"],
                        week=sel["week"], evidence="true")
        names = [e["name"] for e in full["evidence"]]
        self.assertIn("shared_capacity", names)
        csv = self.client.get("/api/plan/investigation/shared_capacity.csv",
                              params={"scenario": "Baseline", "plant": sel["plant"], "product": sel["product"], "week": sel["week"]})
        self.assertEqual(csv.status_code, 200)
        self.assertTrue(csv.text.startswith("Investigation_Run_ID,"))
        self.assertEqual(self.client.get("/api/plan/investigation/nope.csv", params={"scenario": "Baseline"}).status_code, 404)
        self.assertEqual(self.client.get("/api/plan/investigation", params={"scenario": "Baseline", "week": "bad"}).status_code, 422)

    # ------------------------------------------------------------ Materials

    def test_materials_page_and_supplier_filter(self):
        body = self.get("/api/plan/materials", scenario="Combined_Stress")
        self.assertTrue(body["available"])
        kpis = self.plan.extra["line_material_kpis"]
        row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == "Combined_Stress")].iloc[0]
        self.assertEqual(body["kpis"]["Planned_PO_Count"], int(row.Planned_PO_Count))
        self.assertEqual(len(body["planned"]), int(row.Planned_PO_Count))
        self.assertEqual(len(body["past_due"]), int(row.Past_Due_Release_Count))
        self.assertIsNotNone(body["timeline"])
        supplier = body["shortages"][0]["Supplier"]
        filtered = self.get("/api/plan/materials", scenario="Combined_Stress", supplier=supplier)
        self.assertTrue(all(r["Supplier"] == supplier for r in filtered["shortages"] + filtered["expedite"] + filtered["coverage"]))
        self.assertEqual([r["Supplier"] for r in filtered["supplier_overview"]], [supplier])
        self.assertTrue(all(r["Supplier"] == supplier for r in filtered["order_schedule"]))
        self.assertEqual(self.client.get("/api/plan/materials", params={"scenario": "Baseline", "supplier": "Nobody"}).status_code, 404)
        key = body["keys"][-1]
        chosen = self.get("/api/plan/materials", scenario="Combined_Stress", plant=key["plant"], material=key["material"])
        self.assertEqual((chosen["timeline"]["plant"], chosen["timeline"]["material"]), (key["plant"], key["material"]))

    def test_materials_time_range_and_w3_0_columns(self):
        """W3-0: the supplier overview follows the time range; planned POs show the MOQ / lot-size extra."""
        default = self.get("/api/plan/materials", scenario="Combined_Stress")
        self.assertEqual((default["range"]["span"], len(default["range"]["weeks"])), (1, 1))  # Owner: one week by default
        whole = self.get("/api/plan/materials", scenario="Combined_Stress", span=0)
        first = self.get("/api/plan/materials", scenario="Combined_Stress", span=1)
        self.assertEqual(first["range"]["weeks"], [first["range"]["start"]])
        total = lambda body: sum(r["PO_Count"] for r in body["supplier_overview"])
        self.assertEqual(total(whole), len(whole["planned"]))
        self.assertLessEqual(total(first), total(default))
        self.assertEqual(total(first), sum(1 for r in whole["planned"] if r["Release_Week"] <= first["range"]["end"]))
        self.assertEqual(sum(r["PO_Count"] for r in whole["order_schedule"]), len(whole["planned"]))
        self.assertEqual(whole["supplier_overview"][0]["Status"], "URGENT")
        for row in whole["planned"]:
            self.assertAlmostEqual(row["Extra_Order_Qty"], row["Planned_PO_Qty"] - row["Net_Requirement_Qty"], places=6)
            self.assertGreaterEqual(row["Extra_Order_Qty"], -1e-6)
        self.assertTrue(all("PO_Qty" in r for r in whole["expedite"]))
        affected = whole["kpis"]["Material_Affected_Products"]
        allocation = self.plan.outputs["allocation"]
        rows = allocation[allocation.Scenario.eq("Combined_Stress") & allocation.Binding_Constraint.eq("MATERIAL")
                          & (allocation.Unmet_Production_Qty > 1e-6)]
        self.assertEqual(affected, rows["Product Card Id"].nunique())
        self.assertEqual(self.get("/api/plan/overview", scenario="Combined_Stress")["enterprise_kpis"]["Material_Affected_Products"], affected)
        self.assertEqual(self.client.get("/api/plan/materials", params={"scenario": "Baseline", "span": 3}).status_code, 422)

    def test_add_pull_in_to_countermeasures(self):
        body = self.get("/api/plan/materials", scenario="Baseline")
        pull = next(r for r in body["expedite"] if r["Action"] == "PULL_IN")
        request = {"scenario": "Baseline", "po_id": pull["PO_ID"], "week": pull["Shortage_Week"]}
        self.assertEqual(self.client.post("/api/plan/countermeasures/pull-in", json=request).status_code, 403)
        added = self.client.post("/api/plan/countermeasures/pull-in", json=request, headers=self.headers).json()
        self.assertEqual(added["base"], "Baseline")
        self.assertIn({"PO_ID": pull["PO_ID"], "New_Week": pull["Shortage_Week"]}, added["levers"]["PO_Arrival_Changes"])
        again = self.client.post("/api/plan/countermeasures/pull-in", json=request, headers=self.headers).json()
        self.assertEqual(again["count"], added["count"])   # the same PO is replaced, not added twice
        wrong = {**request, "po_id": "PO-NOPE"}
        self.assertEqual(self.client.post("/api/plan/countermeasures/pull-in", json=wrong, headers=self.headers).status_code, 404)
        self.assertEqual(self.get("/api/plan/countermeasures")["set"]["count"], again["count"])


if __name__ == "__main__":
    unittest.main()
