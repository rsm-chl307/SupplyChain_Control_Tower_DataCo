"""Stage 8 answer quality P1-7: prose rendering, labels and the AI-error notice."""
import unittest

from tests.test_stage7_cloud_tool_service import FakeTransport
from tests import test_stage7_copilot_real_ui as stage7_ui

NOTICE_EN = "AI can make mistakes."
NOTICE_ZH = "AI 可能會犯錯。"


class Stage8AnswerUITests(stage7_ui.Stage7CopilotRealUITests):
    """Reuses the Stage 7 AppTest harness (fake HTTPS transport, no network)."""

    # Run only the Stage 8 cases here; the inherited Stage 7 cases run in their own module.
    test_real_tool_answer_is_shown_with_source_facts = None
    test_what_if_answer_shows_the_verified_inputs = None
    test_read_answer_has_no_what_if_inputs_line = None
    test_fail_closed_answer_shows_rephrase_and_keeps_nothing = None
    test_provider_spend_limit_message = None
    test_role_change_clears_previous_answer = None
    test_disabled_flag_keeps_fake_path_without_network = None

    def _markdown(self):
        return "\n".join(item.value for item in self.app.markdown)

    def _info(self):
        return "\n".join(item.value for item in self.app.info)

    def test_notice_is_shown_before_unlock_in_both_languages(self):
        self.app.button_group(key="ui_workspace").set_value("copilot").run()
        self.assertIn(NOTICE_EN, self._info())
        self.assertIn("copilot_ai_password", {item.key for item in self.app.text_input})
        self.app.session_state["ui_locale"] = "zh-TW"
        self.app.run()
        self.assertIn(NOTICE_ZH, self._info())

    def test_prose_answer_with_markers_interpretation_and_notice(self):
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        markdown = self._markdown()
        self.assertIn("Verified synthetic Planning evidence is shown", markdown)
        self.assertNotIn("\\[1\\]", markdown)                    # Q6 (P3): no inline markers
        self.assertIn("✓ All numbers checked", self._texts())
        plain = markdown.replace("\\", "")
        self.assertIn("(Interpretation) This suggests the plan needs attention.", plain)
        self.assertNotIn("*This suggests", plain)                # No italics (Owner request)
        texts = self._texts()
        self.assertIn("AI answer — numbers source-verified", texts)
        self.assertIn("Sentences marked (Interpretation) are AI interpretation", texts)
        self.assertNotIn("Italics", texts)
        self.assertIn(NOTICE_EN, texts)                         # Repeated under the answer
        self.assertNotIn("Suggested next steps", markdown)      # Analytical tier: no recommendation
        for heading in ("Conclusion", "Evidence", "Limitations"):
            self.assertNotIn(heading, [item.value for item in self.app.subheader])

    def test_interpretation_label_in_traditional_chinese(self):
        self._ready()
        self.app.session_state["ui_locale"] = "zh-TW"
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("（解讀） This suggests", self._markdown().replace("\\", ""))
        self.assertIn("標示（解讀）的句子為 AI 的解讀", self._texts())

    def test_decision_answer_lists_recommendations_as_not_verified(self):
        self.transport = FakeTransport(("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}))
        self._ready(question="Simulate P1 with demand 1.1 and capacity 0.8.")
        self.app.button(key="copilot_ask_live").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("Suggested next steps (not verified results)", self._markdown().replace("\\", ""))

    def test_partial_status_badge(self):
        self.transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                       status_v2="PARTIAL")
        self._ready()
        self.app.button(key="copilot_ask_live").click().run()
        self.assertIn("Partial answer", self._texts())


if __name__ == "__main__":
    unittest.main()
