import asyncio
import inspect
import json
import unittest
from collections import Counter
from pathlib import Path

from catalog import CatalogService, ProductNotFound

ROOT = Path(__file__).resolve().parents[1]


class Contract(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.s = CatalogService()
        self.rows = json.loads((ROOT / "data/products.json").read_text(encoding="utf8"))

    def test_signature(self):
        for fn in (self.s.search, self.s.search_async):
            args = inspect.signature(fn).parameters
            self.assertEqual(list(args), ["query", "category", "limit", "offset"])
            self.assertEqual([a.default for a in list(args.values())[1:]], [None, 10, 0])
            self.assertTrue(all(a.kind == a.KEYWORD_ONLY for a in list(args.values())[1:]))
        self.assertEqual(list(inspect.signature(self.s.get_product).parameters), ["product_id"])
        for fn in (self.s.all_products, self.s.list_categories):
            self.assertFalse(inspect.signature(fn).parameters)

    def test_lookup_and_listing(self):
        self.assertEqual(self.s.all_products(), self.rows)
        self.assertEqual(self.s.list_categories(), sorted({p["category"] for p in self.rows}))
        for p in self.rows:
            self.assertEqual(self.s.get_product(p["id"]), p)
        for key in ("p-0001", "90012", "", "missing"):
            with self.assertRaises(ProductNotFound):
                self.s.get_product(key)

    def test_search(self):
        for q in ("", " ", "!!!", "xyzzy"):
            self.assertEqual(self.s.search(q), [])
        for q in ("Hex Bolt M12 x 50mm", "fst-hb-m12x50", "hexagon"):
            self.assertEqual(self.s.search(q)[0], self.rows[0])
        hits = self.s.search("CABLE")
        self.assertEqual(len(hits), 10)
        self.assertEqual(hits[:2], self.rows[16:18])
        self.assertEqual(hits[1:4], self.s.search(" cable ", offset=1, limit=3))
        self.assertEqual(self.s.search("cable", limit=0), [])

    async def test_async(self):
        self.assertTrue(inspect.iscoroutinefunction(self.s.search_async))
        task = asyncio.create_task(self.s.search_async("cable", limit=3, offset=2))
        await asyncio.sleep(0)
        self.assertFalse(task.done())
        self.assertEqual(await task, self.s.search("cable", limit=3, offset=2))

    async def test_observed_category_leak(self):
        hits = self.s.search("cable")
        self.assertEqual(hits, self.s.search("cable", category="Fasteners"))
        self.assertEqual(hits, await self.s.search_async("cable", category="Fasteners"))
        self.assertTrue(all(p["category"] != "Fasteners" for p in hits))

    def test_period_is_part_of_token(self):
        self.assertEqual(self.s.search("shank"), [])
        self.assertEqual(self.s.search("shank."), self.rows[:3:2])

    def test_page_modes(self):
        self.assertEqual(self.s.search("cable", limit=1, offset=99), [])
        legacy = CatalogService(page_mode="legacy")
        self.assertEqual(legacy.search("cable", limit=1, offset=99), self.rows[21:22])

    def test_dataset(self):
        self.assertEqual(len(self.rows), 63)
        self.assertEqual(len({p["id"] for p in self.rows}), 63)
        self.assertEqual(len({p["code"] for p in self.rows}), 63)
        self.assertEqual(len({p["code"].strip().casefold() for p in self.rows}), 62)
        self.assertEqual(len({p["name"] for p in self.rows}), 62)
        self.assertEqual({p["currency"] for p in self.rows}, {"MYR"})
        strings = "id code name description category currency uom".split()
        for p in self.rows:
            self.assertEqual(set(p), {*strings, "price", "stock"})
            for key in strings:
                self.assertIsInstance(p[key], str)
                self.assertTrue(p[key].strip())
        self.assertEqual(Counter(type(p["price"]) for p in self.rows), {float: 61, type(None): 2})
        self.assertEqual(Counter(type(p["stock"]) for p in self.rows), {int: 62, type(None): 1})
        self.assertEqual(max(len(p["description"]) for p in self.rows), 3635)
        self.assertEqual(len(self.s.list_categories()), 10)

    def test_keyword(self):
        results = keyword_results(self.s)
        self.assertEqual(len(results), 20)
        self.assertEqual(sum(expected == actual for _, expected, actual in results), 10)


def keyword_results(service):
    results = []
    for item in json.loads((ROOT / "eval/queries.json").read_text(encoding="utf8")):
        hits = service.search(item["query"])
        results.append((item["query"], item["expected_id"], hits[0]["id"] if hits else None))
    return results


def audit():
    service = CatalogService()
    rows = service.all_products()
    for key in rows[0]:
        print(key, Counter(type(p[key]).__name__ if key in p else "missing" for p in rows))
    print(Counter(p["category"] for p in rows))
    for p in rows:
        print(p["id"], repr(p["name"]), ascii(p["code"]), p["price"], p["stock"], len(p["description"]))
    print("Query | expected | actual")
    results = keyword_results(service)
    for row in results:
        print(*row, sep=" | ")
    print("Correct", sum(expected == actual for _, expected, actual in results), "/", len(results))
