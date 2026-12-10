"""Overview "Ask Copilot" card and Top risks (UI/UX plan §4). Synthetic password, no network."""
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dashboard import copilot_view
from src.ai_copilot.cloud_access import password_verifier
from src.ai_copilot.provider import FakeProvider
from tests import ui_nav

APP = "dashboard/scenario_planning_app.py"
SUBMIT = "FormSubmitter:copilot_ai_access-Unlock AI preview"
TEST_PASSWORD = "offline-test-password-only"


class OverviewCopilotCardTests(unittest.TestCase):
    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        salt = bytes(range(32))
        self.settings = {"AI_ACCESS_SALT_HEX": salt.hex(),
                         "AI_ACCESS_SCRYPT_HEX": password_verifier(TEST_PASSWORD, salt).hex()}

    # UI/UX plan 10.x (875150a, Owner decision 2026-12-03): the separate Copilot page and the Overview
    # "Ask Copilot" card were removed; the Copilot panel itself (password form, suggestions, question box)
    # is rendered at the bottom of the Overview page. These tests check the same guarantees there.

    def _overview(self):
        app = AppTest.from_file(APP, default_timeout=90)
        app.session_state["ui_locale"] = "en"  # Default UI language is zh-TW; English labels are checked.
        app.run()
        app.button(key="ui_load_demo").click().run()
        self.assertEqual(ui_nav.current_page(app), "overview")
        self.assertFalse(app.exception)
        return app

    def _unlock(self, app):
        app.text_input(key="copilot_ai_password").set_value(TEST_PASSWORD)
        app.button(key=SUBMIT).click().run()

    def test_locked_copilot_on_overview_reads_no_secrets_until_unlock(self):
        with patch.object(copilot_view, "ai_settings", side_effect=AssertionError("Secrets read while locked")):
            app = self._overview()
            self.assertIn("copilot_ai_password", [w.key for w in app.text_input])
            self.assertNotIn("copilot_suggestion", [w.key for w in app.button_group])
            self.assertNotIn("copilot_question", [w.key for w in app.text_area])
            markdown = [m.value for m in app.markdown]
            self.assertIn("**Top risks**", markdown)
            self.assertFalse(app.exception)
        # The password form on the Overview page reads the settings only once a password is submitted.
        with patch.object(copilot_view, "ai_settings", return_value=self.settings):
            self._unlock(app)
            self.assertEqual(ui_nav.current_page(app), "overview")
            self.assertIn("copilot_question", [w.key for w in app.text_area])
            self.assertIn("copilot_suggestion", [w.key for w in app.button_group])
        self.assertFalse(app.exception)

    def test_unlocked_suggestion_fills_question_without_provider_call(self):
        with patch.object(copilot_view, "ai_settings", return_value=self.settings), \
                patch.object(FakeProvider, "execute", side_effect=AssertionError("Provider called")):
            app = self._overview()
            self._unlock(app)
            pills = app.button_group(key="copilot_suggestion")
            self.assertFalse(pills.disabled)
            question = copilot_view._SUGGESTIONS["PLANNER"][0][0]
            pills.set_value(question).run()
            self.assertEqual(ui_nav.current_page(app), "overview")
            self.assertEqual(app.text_area(key="copilot_question").value, question)
            self.assertNotIn("copilot_result", app.session_state)
            self.assertFalse(app.exception)

if __name__ == "__main__":
    unittest.main()
