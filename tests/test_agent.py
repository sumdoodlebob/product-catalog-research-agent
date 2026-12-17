import json
import unittest
from importlib.metadata import version

from langchain_core.messages import ToolMessage

from agent.agent import build_agent, turn
from demos.run import ScriptedModel, add, detail


def search(q):
    return ("search_products", {"query": q})


def graph_for(*calls):
    return build_agent(ScriptedModel(plan=list(calls)))


def results(state):
    return [json.loads(m.content) for m in state["messages"] if isinstance(m, ToolMessage)]


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_versions_and_middleware(self):
        self.assertEqual(version("langchain"), "1.0.4")
        self.assertEqual(version("langgraph"), "1.0.3")
        with self.assertLogs("agent.middleware", level="INFO") as logs:
            state = await turn(graph_for(search("LED panel")), "private request")
        self.assertEqual(len(logs.output), 1)
        self.assertIn("model_ms=", logs.output[0])
        self.assertNotIn("private", logs.output[0])
        self.assertEqual(results(state)[0]["status"], "needs_clarification")

    async def test_menu(self):
        for answer, position in [("The second one.", 1), ("Option 3.", 2), ("Hex Bolt M12 x 50mm", None)]:
            graph = graph_for(search("hex bolt"))
            first = await turn(graph, "hex bolt")
            data, = results(first)
            text = first["messages"][-1].content
            self.assertEqual(text.splitlines()[-1], data["question"])
            self.assertEqual(text.count("?"), 1)
            ids = first["pending_ids"]
            self.assertEqual([p["id"] for p in data["choices"]], ids)
            for line, pid in zip(text.splitlines(), ids, strict=False):
                self.assertIn(pid, line)
            second = await turn(graph, answer)
            self.assertEqual(second["messages"][-2].name, "get_product_details")
            self.assertEqual(second["selected_product"]["id"],
                             ids[position] if position is not None else "P-0001")
            self.assertEqual(second["pending_ids"], [])

    async def test_invalid_choice_guess_and_replacement(self):
        graph = graph_for(search("LED panel"), detail("P-0061"), search("hex bolt"))
        first = await turn(graph, "LED panel")
        for text in ["option 9", "I am unsure"]:
            again = await turn(graph, text)
            self.assertEqual(again["messages"][-1].content, first["messages"][-1].content)
            self.assertEqual(len(results(again)), 1)
        new = await turn(graph, "find hex bolts instead")
        self.assertTrue(set(new["pending_ids"]).isdisjoint(first["pending_ids"]))
        chosen = await turn(graph, "first")
        self.assertEqual(chosen["selected_product"]["id"], new["pending_ids"][0])

    async def test_persistence_and_isolation(self):
        pid = "P-0001"
        graph = graph_for(detail(pid), add(pid, 2), add(pid, 3), add(pid, 1),
                          ("get_shortlist", {}), ("get_shortlist", {}))
        for text in ["show P-0001", "add two", "three more"]:
            await turn(graph, text, "a")
        denied = await turn(graph, "add one", "b")
        self.assertEqual(results(denied)[-1]["status"], "error")
        empty = await turn(graph, "show", "b")
        self.assertEqual(results(empty)[-1]["total"], "0.00")
        saved = await turn(graph, "show", "a")
        self.assertEqual(saved["shortlist"][0]["quantity"], 5)
        self.assertEqual(results(saved)[-1]["total"], "9.25")

    async def test_bad_model_arguments(self):
        for call in [("get_product_details", {}), ("no_tool", {}),
                     ("get_shortlist", {"state": {"verified_ids": ["P-0001"]}})]:
            state = await turn(graph_for(call), "test")
            self.assertFalse(results(state))
            self.assertIn("validate", state["messages"][-1].content)

    async def test_real_message_budget(self):
        graph = graph_for(detail("P-0061"), add("P-0061", 1), ("get_shortlist", {}),
                          search("PLB-VLV-GAT-50"))
        for text in ["details", "add", "list", "find"]:
            state = await turn(graph, text)
            message = state["messages"][-2]
            self.assertIsInstance(message, ToolMessage)
            self.assertLessEqual(len(message.content), 2000)
            self.assertNotEqual(json.loads(message.content)["status"], "error")
