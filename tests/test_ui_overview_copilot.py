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

    def _overview(self):
        app = AppTest.from_file(APP, default_timeout=90).run()
        app.button(key="ui_load_demo").click().run()
        self.assertEqual(ui_nav.current_page(app), "overview")
        self.assertFalse(app.exception)
        return app

    def test_locked_card_reads_no_secrets_and_opens_copilot(self):
        with patch.object(copilot_view, "ai_settings", side_effect=AssertionError("Secrets read while locked")):
            app = self._overview()
            pills = app.button_group(key="ui_overview_suggestion")
            self.assertTrue(pills.disabled)
            self.assertNotIn("ui_overview_question", [w.key for w in app.text_input])
            markdown = [m.value for m in app.markdown]
            self.assertIn("**Top risks**", markdown)
            self.assertFalse(app.exception)
        # The Copilot page (unchanged) owns the password form and reads the settings there.
        with patch.object(copilot_view, "ai_settings", return_value=self.settings):
            app.button(key="ui_overview_unlock").click().run()
        self.assertEqual(ui_nav.current_page(app), "copilot")
        self.assertFalse(app.exception)

    def test_unlocked_suggestion_is_handed_to_copilot_without_provider_call(self):
        with patch.object(copilot_view, "ai_settings", return_value=self.settings), \
                patch.object(FakeProvider, "execute", side_effect=AssertionError("Provider called")):
            app = self._overview()
            ui_nav.go(app, "copilot")
            app.text_input(key="copilot_ai_password").set_value(TEST_PASSWORD)
            app.button(key=SUBMIT).click().run()
            ui_nav.go(app, "overview")
            pills = app.button_group(key="ui_overview_suggestion")
            self.assertFalse(pills.disabled)
            question = copilot_view._SUGGESTIONS["PLANNER"][0][0]
            pills.set_value(question).run()
            self.assertEqual(ui_nav.current_page(app), "copilot")
            self.assertEqual(app.text_area(key="copilot_question").value, question)
            self.assertNotIn("copilot_result", app.session_state)
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
