"""Stage 7 WP7.5: Copilot UI on the real tool path, with fake HTTPS transport only."""
import socket
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dashboard import copilot_view
from src.ai_copilot import cloud_ai_service as service_module
from src.ai_copilot.cloud_access import password_verifier
from tests.test_stage7_cloud_tool_service import FAKE_KEY, FakeTransport

APP = "dashboard/scenario_planning_app.py"
SUBMIT = "FormSubmitter:copilot_ai_access-Unlock AI preview"
TEST_PASSWORD = "offline-test-password-only"
ANSWER_HEADING = copilot_view.LABELS["ai_tool_answer"][0]


class Stage7CopilotRealUITests(unittest.TestCase):
    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)
        salt = bytes(range(32))
        self.settings = {
            "AI_ACCESS_SALT_HEX": salt.hex(),
            "AI_ACCESS_SCRYPT_HEX": password_verifier(TEST_PASSWORD, salt).hex(),
            "AI_REAL_PROVIDER_ENABLED": True, "AI_MODEL_ID": "gpt-6-luna",
            "AI_PRICE_MODEL_ID": "gpt-6-luna", "AI_PRICE_INPUT_USD_PER_MILLION": "0.10",
            "AI_PRICE_OUTPUT_USD_PER_MILLION": "0.50", "AI_SESSION_ESTIMATED_USD_LIMIT": "0.10",
            "OPENAI_API_KEY": FAKE_KEY,
        }
        settings_patch = patch.object(copilot_view, "ai_settings", side_effect=lambda: self.settings)
        settings_patch.start()
        self.addCleanup(settings_patch.stop)
        copilot_view.cloud_ai_service.clear()  # Fresh process-local limits per test.
        self.transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        transport_patch = patch.object(service_module, "HTTPSResponsesTransport",
                                       side_effect=lambda: self.transport)
        transport_patch.start()
        self.addCleanup(transport_patch.stop)
        self.app = AppTest.from_file(APP, default_timeout=120)
        self.app.session_state["ui_locale"] = "en"  # default UI language is zh-TW (Owner 2026-12-03); texts below are English
        self.app.run()

    def _ready(self, question="What is the verified service-level risk?"):
        self.app.button_group(key="ui_workspace").set_value("overview").run()  # Copilot is part of Overview (Owner decision 2026-12-03)
        self.app.text_input(key="copilot_ai_password").set_value(TEST_PASSWORD)
        self.app.button(key=SUBMIT).click().run()
        self.app.button(key="copilot_start").click().run()
        self.app.button(key="copilot_prepare").click().run()
        self.app.text_area(key="copilot_question").set_value(question)
        self.assertFalse(self.app.exception)

    def _texts(self):
        # Stage 8: the v2 answer prose is rendered with st.markdown (escaped model text).
        return "\n".join([item.value for item in self.app.text] + [item.value for item in self.app.caption]
                         + [item.value for item in self.app.subheader] + [item.value for item in self.app.error]
                         + [item.value.replace("\\", "") for item in self.app.markdown]
                         + [item.value for item in self.app.info])

    def test_real_tool_answer_is_shown_with_source_facts(self):
        self._ready()
        keys = {button.key for button in self.app.button}
        self.assertIn("copilot_ask_live", keys)
        self.assertNotIn("copilot_ask", keys)
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        answer = self.app.session_state["copilot_ai_tool_answer"]
        self.assertEqual(answer.tool_name, "read_planning_section")
        self.assertEqual(len(self.transport.payloads), 2)
        texts = self._texts()
        # Answer heading reworded in the UI/UX localization pass (commit 875150a).
        self.assertIn(ANSWER_HEADING, [item.value for item in self.app.subheader])
        self.assertIn("read_planning_section", texts)
        self.assertIn("Verified synthetic Planning evidence is shown.", texts)
        state = repr(self.app.session_state)
        for secret in (TEST_PASSWORD, FAKE_KEY, self.settings["AI_ACCESS_SCRYPT_HEX"]):
            self.assertNotIn(secret, state)

    def test_what_if_answer_shows_the_verified_inputs(self):
        # The Copilot profile names plants by PLT-n aliases and shows the plant name
        # (Owner decisions 2026-12-05, commit 6a9f738 "any-plant what-if"; item B display names).
        self.transport = FakeTransport(("simulate_synthetic_what_if", {
            "plant_id": "PLT-1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}))
        self._ready(question="Simulate PLT-1 with demand 1.1 and capacity 0.8.")
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        plant = copilot_view._alias_labels(self.app.session_state["copilot_outcome"].review).get("PLT-1", "PLT-1")
        self.assertIn(f"What-if inputs used: plant {plant} · demand ×1.1 · capacity ×0.8", self._texts())

    def test_read_answer_has_no_what_if_inputs_line(self):
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertNotIn("What-if inputs used", self._texts())

    def test_fail_closed_answer_shows_rephrase_and_keeps_nothing(self):
        # Coverage redesign Q5 (2026-12-08): the model cites only source_ref and field, never values,
        # so the unverifiable answer is one whose every citation is fabricated (see
        # tests/test_stage7_cloud_tool_service.py test_fabricated_or_numeric_explanations_are_rejected).
        def fabricate(proposed):
            for fact in proposed["facts"]:
                fact["source_ref"] = "fabricated"
        self.transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                       explanation=fabricate)
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        self.assertNotIn("copilot_ai_tool_answer", self.app.session_state)
        # Refusal feedback phase 1 (2026-12-15): cause sentence, retry note, tips and the code as a caption.
        self.assertIn("could not be checked against the plan", self._texts())
        self.assertIn("You can try", self._texts())

    def test_provider_spend_limit_message(self):
        self.transport = FakeTransport(status=429, error_code="project_spend_limit_exceeded")
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertIn("monthly AI budget has been reached", self._texts())

    def test_role_change_clears_previous_answer(self):
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertIn("copilot_ai_tool_answer", self.app.session_state)
        self.app.button_group(key="copilot_tool_role").set_value("BUYER").run()
        self.assertNotIn("copilot_ai_tool_answer", self.app.session_state)
        self.assertNotIn(ANSWER_HEADING, [item.value for item in self.app.subheader])

    def test_disabled_flag_keeps_fake_path_without_network(self):
        self.settings["AI_REAL_PROVIDER_ENABLED"] = False
        self._ready()
        keys = {button.key for button in self.app.button}
        self.assertIn("copilot_ask", keys)
        self.assertNotIn("copilot_ask_live", keys)
        self.app.button(key="copilot_ask").click().run()
        self.assertEqual(self.app.session_state["copilot_result"].status, "VALIDATED")
        self.assertEqual(self.transport.payloads, [])


if __name__ == "__main__":
    unittest.main()


class CopilotChatRoomTests(Stage7CopilotRealUITests):
    """Chat room (Owner decision 2026-12-11): earlier turns stay visible; 10 questions per Demo conversation."""

    def _log(self):
        logs = self.app.session_state["copilot_chat_log"] if "copilot_chat_log" in self.app.session_state else {}
        return next(iter(logs.values()), [])

    def test_turns_accumulate_and_the_limit_disables_asking(self):
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        log = self._log()
        self.assertEqual(len(log), 1)
        self.assertIsNotNone(log[0]["answer"])
        self.assertIn("Conversation: 1 of 10 questions", self._texts())
        # Fill the conversation (earlier turns are shown again without any AI request).
        requests = len(self.transport.payloads)
        key = next(iter(self.app.session_state["copilot_chat_log"]))
        self.app.session_state["copilot_chat_log"] = {key: log * copilot_view.MAX_CHAT_TURNS}
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.transport.payloads), requests)
        self.assertEqual([s.value for s in self.app.subheader].count(ANSWER_HEADING), copilot_view.MAX_CHAT_TURNS)
        self.assertTrue(self.app.button(key="copilot_ask_live").disabled)
        self.assertIn("reached 10 questions", " ".join(w.value for w in self.app.warning))
        # A new conversation clears the log and the AI history for this plan and role.
        self.app.button(key="copilot_chat_new").click().run()
        self.assertEqual(self._log(), [])
        self.assertEqual(self.app.session_state["copilot_ai_tool_history"], [])
        self.assertFalse(self.app.button(key="copilot_ask_live").disabled)

    def test_refused_answer_is_a_chat_turn(self):
        def fabricate(proposed):
            for fact in proposed["facts"]:
                fact["source_ref"] = "fabricated"
        self.transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                       explanation=fabricate)
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        log = self._log()
        self.assertEqual(len(log), 1)
        self.assertIn("could not be checked against the plan", log[0]["error"])
        self.assertEqual(log[0]["refusal"]["kind"], "ai_check")
        self.assertIn("Error code (for support):", self._texts())

    def test_refusal_before_any_request_is_not_a_chat_turn(self):
        self.transport = FakeTransport(status=429, error_code="project_spend_limit_exceeded")
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertIn("monthly AI budget has been reached", self._texts())
        self.assertEqual(self._log(), [])
