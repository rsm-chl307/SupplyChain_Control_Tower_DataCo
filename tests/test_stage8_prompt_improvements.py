"""WP2 (2026-12-02): scope control, Traditional Chinese, what-if explanations; safety text kept."""
import unittest

from src.ai_copilot import stage6_local_validation as s6

SELECTION = (s6.SELECTION_INSTRUCTIONS, s6.PLANNER_ROUTING_INSTRUCTIONS)


class PromptImprovementTests(unittest.TestCase):
    def test_scope_control_declines_unrelated_but_keeps_supply_chain_concepts(self):
        for text in SELECTION:
            self.assertIn("Politely decline unrelated requests", text)
            self.assertIn("without fulfilling them", text)
            self.assertIn("closely related supply-chain concepts", text)

    def test_chinese_questions_get_traditional_chinese(self):
        for text in SELECTION + (s6.EXPLANATION_INSTRUCTIONS,):
            self.assertIn("Traditional Chinese (zh-TW)", text)
            self.assertIn("never in Simplified Chinese", text)

    def test_what_if_explanations_are_grounded(self):
        text = s6.EXPLANATION_INSTRUCTIONS
        for phrase in ("changed assumptions", "verified KPI values", "operational implications",
                       "compare with Baseline only when", "never invent values"):
            self.assertIn(phrase, text)

    def test_existing_safety_requirements_are_kept(self):
        for text in SELECTION:
            for phrase in ("Never invent Planning values", "Do not execute business actions",
                           "never present a different value as an estimate"):
                self.assertIn(phrase, text)
        for phrase in ("copied exactly from the tool result", "Never invent", "exact field, value",
                       "never present another value as an estimate"):
            self.assertIn(phrase, s6.EXPLANATION_INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
