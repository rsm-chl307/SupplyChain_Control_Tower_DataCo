"""Offline contracts for the inactive Planner/Buyer preparation path."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.decision_prep import (
    BUYER_MISSING_DATA, FIXED_MODEL_ID, MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS,
    PreparationRejected, build_context, check_offline_access, enforce_token_caps,
    prepare_prompt, usage_record, validate_response,
)
from src.ai_copilot.provider import REAL_PROVIDER_DISPATCH_LOCKED
from src.ai_copilot.provider_base import FakeProvider, ProviderResult
from src.synthetic_context import SyntheticHarness


class DecisionPreparationTests(unittest.TestCase):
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

    def test_planner_context_is_deterministic_and_source_backed(self):
        first = build_context(self.review, role="PLANNER", now=self.now)
        second = build_context(self.review, role="PLANNER", now=self.now)
        self.assertEqual(first, second)
        brief = self.review.verify()
        self.assertEqual(first["planning_run_id"], brief["run_context"]["Run_ID"])
        self.assertEqual(first["scenario_id"], brief["run_context"]["Scenario"])
        self.assertEqual(first["sections"]["service_analysis"], brief["service_analysis"])
        self.assertEqual(first["brief_digest"], self.review.content_digest)
        self.assertEqual(first["planning_period"], brief["data_scope"]["Planning_Horizon"])

    def test_buyer_profile_discloses_missing_procurement_data(self):
        context = build_context(self.review, role="BUYER", now=self.now)
        self.assertNotIn("scenario_comparison", context["sections"])
        self.assertEqual(tuple(context["data_limitations"]), BUYER_MISSING_DATA)
        prompt = prepare_prompt(context, "Which material should we buy?", review=self.review)
        self.assertEqual(prompt["model_id"], FIXED_MODEL_ID)
        self.assertEqual(FIXED_MODEL_ID, "gpt-6-luna")
        self.assertIn("Material-specific", prompt["role_instructions"])
        context["quantity_unit"] = "altered"
        with self.assertRaises(PreparationRejected):
            prepare_prompt(context, "Why?", review=self.review)

    def test_missing_invalid_and_stale_context_rejected(self):
        with self.assertRaises(PreparationRejected):
            build_context(None, role="PLANNER", now=self.now)
        with self.assertRaises(PreparationRejected):
            build_context(self.review, role="BUYER", now=self.now + timedelta(days=2))
        with self.assertRaises(PreparationRejected):
            build_context(self.review, role="OTHER", now=self.now)
        with self.assertRaises(PreparationRejected):
            build_context(self.review, role="PLANNER", now=self.now, max_age_seconds=0)

    def test_response_schema_and_reference_validation(self):
        context = build_context(self.review, role="PLANNER", now=self.now)
        ref = context["source_manifest"][0]["source_ref_id"]
        response = {
            "response_version": "decision-response-1.0", "summary": "Capacity needs review",
            "findings": [{"text": "Observed planning signal", "evidence_refs": [ref]}],
            "supporting_evidence": [ref], "root_cause_hypotheses": [],
            "business_impact": "Service may be affected", "recommended_actions": [],
            "uncertainty": "Further validation needed", "data_limitations": [],
            "referenced_run_id": context["planning_run_id"],
            "referenced_scenario_id": context["scenario_id"],
            "context_id": context["context_id"],
        }
        raw = json.dumps(response).encode()
        self.assertEqual(validate_response(raw, context, review=self.review), response)
        response["findings"][0]["evidence_refs"] = ["s99999"]
        with self.assertRaises(PreparationRejected):
            validate_response(json.dumps(response).encode(), context, review=self.review)
        with self.assertRaises(PreparationRejected):
            validate_response(b'{"summary":"x","summary":"y"}', context, review=self.review)
        changed = dict(context, role="BUYER")
        with self.assertRaises(PreparationRejected):
            validate_response(raw, changed, review=self.review)
        response["findings"][0]["evidence_refs"] = [ref]
        response["summary"] = "Service is 92 percent"
        with self.assertRaises(PreparationRejected):
            validate_response(json.dumps(response).encode(), context, review=self.review)

    def test_offline_provider_lock_and_fake_regression(self):
        self.assertTrue(REAL_PROVIDER_DISPATCH_LOCKED)
        check_offline_access(real_enabled=False, dispatch_locked=True,
                             model_id=FIXED_MODEL_ID, key_present=False)
        for enabled, locked, model in ((True, True, FIXED_MODEL_ID),
                                       (False, False, FIXED_MODEL_ID),
                                       (False, True, "other")):
            with self.assertRaises(PreparationRejected):
                check_offline_access(real_enabled=enabled, dispatch_locked=locked,
                                     model_id=model, key_present=False)
        fake = FakeProvider(ProviderResult("SUCCEEDED", b"{}"))
        self.assertEqual(fake.result.status, "SUCCEEDED")
        self.assertEqual(fake.calls, [])

    def test_token_and_cost_limits(self):
        enforce_token_caps(MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS)
        with self.assertRaises(PreparationRejected):
            enforce_token_caps(MAX_INPUT_TOKENS + 1, 1)
        with self.assertRaises(PreparationRejected):
            enforce_token_caps(1, MAX_OUTPUT_TOKENS + 1)
        context = build_context(self.review, role="PLANNER", now=self.now)
        record = usage_record(request_id="offline-1", context_id=context["context_id"],
                              input_tokens=100, output_tokens=50,
                              input_usd_per_million=Decimal("1"),
                              output_usd_per_million=Decimal("2"))
        self.assertEqual(record["estimated_usd"], "0.0002")
        self.assertNotIn("key", record)

    def test_context_size_boundary(self):
        with patch("src.ai_copilot.decision_prep.MAX_CONTEXT_BYTES", 100):
            with self.assertRaises(PreparationRejected):
                build_context(self.review, role="PLANNER", now=self.now)

    def test_buyer_response_must_disclose_missing_data(self):
        context = build_context(self.review, role="BUYER", now=self.now)
        ref = context["source_manifest"][0]["source_ref_id"]
        response = {
            "response_version": "decision-response-1.0", "summary": "Inventory signal needs review",
            "findings": [{"text": "Product inventory risk is visible", "evidence_refs": [ref]}],
            "supporting_evidence": [ref], "root_cause_hypotheses": [],
            "business_impact": "Production may be affected", "recommended_actions": [],
            "uncertainty": "Material supply is unknown", "data_limitations": [],
            "referenced_run_id": context["planning_run_id"],
            "referenced_scenario_id": context["scenario_id"],
            "context_id": context["context_id"],
        }
        with self.assertRaises(PreparationRejected):
            validate_response(json.dumps(response).encode(), context, review=self.review)
        response["data_limitations"] = list(BUYER_MISSING_DATA)
        self.assertEqual(validate_response(json.dumps(response).encode(), context,
                                           review=self.review), response)


if __name__ == "__main__":
    unittest.main()
