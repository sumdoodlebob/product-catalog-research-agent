"""Independent catalog validation. Run python validate_search.py from the root.

An empty ID list requires abstention. For ambiguous groups, all listed
variants belong in the first five and none should be automatically selected.
False negatives count complete abstentions on positive queries. Top-five
misses also count cases where only irrelevant rows were returned.
"""
import hashlib
import json
from pathlib import Path


def evaluate(index):
    raw = Path(__file__).with_name("data").joinpath("validation.json").read_bytes()
    results = []
    for case in json.loads(raw):
        hits, auto = index.rank(case["query"])
        ids = [row["id"] for row, _ in hits[:5]]
        results.append({**case, "top5": ids, "auto": bool(auto)})

    positives = [r for r in results if r["ids"]]
    negatives = [r for r in results if not r["ids"]]
    ambiguous = [r for r in positives if r.get("clarify")]
    automatic = [r for r in results if r["auto"]]
    menus = [r for r in results if r["top5"] and not r["auto"]]
    false_positive = sum(bool(r["top5"]) for r in negatives)
    false_negative = sum(not r["top5"] for r in positives)
    correct_auto = sum(bool(r["top5"]) and r["top5"][0] in r["ids"]
                       and not r.get("clarify", False) for r in automatic)
    return {
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "positive": len(positives),
        "negative": len(negatives),
        "top1_correct": sum(bool(r["top5"]) and r["top5"][0] in r["ids"] for r in positives),
        "top5_correct": sum(bool(set(r["top5"]) & set(r["ids"])) for r in positives),
        "false_positives": false_positive,
        "false_positive_rate": false_positive / len(negatives),
        "false_negatives": false_negative,
        "false_negative_rate": false_negative / len(positives),
        "correct_auto": correct_auto,
        "incorrect_auto": len(automatic) - correct_auto,
        "requested_clarifications": len(ambiguous),
        "complete_clarifications": sum(not r["auto"] and set(r["ids"]) <= set(r["top5"])
                                       for r in ambiguous),
        "menus": len(menus),
        "menus_with_relevant_choice": sum(bool(set(r["top5"]) & set(r["ids"])) for r in menus),
        "menu_relevant_rows": sum(len(set(r["top5"]) & set(r["ids"])) for r in menus),
        "menu_rows": sum(len(r["top5"]) for r in menus),
        "results": results,
    }


if __name__ == "__main__":
    from agent.search import SearchIndex
    from catalog import CatalogService

    print(json.dumps(evaluate(SearchIndex(CatalogService().all_products())), indent=2))
