"""Synthetic reproductions of candidate Stage 3.3 local rejection rules."""
import json
import unittest
from datetime import datetime, timezone

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.decision_prep import (
    RESPONSE_SCHEMA, RESPONSE_VERSION, ResponseValidationRejected,
    build_context, validate_response,
)
from src.synthetic_context import SyntheticHarness


class ResponseValidationDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        cls.context = build_context(cls.review, role="PLANNER", now=datetime.now(timezone.utc))

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def valid(self):
        ref = self.context["source_manifest"][0]["source_ref_id"]
        return {
            "response_version": RESPONSE_VERSION, "summary": "Capacity needs review",
            "findings": [{"text": "Observed planning signal", "evidence_refs": [ref]}],
            "supporting_evidence": [ref], "root_cause_hypotheses": [],
            "business_impact": "Service may be affected", "recommended_actions": [],
            "uncertainty": "Further validation needed", "data_limitations": [],
            "referenced_run_id": self.context["planning_run_id"],
            "referenced_scenario_id": self.context["scenario_id"],
            "context_id": self.context["context_id"],
        }

    def check(self, value, *, code, stage, path):
        with self.assertRaises(ResponseValidationRejected) as caught:
            validate_response(json.dumps(value).encode(), self.context, review=self.review)
        issue = caught.exception
        self.assertEqual((issue.reason_code, issue.validation_stage, issue.field_path),
                         (code, stage, path))
        self.assertNotIn("s99999", str(issue))
        self.assertNotIn(self.context["planning_run_id"], str(issue))
        self.assertEqual(set(issue.safe_metadata()), {
            "validation_stage", "field_path", "reason_code",
            "expected_constraint", "actual_value_type"})

    def test_valid_output_still_accepted_and_schema_intact(self):
        value = self.valid()
        self.assertEqual(validate_response(json.dumps(value).encode(), self.context,
                                           review=self.review), value)
        self.assertTrue(RESPONSE_SCHEMA["properties"]["supporting_evidence"]["uniqueItems"])
        self.assertEqual(RESPONSE_SCHEMA["properties"]["response_version"]["const"],
                         RESPONSE_VERSION)

    def test_required_type_fixed_value_and_unique_array(self):
        value = self.valid()
        del value["summary"]
        self.check(value, code="REQUIRED_FIELD_MISSING", stage="schema",
                   path="response.summary")
        value = self.valid()
        value["summary"] = 42
        self.check(value, code="FIELD_TYPE_INVALID", stage="schema",
                   path="response.summary")
        value = self.valid()
        value["response_version"] = "wrong-version"
        self.check(value, code="FIXED_VALUE_INVALID", stage="schema",
                   path="response.response_version")
        value = self.valid()
        value["supporting_evidence"] *= 2
        self.check(value, code="ARRAY_DUPLICATE", stage="schema",
                   path="response.supporting_evidence")

    def test_identity_provenance_and_narrative(self):
        for field, code in (("referenced_run_id", "RUN_ID_MISMATCH"),
                            ("referenced_scenario_id", "SCENARIO_ID_MISMATCH"),
                            ("context_id", "CONTEXT_ID_MISMATCH")):
            value = self.valid()
            value[field] = "wrong"
            self.check(value, code=code, stage="identity", path="response." + field)
        value = self.valid()
        value["findings"][0]["evidence_refs"] = ["s99999"]
        self.check(value, code="UNKNOWN_SOURCE_REFERENCE", stage="provenance",
                   path="response.findings[0].evidence_refs")
        value = self.valid()
        value["summary"] = "Service is 92 percent"
        self.check(value, code="NUMERIC_NARRATIVE_REQUIRES_REVIEW", stage="narrative",
                   path="response.summary")

    def test_duplicate_json_key_classified_without_value_leak(self):
        with self.assertRaises(ResponseValidationRejected) as caught:
            validate_response(b'{"summary":"secret text","summary":"other"}',
                              self.context, review=self.review)
        self.assertEqual(caught.exception.reason_code, "DUPLICATE_JSON_KEY")
        self.assertNotIn("secret text", str(caught.exception))

    def test_unexpected_field_and_empty_evidence_still_rejected(self):
        value = self.valid()
        value["unexpected"] = "sensitive content"
        self.check(value, code="UNEXPECTED_FIELD", stage="schema", path="response")
        value = self.valid()
        value["findings"][0]["evidence_refs"] = []
        self.check(value, code="FINDING_EVIDENCE_MISSING", stage="provenance",
                   path="response.findings")

    def test_buyer_missing_data_boundary_is_classified(self):
        buyer = build_context(self.review, role="BUYER", now=datetime.now(timezone.utc))
        ref = buyer["source_manifest"][0]["source_ref_id"]
        value = self.valid()
        value["findings"][0]["evidence_refs"] = [ref]
        value["supporting_evidence"] = [ref]
        value["referenced_run_id"] = buyer["planning_run_id"]
        value["referenced_scenario_id"] = buyer["scenario_id"]
        value["context_id"] = buyer["context_id"]
        with self.assertRaises(ResponseValidationRejected) as caught:
            validate_response(json.dumps(value).encode(), buyer, review=self.review)
        self.assertEqual((caught.exception.reason_code, caught.exception.field_path),
                         ("BUYER_LIMITATION_MISSING", "response.data_limitations"))
