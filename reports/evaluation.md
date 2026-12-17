# Retrieval experiment

Run `python evaluate.py` at the project root. The script uses the unmodified
service for the keyword comparison and the same `SearchIndex.rank` as the
search tool for both hybrid runs. Only the evaluator reads the labels.
A correct first hit counts even when the user must confirm it. No hit is a miss.

| Method | Top 1 | Auto-selected | Wrong among auto-selected |
|---|---:|---:|---:|
| CatalogService.search | 10/20 | N/A | N/A |
| [Baseline](eval_before.json) | 12/20 | 3/20 | 0/3 |
| [Tuned](eval_after.json) | 13/20 | 3/20 | 0/3 |

## Ranking

Case-fold, collapse whitespace and unify common hyphens for exact comparison.
For term matching, split letters and numbers into separate runs, retain
decimals, remove a trailing .0 and drop a small set of common words and
the dimension separator x. This lets "6mm" match "6.0mm". It can also
match numbers that mean different things, such as a size and a pack count.

* S is cosine similarity over binary TF-IDF vectors of query and product
  (name, code, description). Each distinct term gets weight
  `1 + ln((N+1)/(df+1))`, where df counts products containing that term.
  Unknown query terms have zero document frequency. Counting each term
  once reduces the influence of repetitive descriptions.
* K is the fraction of distinct query terms in the name or code.
* Score = 0.55 S + 0.45 K + 0.10 if both signals fire, plus one exact
  bonus for a full code match (0.45 before, 0.65 after) or otherwise
  a full name match (0.50). The signals overlap by design. Any positive K
  also activates S, so the agreement bonus effectively rewards name/code
  hits over description-only hits. Scores can exceed one.
* Require a shared term and score at least 0.12. Order by descending
  score then ascending ID. Auto-select only at 0.80 or higher with a
  lead of at least 0.14 over second place (zero for no runner-up)
  and at most one exact match. These are conservative heuristics.
  Even a unique exact match could be wrong if the user omitted a variant.

## Every hybrid miss

| Query | Expected | Before | After |
|---|---|---|---|
| TORQMAX | P-0043 Torque Wrench 1/2 inch Drive 40-210Nm | P-0042 TORQMAX | P-0043 Torque Wrench 1/2 inch Drive 40-210Nm |
| elcb | P-0026 RCCB 40A 30mA | None | None |
| hard hat with vents | P-0049 Safety Helmet Vented | None | None |
| rust loosener can | P-0055 WD-40/400ML | None | None |
| disposable hand protection | P-0050 Nitrile Gloves Box 100 | P-0029 Surge Protection Device Type 2 40kA | P-0029 Surge Protection Device Type 2 40kA |
| fluorescent worker jacket | P-0052 High Visibility Vest | None | None |
| spike arrestor for switchboard | P-0029 Surge Protection Device Type 2 40kA | None | None |
| dynabolt | P-0007 Anchor Bolt 10 x 100mm | None | None |

The only change increased the full code bonus to prioritize an identifier
over a competing display name. This fixed TORQMAX and introduced no
regressions. Both rows remain choices because the input exactly matches
two products. The baseline file reproduced byte-for-byte after tuning on
the same machine (SHA-256
`da5cb77c0874a557159640b0e376bce85a6672a8d375f2b47c85ae14e065a0c0`).

TF-IDF measures lexical similarity. It misses vocabulary changes and can
overvalue a shared word such as "protection". No aliases were added.
Tuning and measuring on the same 20 examples gives no independent
estimate of performance on new requests.

## Robustness revision

The original results remain in eval_initial_before.json and eval_initial_after.json. The current ranker still scores 12/20 and 13/20, with 3 automatic selections and zero incorrect selections. Scores can differ. The coverage gate changes the disposable hand protection miss from P-0029 to no result. The table above describes the original experiment. See robustness.json for the separate evaluation.
