"""Run from repository root with python evaluate.py."""
import json
from pathlib import Path

from agent.search import BASELINE_CODE_BONUS, TUNED_CODE_BONUS, SearchIndex
from catalog import CatalogService


def evaluate(service, cases, bonus):
    index = SearchIndex(service.all_products(), code_bonus=bonus)
    results = []
    for case in cases:
        query = case["query"]
        backend = service.search(query)
        hits, auto = index.rank(query)
        results.append({
            **case,
            "keyword_id": backend[0]["id"] if backend else None,
            "actual_id": hits[0][0]["id"] if hits else None,
            "top_score": round(hits[0][1], 5) if hits else None,
            "auto": auto,
        })
    failures = [r for r in results if r["expected_id"] != r["actual_id"]]
    return {
        "code_bonus": bonus,
        "queries": len(results),
        "keyword_correct": sum(r["keyword_id"] == r["expected_id"] for r in results),
        "correct": len(results) - len(failures),
        "auto_selections": sum(r["auto"] for r in results),
        "incorrect_auto": sum(r["auto"] for r in failures),
        "results": results,
    }


def main():
    service = CatalogService()
    cases = json.loads(Path("eval/queries.json").read_text(encoding="utf-8"))
    for label, bonus in [("before", BASELINE_CODE_BONUS), ("after", TUNED_CODE_BONUS)]:
        report = evaluate(service, cases, bonus)
        path = Path(f"reports/eval_{label}.json")
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(label, {k: v for k, v in report.items() if k != "results"})
        for result in report["results"]:
            if result["expected_id"] != result["actual_id"]:
                print(result)


if __name__ == "__main__":
    main()

