STATUS: done

1. **Order 15 · Prompt 15 · Lossless matching indexes** (`prompts/15-p15-lossless-matching-indexes.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `92c21f23`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. Before this run it was 29 commits ahead of `origin/main`: orders 2–12 and 14 with their records commits, `e3ef639c` to `92c21f23` (see `git log origin/main..92c21f23`).
   - Gates: Needs first is blank. After = 5, which has a `STATUS: done` report.
   - Commits I made (one per item):
     - `dd0df0b4` Sprint 1005: three-way match fuzzy fallback finds each PO's best document through a lossless index
     - `52262e70` Sprint 1006: bank rec one-to-one matching takes each bank row's ledger entry from an index, not a copied and sorted bucket list
     - `20c57ec8` Sprint 1007: bank rec split pass reads its candidate pool from an index and prunes the piece search without changing a split
     - `a5041986` Sprint 1008: AP vendor-name variations and payroll address matching find their similar pairs through the lossless index
     - The next commit adds this report, ticks the queue row in `tasks/todo.md` and adds a lessons entry (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **How results were kept identical.** Before changing each item I copied the current routine verbatim into `backend/tests/reference_impls/` (checked byte for byte against `92c21f23`). I also saved the complete serialized result of the current code on every fixture to `D:/Dev/_order15_scratch/` (outside the repo). For 15A and 15D that was the unchanged working tree; for 15B and 15C, `bank_reconciliation.py` taken from `git show HEAD`. After each change I compared the new results with the saved ones, field for field and in order. **15A: 12 of 12 identical. 15B: 16 of 16. 15C: 16 of 16, and the 15B set again with 15C in place: 16 of 16. 15D: 10 of 10.** There was no difference to show you. Each item also has a seeded randomized test that runs the reference and the new routine on generated inputs and requires identical serialized output. For each item I also broke the new code on purpose in two ways, and both broken versions failed the new tests.

   One fixture problem along the way, in my scratch code and not the product: the varied-vendor fixture built names from a Python `set` and shuffled them, so each process got a different fixture (hash randomization) and the first comparison showed DIFF. I fixed the fixture (sort, then shuffle) and re-saved its baseline from the verbatim reference copy. All 12 results then matched.

2. **FINISH WITH**

| Item | Outcome | Size | Time before → after | Files changed | Tests added |
| --- | --- | --- | --- | --- | --- |
| **15A · Three-way match fuzzy fallback** | **Fixed.** Reproduced: the code matched the description. With unmatched references, 250 / 500 / 1,000 per file took 0.65 / 2.30 / 8.34 s (the review measured 0.45 / 1.83 / 7). | 1,000 per file, default config: mixed / paired / identical vendor / numbered vendors / varied vendors / tied scores | 8.2 → 0.5 · 6.9 → 0.4 · 20.9 → 0.05 · 12.4 → 3.2 · 15.6 → 0.35 · 21.5 → 1.4 s | `backend/three_way_match_engine.py` (`_FuzzyCandidates`, `_Bucket`, `_match_fuzzy`; `_best_fuzzy_invoice`/`_best_fuzzy_receipt` replaced, no other callers); `backend/shared/fuzzy_match.py` (new `SimilarityCandidateIndex`) | `tests/test_sprint1005_twm_fuzzy_index.py` (236: 150 random populations × random configs, 20 larger default-config populations, paired 300-doc runs, ties, NaN quantities, fuzzy off, 61 index-vs-difflib checks); `tests/reference_impls/three_way_fuzzy_before_order15.py` |
| | | 1,000 per file, loose config (vendor 0.6, composite 0.5) | 12.2 → 1.4 · 11.5 → 0.8 · 20.9 → 0.05 · 35.3 → 1.9 · **31.0 → 30.1** · 25.9 → 2.0 s | | |
| | | **10,000 unmatched, identical vendors** | **3,016 s → 1.2 s** (9,561 full / 435 partial both) | | |
| | | **10,000 unmatched, varied vendors** | **2,383 s → 11.5 s** (214 / 550 both) | | |
| | | 10,000 mixed (typo variants of 20 names, random amounts) | old not run (about 800 s by scaling 8.2 s × 100) → 14.2 s | | |
| **15B · Bank one-to-one matching** | **Fixed.** Reproduced (one-to-one phase, identical $34.12 on one date): 500 / 1,000 / 2,000 rows took 0.08 / 0.30 / 1.15 s (the review measured 0.034 / 0.120 / 0.555). | one-to-one phase, identical amounts: 500 / 1,000 / 2,000 | 0.08 → 0.04 · 0.30 → 0.05 · 1.15 → 0.09 s | `backend/bank_reconciliation.py` (`_OpenLedgerRun`, `_shift_date`, `match_transactions`) | `tests/test_sprint1006_bank_match_index.py` (214: 200 random row sets × random tolerances incl. negative and huge date tolerances, 10 × 400-row sets, 1,000 identical rows, missing dates, one-cent differences, candidate order); `tests/reference_impls/bank_matching_before_order15.py` |
| | | **10,000 / 50,000 rows per side** | **39.9 → 0.52 s · 845 → 3.1 s** | | |
| | | whole `match_transactions` at 2,000 rows, after 15C: identical / missing dates / one-cent / mixed / identical with negative date tolerance | 1.13 → 0.07 · 1.35 → 0.22 · 6.32 → 0.26 · 6.50 → 0.46 · 14.0 → 0.10 s | | |
| **15C · Bank split matching** | **Fixed.** Reproduced: 3,000 unmatched per side with every ledger amount too large to be a piece took 12.2 s in the split phase (the review measured 5.47 s). | whole `match_transactions`, 3,000 per side: all rejected / overlapping dates / valid splits; 1,500 undated | 11.8 → 0.22 · 16.0 → 1.2 · 78.6 → 2.1 · 26.3 → 1.1 s | `backend/bank_reconciliation.py` (`_SplitCandidateIndex`, `_run_items`, `_sums_are_exact`, `_find_split_subset`, `_split_match_pass`) | `tests/test_sprint1007_bank_split_index.py` (458: 150 random split populations × random caps/tolerances, 6 × 150-item populations, all rejected, cap ranking with undated items, 300 direct subset-search comparisons incl. many-digit and mixed-sign pools) |
| | | **split phase, 50,000 per side: all rejected** | **3,801 s → 2.2 s** | | |
| | | split phase, 50,000 per side: overlapping dates / valid splits | old not run → 44 s · 25 s | | |
| **15D · Vendor-name and employee-address similarity** | **Fixed.** Reproduced: 1,000 distinct vendor names took 5.5 s at 0.85; 1,000 employees took 7.3 s (the review measured 500 vendors in 0.46 s). | 1,000 names, AP at 0.85 / 0.70 / 0.95, similar then distinct | 0.94 → 0.44 · 1.54 → 0.62 · 0.75 → 0.47; distinct 5.5 → 0.26 · 8.9 → 3.2 · 3.6 → 0.22 s | `backend/shared/fuzzy_match.py` (new `pairs_that_flag`); `backend/services/audit/ap_testing/analysis.py`; `backend/services/audit/payroll_testing/analysis.py` | `tests/test_sprint1008_similar_pairs_index.py` (392: 120 AP and 120 payroll random populations × thresholds, 600-row runs, 400 employees at one address, 150 generator-contract runs); `tests/reference_impls/fuzzy_pairs_before_order15.py` |
| | | 1,000 employees, payroll at 0.90 (with bank part) / 0.75 (without), shared then distinct addresses | 7.3 → 0.17 · 9.0 → 0.43; distinct 7.7 → 0.29 · 9.4 → 1.4 s | | |
| | | **10,000 distinct vendors / employees** | **AP 548 → 9.5 s (559 flags both) · payroll 760 → 6.9 s (2,036 both)** | | |
| | | 10,000 similar names / shared addresses | old not run → AP 2.2 s · payroll 2.6 s | | |
| | | **50,000 distinct vendors / employees** | old not run (about 13,700 s and 19,000 s by scaling the 10,000 runs × 25) → **AP 198 s · payroll 131 s** | | |

**Why each pruning rule cannot exclude an eligible pair** (each one is also a code comment):

| Rule | Item | Argument |
| --- | --- | --- |
| Candidate index on strings | 15A, 15D | It leaves out only strings that fail one of `similarity_at_least`'s own guards (`real_quick_ratio`, `quick_ratio`), computed exactly as difflib computes them, in both argument orders, so the pair was never a hit. The prefix filter uses a minimum overlap lowered by 1e-6 below the float guard. Characters beyond 160 distinct share a column, which can only raise the overlap. Checked on 1.1 million random pairs, plus 61 test cases. |
| Vendor-group bound, then candidate bound | 15A | The other score parts are at most 1.0 (the date part is exactly 0.5 for all candidates when the PO has no usable date), and float `*`/`+` never decrease when an operand grows, so the bound is at least every composite. Below the current best, a candidate can't beat or tie it. Below the threshold, it can't be the pick of a PO that matches, and an unmatched PO stays unmatched either way. |
| Outward search by amount or quantity | 15A | The amount and quantity scores never rise as the difference grows (Decimal and float rounding are monotone), so the nearest unvisited bucket bounds every unvisited one. |
| Buckets of equal value and tie key | 15A | Documents with the same vendor, value and parsed date (invoices), or the same vendor and quantity (receipts), score the same, so only the earliest open one can win a tie. |
| Receipt searched only after the invoice passes | 15A | When the invoice fails, the old code computed the receipt and never used it. |
| Runs by (cent key, date, sign) and a binary-searched stretch | 15B | The runs hold exactly the date-eligible candidates. In a run of one sign, `-abs` order is amount order, so the entries within tolerance are one contiguous stretch. The first open entry at its start is that run's first passing entry. The earliest across runs, in (`-abs`, cent key, ledger order), is the entry the old scan stopped at. |
| Sign, amount tail and date window | 15C | Sprint 829/833 rules: a piece has the bank's sign, is never zero, is at most abs(bank) + tolerance, and is undated or within the date window. The index reads exactly those entries. Over the cap, the runs are already in the old rank order (nearest date, undated last; larger pieces; ledger order), so the first 20 are read off their fronts. |
| Pruned piece search | 15C | Same combination order. A prefix is skipped only when its magnitude is already past the range (same sign, so every further piece adds) or cannot reach it with the largest pieces left. This applies only when every sum is exact in the Decimal context; otherwise the old loop runs. |
| Settled members | 15D | Both loops flag every row of both members at a hit, so a hit between two members that already had hits flags nothing. Equal addresses are grouped, and each distinct pair is compared once, always in the direction (value i, value j). |

**Needs your decision:** whether to publish a separate population limit for the vendor-name test (AP-T11) and the address part of PR-T10. See "For the owner to read".

3. **Tests**
   - New: `test_sprint1005_twm_fuzzy_index.py` **236 passed**; `test_sprint1006_bank_match_index.py` **214 passed**; `test_sprint1007_bank_split_index.py` **458 passed**; `test_sprint1008_similar_pairs_index.py` **392 passed**.
   - Suites named in the prompt plus related ones:
     - Three-way match (`test_three_way_match`, `test_sprint_829_round2`, `test_sprint886_twm_classification`, `test_sprint_815_parse_memo`, `test_three_way_comparison`): 259 passed. The first run had 3 failures in `test_three_way_comparison`: the API tests hit `no such column: subscriptions.conflicting_stripe_subscription_id` in the local, git-ignored `backend/paciolus.db`. With a fresh SQLite file (`DATABASE_URL`) all 38 pass. See below.
     - Bank rec (`test_bank_reconciliation`, `test_bank_rec_split_and_jes`, `test_bank_rec_split_bound`, `test_bank_rec_export_838`, `test_bank_rec_decimal_port`, `test_sprint1004…`, memo, materiality, 886 export, 969 bridge): 942 passed, with both new bank files.
     - AP and payroll (core, engine, memo, tier 2, tier 3, and 1008): 778 passed.
   - **Full backend suite** (`pytest -n 6`, separate `--basetemp`): **15,487 passed, 3 failed, 9 skipped**. The 3 failures are the ones earlier orders recorded, caused by the local git-ignored `backend/_pytest_tmp/`: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2.
   - Lint: ruff check and format are clean (the commit hook ran both). mypy reports no new errors in the changed files: `bank_reconciliation.py` is at its 7 pre-existing errors, and the others have none.
   - Frontend (nothing changed there; run because CLAUDE.md requires it): `npm run build` passed; `npm test` **2,655 / 2,655** (276 suites).

## Needs the owner

Nothing. No work stopped. The population-limit question the prompt asked me to raise is under "For the owner to read".

## For the owner to read

**1. Population limit for all-distinct name lists (your decision; the prompt asked for the measured times).** Lossless pruning leaves an all-distinct population close to quadratic, as the prompt expected. Most of what remains is `SequenceMatcher.ratio()` on pairs that pass both of difflib's guards, about 70% of the time in a profile; the old code computed those same ratios. The rest is the index scanning the length-eligible names.

| Test | 1,000 distinct | 10,000 distinct | 50,000 distinct |
| --- | --- | --- | --- |
| AP-T11 vendor-name variations (0.85) | 0.26 s | 9.5 s (was 548 s) | 198 s |
| PR-T10 address part (0.90) | 0.29 s | 6.9 s (was 760 s) | 131 s |
| Three-way fuzzy, varied vendors (default config) | 0.35 s | 11.5 s (was 2,383 s) | not run |

My recommendation: don't publish a separate limit yet. Decide it with order 20, using the order 19 load test. If the row limit chosen there lets a file reach about 50,000 distinct vendor names, and a request can't run for about 3 minutes, set an AP-T11 / PR-T10 population limit near 20,000 distinct names (about 40 s by the near-quadratic trend between my 10,000 and 50,000 measurements; not measured directly). Above it, report the test as not run. Real vendor lists rarely reach 10,000 distinct names, and at 10,000 both tests now finish in under 10 s.

**2. What's still slow, and why I left it.**
- Three-way match with a loose vendor threshold (0.6) on varied vendors: 31 → 30 s at 1,000 per file. At 0.6 nearly every vendor pair passes the guards, so the ratios have to be computed. The default (0.85) takes 0.35 s.
- Three-way match where POs have no good counterpart (the "mixed" 10,000 fixture, 14 s): weak best scores keep the bound high, so more buckets get visited. Still about 50× faster than the old code by scaling.
- Bank split matching on dense populations, 50,000 per side: 44 s (overlapping dates) and 25 s (valid splits). The remaining cost is the 2–4 piece search over at most 20 candidates, which stays bounded per bank item (at most 6,175 sums) and so grows linearly. Pruning only helps when the pieces are large or small relative to the target.

**3. Local environment notes (not product issues).**
- `backend/paciolus.db` (git-ignored, dated 2026-12-16) is missing the `subscriptions.conflicting_stripe_subscription_id` column. Without xdist, API tests use it through `backend/.env` and fail. Recommendation: delete it or run `alembic upgrade head` against it. CI and `pytest -n` use fresh databases and aren't affected.
- `backend/_pytest_tmp/` still causes the 3 known full-suite failures (as in earlier reports).

**4. Behaviour notes.**
- Documents or rows that share a row number are consumed together, as before; the random tests include repeats.
- A NaN or infinite amount or quantity can't be ordered, so that vendor group is scanned in full, as the old code did. Parsed uploads don't produce such values (`safe_decimal` and `safe_float` reject them).
- The shared `SimilarityCandidateIndex` uses numpy, which arrives through pandas and is already imported directly elsewhere.
- Timings were taken on this machine while other benchmarks sometimes ran in parallel (16 cores), so treat small differences as noise. The before and after runs of each pair used the same harness.
