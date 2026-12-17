import json
import threading
import unittest
from copy import deepcopy
from unittest.mock import patch

from langchain_core.utils.function_calling import convert_to_openai_tool

from agent.state import add_shortlist_items
from agent.tools import (
    TOOLS, add_to_shortlist, catalog, get_product_details, get_shortlist, index,
    search_products, select,
)


class ReducerTests(unittest.TestCase):
    def test_merge_replace_clear_and_no_mutation(self):
        a = {"id": "a", "quantity": 1}
        b = {"id": "b", "quantity": 2}
        current, delta = [a], [b, a]
        original = deepcopy((current, delta))
        self.assertEqual(add_shortlist_items(None, delta), delta)
        self.assertEqual(add_shortlist_items(current, delta), [{**a, "quantity": 2}, b])
        self.assertEqual(add_shortlist_items(current, {"replace": [b]}), [b])
        self.assertEqual(add_shortlist_items(current, {"replace": []}), [])
        self.assertEqual(add_shortlist_items(current, None), [])
        self.assertEqual((current, delta), original)


class ToolTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, tool, state, **args):
        result = await tool.ainvoke({
            "type": "tool_call", "name": tool.name, "id": "test",
            "args": {"state": state, **args},
        })
        msg, = result.update["messages"]
        self.assertEqual(msg.tool_call_id, "test")
        self.assertLessEqual(len(msg.content), 2000)
        return result.update, json.loads(msg.content)

    def test_model_schema(self):
        schemas = [convert_to_openai_tool(t)["function"]["parameters"]["properties"]
                   for t in TOOLS]
        self.assertEqual([set(s) for s in schemas],
                         [{"query", "action"}, {"product_id"}, {"product_id", "quantity"}, set()])
        self.assertEqual(schemas[2]["quantity"]["type"], "integer")

    async def test_search_off_event_loop_and_provenance(self):
        loop_thread = threading.get_ident()
        rank = index.rank

        def check_thread(query):
            self.assertNotEqual(threading.get_ident(), loop_thread)
            return rank(query)

        with patch.object(index, "rank", check_thread):
            state, body = await self.call(search_products, {}, query="FST-HB-M12X50")
        self.assertEqual(body["status"], "selected")
        self.assertEqual(state["verified_ids"], ["P-0001"])
        self.assertEqual(state["selected_product"]["id"], "P-0001")
        _, body = await self.call(add_to_shortlist, state, product_id="P-0001", quantity=1)
        self.assertEqual(body["status"], "added")

    async def test_pending_choices_and_reset(self):
        state, body = await self.call(search_products, {}, query="hex bolt")
        self.assertEqual(body["status"], "needs_clarification")
        self.assertTrue(body["question"])
        self.assertEqual(state["pending_ids"], [c["id"] for c in body["choices"]])
        self.assertLessEqual(len(state["pending_ids"]), 5)
        _, bad = await self.call(get_product_details, state, product_id="P-0061")
        self.assertEqual(bad["status"], "error")
        chosen = state["pending_ids"][1]
        _, bad = await self.call(add_to_shortlist, state, product_id=chosen, quantity=1)
        self.assertEqual(bad["status"], "error")
        resolved, _ = await self.call(get_product_details, state, product_id=chosen)
        self.assertEqual(resolved["verified_ids"], [chosen])
        self.assertEqual(resolved["pending_ids"], [])
        reset, no_hits = await self.call(search_products, state, query="xyzzy")
        self.assertEqual(no_hits["status"], "no_results")
        self.assertEqual(reset["pending_ids"], [])

    async def test_oversized_menu_clears_stale_choices(self):
        row = dict(catalog.get_product("P-0001"), name="x" * 3000)
        with patch.object(index, "rank", return_value=([(row, 0.4)], False)):
            update, body = await self.call(search_products, {"pending_ids": ["P-0033"]}, query="bolt")
        self.assertEqual(body["status"], "error")
        self.assertEqual(update["pending_ids"], [])

    async def test_unknown_unverified_and_unavailable(self):
        _, body = await self.call(get_product_details, {}, product_id="missing")
        self.assertEqual(body["status"], "error")
        for pid in ["missing", "P-0008", "P-0028", "P-0053", "0090012", "P-0001"]:
            state = {"verified_ids": [pid]} if pid != "P-0001" else {}
            update, body = await self.call(add_to_shortlist, state, product_id=pid, quantity=1)
            self.assertEqual(body["status"], "error", pid)
            self.assertNotIn("shortlist", update)

    async def test_quantity_validation_and_cumulative_stock(self):
        state = {"verified_ids": ["P-0001"], "shortlist": [{"id": "P-0001", "quantity": 419}]}
        for qty in [True, False, 1.0, "1", None, -1, 0, 2]:
            update, body = await self.call(add_to_shortlist, state, product_id="P-0001", quantity=qty)
            self.assertEqual(body["status"], "error", qty)
            self.assertNotIn("shortlist", update)

    async def test_description_budget(self):
        state, body = await self.call(get_product_details, {}, product_id="P-0061")
        self.assertTrue(body["description_truncated"])
        self.assertEqual(len(state["selected_product"]["description"]), 3635)
        self.assertTrue({"id", "price", "stock", "name", "description"} <= body["product"].keys())
        state, body = await self.call(search_products, {}, query="PLB-VLV-GAT-50")
        self.assertTrue(body["description_truncated"])
        row = dict(state["selected_product"], description='"\n' * 4000)
        content = select("test", {}, row, status="ok").update["messages"][0].content
        self.assertLessEqual(len(content), 2000)
        self.assertTrue(json.loads(content)["product"]["description"].endswith("…"))

    async def test_totals_without_lookup_and_compaction(self):
        rows = [{"id": str(i), "name": f"Product {i}", "unit_price": "1.85", "quantity": 3}
                for i in range(100)]
        with patch.object(catalog, "get_product", side_effect=AssertionError):
            _, empty = await self.call(get_shortlist, {})
            _, full = await self.call(get_shortlist, {"shortlist": rows})
        self.assertEqual(empty["total"], "0.00")
        self.assertEqual(full["total"], "555.00")
        self.assertEqual(full["items"][0]["line_total"], "5.55")
        self.assertGreater(full["omitted"], 0)
        self.assertEqual(len(full["items"]) + full["omitted"], 100)
        self.assertEqual(len(rows), 100)

