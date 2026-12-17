import unittest

from agent.agent import turn
from demos.run import add, detail
from tests.test_agent import graph_for, results, search


def action(name):
    return ("search_products", {"query": "", "action": name})


class Clarification(unittest.IsolatedAsyncioTestCase):
    async def test_none_give_me_more(self):
        graph = graph_for(search("LED panels"), action("more"))
        first = await turn(graph, "Find LED panels")
        state = await turn(graph, "None, give me more")
        self.assertEqual(state["rejected_ids"], sorted(first["pending_ids"]))
        self.assertIn("no additional matches", state["messages"][-1].content)
        self.assertFalse(state["pending_ids"])
        self.assertFalse(state.get("verified_ids"))

    async def test_none_then_yes(self):
        graph = graph_for(search("LED"), action("reject"), action("more"), search("hex bolt"))
        menu = await turn(graph, "What other LED models")
        self.assertEqual(len(menu["pending_ids"]), 2)
        rejected = await turn(graph, "None")
        self.assertFalse(rejected["pending_ids"])
        state = await turn(graph, "yes")
        self.assertEqual(results(state)[-1]["status"], "no_results")
        self.assertFalse(state["pending_ids"])
        fresh = await turn(graph, "Find hex bolts instead")
        self.assertTrue(fresh["pending_ids"])
        self.assertFalse(fresh["rejected_ids"])
        chosen = await turn(graph, "Hex Bolt M12 x 50mm")
        self.assertEqual(chosen["selected_product"]["id"], "P-0001")

    async def test_more_then_select(self):
        graph = graph_for(search("cable"), action("more"))
        first = await turn(graph, "Find cable")
        second = await turn(graph, "Show me alternatives")
        self.assertTrue(second["pending_ids"])
        self.assertTrue(set(first["pending_ids"]).isdisjoint(second["pending_ids"]))
        self.assertTrue(second["messages"][-1].content.endswith(results(second)[-1]["question"]))
        choice = await turn(graph, "2")
        self.assertEqual(choice["selected_product"]["id"], second["pending_ids"][1])

    async def test_shortlist_and_cancel(self):
        graph = graph_for(detail("P-0001"), add("P-0001", 2), search("LED"),
                          ("get_shortlist", {}), action("cancel"))
        await turn(graph, "Show P-0001")
        saved = await turn(graph, "Add two")
        menu = await turn(graph, "Find LED panels")
        viewed = await turn(graph, "Show my shortlist")
        self.assertEqual(results(viewed)[-1]["total"], "3.70")
        self.assertEqual(viewed["pending_ids"], menu["pending_ids"])
        closed = await turn(graph, "Cancel")
        self.assertFalse(closed["pending_ids"])
        self.assertEqual(closed["shortlist"], saved["shortlist"])
        self.assertEqual(closed["verified_ids"], saved["verified_ids"])

    async def test_fresh_search_resets_exclusions_after_reject_or_cancel(self):
        for dismissal in ("reject", "cancel"):
            graph = graph_for(search("LED"), action(dismissal), search("cable"),
                              action("cancel"), search("LED"))
            original = await turn(graph, "Find LED")
            await turn(graph, "Different wording for dismissing")
            cable = await turn(graph, "Let's look at cable instead")
            self.assertFalse(cable["rejected_ids"])
            await turn(graph, "Forget that")
            returned = await turn(graph, "Back to the lights please")
            self.assertEqual(returned["pending_ids"], original["pending_ids"])
            self.assertFalse(returned["rejected_ids"])

    async def test_natural_selection_stays_in_pending(self):
        graph = graph_for(search("LED"), detail("P-0033"))
        await turn(graph, "Find LED")
        chosen = await turn(graph, "The higher wattage version sounds right")
        self.assertEqual(chosen["selected_product"]["id"], "P-0033")
        self.assertEqual(chosen["pending_ids"], [])
