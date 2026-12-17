# Assessment verification

Tested on Windows with Python 3.14.0. From the project root run `python -m unittest discover -v`. **52 offline tests passed. The two opt-in tests previously passed on DeepSeek and were skipped for the offline provider configuration audit.** Without live configuration the provider tests skip. File paths are relative to the project root.

| Requirement | Status | Evidence |
|---|---|---|
| Supplied backend, dataset and evaluation remain intact | PASS | `git diff --exit-code a9a321d` showed no changes to any tracked starter file. The implementation README is separate. |
| Preimplementation verification of five service methods and export | PASS | tests/test_contract.py, nine passing checks including two follow-up regressions. reports/catalog_verification.md records defects, signatures, ordering, types and distributions. |
| Keyword reproduction | PASS | test_keyword compared 20 first IDs, 10 correct. Failure table in reports/catalog_verification.md. |
| Python, exact framework versions and dependency compatibility | PASS | tests/test_agent.py checks runtime versions 1.0.4 and 1.0.3. pip check reported no broken requirements. requirements.txt also pins the compatible prebuilt helper. |
| create_agent, system prompt and exactly four public tools | PASS | agent/agent.py executed by tests/test_adapter.py. Captured the system role and four function names through local HTTP transport. test_model_schema checked public parameters. |
| Hybrid ranking and selection rules | PASS | Seven tests in tests/test_search.py including full names, codes, description matches, margin, collisions, no hits and evaluation reproduction. |
| Genuine asynchronous search | PASS | test_search_off_event_loop_and_provenance checked thread identity inside rank. agent/tools.py awaits asyncio.to_thread. |
| Selection, no results and ordered clarification | PASS | tests/test_tools.py checks selected state, five-choice bound, reset and rejected IDs. tests/test_agent.py checks question, order, invalid option, model guess, new search, ordinal, option number and name. |
| Rejecting a menu, alternatives and cancellation | PASS | Six tests in tests/test_clarification.py. Live DeepSeek sessions exhausted both LED queries, selected P-0022 from a second cable menu, and preserved two bolts through cancellation. |
| Details, missing IDs and long descriptions | PASS | test_description_budget and test_unknown_unverified_and_unavailable. Real P-0061 has 3,635 description characters. Required fields survived truncation. |
| Shortlist provenance, quantities and availability | PASS | tests/test_tools.py exercised unverified existing and absent IDs, zero, bool, string, float, negative, nulls, cumulative overstock and unavailable products. |
| InjectedState and Command updates | PASS | tests/test_agent.py executes tool calls with only public inputs and checks checkpointed outputs. tests/test_tools.py inspects Command updates. |
| Pure merge, replace, reset and clear | PASS | test_merge_replace_clear_and_no_mutation checks None, list deltas, explicit replacement and unchanged inputs in agent/state.py. |
| Saved prices, empty state, totals and omitted rows | PASS | test_totals_without_lookup_and_compaction blocked backend lookup. 100 synthetic rows retained MYR 555.00. demos/shortlist_state.live.md shows six bolts and three nuts totaling MYR 12.15. |
| State persistence and thread isolation | PASS | test_persistence_and_isolation merged 2 + 3 in thread a, denied an unverified add in b and read MYR 9.25 and MYR 0.00 respectively. |
| Model wrapper runs asynchronously | PASS | test_versions_and_middleware captured one duration log for a search and no raw request text. agent/middleware.py also rejects invalid argument shapes. |
| Repeated reads and writes, override attempts, malformed responses and stale state | PASS | tests/test_guards.py exercises six adversarial cases. test_oversized_menu_clears_stale_choices checks a synthetic oversized name. |
| Serialized 2,000-character ceiling | PASS | test_real_message_budget checked all four ToolMessages. tests/test_adapter.py checked outgoing JSON. tests/test_tools.py covers escaped descriptions, errors and many rows. |
| Both 20-query runs, single change, regressions and auto-selection | PASS | python evaluate.py and test_reproduce_saved_evaluations matched reports/eval_before.json and eval_after.json. reports/evaluation.md lists all failed queries with expected and predicted products. 12 to 13 correct, one fix, zero regressions, each auto-selected 3 with zero errors. |
| Offline demonstration fallback | PASS | python -X utf8 -m demos.run executed real tools with a scripted model. Offline files regenerate on demand. |
| Live provider test and three live conversations | PASS | tests/test_live.py asserted middleware logging and P-0001 price. DeepSeek Flash produced 16 timed calls across demos/*.live.md. Middleware resolved the second LED choice. The model declined zero before calling add. The next shortlist read confirmed MYR 1.85. |
| CLI and configuration | PASS | main.py looked up P-0001 via DeepSeek and returned MYR 1.85. The OpenAI option was tested locally with mock HTTP only. |
| Technical answers, reproduction steps and limits | PASS | README-agent.md and reports/technical_writeup.md reviewed against contract output, evaluation JSON and replays. |
| Credential hygiene | PASS | git ls-files showed no .env, git check-ignore matched .env, .env.example has a blank key. No local commits or pushes. |

Batch operations were optional and are omitted. These tests cover one sequential session per thread.



The robustness revision replaces phrase controls with the search action schema. Six clarification tests verify fresh/alternative isolation. Two tests verify the independent raw retrieval set. Reports/live_stress.json records three real DeepSeek sessions. Original search data and evaluation queries remain unchanged.

The live replacement test uses five separate LED menus. A named replacement should trigger one fresh search. Dismissal alone should reject, and a request for alternatives should check the remaining matches. These decisions depend on provider interpretation and can vary.
