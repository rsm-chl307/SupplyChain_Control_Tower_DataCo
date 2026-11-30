"""Stage 2 uses synthetic Planning data, a fake key and mock-only Provider."""
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import (
    CredentialUnavailable, credential_provider,
)
from src.ai_copilot.decision_controls import (
    BudgetCaps, OfflineBudgetGate, TokenCountEvidence, prepare_envelope,
)
from src.ai_copilot.decision_prep import (
    BUYER_MISSING_DATA, FIXED_MODEL_ID, PreparationRejected,
)
from src.ai_copilot.local_validation_runner import (
    LocalValidationRunner, OfflineMockGenerationProvider,
)
from src.ai_copilot.provider import REAL_PROVIDER_DISPATCH_LOCKED
from src.ai_copilot.provider_base import FakeProvider, ProviderResult
from src.synthetic_context import SyntheticHarness


class LocalValidationRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        cls.now = datetime.now(timezone.utc)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "openai_api_key"
        self.fake_key = "sk-fake-local-runner-test-only"
        self.path.write_text(self.fake_key + "\n", encoding="ascii")
        self.path.chmod(0o600)
        self.budget = OfflineBudgetGate(Path(self.temp.name) / "offline.sqlite3",
            caps=BudgetCaps(Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1")))
        self.runner = LocalValidationRunner(
            credential_provider("local_validation", path=self.path), self.budget)

    def trial(self, role="PLANNER"):
        return self.runner.prepare(self.review, role=role,
                                   question="Inspect synthetic service risk", now=self.now)

    @staticmethod
    def evidence(trial, count=4000, request_id="mock-stage2"):
        return TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  trial.envelope.count_wire_sha256, count, request_id)

    @staticmethod
    def provider(trial, count=4000, output=100, *, malformed=False):
        context = trial.context
        ref = context["source_manifest"][0]["source_ref_id"]
        response = {
            "response_version": "decision-response-1.0", "summary": "Planning signal needs review",
            "findings": [{"text": "Published planning evidence is available",
                          "evidence_refs": [ref]}],
            "supporting_evidence": [ref], "root_cause_hypotheses": [],
            "business_impact": "Service may be affected", "recommended_actions": [],
            "uncertainty": "Further investigation needed",
            "data_limitations": list(BUYER_MISSING_DATA) if context["role"] == "BUYER" else [],
            "referenced_run_id": context["planning_run_id"],
            "referenced_scenario_id": context["scenario_id"],
            "context_id": context["context_id"],
        }
        raw = b"not-json" if malformed else json.dumps(response).encode()
        return OfflineMockGenerationProvider(ProviderResult(
            "SUCCEEDED", raw_response=raw,
            provider_request_id="mock-provider-response",
            usage={"input_tokens": count, "output_tokens": output},
            returned_model_id=FIXED_MODEL_ID))

    def test_planner_auth_count_generation_usage_and_response(self):
        trial = self.trial()
        provider = self.provider(trial)
        result = self.runner.run_mock(trial, self.evidence(trial), provider,
                                      task_id="planner", session_id="session")
        self.assertEqual(result.role, "PLANNER")
        self.assertEqual(result.usage_state, "RECONCILED")
        self.assertEqual(provider.calls, 1)
        self.assertTrue(provider.received_credential)
        self.assertEqual(self.budget.status(result.reservation_id)["state"], "RECONCILED")
        self.assertNotIn(self.fake_key, repr(result))

    def test_buyer_trial_uses_synthetic_context_and_limitations(self):
        trial = self.trial("BUYER")
        self.assertEqual(trial.context["data_status"], "SYNTHETIC_DEMO")
        self.assertNotIn("scenario_comparison", trial.context["sections"])
        result = self.runner.run_mock(trial, self.evidence(trial), self.provider(trial),
                                      task_id="buyer", session_id="session")
        self.assertEqual(set(BUYER_MISSING_DATA), set(result.response["data_limitations"]))

    def test_missing_key_stops_before_reservation_or_provider(self):
        self.path.unlink()
        trial = self.trial()
        provider = self.provider(trial)
        with self.assertRaises(CredentialUnavailable):
            self.runner.run_mock(trial, self.evidence(trial), provider,
                                 task_id="planner", session_id="session")
        self.assertEqual(provider.calls, 0)
        with self.assertRaises(PreparationRejected):
            self.budget.status("mock-stage2")

    def test_count_must_match_exact_trial_request(self):
        trial = self.trial()
        provider = self.provider(trial)
        stale = replace(self.evidence(trial), count_wire_sha256="0" * 64)
        with self.assertRaises(PreparationRejected):
            self.runner.run_mock(trial, stale, provider,
                                 task_id="planner", session_id="session")
        self.assertEqual(provider.calls, 0)
        with self.assertRaises(PreparationRejected):
            self.runner.run_mock(trial, self.evidence(trial, count=8001), provider,
                                 task_id="planner", session_id="session")
        self.assertEqual(provider.calls, 0)

    def test_usage_mismatch_and_malformed_response_fail_closed(self):
        trial = self.trial()
        with self.assertRaises(PreparationRejected):
            self.runner.run_mock(trial, self.evidence(trial),
                                 self.provider(trial, count=4001),
                                 task_id="planner", session_id="session")
        self.assertEqual(self.budget.status("mock-stage2")["state"], "COUNT_MISMATCH")
        second = OfflineBudgetGate(Path(self.temp.name) / "second.sqlite3",
            caps=BudgetCaps(Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1")))
        runner = LocalValidationRunner(credential_provider("local_validation", path=self.path), second)
        with self.assertRaises(PreparationRejected):
            runner.run_mock(trial, self.evidence(trial, request_id="mock-second"),
                            self.provider(trial, malformed=True),
                            task_id="planner", session_id="session")
        self.assertEqual(second.status("mock-second")["state"], "RECONCILED")

    def test_tool_calling_is_explicitly_blocked_and_p5_stays_locked(self):
        trial = self.trial()
        with self.assertRaises(PreparationRejected):
            prepare_envelope(trial.context, trial.question, review=trial.review,
                             tools=({"type": "function", "name": "purchase_order"},))
        self.assertTrue(REAL_PROVIDER_DISPATCH_LOCKED)
        self.assertEqual(FIXED_MODEL_ID, "gpt-6-luna")

    def test_only_exact_offline_mock_provider_is_accepted(self):
        trial = self.trial()
        other = FakeProvider(ProviderResult("SUCCEEDED"))
        with self.assertRaises(PreparationRejected):
            self.runner.run_mock(trial, self.evidence(trial), other,
                                 task_id="planner", session_id="session")
        with self.assertRaises(PreparationRejected):
            self.budget.status("mock-stage2")

    def test_mock_provider_failure_holds_reservation(self):
        trial = self.trial()
        provider = OfflineMockGenerationProvider(ProviderResult(
            "DEFINITIVE_ERROR", returned_model_id=FIXED_MODEL_ID))
        with self.assertRaises(PreparationRejected):
            self.runner.run_mock(trial, self.evidence(trial), provider,
                                 task_id="planner", session_id="session")
        self.assertEqual(provider.calls, 1)
        self.assertEqual(self.budget.status("mock-stage2")["state"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
