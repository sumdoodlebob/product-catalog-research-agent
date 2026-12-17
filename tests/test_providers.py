"""Offline wire checks with synthetic credentials and no network."""
import json
import os
import unittest
from unittest.mock import patch

import httpx

from agent.agent import build_agent, turn
from agent.middleware import ProviderError
from main import live_model


class Providers(unittest.IsolatedAsyncioTestCase):
    def test_invalid_settings(self):
        for override in [
            {"LLM_PROVIDER": "unknown"}, {"LLM_PROVIDER": "deepseek"},
            {"OPENAI_MODEL": " "}, {"OPENAI_API_KEY": " "},
            {"OPENAI_BASE_URL": "https://name:dummy@api.invalid"},
            {"OPENAI_BASE_URL": "http://remote.invalid/v1"},
            {"OPENAI_BASE_URL": "https://host.invalid:bad"},
            {"OPENAI_BASE_URL": "https://host.invalid/v1/chat/completions"},
        ]:
            with patch.dict(os.environ, {"OPENAI_API_KEY": "dummy", **override}, clear=True):
                with self.assertRaises(SystemExit) as err:
                    live_model()
                self.assertNotIn("dummy", str(err.exception))
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(SystemExit, "offline"):
                live_model()

    async def test_provider_requests(self):
        for settings, endpoint, name, key in [
            ({}, "https://api.deepseek.com", "deepseek-flash", "deep"),
            ({"LLM_PROVIDER": "openai"}, "https://api.openai.com/v1", "gpt-4.1-mini", "open"),
            ({"DEEPSEEK_API_KEY": "", "OPENAI_BASE_URL": "http://localhost:8000/v1/",
              "OPENAI_MODEL": "custom"}, "http://localhost:8000/v1", "custom", "open"),
            ({"DEEPSEEK_MODEL": "other", "DEEPSEEK_BASE_URL": "https://deep.invalid"},
             "https://deep.invalid", "other", "deep"),
        ]:
            def respond(request):
                self.assertEqual(str(request.url), endpoint + "/chat/completions")
                self.assertEqual(request.headers["Authorization"], "Bearer " + key)
                body = json.loads(request.content)
                self.assertEqual(body["model"], name)
                self.assertEqual(len(body["tools"]), 4)
                self.assertEqual("thinking" in body, key == "deep")
                return httpx.Response(200, json={"model": name, "id": "offline", "created": 1,
                    "object": "chat.completion", "choices": [{"index": 0, "finish_reason": "stop",
                    "message": {"role": "assistant", "content": "received"}}]})

            env = {"DEEPSEEK_API_KEY": "deep", "OPENAI_API_KEY": "open", **settings}
            with patch.dict(os.environ, env, clear=True), patch.object(
                    httpx.AsyncHTTPTransport, "handle_async_request",
                    httpx.MockTransport(respond).handle_async_request):
                state = await turn(build_agent(live_model()), "hello")
                self.assertEqual(state["messages"][-1].content, "received")

    async def test_redacted_auth_failure(self):
        marker = "synthetic-private-marker"
        def denied(request):
            return httpx.Response(401, json={"error": {"message": marker}})
        with patch.dict(os.environ, {"OPENAI_API_KEY": marker}, clear=True), patch.object(
                httpx.AsyncHTTPTransport, "handle_async_request",
                httpx.MockTransport(denied).handle_async_request):
            with self.assertLogs("agent.middleware", level="INFO") as logs:
                with self.assertRaisesRegex(ProviderError, "API key") as err:
                    await turn(build_agent(live_model()), "hello")
            self.assertNotIn(marker, str(err.exception) + str(logs.output))
