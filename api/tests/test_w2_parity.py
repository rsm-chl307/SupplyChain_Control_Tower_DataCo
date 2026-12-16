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
from api.views import data as data_view
from api.views import guide as guide_view
from api.views import materials, overview, risks, thisweek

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
            weeks = sorted(pd.to_datetime(self.plan.outputs["allocation"].Order_Date).unique())
            for span in buyer_views.RANGE_CHOICES:   # W3-0 supplier overview and order schedule
                end = buyer_views.range_end(weeks, span)
                self.assertEqual(materials.range_end(weeks, span), end)
                pd.testing.assert_frame_equal(materials.supplier_overview(extra, suggestions, scenario, end),
                                              buyer_views.supplier_overview(extra, suggestions, scenario, end))
                pd.testing.assert_frame_equal(materials.order_schedule(extra, scenario, end),
                                              buyer_views.order_schedule(extra, scenario, end))
            self.assertEqual(overview.material_affected_products(self.plan.outputs["allocation"], scenario),
                             enterprise_views.material_affected_products(self.plan.outputs["allocation"], scenario))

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

    def test_countermeasure_logic(self):
        """W3: attach, the limit pre-checks and the comparison match dashboard/countermeasure_views."""
        from api.plan import run_config
        from api.views import countermeasures
        from dashboard import countermeasure_views
        extra, outputs = self.plan.extra, self.plan.outputs
        weeks = sorted(pd.to_datetime(outputs["allocation"].Order_Date).unique())
        for line in sorted(extra["line_results"].Line_ID.unique())[:3]:
            for week in weeks[:3]:
                self.assertEqual(countermeasures.line_hours_limit(extra["line_results"], "Combined_Stress", line, week),
                                 countermeasure_views.line_hours_limit(extra["line_results"], "Combined_Stress", line, week))
        for plant in sorted(outputs["pools"].Plant_ID.unique()):
            self.assertEqual(countermeasures.plant_capacity_limit(outputs["pools"], "Baseline", plant, weeks[0]),
                             countermeasure_views.plant_capacity_limit(outputs["pools"], "Baseline", plant, weeks[0]))
        cm = {"base": "Combined_Stress", "levers": {"Extra_Line_Hours": [{"Line_ID": "P1-FW1", "Week": "2017-01-15", "Hours": 8.0}],
                                                    "Extra_Plant_Capacity": [], "PO_Arrival_Changes": [],
                                                    "Priority_Changes": [{"Product_ID": "1010", "Planning_Priority": 3}]}}
        config = countermeasures.attach(self.plan.source["config"], cm)
        self.assertEqual(config, countermeasure_views.attach(self.plan.source["config"], cm))
        with tempfile.TemporaryDirectory() as root:
            plan = run_config(config, Path(self.plan.source["inputs_dir"]), Path(root), self.plan.source)
            run = {"outputs": plan.outputs, "extra": plan.extra}
            pd.testing.assert_frame_equal(countermeasures.comparison(plan.outputs, plan.extra, "Combined_Stress"),
                                          countermeasure_views.comparison(run, "Combined_Stress"))


class W3Parity(unittest.TestCase):
    """W3: the Data page copies and the guide parsing match the Streamlit originals."""

    def test_guide_sections(self):
        from dashboard.user_guide.guide_content import load_sections
        from dashboard.user_guide.guide_navigation import navigation
        for locale in ("zh-TW", "en"):
            web = guide_view.load_sections(locale)
            streamlit = load_sections(locale)
            self.assertEqual([(s["id"], s["title"]) for s in web], list(navigation(locale)))
            self.assertEqual([(s["id"], s["title"], s["introduction"], [(x["title"], x["markdown"]) for x in s["subsections"]])
                              for s in web],
                             [(s.section_id, s.title, s.introduction, [(x.title, x.markdown) for x in s.subsections])
                              for s in streamlit])

    def test_data_page_constants_and_helpers(self):
        self.assertEqual(data_view.CSV_INPUT_SCHEMAS, app.CSV_INPUT_SCHEMAS)
        self.assertEqual(data_view.CSV_FIELD_ALIASES, app.CSV_FIELD_ALIASES)
        self.assertEqual(data_view.ENTERPRISE_DATASETS, app.ENTERPRISE_DATASETS)
        self.assertEqual(data_view.REPLACED_BY_LINES, app.REPLACED_BY_LINES)
        for format_ in ("WEEKLY", "ORDER_LINES"):
            for dataset in app.CSV_INPUT_SCHEMAS:
                self.assertEqual(data_view.upload_columns(dataset, format_), app._upload_columns(dataset, format_))
        columns = ["SKU", "Title", "site", "week_ending", "units", "Order Status"]
        for field in app.CSV_FIELD_ALIASES:
            self.assertEqual(data_view.suggested_column(field, columns), app._suggested_column(field, columns))
        preview = pd.DataFrame({"Date": ["2017-01-02", "2017-01-20", "bad"]})
        for format_, mapping in (("ORDER_LINES", {"Date": "Date"}), ("WEEKLY", {})):
            self.assertEqual(data_view.suggested_horizon(preview, mapping, format_),
                             app._suggested_horizon(preview, mapping, format_))
        for present in ({}, {"lines": 1}, {"materials": 1}, {"lines": 1, "line_products": 1, "changeovers": 1, "bom": 1}):
            self.assertEqual(data_view.line_material_upload_errors(present), app._line_material_upload_errors(present))

    def test_upload_config(self):
        from datetime import date
        assumptions = {"quantity_unit": "pcs", "use_priority": True, "planning_priority": 2, "use_factor": True,
                       "uniform_factor": 1.5, "workload_unit": "EqWU", "zero_inventory": True, "zero_backlog": False,
                       "no_receipts": True, "capacity_calibration": True, "target_utilization": 0.8}
        uploads = {d: (object() if d in ("products", "plants", "product_plant_mapping", "demand") else None)
                   for d in app.CSV_INPUT_SCHEMAS}
        mappings = {"products": {"Product_ID": "sku", "Product_Name": "title"}, "plants": {"Plant_ID": "site"},
                    "product_plant_mapping": {"Product_ID": "sku"}, "demand": {"Product_ID": "sku", "Week": "w", "Demand_Qty": "q"}}
        kwargs = dict(uploads=uploads, mappings=mappings, demand_format="WEEKLY", status_eligibility={},
                      already_qualified=True, source_is_complete=False, quantity_step=0.0, assumption_version="v1",
                      start_week=date(2017, 1, 8), end_week=date(2017, 1, 29), interpretation="USER_PROVIDED_PLAN",
                      surge_pct=10.0, disruption_pct=20.0, disrupted_plants=["P1"], lost_sales_pct=0.0, assumptions=assumptions)
        self.assertEqual(data_view.build_upload_config(**kwargs, provenance={}), app._build_upload_config(**kwargs))


if __name__ == "__main__":
    unittest.main()
