"""Opt in explicitly. This test sends the synthetic prompt to the provider."""
import asyncio
import os
import unittest

from agent.agent import build_agent, turn
from main import live_model


@unittest.skipUnless(os.getenv("RUN_LIVE") == "1" and
                     (os.getenv("OPENAI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")),
                     "requires RUN_LIVE=1 and a provider key")
class Live(unittest.IsolatedAsyncioTestCase):
    async def test_replace_or_dismiss_menu(self):
        graph = build_agent(live_model())

        async def check(text, action, expected):
            first = await turn(graph, "Find LED panels", text)
            self.assertEqual(set(first["pending_ids"]), {"P-0032", "P-0033"})
            state = await turn(graph, text, text)
            new = state["messages"][len(first["messages"]):]
            calls = [c for m in new for c in getattr(m, "tool_calls", [])]
            self.assertEqual([c["name"] for c in calls], ["search_products"], text)
            self.assertEqual(calls[0]["args"].get("action", "fresh"), action, text)
            self.assertTrue(set(first["pending_ids"]).isdisjoint(state["pending_ids"]))
            if expected:
                self.assertTrue(expected.intersection(state["pending_ids"]), text)
            else:
                self.assertFalse(state["pending_ids"])
                self.assertEqual(set(state["rejected_ids"]), set(first["pending_ids"]))

        await asyncio.gather(
            check("None of those, find cables instead", "fresh", {"P-0010", "P-0011"}),
            check("Forget those, show me gloves", "fresh", {"P-0050"}),
            check("Neither, I want bolts instead", "fresh", {"P-0001", "P-0002"}),
            check("None", "reject", set()),
            check("Actually, find something else", "more", set()),
        )

    async def test_lookup(self):
        with self.assertLogs("agent.middleware", level="INFO") as logs:
            state = await turn(build_agent(live_model()), "Show details for product ID P-0001.")
        self.assertTrue(any("model_ms=" in line for line in logs.output))
        self.assertEqual(state["selected_product"]["id"], "P-0001")
        self.assertIn("1.85", state["messages"][-1].content)
