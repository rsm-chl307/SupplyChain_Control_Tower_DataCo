"""Offline tests for the one-shot Stage 3.2 real-generation adapter."""
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_controls import (
    BASIC_TEXT_OUTPUT_TOKENS, TokenCountEvidence,
    prepare_basic_text_envelope, validated_count_wire,
)
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, PreparationRejected, build_context
from src.ai_copilot.real_basic_generation import (
    GenerationHTTPResponse, RealGenerationRejected, generate_basic_text,
    verify_real_generation_evidence,
)
from src.ai_copilot.real_token_count import RealAPITokenCountEvidence
from src.synthetic_context import SyntheticHarness


class MockGenerationTransport:
    def __init__(self, response):
        self.response = response
        self.calls = 0
        self.payload = None
        self.credential_seen = False

    def generate(self, payload, *, api_key, timeout_seconds):
        self.calls += 1
        self.payload = payload
        self.credential_seen = api_key == "sk-fake-stage32-validation-only"
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class RealBasicGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review
        context = build_context(cls.review, role="PLANNER", now=datetime.now(timezone.utc))
        cls.envelope = prepare_basic_text_envelope(context, "Summarize one risk.", review=cls.review)
        cls.count = RealAPITokenCountEvidence(
            "REAL_API", FIXED_MODEL_ID, cls.envelope.context_id,
            cls.envelope.wire_sha256, cls.envelope.count_wire_sha256,
            100, "req_mock_count_32", datetime.now(timezone.utc).isoformat(), 200)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "openai_api_key"
        path.write_text("sk-fake-stage32-validation-only\n", encoding="ascii")
        path.chmod(0o600)
        self.credential = credential_provider("local_validation", path=path)

    @staticmethod
    def response(*, status="completed", usage=None, output=None):
        if usage is None:
            usage = {"input_tokens": 100, "output_tokens": 12, "total_tokens": 112,
                     "input_tokens_details": {"cached_tokens": 0},
                     "output_tokens_details": {"reasoning_tokens": 2}}
        if output is None:
            output = [{"type": "message", "status": "completed", "role": "assistant",
                       "content": [{"type": "output_text", "text": "One risk needs review."}]}]
        body = {"object": "response", "id": "resp_mock_32", "status": status,
                "model": FIXED_MODEL_ID, "output": output, "usage": usage}
        return GenerationHTTPResponse(200, json.dumps(body).encode(), "req_mock_gen_32")

    def test_basic_text_generation_evidence_and_usage(self):
        self.assertEqual(self.envelope.max_output_tokens, BASIC_TEXT_OUTPUT_TOKENS)
        self.assertEqual(json.loads(self.envelope.wire)["text"], {"format": {"type": "text"}})
        self.assertEqual(json.loads(validated_count_wire(self.envelope))["model"], FIXED_MODEL_ID)
        transport = MockGenerationTransport(self.response())
        evidence = generate_basic_text(self.envelope, self.count, self.credential,
                                       transport=transport)
        self.assertEqual(transport.calls, 1)
        self.assertEqual(transport.payload, self.envelope.wire)
        self.assertTrue(transport.credential_seen)
        self.assertEqual((evidence.input_tokens, evidence.output_tokens, evidence.total_tokens),
                         (100, 12, 112))
        self.assertEqual(evidence.reasoning_output_tokens, 2)
        verify_real_generation_evidence(self.envelope, self.count, evidence)
        self.assertNotIn("sk-fake", repr(evidence))

    def test_offline_mock_or_stale_count_rejected_before_network(self):
        transport = MockGenerationTransport(self.response())
        mock = TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  self.envelope.count_wire_sha256, 100, "mock-32")
        with self.assertRaises(PreparationRejected):
            generate_basic_text(self.envelope, mock, self.credential, transport=transport)
        with self.assertRaises(PreparationRejected):
            generate_basic_text(self.envelope, replace(self.count, full_request_sha256="0" * 64),
                                self.credential, transport=transport)
        self.assertEqual(transport.calls, 0)

    def test_http_error_sanitized_without_retry(self):
        body = json.dumps({"error": {"type": "invalid_request_error", "code": "bad_request",
                                     "param": "model", "message": "sk-fake-stage32-validation-only"}}).encode()
        transport = MockGenerationTransport(GenerationHTTPResponse(400, body, "req_error_32"))
        with self.assertRaises(RealGenerationRejected) as caught:
            generate_basic_text(self.envelope, self.count, self.credential, transport=transport)
        self.assertEqual(transport.calls, 1)
        self.assertEqual((caught.exception.http_status, caught.exception.error_param), (400, "model"))
        self.assertNotIn("sk-fake", repr(caught.exception))

    def test_incomplete_empty_and_invalid_usage_rejected(self):
        for response in (
            self.response(status="incomplete"),
            self.response(output=[]),
            self.response(usage={"input_tokens": 100, "output_tokens": 12, "total_tokens": 113}),
        ):
            with self.subTest(response=response.body[:20]):
                with self.assertRaises(RealGenerationRejected):
                    generate_basic_text(self.envelope, self.count, self.credential,
                                        transport=MockGenerationTransport(response))

    def test_missing_key_stops_before_network(self):
        path = Path(self.temp.name) / "missing_key"
        transport = MockGenerationTransport(self.response())
        with self.assertRaises(CredentialUnavailable):
            generate_basic_text(self.envelope, self.count,
                                credential_provider("local_validation", path=path),
                                transport=transport)
        self.assertEqual(transport.calls, 0)
