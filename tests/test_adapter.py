"""Exercise the installed OpenAI adapter without sending data off machine."""
import json
import unittest

import httpx
from langchain_openai import ChatOpenAI

from agent.agent import build_agent, turn


class Adapter(unittest.IsolatedAsyncioTestCase):
    async def test_wire_format(self):
        requests = []

        def respond(request):
            data = json.loads(request.content)
            requests.append(data)
            if len(requests) == 1:
                message = {"role": "assistant", "content": None, "tool_calls": [{
                    "type": "function", "id": "read1", "function": {
                        "name": "get_product_details",
                        "arguments": json.dumps({"product_id": "P-0061"}),
                    },
                }]}
            else:
                message = {"role": "assistant", "content": "Done"}
            return httpx.Response(200, json={
                "id": "offline", "created": 1, "object": "chat.completion", "model": data["model"],
                "choices": [{"index": 0, "message": message,
                             "finish_reason": "tool_calls" if len(requests) == 1 else "stop"}],
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            model = ChatOpenAI(api_key="unused", model="gpt-4.1-mini", http_async_client=client,
                               base_url="https://offline.invalid/v1", max_retries=0)
            await turn(build_agent(model), "Show P-0061")

        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0]["messages"][0]["role"], "system")
        self.assertEqual([t["function"]["name"] for t in requests[0]["tools"]],
                         ["search_products", "get_product_details", "add_to_shortlist", "get_shortlist"])
        result = requests[1]["messages"][-1]
        self.assertEqual(result["role"], "tool")
        self.assertEqual(result["tool_call_id"], "read1")
        self.assertLessEqual(len(result["content"]), 2000)
        self.assertTrue(json.loads(result["content"])["description_truncated"])
