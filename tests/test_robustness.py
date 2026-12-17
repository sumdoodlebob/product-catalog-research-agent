import json
import unittest
from pathlib import Path

from agent.search import SearchIndex
from catalog import CatalogService
from robustness_eval import measure


class Robustness(unittest.TestCase):
    def test_independent_set_and_repeatability(self):
        rows = CatalogService().all_products()
        cases = json.loads(Path("data/robustness_queries.json").read_text(encoding="utf8"))
        valid_ids = {p["id"] for p in rows}
        self.assertGreaterEqual(len(cases), 40)
        self.assertEqual(len(cases), len({c["query"] for c in cases}))
        self.assertGreaterEqual(sum(not c["expected_ids"] for c in cases), 10)
        for case in cases:
            self.assertLessEqual(set(case["expected_ids"]), valid_ids)
        report = measure(SearchIndex(rows), cases)
        self.assertEqual(report["consistent_repeats"], len(cases))
        self.assertEqual(report["incorrect_auto"], 0)

    def test_case_and_code_identity(self):
        index = SearchIndex(CatalogService().all_products())
        first = index.rank("CBL-PVC-25")
        self.assertEqual(first, index.rank("cbl-pvc-25"))
        self.assertEqual(first[0][0][0]["id"], "P-0011")
