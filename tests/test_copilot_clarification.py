"""Item A (Owner decision 2026-12-11): fixed options for ambiguous terms before the AI is called."""
from __future__ import annotations

import unittest

from src.ai_copilot.clarification import AMBIGUOUS_TERMS, ambiguous_term, clarified_question
from src.ai_copilot.stage6_local_validation import MAX_TOOL_QUESTION_CHARS


class AmbiguousTermTests(unittest.TestCase):
    def test_ambiguous_questions_are_detected(self):
        for question, term_id in (("in demand surge which items run out that are fine today?", "STOCKOUT"),
                                  ("哪些產品會缺貨？", "STOCKOUT"),
                                  ("top 10 lowest fill rate products", "FILL_RATE"),
                                  ("各產品滿足率多少", "FILL_RATE")):
            self.assertEqual(ambiguous_term(question).term_id, term_id, question)

    def test_specific_or_unrelated_questions_are_not_asked(self):
        for question in ("哪些產品期末缺貨？", "which products have demand not delivered in its week?",
                         "what is the in-week fill rate?", "需求滿足率是多少", "Which plant is the bottleneck?",
                         "最先缺的是哪幾個"):
            self.assertIsNone(ambiguous_term(question), question)

    def test_resolved_terms_are_not_asked_again(self):
        self.assertIsNone(ambiguous_term("哪些產品會缺貨？", frozenset({"STOCKOUT"})))

    def test_every_term_has_a_default_both_option_last(self):
        for term in AMBIGUOUS_TERMS:
            self.assertEqual(term.options[-1].option_id, "BOTH")
            self.assertGreaterEqual(len(term.options), 3)

    def test_clarified_question_fits_the_request_limit(self):
        question = "x" * 500
        both = {term.term_id: "BOTH" for term in AMBIGUOUS_TERMS}
        for zh in (True, False):
            sent = clarified_question(question, both, zh)
            self.assertTrue(sent.startswith(question))
            self.assertLessEqual(len(sent), MAX_TOOL_QUESTION_CHARS)
        self.assertIn("當週", clarified_question("會缺貨嗎", {"STOCKOUT": "IN_WEEK"}, True))
        self.assertEqual(clarified_question("q", {}, True), "q")


def _clarify_script():
    import streamlit as st
    from types import SimpleNamespace
    from dashboard import copilot_view
    question = st.session_state.get("q", "哪些產品會缺貨？")
    asked = st.button("ask", key="ask")
    sent = copilot_view._clarified_for_sending(SimpleNamespace(signature="sig"), "BUYER",
                                               ("sig", "BUYER", question), question, asked)
    if sent is not None:
        st.session_state["sent"] = sent


class ClarifyViewTests(unittest.TestCase):
    def test_options_then_send_with_the_chosen_meaning(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_function(_clarify_script).run()
        app.button(key="ask").click().run()
        self.assertNotIn("sent", app.session_state)  # Options first; nothing sent to the AI.
        self.assertEqual(len(app.info), 1)
        app.button(key="copilot_clarify_STOCKOUT_IN_WEEK").click().run()
        self.assertFalse(app.exception)
        self.assertIn("沒有在當週交付", app.session_state["sent"])
        # Asked once: the next question with the same word is sent without options.
        app.session_state["q"] = "那會缺貨多少？"
        del app.session_state["sent"]
        app.button(key="ask").click().run()
        self.assertIn("沒有在當週交付", app.session_state["sent"])

    def test_pressing_ask_again_chooses_both(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_function(_clarify_script).run()
        app.button(key="ask").click().run()
        app.button(key="ask").click().run()
        self.assertIn("兩種情況", app.session_state["sent"])

    def test_clear_question_is_sent_directly(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_function(_clarify_script)
        app.session_state["q"] = "Which plant is the bottleneck?"
        app.run()
        app.button(key="ask").click().run()
        self.assertEqual(app.session_state["sent"], "Which plant is the bottleneck?")


if __name__ == "__main__":
    unittest.main()
