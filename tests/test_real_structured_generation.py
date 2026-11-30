"""Offline strict-response tests; no OpenAI network requests."""
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import credential_provider
from src.ai_copilot.decision_controls import (
    TokenCountEvidence, prepare_envelope, validated_count_wire,
)
from src.ai_copilot.decision_prep import (
    FIXED_MODEL_ID, RESPONSE_SCHEMA, PreparationRejected, build_context,
    validate_response,
)
from src.ai_copilot.real_basic_generation import GenerationHTTPResponse, RealGenerationRejected
from src.ai_copilot.real_structured_generation import (
    generate_structured, verify_real_structured_evidence,
)
from src.ai_copilot.real_token_count import RealAPITokenCountEvidence
from src.synthetic_context import SyntheticHarness


class MockTransport:
    def __init__(self, response):
        self.response = response
        self.calls = 0
        self.payload = None

    def generate(self, payload, *, api_key, timeout_seconds):
        self.calls += 1
        self.payload = payload
        assert api_key == "sk-fake-structured-validation"
        return self.response


class StructuredGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        cls.context = build_context(cls.review, role="PLANNER", now=datetime.now(timezone.utc))
        cls.envelope = prepare_envelope(cls.context, "Summarize planning risk.", review=cls.review)
        cls.count = RealAPITokenCountEvidence(
            "REAL_API", FIXED_MODEL_ID, cls.envelope.context_id,
            cls.envelope.wire_sha256, cls.envelope.count_wire_sha256, 100,
            "req_mock_count_33", datetime.now(timezone.utc).isoformat(), 200)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "key"
        path.write_text("sk-fake-structured-validation\n", encoding="ascii")
        path.chmod(0o600)
        self.credential = credential_provider("local_validation", path=path)

    def valid_text(self):
        ref = self.context["source_manifest"][0]["source_ref_id"]
        response = {
            "response_version": "decision-response-1.0", "summary": "Capacity needs review",
            "findings": [{"text": "Observed planning signal", "evidence_refs": [ref]}],
            "supporting_evidence": [ref], "root_cause_hypotheses": [],
            "business_impact": "Service may be affected", "recommended_actions": [],
            "uncertainty": "Further validation needed", "data_limitations": [],
            "referenced_run_id": self.context["planning_run_id"],
            "referenced_scenario_id": self.context["scenario_id"],
            "context_id": self.context["context_id"],
        }
        return json.dumps(response)

    @staticmethod
    def http_response(text, *, status="completed", part_type="output_text"):
        body = {"object": "response", "id": "resp_mock_33", "status": status,
                "model": FIXED_MODEL_ID,
                "output": [{"type": "message", "status": "completed", "role": "assistant",
                            "content": [{"type": part_type, "text": text}]}],
                "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}
        return GenerationHTTPResponse(200, json.dumps(body).encode(), "req_mock_gen_33")

    def test_api_schema_transformed_local_schema_unchanged(self):
        fmt = json.loads(self.envelope.wire)["text"]["format"]
        self.assertEqual((fmt["type"], fmt["strict"]), ("json_schema", True))
        self.assertNotIn('"uniqueItems"', json.dumps(fmt["schema"]))
        self.assertNotIn('"const"', json.dumps(fmt["schema"]))
        self.assertIn('"uniqueItems"', json.dumps(RESPONSE_SCHEMA))
        self.assertIn('"const"', json.dumps(RESPONSE_SCHEMA))
        self.assertEqual(json.loads(validated_count_wire(self.envelope))["text"]["format"], fmt)
        self.assertEqual(validate_response(self.valid_text().encode(), self.context,
                                           review=self.review)["summary"], "Capacity needs review")

    def test_structured_success_and_evidence(self):
        transport = MockTransport(self.http_response(self.valid_text()))
        evidence = generate_structured(self.envelope, self.count, self.context, self.review,
                                       self.credential, transport=transport)
        self.assertEqual(transport.calls, 1)
        self.assertEqual(transport.payload, self.envelope.wire)
        self.assertEqual(evidence.source, "REAL_API_STRUCTURED_GENERATION")
        self.assertEqual(evidence.schema_validation, "PASS")
        verify_real_structured_evidence(self.envelope, self.count, evidence)
        with self.assertRaises(PreparationRejected):
            verify_real_structured_evidence(self.envelope, self.count,
                                            replace(evidence, schema_validation="FAIL"))
        with self.assertRaises(PreparationRejected):
            verify_real_structured_evidence(self.envelope, self.count, object())

    def test_mock_and_stale_count_stop_before_network(self):
        transport = MockTransport(self.http_response(self.valid_text()))
        mock = TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  self.envelope.count_wire_sha256, 100, "mock-33")
        with self.assertRaises(PreparationRejected):
            generate_structured(self.envelope, mock, self.context, self.review,
                                self.credential, transport=transport)
        with self.assertRaises(PreparationRejected):
            generate_structured(self.envelope, replace(self.count, full_request_sha256="0" * 64),
                                self.context, self.review, self.credential, transport=transport)
        self.assertEqual(transport.calls, 0)

    def test_refusal_incomplete_empty_invalid_json_and_schema_rejected(self):
        cases = (
            (self.http_response("No", part_type="refusal"), "STRUCTURED_REFUSAL"),
            (self.http_response(self.valid_text(), status="incomplete"), "STRUCTURED_INCOMPLETE"),
            (self.http_response(""), "STRUCTURED_OUTPUT_EMPTY_OR_AMBIGUOUS"),
            (self.http_response("{bad json"), "STRUCTURED_JSON_INVALID"),
            (self.http_response('{"summary":"missing fields"}'),
             "STRUCTURED_LOCAL_VALIDATION_FAILED"),
        )
        for response, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(RealGenerationRejected) as caught:
                    generate_structured(self.envelope, self.count, self.context, self.review,
                                        self.credential, transport=MockTransport(response))
                self.assertEqual(caught.exception.code, code)

    def test_http_error_sanitized(self):
        body = b'{"error":{"type":"invalid_request_error","code":"bad_schema","param":"text.format.schema","message":"secret text"}}'
        transport = MockTransport(GenerationHTTPResponse(400, body, "req_error_33"))
        with self.assertRaises(RealGenerationRejected) as caught:
            generate_structured(self.envelope, self.count, self.context, self.review,
                                self.credential, transport=transport)
        self.assertEqual(caught.exception.error_param, "text.format.schema")
        self.assertEqual(transport.calls, 1)
        self.assertNotIn("secret text", repr(caught.exception))

    def test_local_rejection_exposes_safe_diagnostic_only(self):
        value = json.loads(self.valid_text())
        value["summary"] = "Secret planning value 92"
        response = self.http_response(json.dumps(value))
        with self.assertRaises(RealGenerationRejected) as caught:
            generate_structured(self.envelope, self.count, self.context, self.review,
                                self.credential, transport=MockTransport(response))
        self.assertEqual(caught.exception.code, "STRUCTURED_LOCAL_VALIDATION_FAILED")
        self.assertEqual(caught.exception.validation_diagnostic["reason_code"],
                         "NUMERIC_NARRATIVE_REQUIRES_REVIEW")
        self.assertEqual(caught.exception.validation_diagnostic["field_path"],
                         "response.summary")
        self.assertNotIn("Secret planning", repr(caught.exception))
