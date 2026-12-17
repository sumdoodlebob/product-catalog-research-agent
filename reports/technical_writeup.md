# Product catalog research agent

## 1. How does the ranking work?

The local index uses all 63 rows. It normalizes Unicode, case and whitespace, splits letters from numbers and treats 6.0 and 6 alike. Query terms use catalog-supported singulars and conservative fuzzy correction, which disables automatic selection. Category words can support a product match. A majority of terms must match. Numeric specifications must occur in the name or description unless the query matches code tokens. Full coverage takes priority over partial matches. A product must share a term with the query and score at least 0.12.

**Score = 0.55 × TF-IDF cosine + 0.45 × keyword coverage + agreement + exact match.**

Cosine compares the query with name, code and description. Each term counts once to limit the effect of repetition. Keyword coverage is the fraction of distinct query terms found in the name or code. The 0.10 agreement bonus favors those fields, since any keyword hit also contributes to cosine. A full normalized name adds 0.50. A full code takes precedence and adds 0.65 in the final version. Ties break by ascending ID.

The score can exceed one. It measures ranking strength, with no probability calibration. Automatic selection requires at least 0.80, a lead of 0.14 over the next result (zero if absent) and no competing exact match. Otherwise the tool offers up to five choices or suggests another search if none qualify. Even a strong match can mislead when a buyer omits a variant or a number denotes size on one item and pack count on another.

## 2. What did the backend checks establish?

Before implementing the agent, contract tests compared the source and starter README with calls to all five methods. The [verification report](catalog_verification.md) records signatures, paging, ordering, empty input, case behavior and missing IDs. Both search methods returned the same ten cable rows even when filtered to Fasteners. The source filters a local variable then queries the full index. The integration builds its own index from all_products(). The async backend yields once before synchronous work, so the search tool offloads ranking with asyncio.to_thread.

The export has 63 unique string IDs across ten categories. Two IDs have leading zeros. Duplicate names, dash variants and a trailing SKU space complicate matching. Two prices and one stock count are missing. These rows remain discoverable, but additions require a known MYR price and sufficient known stock.

## 3. What changed in evaluation?

Keyword search scored **10/20**. The frozen hybrid scored **12/20**. Raising only the exact code bonus from 0.45 to 0.65 produced **13/20**. TORQMAX moved from the product named TORQMAX (P-0042) to the wrench with that code (P-0043). Both remain options. There were no regressions. Each hybrid auto-selected 3/20, all correct. Ranking credit depends on the first result even when confirmation is required.

Both runs missed “elcb”, “hard hat with vents”, “rust loosener can”, “fluorescent worker jacket”, “spike arrestor for switchboard” and “dynabolt” with no qualifying hit. “disposable hand protection” now returns no match because the coverage filter rejects the incidental word “protection”. TORQMAX was the only additional baseline miss. [Per-query results](evaluation.md) include the expected and actual products. These same 20 examples informed tuning, so they cannot establish generalization.

## 4. What stops invented additions?

The model can propose an ID. Python accepts it only if this thread previously selected it through confident search or a successful detail lookup. A pending menu restricts details to listed IDs. DeepSeek chooses fresh search, alternatives, rejection or cancellation through a tool argument. Python scopes exclusions to the current search and preserves the shortlist. State is injected outside the model schema. The tool checks the catalog again, rejects nonpositive or noninteger quantities and compares the merged quantity with stock. Only a successful Command supplies a delta to the reducer. Totals use decimal arithmetic over saved prices.

Retrieval alone cannot establish intent. A model could look up a real but unintended ID first. A consequential purchase would need explicit user confirmation.

**Result budget.** Each tool measures compact JSON including escaped characters. A long description keeps the longest fitting prefix, an ellipsis and a truncation flag. The full row stays in state. Shortlists drop trailing rows after computing the overall total and report the omitted count. If essential fields exceed 2,000 characters, the tool returns a short error without changing the shortlist or verifying an ID. Oversized selections and menus also clear the current selection and pending IDs.

## 5. What would improve the system?

Test a small local sentence encoder as a second retrieval signal for vocabulary gaps such as hard hat versus safety helmet. Freeze a separate set of unseen requests first, then compare first-hit accuracy, incorrect automatic selections and latency against this lexical baseline.

