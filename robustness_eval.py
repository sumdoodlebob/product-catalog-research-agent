"""Independent raw-retrieval diagnostics. This does not measure LLM rewrites."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

from catalog import CatalogService
from agent.search import SearchIndex


def measure(index, cases):
    results = []
    for case in cases:
        hits, auto = index.rank(case["query"])
        repeated, repeated_auto = index.rank(case["query"])
        ids = [p["id"] for p, _ in hits]
        expected = set(case["expected_ids"])
        correct = bool(ids and ids[0] in expected) if expected else not ids
        results.append({**case, "top_id": ids[0] if ids else None,
                        "choice_ids": ids[:5], "auto": auto, "correct": correct,
                        "relevant_choice": bool(expected.intersection(ids[:5])),
                        "consistent": ids == [p["id"] for p, _ in repeated] and auto == repeated_auto})
    positives = [r for r in results if r["expected_ids"]]
    negatives = [r for r in results if not r["expected_ids"]]
    kinds = sorted({r["kind"] for r in results})
    return {
        "scope": "Raw retrieval only. Model intent extraction and state isolation require separate graph tests.",
        "queries": len(results),
        "positive_top1": sum(r["correct"] for r in positives),
        "positive_count": len(positives),
        "correct_auto": sum(r["auto"] and r["correct"] for r in positives),
        "incorrect_auto": sum(r["auto"] and (not r["correct"] or not r["expected_ids"]) for r in results),
        "relevant_in_top5": sum(r["relevant_choice"] for r in positives),
        "clarification_count": sum(bool(r["choice_ids"]) and not r["auto"] for r in positives),
        "clarifications_with_relevant_choice": sum(r["relevant_choice"] and not r["auto"] for r in positives),
        "no_match_correct": sum(r["correct"] for r in negatives),
        "no_match_count": len(negatives),
        "consistent_repeats": sum(r["consistent"] for r in results),
        "by_kind": {kind: {"correct": sum(r["correct"] for r in results if r["kind"] == kind),
                           "count": sum(r["kind"] == kind for r in results)}
                    for kind in kinds},
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-module", help="Optional saved implementation to compare")
    args = parser.parse_args()
    cases = json.loads(Path("data/robustness_queries.json").read_text(encoding="utf8"))
    rows = CatalogService().all_products()
    path = Path("reports/robustness.json")
    previous = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    report = {"current": measure(SearchIndex(rows), cases)}
    for key in ("baseline", "baseline_source_sha256"):
        if key in previous:
            report[key] = previous[key]
    report["dataset_sha256"] = hashlib.sha256(Path("data/robustness_queries.json").read_bytes()).hexdigest()
    if args.baseline_module:
        spec = importlib.util.spec_from_file_location("baseline_search", args.baseline_module)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        report["baseline"] = measure(module.SearchIndex(rows), cases)
        report["baseline_source_sha256"] = hashlib.sha256(Path(args.baseline_module).read_bytes()).hexdigest()
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    for name, metrics in report.items():
        if isinstance(metrics, dict):
            print(name, {k: v for k, v in metrics.items() if k != "results"})


if __name__ == "__main__":
    main()
