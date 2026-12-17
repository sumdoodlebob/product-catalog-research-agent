# Catalog verification

At starter commit `a9a321d`, I compared the README and service source with the export and ran the standard-library tests against the bundled service. The initial seven checks preceded agent implementation. Two additional regressions cover punctuation and page modes. All nine pass, including a test that deliberately records the category defect.

Run from the checkout root with Python 3.14.0 (the interpreter used for this audit).

```sh
python -m unittest discover -s tests -p test_contract.py -v
python -c "import sys; sys.path.insert(0,'tests'); import test_contract; test_contract.audit()"
```

The second command prints types, category counts, per-row names, codes, prices, stock and description lengths, then all twenty keyword predictions.

## Contract and findings

- `all_products()` returns a list of dictionaries in JSON order. The source copies the outer list only. Treat returned dictionaries as read-only. `list_categories()` returns sorted unique strings. `get_product(product_id)` matches every row exactly and raises `ProductNotFound` for missing, empty, lowercased and de-padded IDs.
- Both search methods accept `(query, *, category=None, limit=10, offset=0)` and produce ranked lists of dictionaries after awaiting the async form. Empty, whitespace, punctuation-only (`!!!`) and unknown (`xyzzy`) probes returned empty lists. Case and outer whitespace are ignored. Full name, lowercase SKU and description term `hexagon` all rank P-0001 first. The tokenizer includes periods, so `shank` misses both rows matched by `shank.`.
- Source scoring uses distinct query token coverage, plus 1 for a substring in name and code joined by a space and another 0.5 for a prefix. At least one token must match. Equal scores sort by ascending string ID. The first two `cable` results are P-0017 and P-0018. Strict paging slices by offset and zero limit returns no rows. With limit 1 and offset 99, strict returns nothing and the documented legacy mode repeats P-0022.
- **Category restriction is broken.** Both searches for `cable` with `category="Fasteners"` return the same ten Cables & Wiring rows as unrestricted search. The method filters a local variable but queries the original index. The integration should use the full export for ranking. Any future category restriction must filter locally before pagination.
- `search_async` yields to the event loop once in the scheduling probe. Source inspection shows `asyncio.sleep(0)` followed by synchronous search. This offers no offloading of ranking work.

## Data quality

All 63 IDs and raw SKUs are distinct. Every row has all nine fields. Seven fields are nonempty strings, including the zero-padded IDs 0090012 and 0090013. Prices are 61 floats and two nulls (P-0053, 0090012), all in MYR. Stock has 62 integers including zero on P-0028 and one null on P-0008. Null values are allowed by the README. P-0061 has a 3,635-character description, the only one above 500.

Cable Gland PG16 names two products (P-0017 and P-0018). Their codes differ by a BR suffix. P-0011 has trailing code whitespace. P-0024 uses en dashes. Case folding conflates P-0030 and P-0031. TORQMAX names P-0042 and identifies P-0043 by code. P-0055 has a code-like name and prose SKU. Treat both fields as searchable and retain IDs for disambiguation.

| Category | Rows |
|---|---:|
| Cables & Wiring | 13 |
| Fasteners | 9 |
| Circuit Protection | 7 |
| Hand Tools | 7 |
| Safety Equipment | 6 |
| Electrical | 5 |
| Electricals | 4 |
| Power Tools | 4 |
| Adhesives & Sealants | 4 |
| Plumbing | 4 |

## Plain keyword baseline

The first result of unmodified `search(query)` matched the expected ID **10/20**, agreeing with the employer. Empty lists count as misses. Six failures returned another product and four had no hits.

| Query | Expected | First |
|---|---|---|
| armoured cable 6mm | P-0022 | P-0013 |
| TORQMAX | P-0043 | P-0042 |
| wd40 | P-0055 | none |
| elcb | P-0026 | none |
| hard hat with vents | P-0049 | P-0016 |
| rust loosener can | P-0055 | P-0061 |
| disposable hand protection | P-0050 | P-0029 |
| fluorescent worker jacket | P-0052 | none |
| spike arrestor for switchboard | P-0029 | P-0002 |
| dynabolt | P-0007 | none |
