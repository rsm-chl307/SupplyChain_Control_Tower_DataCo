"""Offline Stage 5 product integration checks; no network or credentials."""
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dashboard import copilot_view
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.cloud_access import password_verifier
from src.synthetic_context import SyntheticHarness


APP = "dashboard/scenario_planning_app.py"
PASSWORD = "offline-stage5-test-only"
SUBMIT = "FormSubmitter:copilot_ai_access-Unlock AI preview"


class Stage5RoleContextUITests(unittest.TestCase):
    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        salt = bytes(range(32))
        settings = {"AI_ACCESS_SALT_HEX": salt.hex(),
                    "AI_ACCESS_SCRYPT_HEX": password_verifier(PASSWORD, salt).hex()}
        setting_patch = patch.object(copilot_view, "ai_settings", return_value=settings)
        setting_patch.start()
        self.addCleanup(setting_patch.stop)
        self.app = AppTest.from_file(APP, default_timeout=60)
        # UI redesign: the Copilot panel is part of the Overview start page (Owner decision 2026-12-03;
        # no separate Copilot page) and zh-TW is the default language; these checks use English labels.
        self.app.session_state["ui_locale"] = "en"
        self.app.run()
        self.assertEqual(self.app.button_group(key="ui_workspace").value, "overview")

    def authenticate(self):
        self.app.text_input(key="copilot_ai_password").set_value(PASSWORD)
        self.app.button(key=SUBMIT).click().run()
        self.assertFalse(self.app.exception)

    def prepare(self):
        self.authenticate()
        self.app.button(key="copilot_start").click().run()
        self.app.button(key="copilot_prepare").click().run()
        self.assertFalse(self.app.exception)

    def test_role_selection_is_behind_existing_access_gate(self):
        self.assertFalse(any(box.key == "copilot_tool_role" for box in self.app.selectbox))
        self.authenticate()
        self.assertEqual(self.app.button_group(key="copilot_tool_role").value, "PLANNER")
        self.app.button_group(key="copilot_tool_role").set_value("BUYER").run()
        self.assertEqual(self.app.session_state["_copilot_tool_role"], "BUYER")

    def test_role_context_and_access_expiry_clear_tool_state(self):
        self.prepare()
        self.app.session_state["copilot_tool_result"] = "old-result"
        self.app.session_state["copilot_tool_context_id"] = "old-context"
        self.app.button_group(key="copilot_tool_role").set_value("BUYER").run()
        self.assertNotIn("copilot_tool_result", self.app.session_state)
        self.app.session_state["copilot_tool_result"] = "old-result"
        self.app.selectbox(key="copilot_synthetic_scenario").set_value("Demand_Surge").run()
        self.assertNotIn("copilot_tool_result", self.app.session_state)
        self.app.session_state["copilot_tool_result"] = "old-result"
        self.app.session_state["_ai_access_until"] = 0
        self.app.run()
        self.assertNotIn("copilot_tool_result", self.app.session_state)
        self.assertFalse(any(box.key == "copilot_tool_role" for box in self.app.selectbox))

    def test_foreign_run_brief_is_rejected(self):
        self.prepare()
        other = SyntheticHarness()
        self.addCleanup(other.close)
        outcome = prepare_brief(other, other.issue("Demand_Surge"))
        self.assertEqual(outcome.status, "VALIDATED")
        self.app.session_state["copilot_outcome"] = outcome
        self.app.session_state["copilot_tool_result"] = "old-result"
        self.app.run()
        self.assertNotIn("copilot_tool_result", self.app.session_state)
        # Label rewritten in plain language (875150a); same blocked state.
        self.assertTrue(any("data check failed" in item.value for item in self.app.error))

    def test_planner_tool_result_is_source_backed_and_question_bound(self):
        self.prepare()
        self.app.text_area(key="copilot_question").set_value("Compare capacity and service")
        self.app.button(key="copilot_tool_preview").click().run()
        self.assertFalse(self.app.exception)
        answer = self.app.session_state["copilot_tool_result"]
        self.assertEqual(len(answer.executions), 2)
        self.assertTrue(answer.facts)
        self.assertFalse(any(button.key == "copilot_execute" for button in self.app.button))
        self.assertTrue(any("Verified Planning results" in item.value
                            for item in self.app.subheader))
        self.app.text_area(key="copilot_question").set_value("Different question").run()
        self.assertNotIn("copilot_tool_result", self.app.session_state)

    def test_buyer_tool_access_and_no_lookup(self):
        self.prepare()
        self.app.button_group(key="copilot_tool_role").set_value("BUYER").run()
        self.app.text_area(key="copilot_question").set_value("Inventory shortage")
        self.app.button(key="copilot_tool_preview").click().run()
        self.assertEqual(self.app.session_state["copilot_tool_result"].executions[0]
                         .result["section"], "inventory_analysis")
        # Q12 option A (Owner decision, 9ae440a; COPILOT_COVERAGE_AND_CITATION_DECISIONS.md): on the Copilot
        # path the Buyer has the Planner's sections, so capacity_analysis is no longer ROLE_FORBIDDEN.
        self.app.text_area(key="copilot_question").set_value("Capacity bottleneck")
        self.app.button(key="copilot_tool_preview").click().run()
        self.assertEqual(self.app.session_state["copilot_tool_result"].executions[0]
                         .result["section"], "capacity_analysis")
        self.assertFalse(any("ROLE_FORBIDDEN" in item.value for item in self.app.error))
        self.app.text_area(key="copilot_question").set_value("Hello")
        self.app.button(key="copilot_tool_preview").click().run()
        self.assertEqual(self.app.session_state["copilot_tool_result"].executions, ())
        self.assertTrue(any("No direct lookup matches" in item.value
                            for item in self.app.info))


if __name__ == "__main__":
    unittest.main()
