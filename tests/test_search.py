import json
import unittest
from pathlib import Path

from agent.search import (
    AUTO_THRESHOLD, BASELINE_CODE_BONUS, MIN_MARGIN, TUNED_CODE_BONUS, SearchIndex,
)
from catalog import CatalogService
from evaluate import evaluate


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = CatalogService()
        cls.index = SearchIndex(cls.service.all_products())

    def test_unique_exact_matches(self):
        for query, expected in [
            ("  hex BOLT M12 x 50mm ", "P-0001"),
            ("cbl-pvc-25", "P-0011"),
            ("FST-HB-M12X50", "P-0001"),
        ]:
            with self.subTest(query=query):
                hits, auto = self.index.rank(query)
                self.assertEqual(hits[0][0]["id"], expected)
                self.assertTrue(auto)

    def test_description_only_below_threshold(self):
        hits, auto = self.index.rank("galvanised")
        self.assertEqual([p["id"] for p, _ in hits], ["P-0002"])
        self.assertLess(hits[0][1], AUTO_THRESHOLD)
        self.assertFalse(auto)

    def test_ambiguous_and_normalized_collisions(self):
        for query, ids in [
            ("hex bolt", {"P-0001", "P-0002", "P-0003", "P-0009"}),
            ("LED panel", {"P-0032", "P-0033"}),
            ("Cable Gland PG16", {"P-0017", "P-0018"}),
            ("MCB-63A-C", {"P-0023", "P-0024"}),
            ("SW-2G-13A", {"P-0030", "P-0031"}),
            ("TORQMAX", {"P-0042", "P-0043"}),
        ]:
            with self.subTest(query=query):
                hits, auto = self.index.rank(query)
                self.assertEqual({p["id"] for p, _ in hits[:len(ids)]}, ids)
                self.assertFalse(auto)

    def test_high_score_needs_margin(self):
        hits, auto = self.index.rank("hex bolt m12 50")
        self.assertGreaterEqual(hits[0][1], AUTO_THRESHOLD)
        self.assertLess(hits[0][1] - hits[1][1], MIN_MARGIN)
        self.assertFalse(auto)

    def test_unit_normalization(self):
        hits, auto = self.index.rank("armoured cable 6mm")
        self.assertEqual(hits[0][0]["id"], "P-0022")
        self.assertTrue(auto)

    def test_no_hits(self):
        for query in ("", " !  ", "zzzzzz", "the and with"):
            self.assertEqual(self.index.rank(query), ([], False))

    def test_reproduce_saved_evaluations(self):
        cases = json.loads(Path("eval/queries.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 20)
        for label, bonus in [("before", BASELINE_CODE_BONUS), ("after", TUNED_CODE_BONUS)]:
            saved = Path(f"reports/eval_{label}.json").read_text(encoding="utf-8")
            self.assertEqual(evaluate(self.service, cases, bonus), json.loads(saved))
