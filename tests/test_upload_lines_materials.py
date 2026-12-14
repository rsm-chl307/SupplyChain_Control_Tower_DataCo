"""Planner/buyer SCOPE WP-1: line and material files go through the upload form.

The demo v2 files are uploaded as a user would, validated, planned, and the
Materials page and the Lines view appear. Uploading without line files works as before
(covered by tests/test_dashboard_upload_workflow.py).
"""
from datetime import date
from pathlib import Path
import os
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from tests.ui_nav import go

ROOT = Path(__file__).resolve().parents[1]
DEMO_V2 = ROOT / "examples" / "planning" / "synthetic_enterprise"
APP = str(ROOT / "dashboard" / "scenario_planning_app.py")
CORE = ("products", "plants", "product_plant_mapping", "demand", "initial_inventory", "external_receipts")
ENTERPRISE = ("lines", "line_calendar", "line_products", "changeovers",
              "materials", "bom", "material_inventory", "open_purchase_orders")


class LineMaterialUploadErrorTests(unittest.TestCase):
    """The file-grouping rule shown before validation (pure function)."""

    def setUp(self):
        from dashboard import scenario_planning_app as app
        self.errors = app._line_material_upload_errors

    def test_no_enterprise_files_no_errors(self):
        self.assertEqual(self.errors({"products": object()}), [])

    def test_materials_without_lines_are_blocked(self):
        errors = self.errors({name: object() for name in ("materials", "bom", "material_inventory")})
        self.assertTrue(any("need the Production lines file" in error for error in errors))

    def test_lines_need_line_products_and_changeovers(self):
        errors = self.errors({"lines": object()})
        self.assertEqual(len(errors), 2)

    def test_complete_set_has_no_errors(self):
        self.assertEqual(self.errors({name: object() for name in ENTERPRISE}), [])

    def test_material_group_must_be_complete(self):
        uploads = {name: object() for name in ("lines", "line_products", "changeovers", "materials")}
        errors = self.errors(uploads)
        self.assertEqual(len(errors), 2)  # bom and material inventory missing


class UploadLinesAndMaterialsTests(unittest.TestCase):
    def setUp(self):
        for target, value in (("dashboard.i18n.DEFAULT_LOCALE", "en"),):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        env = patch.dict(os.environ, {"CONTROL_TOWER_AUTOLOAD_DEMO": "0"})
        env.start()
        self.addCleanup(env.stop)
        self.app = AppTest.from_file(APP, default_timeout=240)
        self.app.session_state["ui_locale"] = "en"
        self.app.run()
        go(self.app, "data")

    def _upload(self, names):
        uploaders = self.app.get("file_uploader")
        for name in names:
            uploader = next(item for item in uploaders if item.key == f"upload_widget_{name}")
            uploader.set_value((f"{name}.csv", (DEMO_V2 / f"{name}.csv").read_bytes(), "text/csv"))
        self.app.run()

    def _uploader(self, name):
        return next(item for item in self.app.get("file_uploader") if item.key == f"upload_widget_{name}")

    def test_lines_disable_capacity_factor_uploads_and_options(self):
        self.assertFalse(self._uploader("weekly_capacity").disabled)
        self._upload(["lines"])
        self.assertFalse(self.app.exception)
        self.assertTrue(self._uploader("weekly_capacity").disabled)
        self.assertTrue(self._uploader("workload_factors").disabled)
        self.assertTrue(self.app.checkbox(key="upload_use_factor").disabled)
        self.assertTrue(self.app.checkbox(key="upload_calibrate_capacity").disabled)
        self.assertTrue(any("capacity is taken from line hours" in item.value for item in self.app.caption))

    def test_demo_v2_upload_validates_runs_and_shows_materials_and_lines(self):
        app = self.app
        app.radio(key="upload_demand_format").set_value("ORDER_LINES").run()
        self._upload([*CORE, *ENTERPRISE])
        self.assertFalse(app.exception)
        for index, status in enumerate(["CANCELED", "COMPLETE", "SUSPECTED_FRAUD"]):
            app.selectbox(key=f"eligibility_{index}_{status}").set_value("Qualified" if status == "COMPLETE" else "Excluded")
        app.checkbox(key="upload_ui_user_csv_upload_workflow_checkbox_45").check()
        for widget in app.get("date_input"):
            if widget.key.startswith("upload_start_week_"):
                widget.set_value(date(2017, 1, 8))
            if widget.key.startswith("upload_end_week_"):
                widget.set_value(date(2017, 4, 23))
        app.button(key="FormSubmitter:user_csv_planning_form-Validate and run planning").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error, [item.value for item in app.error])
        self.assertTrue(any("completed and published" in item.value for item in app.success))
        manifest = (Path(app.session_state["sequential_run_dir"]) / "run_manifest.json").read_text()
        self.assertIn("planned_purchase_orders", manifest)
        self.assertIn('"Data_Mode": "USER_DATA"', manifest)

        go(app, "materials")
        self.assertFalse(app.exception)
        self.assertFalse(any("has no material data" in item.value for item in app.info))
        self.assertTrue(any("Planned purchase orders" in str(item.value) for item in app.markdown))

        go(app, "risks")
        self.assertFalse(app.exception)
        self.assertTrue(any("production lines" in str(item.value) for item in app.markdown))


if __name__ == "__main__":
    unittest.main()
