"""Offline budget gates only; no credential or network is imported."""
import unittest
from decimal import Decimal

from src.ai_copilot.stage6_live_budget import Stage6LiveBudget, Stage6BudgetRejected


def _budget(count=4, generation=4, limit="0.10"):
    return Stage6LiveBudget(max_count_requests=count, max_generation_requests=generation,
                            limit_usd=Decimal(limit))


class Stage6LiveBudgetTests(unittest.TestCase):
    def test_limits_must_come_from_explicit_authorization(self):
        with self.assertRaises(TypeError):
            Stage6LiveBudget()  # No default inherited from an earlier authorization.
        for count, generation, limit in ((0, 4, "0.10"), (4, 7, "0.10"), (4, 4, "0.009"),
                                         (4, 4, "1.01"), (4, 4, "NaN"), (True, 4, "0.10")):
            with self.subTest(count=count, generation=generation, limit=limit):
                with self.assertRaises(Stage6BudgetRejected):
                    _budget(count, generation, limit)
        with self.assertRaises(Stage6BudgetRejected):
            Stage6LiveBudget(max_count_requests=4, max_generation_requests=4, limit_usd=0.10)

    def test_authorized_count_and_generation_caps(self):
        budget = _budget()
        for _ in range(4):
            budget.before_count()
            budget.before_generation(8000)
            self.assertLessEqual(budget.reconcile(input_tokens=8000, output_tokens=2500,
                cached_input_tokens=0, service_tier="default"), Decimal("0.01"))
        self.assertEqual(budget.reserved_usd, Decimal("0.04"))
        self.assertEqual(budget.remaining_reserved_budget, Decimal("0.06"))
        with self.assertRaises(Stage6BudgetRejected):
            budget.before_count()
        with self.assertRaises(Stage6BudgetRejected):
            budget.before_generation(100)

    def test_usd_ceiling_blocks_reservation_before_request_cap(self):
        budget = _budget(count=6, generation=6, limit="0.02")
        budget.before_generation(100)
        budget.before_generation(100)
        with self.assertRaises(Stage6BudgetRejected):
            budget.before_generation(100)
        self.assertEqual(budget.generation_requests, 2)

    def test_invalid_usage_and_tier_halt_ledger(self):
        budget = _budget()
        budget.before_generation(100)
        with self.assertRaises(Stage6BudgetRejected):
            budget.reconcile(input_tokens=100, output_tokens=20,
                             cached_input_tokens=None, service_tier="default")
        with self.assertRaises(Stage6BudgetRejected):
            budget.before_generation(100)
        self.assertEqual(budget.reserved_usd, Decimal("0.01"))

    def test_cached_input_is_reconciled_at_official_rate(self):
        budget = _budget()
        budget.before_generation(100)
        self.assertEqual(budget.reconcile(input_tokens=100, output_tokens=10,
            cached_input_tokens=20, service_tier="default"), Decimal("0.0000132"))


if __name__ == "__main__":
    unittest.main()
