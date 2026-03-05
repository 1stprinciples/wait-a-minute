import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import eval.run_openrouter as run_or


class TestRunOpenRouter(unittest.TestCase):
    def test_load_api_key_env(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "env_key"}, clear=True):
            self.assertEqual(run_or.load_api_key(), "env_key")

    def test_load_api_key_envv(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            try:
                os.chdir(tmp)
                Path(".envv").write_text("OPENROUTER_API_KEY=envv_key\n")
                with mock.patch.dict(os.environ, {}, clear=True):
                    self.assertEqual(run_or.load_api_key(), "envv_key")
            finally:
                os.chdir(cwd)

    def test_preflight_dns_false(self):
        with mock.patch("socket.getaddrinfo", side_effect=OSError("dns")):
            self.assertFalse(run_or.preflight_dns("openrouter.ai"))

    def test_preflight_dns_true(self):
        with mock.patch("socket.getaddrinfo", return_value=[("ai", 0, 0, "", ("1.1.1.1", 443))]):
            self.assertTrue(run_or.preflight_dns("openrouter.ai"))

    def test_retry_then_success(self):
        attempts = {"count": 0}

        def fake_http_post_json(*args, **kwargs):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise run_or.urllib.error.HTTPError(url="x", code=429, msg="rate", hdrs=None, fp=None)
            return 200, {"choices": [{"message": {"content": "OK"}}], "usage": {"total_tokens": 4}}

        with mock.patch.object(run_or, "http_post_json", side_effect=fake_http_post_json):
            body, error, status, used_attempts = run_or.call_openrouter_with_retry(
                api_key="k",
                model="m",
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=20,
                temperature=0,
                timeout=5,
                max_retries=2,
                retry_base_sleep=0,
            )
        self.assertIsNotNone(body)
        self.assertIsNone(error)
        self.assertEqual(status, 200)
        self.assertEqual(used_attempts, 2)

    def test_empty_response_is_error(self):
        with mock.patch.object(
            run_or,
            "http_post_json",
            return_value=(200, {"choices": [{"message": {"content": "  "}}]}),
        ):
            body, error, status, attempts = run_or.call_openrouter_with_retry(
                api_key="k",
                model="m",
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=20,
                temperature=0,
                timeout=5,
                max_retries=0,
                retry_base_sleep=0,
            )
        self.assertIsNone(body)
        self.assertEqual(error, "empty_response_content")
        self.assertEqual(status, 200)
        self.assertEqual(attempts, 1)

    def test_model_precheck_fetch_ids(self):
        payload = {"data": [{"id": "openai/gpt-5.2"}, {"id": "anthropic/claude-opus-4.6"}]}

        class FakeResp:
            def read(self):
                return json.dumps(payload).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        with mock.patch("urllib.request.urlopen", return_value=FakeResp()):
            ids = run_or.fetch_live_model_ids("k", timeout=5)
        self.assertIn("openai/gpt-5.2", ids)
        self.assertIn("anthropic/claude-opus-4.6", ids)


if __name__ == "__main__":
    unittest.main()
