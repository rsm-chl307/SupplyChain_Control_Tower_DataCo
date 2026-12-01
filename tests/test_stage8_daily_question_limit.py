"""Stage 8: Secrets-configurable per-process daily question cap (default 30, max 500)."""
import socket
import unittest
from unittest.mock import patch

from dashboard.copilot_view import fake_result
from src.ai_copilot import cloud_ai_service as service_module
from src.ai_copilot.cloud_access import authenticate_ai_access
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService, daily_question_limit
from src.ai_copilot.provider_base import FakeProvider
from tests import test_stage7_cloud_tool_service as stage7
from tests.test_stage7_cloud_tool_service import FakeTransport


class DailyQuestionLimitParsingTests(unittest.TestCase):
    def test_default_and_valid_overrides(self):
        self.assertEqual(daily_question_limit({}), 30)
        self.assertEqual(daily_question_limit({"AI_PROCESS_DAILY_QUESTION_LIMIT": 1}), 1)
        self.assertEqual(daily_question_limit({"AI_PROCESS_DAILY_QUESTION_LIMIT": 500}), 500)

    def test_invalid_overrides_fail_closed(self):
        for value in (0, 501, 10_000, -1, "500", 500.0, True, None.__class__):
            with self.subTest(value=value):
                with self.assertRaises(CloudAIRejected) as caught:
                    daily_question_limit({"AI_PROCESS_DAILY_QUESTION_LIMIT": value})
                self.assertEqual(caught.exception.code, "CONFIGURATION_UNAVAILABLE")


class DailyQuestionLimitServiceTests(unittest.TestCase):
    """Borrows the Stage 7 fixtures (synthetic Brief, fake transport, no network)."""

    setUpClass = classmethod(stage7.CloudToolServiceTests.setUpClass.__func__)
    tearDownClass = classmethod(stage7.CloudToolServiceTests.tearDownClass.__func__)
    setUp = stage7.CloudToolServiceTests.setUp
    ask = stage7.CloudToolServiceTests.ask
    rejected = stage7.CloudToolServiceTests.rejected

    def _fresh_session(self, now):
        session = {}
        self.assertTrue(authenticate_ai_access("test-only-password", self.settings, session, now=now))
        return session

    def test_override_raises_and_lowers_the_shared_daily_cap(self):
        settings = {**self.settings, "AI_PROCESS_DAILY_QUESTION_LIMIT": 2}
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        for index, now in enumerate((101.0, 300.0)):
            self.ask(transport, settings=settings, now=now, question=f"Service risk {index}?")
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, settings=settings, now=500.0, session=self._fresh_session(450.0),
                     question="Service risk again?")
        self.assertEqual(caught.exception.code, "RATE_LIMIT_EXCEEDED")
        self.assertEqual(len(transport.payloads), 4)  # Two questions x two turns, then blocked.

    def test_override_above_default_allows_more_than_thirty(self):
        settings = {**self.settings, "AI_PROCESS_DAILY_QUESTION_LIMIT": 40}
        transport = FakeTransport(no_call_text="I can only answer Planning questions.")
        now = 1_000.0
        for index in range(35):  # New session every 8 questions; spacing respects the window.
            if index % 8 == 0:
                session = self._fresh_session(now)
            self.ask(transport, settings=settings, session=session, now=now,
                     question=f"Off-topic question {index}?")
            now += 25.0
        self.assertEqual(len(transport.payloads), 35)

    def test_invalid_override_blocks_before_dispatch(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        settings = {**self.settings, "AI_PROCESS_DAILY_QUESTION_LIMIT": 501}
        self.rejected("CONFIGURATION_UNAVAILABLE", transport, settings=settings)
        self.assertEqual(transport.payloads, [])

    def test_fake_path_uses_the_same_cap(self):
        settings = {k: v for k, v in self.settings.items()
                    if k in ("AI_ACCESS_SALT_HEX", "AI_ACCESS_SCRYPT_HEX")}  # Fake path settings.
        settings["AI_PROCESS_DAILY_QUESTION_LIMIT"] = 1
        provider = FakeProvider(fake_result(self.review, "Inspect capacity"))
        execute = lambda bound: provider.execute(bound.provider_request)  # noqa: E731
        service = CloudAIService()
        service.ask(self.session, settings, self.review, "Inspect capacity", execute, now=101.0)
        with self.assertRaises(CloudAIRejected) as caught:
            service.ask(self._fresh_session(200.0), settings, self.review, "Inspect demand",
                        execute, now=201.0)
        self.assertEqual(caught.exception.code, "RATE_LIMIT_EXCEEDED")


if __name__ == "__main__":
    unittest.main()
