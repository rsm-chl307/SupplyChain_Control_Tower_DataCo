"""No-network controls for the inactive Planner/Buyer cost gate."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.decision_prep import (
    FIXED_MODEL_ID, PreparationRejected, build_context,
)
from src.ai_copilot.decision_controls import (
    BudgetCaps, OfflineBudgetGate, PreparedEnvelope, StandardTextPrice,
    TokenCountEvidence, prepare_envelope, verify_count_for_offline_accounting,
)
from src.synthetic_context import SyntheticHarness


class DecisionControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = SyntheticHarness()
        outcome = prepare_brief(cls.h, cls.h.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        cls.context = build_context(cls.review, role="PLANNER", now=datetime.now(timezone.utc))
        cls.envelope = prepare_envelope(cls.context, "Inspect service risk", review=cls.review)

    @classmethod
    def tearDownClass(cls):
        cls.h.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "offline.sqlite3"
        self.caps = BudgetCaps(Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1"))
        self.gate = OfflineBudgetGate(self.path, caps=self.caps)

    def evidence(self, request_id="mock-case1", count=4000):
        return TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  self.envelope.count_wire_sha256, count, request_id)

    def test_fixed_model_complete_payload_and_no_tools(self):
        body = json.loads(self.envelope.wire)
        self.assertEqual(body["model"], "gpt-6-luna")
        self.assertEqual(body["tools"], [])
        self.assertEqual(body["tool_choice"], "none")
        self.assertFalse(body["stream"])
        self.assertIn("planning_context", body["input"])
        self.assertIn("schema", body["text"]["format"])
        self.assertIn("Do not invent", body["instructions"])
        self.assertEqual(verify_count_for_offline_accounting(self.envelope, self.evidence()), 4000)
        with self.assertRaises(PreparationRejected):
            prepare_envelope(self.context, "Inspect risk", review=self.review,
                             tools=({"type": "function", "name": "buy"},))
        with self.assertRaises(PreparationRejected):
            prepare_envelope(self.context, "Inspect risk", review=self.review,
                             history=(("user", "large context"),))

    def test_stale_invalid_and_untrusted_count_rejected(self):
        bad = replace(self.evidence(), count_wire_sha256="0" * 64)
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(self.envelope, bad)
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(self.envelope, self.evidence(count=8001))
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(self.envelope,
                replace(self.evidence(), source="OPENAI_COUNT_ENDPOINT"))
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(replace(self.envelope, max_output_tokens=0),
                                                self.evidence())
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(replace(self.envelope, wire=b"{}"), self.evidence())

    def test_official_standard_price_and_unknown_policy(self):
        price = StandardTextPrice()
        self.assertEqual(price.upper_bound(8000, 2500), Decimal("0.00205"))
        with self.assertRaises(PreparationRejected):
            OfflineBudgetGate(self.path, caps=self.caps,
                              price=replace(price, service_tier="fast"))
        with self.assertRaises(PreparationRejected):
            BudgetCaps(Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1.01")).verify()

    def test_reservation_reconciliation_and_missing_usage(self):
        request = self.gate.reserve_mock(self.envelope, self.evidence(),
                                         task_id="task1", session_id="session1")
        self.assertEqual(self.gate.status(request)["state"], "RESERVED")
        self.assertEqual(self.gate.reconcile_mock(request, input_tokens=4000,
                                                 output_tokens=100), "RECONCILED")
        self.assertEqual(self.gate.status(request)["actual_usd"], "0.00045")
        with self.assertRaises(PreparationRejected):
            self.gate.reconcile_mock(request, input_tokens=1, output_tokens=1)
        missing = self.gate.reserve_mock(self.envelope, self.evidence("mock-case2"),
                                         task_id="task1", session_id="session1")
        self.assertEqual(self.gate.reconcile_mock(missing, input_tokens=None,
                                                 output_tokens=None), "UNKNOWN")
        self.assertIsNone(self.gate.status(missing)["actual_usd"])

    def test_budget_exhaustion_and_output_overrun_freeze(self):
        small = BudgetCaps(Decimal("0.001"), Decimal("0.001"),
                           Decimal("0.001"), Decimal("0.001"))
        gate = OfflineBudgetGate(Path(self.temp.name) / "small.sqlite3", caps=small)
        with self.assertRaises(PreparationRejected):
            gate.reserve_mock(self.envelope, self.evidence(), task_id="task", session_id="session")
        request = self.gate.reserve_mock(self.envelope, self.evidence(),
                                         task_id="task", session_id="session")
        self.assertEqual(self.gate.reconcile_mock(request, input_tokens=4000,
                                                 output_tokens=2501), "OVERRUN")
        with self.assertRaises(PreparationRejected):
            self.gate.reserve_mock(self.envelope, self.evidence("mock-case2"),
                                   task_id="task", session_id="session")

    def test_count_generation_mismatch_freezes_gate(self):
        request = self.gate.reserve_mock(self.envelope, self.evidence(),
                                         task_id="task", session_id="session")
        self.assertEqual(self.gate.reconcile_mock(request, input_tokens=4001,
                                                 output_tokens=100), "COUNT_MISMATCH")
        with self.assertRaises(PreparationRejected):
            self.gate.reserve_mock(self.envelope, self.evidence("mock-case2"),
                                   task_id="task", session_id="session")

    def test_atomic_reservation_and_duplicate_rejection(self):
        cap = BudgetCaps(Decimal("0.003"), Decimal("0.003"),
                         Decimal("0.003"), Decimal("0.003"))
        gate = OfflineBudgetGate(Path(self.temp.name) / "atomic.sqlite3", caps=cap)
        def attempt(i):
            try:
                gate.reserve_mock(self.envelope, self.evidence(f"mock-concurrent{i}"),
                                  task_id="same", session_id="same")
                return "reserved"
            except PreparationRejected:
                return "blocked"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, (1, 2)))
        self.assertEqual(sorted(results), ["blocked", "reserved"])
        with self.assertRaises(PreparationRejected):
            gate.reserve_mock(self.envelope, self.evidence("mock-concurrent1"),
                              task_id="same", session_id="same")

    def test_accounting_store_contains_no_prompt_or_credential(self):
        self.gate.reserve_mock(self.envelope, self.evidence(),
                               task_id="task", session_id="session")
        stored = self.path.read_bytes()
        self.assertNotIn(b"Inspect service risk", stored)
        self.assertNotIn(b"planning_context", stored)
        self.assertNotIn(b"OPENAI_API_KEY", stored)


if __name__ == "__main__":
    unittest.main()
