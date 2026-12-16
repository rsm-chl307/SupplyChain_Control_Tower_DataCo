"""W3 Data page and user guide endpoints (web SCOPE W3)."""
from __future__ import annotations

import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app
from api.settings import Settings

DEMO = Path(__file__).resolve().parents[2] / "examples" / "planning" / "synthetic_demo"


class DataPageTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(Settings(session_secret=b"k" * 32)))
        self.headers = {"X-CSRF-Token": self.client.get("/api/session").json()["csrf_token"]}

    def put(self, dataset: str, content: bytes, name: str = "file.csv"):
        return self.client.put(f"/api/data/uploads/{dataset}", params={"name": name}, content=content,
                               headers={**self.headers, "Content-Type": "text/csv"})

    def upload_demo(self) -> dict:
        import json
        config = json.loads((DEMO / "config.json").read_text())
        for dataset in config["files"]:
            if dataset == "external_receipts":  # header only in the demo: refused like Streamlit's preview
                continue
            entry = config["files"][dataset]
            path = entry if isinstance(entry, str) else entry["path"]
            self.assertEqual(self.put(dataset, (DEMO / path).read_bytes(), path).status_code, 200, dataset)
        return config

    def form(self, config: dict, **extra) -> dict:
        mappings = {}
        uploads = {u["dataset"]: u for u in self.client.get("/api/data/schema").json()["uploads"]}
        for dataset, upload in uploads.items():
            mappings[dataset] = {field: column for field, column in upload["suggested"].items() if column}
            if dataset == "demand":
                mappings[dataset] = {k: v for k, v in mappings[dataset].items()
                                     if k in ("Product_ID", "Order_Line_ID", "Date", "Quantity", "Status", "Plant_ID",
                                              "Quantity_Unit")}
        form = {"demand_format": "ORDER_LINES", "mappings": mappings, "start_week": config["planning_start_week"],
                "end_week": config["planning_end_week"], "assumption_version": "web-test", "source_is_complete": True,
                "status_eligibility": config["status_eligibility"],
                "disrupted_plants": ["P1"], "assumptions": {"zero_backlog": True, "no_receipts": True}}
        form.update(extra)
        return form

    def test_schema_templates_and_guide(self):
        schema = self.client.get("/api/data/schema").json()
        ids = [d["id"] for d in schema["datasets"]]
        self.assertEqual(len(ids), 18)  # 9 core + optional priorities + 8 line/material
        self.assertEqual(sum(d["group"] == "enterprise" for d in schema["datasets"]), 8)
        self.assertEqual(schema["uploads"], [])
        demand = next(d for d in schema["datasets"] if d["id"] == "demand")
        self.assertEqual(demand["required"], ["Product_ID", "Week", "Demand_Qty"])
        orders = self.client.get("/api/data/schema", params={"demand_format": "ORDER_LINES"}).json()
        self.assertIn("Order_Line_ID", next(d for d in orders["datasets"] if d["id"] == "demand")["required"])
        template = self.client.get("/api/data/templates/products")
        self.assertEqual(template.status_code, 200)
        self.assertTrue(template.text.startswith("Product_ID"))
        self.assertEqual(self.client.get("/api/data/templates/priorities").status_code, 404)
        self.assertEqual(self.client.get("/api/data/templates/..%2Fconfig").status_code, 404)
        for locale in ("zh-TW", "en"):
            guide = self.client.get("/api/guide", params={"locale": locale}).json()
            self.assertEqual(len(guide["sections"]), 9)
            self.assertTrue(all(s["subsections"] for s in guide["sections"]))
        self.assertEqual(self.client.get("/api/guide", params={"locale": "fr"}).status_code, 422)

    def test_upload_refusals(self):
        self.assertEqual(self.client.put("/api/data/uploads/products", content=b"a\n1\n").status_code, 403)
        self.assertEqual(self.put("nope", b"a\n1\n").json()["detail"]["code"], "DATA_DATASET_UNKNOWN")
        empty = self.put("products", b"Product_ID,Product_Name\n")
        self.assertEqual(empty.json()["detail"]["code"], "DATA_CSV_INVALID")
        self.assertIn("no data rows", empty.json()["detail"]["params"]["message"])
        big = self.put("products", b"x" * (10 * 1024 * 1024 + 1))
        self.assertEqual(big.status_code, 413)
        ok = self.put("products", b"sku,title\n1,Shoe\n", "../../evil.csv")
        self.assertEqual(ok.json()["name"], "evil.csv")
        self.assertEqual(ok.json()["suggested"]["Product_ID"], "sku")
        self.assertEqual(ok.json()["suggested"]["Product_Name"], "title")
        removed = self.client.delete("/api/data/uploads/products", headers=self.headers).json()
        self.assertEqual(removed["uploads"], [])

    def test_blocked_then_ready_and_run(self):
        blocked = self.client.post("/api/data/check", json={"start_week": "2026-01-04", "end_week": "2026-01-04"},
                                   headers=self.headers).json()["report"]
        self.assertEqual(blocked["Status"], "BLOCKED")
        self.assertIn("Upload the required Products CSV.", blocked["Errors"])
        config = self.upload_demo()
        inspected = self.client.post("/api/data/inspect", json={"demand_format": "ORDER_LINES",
                                     "mappings": self.form(config)["mappings"]}, headers=self.headers).json()
        self.assertEqual(inspected["status_values"], sorted(config["status_eligibility"]))
        unclassified = self.client.post("/api/data/check", json=self.form(config, status_eligibility={}),
                                        headers=self.headers).json()["report"]
        self.assertIn("Map and classify every source order status before validating order-line demand.",
                      unclassified["Errors"])
        self.assertEqual(inspected["plants"], ["P1"])
        self.assertEqual(inspected["horizon"][0], config["planning_start_week"])
        not_sunday = self.client.post("/api/data/check", json=self.form(config, start_week="2026-01-05"),
                                      headers=self.headers).json()["report"]
        self.assertIn("Planning horizon dates must be Sundays (week-ending dates).", not_sunday["Errors"])
        ready = self.client.post("/api/data/check", json=self.form(config), headers=self.headers).json()["report"]
        self.assertEqual(ready["Status"], "READY", ready.get("Errors"))
        refused = self.client.post("/api/data/run", json=self.form(config, start_week="x"), headers=self.headers)
        self.assertEqual(refused.status_code, 422)
        self.assertEqual(refused.json()["detail"]["code"], "DATA_BLOCKED")
        started = self.client.post("/api/data/run", json=self.form(config), headers=self.headers).json()
        job = started["job"]
        for _ in range(300):
            job = self.client.get(f"/api/jobs/{job['id']}").json()
            if job["status"] in ("done", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual(job["status"], "done", job)
        plan = self.client.get("/api/plan").json()
        self.assertEqual(plan["data_mode"], "USER_DATA")
        run = self.client.get("/api/data/run").json()
        self.assertEqual(run["assumption_version"], "web-test")
        self.assertEqual(run["downloads"], ["performance_result.csv", "allocation_result.csv", "run_manifest.json"])
        kpis = self.client.get("/api/data/outputs/performance_result.csv")
        self.assertEqual(kpis.status_code, 200)
        self.assertIn("Scenario", kpis.text.splitlines()[0])
        self.assertEqual(self.client.get("/api/data/outputs/config.json").status_code, 404)

    def test_downloads_need_a_plan_and_small_demo_loads(self):
        self.assertEqual(self.client.get("/api/data/outputs/run_manifest.json").status_code, 409)
        self.assertEqual(self.client.get("/api/data/run").json(), {"loaded": False})
        job = self.client.post("/api/plan/demo", params={"which": "small"}, headers=self.headers).json()
        for _ in range(300):
            job = self.client.get(f"/api/jobs/{job['id']}").json()
            if job["status"] in ("done", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual(job["status"], "done", job)
        plan = self.client.get("/api/plan").json()
        self.assertEqual(plan["data_mode"], "SYNTHETIC_DEMO")
        self.assertIn("2017-01-22", str(plan["horizon"]))  # the small demo: three weeks to 2017-01-22
        self.assertEqual(self.client.post("/api/plan/demo", params={"which": "other"}, headers=self.headers).status_code, 422)


if __name__ == "__main__":
    unittest.main()
