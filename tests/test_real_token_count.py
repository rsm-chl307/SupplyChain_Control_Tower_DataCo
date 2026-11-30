"""No-network contract tests for the one-shot REAL_API Count adapter."""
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
    verify_count_for_offline_accounting,
)
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, PreparationRejected, build_context
from src.ai_copilot.real_token_count import (
    CountHTTPResponse, RealAPITokenCountEvidence, RealCountRejected,
    count_real_input_tokens, verify_real_count_evidence,
)
from src.synthetic_context import SyntheticHarness


class MockCountTransport:
    def __init__(self, response):
        self.response = response
        self.calls = 0
        self.payload = None
        self.key_was_received = False

    def count(self, payload, *, api_key, timeout_seconds):
        self.calls += 1
        self.payload = payload
        self.key_was_received = api_key.startswith("sk-")
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class RealTokenCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        cls.context = build_context(cls.review, role="PLANNER", now=datetime.now(timezone.utc))
        cls.envelope = prepare_envelope(cls.context, "Inspect service risk", review=cls.review)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "openai_api_key"
        path.write_text("sk-fake-count-test-only\n", encoding="ascii")
        path.chmod(0o600)
        self.credential = credential_provider("local_validation", path=path)

    def test_count_success_binds_full_and_projection_fingerprints(self):
        transport = MockCountTransport(CountHTTPResponse(
            200, b'{"object":"response.input_tokens","input_tokens":4321}', "req_mock_count_1"))
        evidence = count_real_input_tokens(self.envelope, self.credential, transport=transport)
        self.assertEqual(transport.calls, 1)
        self.assertTrue(transport.key_was_received)
        self.assertEqual(transport.payload, validated_count_wire(self.envelope))
        self.assertEqual(json.loads(transport.payload)["model"], FIXED_MODEL_ID)
        self.assertEqual(evidence.source, "REAL_API")
        self.assertEqual(evidence.input_tokens, 4321)
        self.assertEqual(evidence.full_request_sha256, self.envelope.wire_sha256)
        self.assertEqual(verify_real_count_evidence(self.envelope, evidence), 4321)
        self.assertNotIn("sk-fake", repr(evidence))
        schema = json.loads(transport.payload)["text"]["format"]["schema"]
        self.assertEqual(schema["properties"]["response_version"]["enum"],
                         ["decision-response-1.0"])
        self.assertNotIn("uniqueItems", json.dumps(schema))
        self.assertNotIn('"const"', json.dumps(schema))

    def test_mock_and_real_evidence_cannot_be_interchanged(self):
        mock = TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  self.envelope.count_wire_sha256, 4321, "mock-count")
        with self.assertRaises(PreparationRejected):
            verify_real_count_evidence(self.envelope, mock)
        real = RealAPITokenCountEvidence("REAL_API", FIXED_MODEL_ID,
            self.envelope.context_id, self.envelope.wire_sha256,
            self.envelope.count_wire_sha256, 4321, "req_mock_count_1",
            datetime.now(timezone.utc).isoformat(), 200)
        with self.assertRaises(PreparationRejected):
            verify_count_for_offline_accounting(self.envelope, real)

    def test_http_error_reports_only_allowlisted_metadata(self):
        body = json.dumps({"error": {"type": "invalid_request_error",
            "code": "invalid_schema", "param": "text.format.schema",
            "message": "sensitive prompt sk-fake-count-test-only"}}).encode()
        transport = MockCountTransport(CountHTTPResponse(400, body, "req_safe_1"))
        with self.assertRaises(RealCountRejected) as caught:
            count_real_input_tokens(self.envelope, self.credential, transport=transport)
        error = caught.exception
        self.assertEqual((error.http_status, error.request_id, error.error_type,
                          error.error_code, error.error_param),
                         (400, "req_safe_1", "invalid_request_error", "invalid_schema",
                          "text.format.schema"))
        self.assertNotIn("sensitive", repr(error))
        self.assertNotIn("sk-fake", repr(error))
        unsafe = MockCountTransport(CountHTTPResponse(400, b'{"error":{"param":"secret value"}}',
                                                       "req_unsafe_2"))
        with self.assertRaises(RealCountRejected) as caught:
            count_real_input_tokens(self.envelope, self.credential, transport=unsafe)
        self.assertIsNone(caught.exception.error_param)

    def test_tampered_envelope_or_evidence_rejected_before_request(self):
        transport = MockCountTransport(CountHTTPResponse(
            200, b'{"object":"response.input_tokens","input_tokens":4321}', "req_mock_count_1"))
        with self.assertRaises(PreparationRejected):
            count_real_input_tokens(replace(self.envelope, wire_sha256="0" * 64),
                                    self.credential, transport=transport)
        self.assertEqual(transport.calls, 0)
        evidence = RealAPITokenCountEvidence("REAL_API", FIXED_MODEL_ID,
            self.envelope.context_id, "0" * 64, self.envelope.count_wire_sha256,
            4321, "req_mock_count_1", datetime.now(timezone.utc).isoformat(), 200)
        with self.assertRaises(PreparationRejected):
            verify_real_count_evidence(self.envelope, evidence)

    def test_http_error_is_sanitized_and_never_retried(self):
        transport = MockCountTransport(CountHTTPResponse(
            401, b'{"error":"sk-fake-secret-should-not-appear"}', "req_mock_count_2"))
        with self.assertRaises(RealCountRejected) as caught:
            count_real_input_tokens(self.envelope, self.credential, transport=transport)
        self.assertEqual(transport.calls, 1)
        self.assertEqual(caught.exception.http_status, 401)
        self.assertNotIn("sk-fake-secret", str(caught.exception))

    def test_timeout_and_bad_response_fail_closed(self):
        timeout = MockCountTransport(TimeoutError("sk-fake-secret-should-not-appear"))
        with self.assertRaises(RealCountRejected) as caught:
            count_real_input_tokens(self.envelope, self.credential, transport=timeout)
        self.assertEqual(timeout.calls, 1)
        self.assertNotIn("sk-fake-secret", str(caught.exception))
        bad = MockCountTransport(CountHTTPResponse(200, b'{"input_tokens":1}', "req_bad"))
        with self.assertRaises(RealCountRejected):
            count_real_input_tokens(self.envelope, self.credential, transport=bad)


if __name__ == "__main__":
    unittest.main()
