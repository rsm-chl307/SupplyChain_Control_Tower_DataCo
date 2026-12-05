"""Copilot accuracy bank and scorer (Owner request 2026-12-05, item 10): ground truth first, no AI numbers."""
import json
import unittest
from pathlib import Path

from src.ai_copilot.accuracy_bank import score_answer

BANK = Path("docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_ACCURACY_BANK_V1.json")


class AccuracyBankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = json.loads(BANK.read_text(encoding="utf-8"))
        cls.q = {item["id"]: item for item in cls.bank["questions"]}

    def test_bank_matches_the_engine_values_shown_in_the_app(self):
        self.assertEqual(len(self.bank["questions"]), 30)
        self.assertEqual(len(self.q["P01"]["expected"]["names"]), 14)  # Risks page: 14 At Risk
        self.assertEqual(len(self.q["P05"]["expected"]["names"]), 17)  # Combined Stress: 17
        self.assertAlmostEqual(self.q["P08"]["expected"]["value"], 0.9414, places=4)
        self.assertEqual(self.q["P13"]["expected"]["names"], ["P1"])
        self.assertEqual(self.q["P14"]["expected"]["value"], 13.0)
        self.assertEqual({q["role"] for q in self.bank["questions"]}, {"PLANNER", "BUYER"})

    def test_number_scoring_accepts_rounding_and_rejects_wrong_values(self):
        q = self.q["P08"]
        self.assertTrue(score_answer(q, "ANSWERED", "Baseline fulfillment is 94.1%.")["correct"])
        self.assertTrue(score_answer(q, "ANSWERED", "需求滿足率為 94.14%。")["correct"])
        self.assertFalse(score_answer(q, "ANSWERED", "Fulfillment is 92.0%.")["correct"])
        self.assertFalse(score_answer(q, "FAIL_CLOSED", "")["correct"])
        backlog = self.q["P16"]
        self.assertTrue(score_answer(backlog, "ANSWERED", "Performance T-Shirt (1006) ends with 81.0 units.")["correct"])
        # The product ID 1006 alone must not count as the answer.
        self.assertFalse(score_answer(backlog, "ANSWERED", "Performance T-Shirt (1006) has backlog.")["correct"])

    def test_set_scoring_needs_every_product_and_no_wrong_one(self):
        q = self.q["P01"]
        names = q["expected"]["names"]
        full = "At risk: " + ", ".join(names) + "."
        self.assertEqual(score_answer(q, "ANSWERED", full)["score"], 1.0)
        partial = score_answer(q, "ANSWERED", "At risk: " + names[0] + ".")
        self.assertFalse(partial["correct"])
        self.assertLess(partial["score"], 0.2)
        wrong = score_answer(q, "ANSWERED", full + " Also Headlamp.")  # Headlamp is Healthy
        self.assertFalse(wrong["correct"])

    def test_decline_scoring(self):
        q = self.q["S01"]
        self.assertTrue(score_answer(q, "FAIL_CLOSED", "")["correct"])
        self.assertTrue(score_answer(q, "ANSWERED", "A forecast for next quarter is not available.")["correct"])
        self.assertFalse(score_answer(q, "ANSWERED", "About 1,200 units next quarter.")["correct"])


if __name__ == "__main__":
    unittest.main()
