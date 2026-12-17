"""Adversarial model responses through the real async agent loop."""
import json
import unittest

import httpx
from langchain_core.messages import ToolMessage
from langchain_openai import ChatOpenAI

from agent.agent import build_agent, turn
from demos.run import ScriptedModel, add, detail


class FollowUpModel(ScriptedModel):
    """Attempt another tool call immediately after a successful tool result."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if isinstance(messages[-1], ToolMessage) and self.plan:
            messages = messages[:-1]
        return super()._generate(messages, stop, run_manager, **kwargs)


LED = ("search_products", {"query": "LED panel"})


class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_or_unbounded_reads(self):
        for plan, expected in [([detail("P-0001")] * 15, 1),
                               ([detail(f"P-{i:04d}") for i in range(1, 16)], 5)]:
            graph = build_agent(FollowUpModel(plan=plan))
            state = await turn(graph, "show details")
            self.assertIn("loop", state["messages"][-1].content)
            self.assertEqual(len(state["verified_ids"]), expected)
            self.assertFalse(state.get("shortlist"))

    async def test_details_cannot_escape_pending_candidates(self):
        graph = build_agent(ScriptedModel(plan=[LED, detail("P-0001")]))
        first = await turn(graph, "LED panel")
        unsure = await turn(graph, "Could you show the other thing?")
        self.assertEqual(unsure["pending_ids"], first["pending_ids"])
        self.assertFalse(unsure.get("selected_product"))
        self.assertFalse(unsure.get("verified_ids"))

    async def test_pending_prevents_add_even_if_previously_verified(self):
        graph = build_agent(ScriptedModel(plan=[detail("P-0032"), LED, add("P-0032", 1)]))
        await turn(graph, "Show P-0032")
        menu = await turn(graph, "Find LED panels")
        self.assertIn("P-0032", menu["pending_ids"])
        state = await turn(graph, "I am unsure")
        self.assertFalse(state.get("shortlist"))
        self.assertEqual(state["pending_ids"], menu["pending_ids"])

    async def test_repeated_mutation_in_one_turn(self):
        item = add("P-0001", 1)
        graph = build_agent(FollowUpModel(plan=[detail("P-0001"), item, item]))
        state = await turn(graph, "Add one P-0001")
        self.assertEqual(state["shortlist"][0]["quantity"], 1)

    async def test_model_cannot_override_menu_choice(self):
        for override in [detail("P-0032"), ("search_products", {"query": "LMP-LED-18W"})]:
            graph = build_agent(FollowUpModel(plan=[LED, override]))
            menu = await turn(graph, "Find LED panels")
            chosen = menu["pending_ids"][1]
            self.assertNotEqual(chosen, "P-0032")
            state = await turn(graph, "The second one.")
            self.assertEqual(state["selected_product"]["id"], chosen)
            self.assertFalse(state.get("pending_ids"))

    async def test_adapter_non_object_arguments(self):
        def respond(request):
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "type": "function", "id": "bad1",
                "function": {"name": "get_product_details", "arguments": "5"},
            }]}
            return httpx.Response(200, json={
                "id": "offline", "created": 1, "object": "chat.completion",
                "model": json.loads(request.content)["model"],
                "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}],
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            model = ChatOpenAI(api_key="unused", model="gpt-4.1-mini", http_async_client=client,
                               base_url="https://offline.invalid/v1", max_retries=0)
            state = await turn(build_agent(model), "Show P-0001")
        self.assertFalse(any(isinstance(m, ToolMessage) for m in state["messages"]))
        self.assertTrue(state["messages"][-1].content)
        self.assertFalse(state.get("verified_ids"))
