import unittest
from agent.search import SearchIndex, normalize
from catalog import CatalogService
from tests.test_agent import graph_for, search
from tests.test_clarification import action
from agent.agent import turn
from demos.run import add


class CatalogRelevance(unittest.IsolatedAsyncioTestCase):
    def test_every_exact_name_and_code(self):
        rows = CatalogService().all_products()
        index = SearchIndex(rows)
        keys = {}
        for row in rows:
            for field in ("code", "name"):
                keys.setdefault(normalize(row[field]), set()).add(row["id"])
        for key, ids in keys.items():
            with self.subTest(key=key):
                hits, auto = index.rank(key)
                self.assertEqual({p["id"] for p, _ in hits[:len(ids)]}, ids)
                if len(ids) > 1:
                    self.assertFalse(auto)

    def test_category_typo_and_specifications(self):
        index = SearchIndex(CatalogService().all_products())
        for term in ("safety gloves", "glovs", "gloves"):
            hits, auto = index.rank(term)
            self.assertEqual(hits[0][0]["id"], "P-0050")
            if term == "glovs":
                self.assertFalse(auto)
        hits, auto = index.rank("hex bolt m12 50")
        self.assertEqual({p["id"] for p, _ in hits[:5]}, {"P-0001", "P-0002"})
        self.assertFalse(auto)

    async def test_revisit_after_switch_with_saved_item(self):
        graph = graph_for(search("LED panel"), add("P-0033", 2), search("cable"),
                          action("reject"), search("LED panel"), search("cable"))
        await turn(graph, "Find lighting panels")
        await turn(graph, "Option 2")
        await turn(graph, "Save two")
        first = await turn(graph, "Switch to cable")
        await turn(graph, "None of those")
        await turn(graph, "Back to panels")
        last = await turn(graph, "Try cable again")
        self.assertEqual(first["pending_ids"], last["pending_ids"])
        self.assertTrue(first["pending_ids"])
        self.assertEqual(last["shortlist"][0]["quantity"], 2)
        self.assertFalse(last["rejected_ids"])
