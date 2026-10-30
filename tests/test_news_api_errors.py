"""Offline API-error handling tests: fake SDK, synthetic key, no network."""
from datetime import date
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import news

SENSITIVE = "test-secret-do-not-print"
CONFIG = {
    "ai": {"model": "test-model", "max_output_tokens": 100},
    "news": {"allowed_domains": ["coachingfederation.org"], "lookback_days": 7, "fallback_days": 30},
}


class FakeAPIError(Exception):
    def __init__(self, status=429, code=None, body=None, error_type=None, headers=None):
        super().__init__(SENSITIVE + " raw API response")
        self.status_code = status
        self.code = code
        self.body = body
        self.type = error_type
        self.response = SimpleNamespace(headers=headers or {})


class NewsAPIErrorsTests(unittest.TestCase):
    def research_error(self, error):
        client = SimpleNamespace(responses=SimpleNamespace(create=Mock(side_effect=error)))
        constructor = Mock(return_value=client)
        with patch.dict("sys.modules", {"openai": SimpleNamespace(OpenAI=constructor)}), \
             patch.dict("os.environ", {"OPENAI_API_KEY": SENSITIVE}):
            with self.assertRaises(news.NewsError) as result:
                news.research(CONFIG, date(2026, 10, 30), "professional coaching")
        constructor.assert_called_once_with(timeout=90.0, max_retries=0)
        client.responses.create.assert_called_once()
        message = str(result.exception)
        self.assertNotIn(SENSITIVE, message)
        return message

    def test_specific_billing_codes_are_distinguished(self):
        cases = {
            "credit_balance_exhausted": "API credit balance exhausted",
            "project_spend_limit_exceeded": "API project spend limit reached",
            "organization_spend_limit_exceeded": "API organization spend limit reached",
            "organization_usage_limit_exceeded": "API organization usage limit reached",
            "usage_limit_exceeded": "API billing or usage limit reached",
        }
        for code, expected in cases.items():
            with self.subTest(code=code):
                message = self.research_error(FakeAPIError(code=code))
                self.assertIn(expected, message)
                self.assertIn("Repeating this request will not restore access", message)
                self.assertIn("-NoAi", message)
                self.assertNotIn("retry manually", message)

    def test_sdk_flat_and_nested_body_shapes(self):
        for body in (
            {"code": "credit_balance_exhausted", "message": SENSITIVE},
            {"error": {"code": "credit_balance_exhausted", "message": SENSITIVE}},
        ):
            with self.subTest(body_shape="nested" if "error" in body else "flat"):
                message = self.research_error(FakeAPIError(body=body))
                self.assertIn("API credit balance exhausted", message)

    def test_legacy_quota_and_broad_type_are_supported(self):
        for error in (
            FakeAPIError(code="insufficient_quota"),
            FakeAPIError(body={"type": "insufficient_quota", "message": SENSITIVE}),
            FakeAPIError(body={"error": {"type": "insufficient_quota", "message": SENSITIVE}}),
            FakeAPIError(error_type="insufficient_quota"),
        ):
            self.assertIn("API quota or billing limit reached", self.research_error(error))

    def test_specific_body_code_takes_precedence_over_broad_type(self):
        message = self.research_error(FakeAPIError(
            code="insufficient_quota",
            body={"error": {"code": "project_spend_limit_exceeded", "type": "insufficient_quota"}}))
        self.assertIn("API project spend limit reached", message)

    def test_temporary_limits_honor_retry_after_without_replaying(self):
        for code in ("rate_limit_exceeded", "slow_down"):
            with self.subTest(code=code):
                message = self.research_error(FakeAPIError(code=code, headers={"retry-after": "6.2"}))
                self.assertIn("Temporary API rate limit reached (" + code + ")", message)
                self.assertIn("Wait at least 7 seconds", message)
                self.assertNotIn("credit balance exhausted", message)

    def test_unknown_429_is_not_assumed_to_be_quota_or_rate(self):
        message = self.research_error(FakeAPIError(
            code=SENSITIVE, body={"code": {"malformed": SENSITIVE}, "message": SENSITIVE},
            headers={"retry-after": SENSITIVE}))
        self.assertIn("HTTP 429, but the limit type is unavailable", message)
        self.assertNotIn("Temporary API rate", message)
        self.assertNotIn("API quota or billing limit reached", message)

    def test_auth_and_overload_errors_are_safe(self):
        for status in (401, 403):
            self.assertIn("API authentication or model access failed",
                          self.research_error(FakeAPIError(status=status)))
        message = self.research_error(FakeAPIError(
            status=503, code="server_is_overloaded", headers={"Retry-After": "12"}))
        self.assertIn("API model temporarily overloaded", message)
        self.assertIn("Wait at least 12 seconds", message)

    def test_invalid_or_long_retry_after_remains_private(self):
        for header in (SENSITIVE, "-1", "nan", "inf", "999999999999999"):
            with self.subTest(header=header):
                message = self.research_error(FakeAPIError(
                    code="rate_limit_exceeded", headers={"retry-after": header}))
                self.assertIn("Follow Retry-After if supplied", message)
                self.assertNotIn("Wait at least", message)

    def test_success_still_uses_no_sdk_retries_and_original_model(self):
        response = SimpleNamespace(
            status="completed", output_text='{"stories": []}', id="synthetic-response",
            model_dump=Mock(return_value={"output": [], "usage": {"total_tokens": 0}}))
        create = Mock(return_value=response)
        constructor = Mock(return_value=SimpleNamespace(responses=SimpleNamespace(create=create)))
        with patch.dict("sys.modules", {"openai": SimpleNamespace(OpenAI=constructor)}), \
             patch.dict("os.environ", {"OPENAI_API_KEY": SENSITIVE}):
            stories, evidence = news.research(CONFIG, date(2026, 10, 30), "professional coaching")
        self.assertEqual(stories, [])
        constructor.assert_called_once_with(timeout=90.0, max_retries=0)
        self.assertEqual(create.call_args.kwargs["model"], "test-model")
        self.assertEqual(evidence["response_id"], "synthetic-response")


if __name__ == "__main__":
    unittest.main()
