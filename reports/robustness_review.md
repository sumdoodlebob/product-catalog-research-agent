# Frozen retrieval decision

Run `python validate_search.py` to reproduce the shipped candidate. See validation.json for the three measured variants. The 55 validation requests were labeled separately before scoring and contain no case-insensitive duplicates of the 42 development or 20 employer requests. They cover all ten categories. The earlier development observations below are historical.

| Variant | Positive top 1 | False negatives | False positives | Correct / incorrect auto | Complete ambiguous menus |
|---|---|---|---|---|---|
| Previous | 31/40 | 9/40 | 3/15 | 7 / 0 | 3/7 |
| Shipped lexical | 34/40 | 6/40 | 0/15 | 7 / 0 | 3/7 |
| Lexical plus MiniLM | 37/40 | 3/40 | 3/15 | 7 / 0 | 3/7 |

The shipped version returned only relevant rows in all 27 menus under these labels, but four ambiguity cases lacked complete coverage. Misses included doorbell, angle grind, quick setting glue for metal and conversational requests for screws, spanners and drills. The 42 development cases now give 26/31 positive top one, 29/31 top five, 11/11 negatives, 3 correct auto and no wrong auto. Employer totals remain 10, 12 and 13 out of 20.

Safety gloves originally covered one of two tokens. The gate rejected the tie before the raw 0.251 cosine and 0.5 keyword score could be used. Category now supports coverage without creating a hit on its own. Full term coverage takes precedence and numeric tokens must match name or description unless the code covers the request. This removes three weak bolt results. Inflection handling now considers vocabulary-supported suffixes and compares raw and stripped spellings for unknown alphabetic words from four letters. Removing the final s from glovs too early had lost a valid correction. Thresholds remain 0.84 with a 0.08 lead. Numeric presence does not establish unit compatibility.

The private MiniLM trial used a mean-pooled local all-MiniLM-L6-v2 embedding of name and description on lexical misses without digits. A 0.40 cosine minimum and 0.04 lead were frozen on separate calibration examples. It still suggested coaxial cable for HDMI cable, epoxy for adhesive labels and a helmet for safety cones. The project excludes the model and its dependencies. No query-specific exceptions were added.

Live probes in retrieval_probes.json show the model corrected glovs itself. Direct tests also exercise the raw spelling. The final provider rewrote the hand-protection request to work gloves, which failed. This catalog documents examination gloves and does not establish their suitability for a work hazard. The model can still over-specify search terms. Three further conversations in live_stress.json cover 18 turns with state checks. The implementation is frozen.

# Conversational robustness review

## Prior development round

Inspection and live tool traces confirmed phrase-based routing, literal query-word guards and thread-wide exclusions caused state errors. These controls were replaced with a Literal action argument on the existing search tool. DeepSeek extracts intent and chooses fresh, more, reject or cancel. Python performs every state update through Command. Fresh and cancel reset exclusions. More reuses the active query and filters its previous candidates. Shortlist and verified product state remain independent.

The model may resolve descriptive selection by details, with Python restricting it to the current menu. Ordinal and exact-name selections remain deterministic conveniences. Model timing, malformed-call handling and repeated-call limits remain active. Four tools, framework pins and starter assets remain intact.

Retrieval uses NFKC, catalog-supported singulars and standard-library fuzzy correction. Unknown alphabetic words of at least five letters require similarity 0.84 and a 0.08 lead. Fuzzy corrections cannot trigger automatic selection. Numeric tokens are unchanged. More than half the meaningful query terms must match a candidate unless the name or code matches exactly.

Character trigrams were evaluated privately on 118 synthetic catalog typos. They recovered 117 versus 107 with the existing method, but risk changing numeric identifiers. No additional library or character search was incorporated.

## Earlier measurements (historical)

The separate 42-query set was labeled before changes and covers the supplied examples plus other catalog items. This is a diagnostic development set, not an untouched generalization test. Raw retrieval differs from live conversation quality.

| Measurement | Previous | Current |
|---|---:|---:|
| Relevant top result among 31 positive requests | 25 | 24 |
| Relevant candidate in top five | 27 | 27 |
| Correct automatic selections | 1 | 3 |
| Incorrect automatic selections | 0 | 0 |
| Correct no-match among 11 negatives | 10 | 11 |
| Repeated search consistency | 42/42 | 42/42 |

The gate rejects LED bulb requests instead of suggesting a panel. Full-width SKU input now works. It also rejects cordless dril and timer switches, both previously useful matches. No per-query exception was added. Descriptive recall remains limited. See robustness.json for subgroup counts, predictions and dataset hashes.

Employer evaluation remains 10/20 keyword, 12/20 baseline hybrid and 13/20 tuned hybrid. Original JSON is retained under eval_initial_*.json. The new coverage rule changes an incorrect surge-protector suggestion to a no-match. It does not improve the fixed top-one count.

## Actual DeepSeek stress test

Three live conversations covering 18 user turns are recorded in the latest live_stress.json replay. They passed assertions for returning from cable to LED, clearing exclusions, selecting the second LED panel, adding three units and preserving the shortlist through category changes. The observed total was MYR 144.00. A second conversation accepted pannels, rejected choices, exhausted alternatives and cancelled before searching for 2.5mm PVC cable. A third rejected Lamborghini and food requests and handled a screwdriver search.

An earlier run of recessed ceiling lighting returned no match, so descriptive intent is not solved. Copper cables included several cable products without explicit material filtering. The model must avoid claiming unverified material compatibility. Cancellation, synonyms and intent interpretation still depend on model behavior. These sessions demonstrate observed behavior, not complete language coverage.

## Verification

The previous archive was extracted and tested with the pinned environment. All 47 tests passed including the live smoke test. The two fixed evaluation runs, offline demos and archive integrity checks also passed. The changed code introduces no additional dependency. No external publication or submission was performed.
