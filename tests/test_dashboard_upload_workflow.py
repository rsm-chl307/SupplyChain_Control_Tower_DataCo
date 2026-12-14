"""Streamlit acceptance checks for uploaded CSV readiness and planning runs."""

from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from tests.ui_nav import go


ROOT = Path(__file__).resolve().parents[1]
USER_EXAMPLE = ROOT / "examples" / "planning" / "user_data"
APP = ROOT / "dashboard" / "scenario_planning_app.py"


class DashboardUploadWorkflowTests(unittest.TestCase):
    def setUp(self):
        # The default UI language is zh-TW since 2026-12-03; these checks use the English texts
        # (form submit keys are derived from button labels). Patching the default also keeps
        # AppTest's own format_func calls, made outside a script run, in English.
        patcher = patch("dashboard.i18n.DEFAULT_LOCALE", "en")
        patcher.start()
        self.addCleanup(patcher.stop)

    def app_with_user_example(self):
        app = AppTest.from_file(str(APP), default_timeout=60)
        app.session_state["ui_locale"] = "en"
        app.run()
        go(app, "data")   # UI/UX U1: uploads live on the Data page
        filenames = {
            "products": "products.csv",
            "plants": "plants.csv",
            "product_plant_mapping": "mapping.csv",
            "demand": "demand.csv",
            "weekly_capacity": "capacity.csv",
            "workload_factors": "factors.csv",
            "initial_inventory": "initial_inventory.csv",
            "opening_backlog": "opening_backlog.csv",
            "external_receipts": "receipts.csv",
        }
        uploaders = app.get("file_uploader")
        for dataset, filename in filenames.items():
            uploader = next(item for item in uploaders if item.key == f"upload_widget_{dataset}")
            uploader.set_value((filename, (USER_EXAMPLE / filename).read_bytes(), "text/csv"))
        app.run()
        app.selectbox(key="eligibility_0_RELEASED").set_value("Qualified")
        return app

    def test_uploads_mappings_and_scenario_settings_survive_model_switch(self):
        app = self.app_with_user_example()
        app.number_input(key="upload_surge_pct").set_value(17.0).run()

        app.selectbox(key="ui_planning_model").set_value("Legacy independent weeks").run()
        app.selectbox(key="ui_planning_model").set_value("Sequential workload").run()

        self.assertFalse(app.exception)
        self.assertTrue(any("Retained upload: products.csv" in item.value for item in app.caption))
        self.assertEqual(app.number_input(key="upload_surge_pct").value, 17.0)
        self.assertEqual(app.selectbox(key="map_products_Product_ID_products.csv").value, "sku")
        self.assertEqual(app.selectbox(key="eligibility_0_RELEASED").value, "Qualified")

        app.button(key="FormSubmitter:user_csv_planning_form-Validate inputs").click().run()
        self.assertTrue(any("Data readiness: READY" in item.value for item in app.success))

    def test_uploaded_user_data_validates_runs_and_loads_published_outputs(self):
        app = self.app_with_user_example()
        app.button(key="FormSubmitter:user_csv_planning_form-Validate and run planning").click().run()

        self.assertFalse(app.exception)
        # UI/UX U1: planning runs only when readiness is READY; after the run the page reruns
        # and shows the one-time completion message with the new active run.
        self.assertFalse(app.error)
        self.assertTrue(any("completed and published" in item.value for item in app.success))
        self.assertTrue(any("Active results:" in item.value for item in app.caption))
        self.assertIn("Download KPI results", [item.label for item in app.get("download_button")])
        self.assertIn("Download allocation detail", [item.label for item in app.get("download_button")])
        go(app, "risks")   # The published run is active on every page
        self.assertTrue(any("Product Risk" in item.label for item in app.get("tab")))
        self.assertIn("Root Cause Investigation", [item.label for item in app.get("tab")])
        app.button(key="investigate_plant").click().run()
        self.assertEqual(app.session_state["risk_tabs"], "Root Cause Investigation")
        app.selectbox(key="investigation_week").select_index(1).run()
        app.toggle(key="investigation_show_evidence").set_value(True).run()
        self.assertFalse(app.exception)
        # Since 2026-12-14 (live adjustment panel) uploaded files stay available for the session,
        # so the evidence can still read the original source rows.
        statuses = [item.value for item in app.dataframe if "Source_Status" in item.value]
        self.assertTrue(statuses)
        self.assertFalse(any("original source file is missing" in str(frame) for frame in statuses))

    def test_duplicate_column_mapping_is_reported_and_blocks_execution(self):
        app = self.app_with_user_example()
        app.selectbox(key="map_products_Product_ID_products.csv").set_value("title")
        app.button(key="FormSubmitter:user_csv_planning_form-Validate inputs").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("BLOCKED" in item.value for item in app.error))
        self.assertTrue(any("mapped more than once" in item.value for item in app.markdown))
        self.assertFalse(any("Planning run completed" in item.value for item in app.success))


if __name__ == "__main__":
    unittest.main()
