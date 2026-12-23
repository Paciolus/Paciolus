STATUS: done

1. **Order 14 · Prompt 9 · Grouped evidence for pair tests** (`prompts/14-p09-grouped-evidence-for-pair-tests.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `a1dd1c79`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. Before this run it was 25 commits ahead of `origin/main`: orders 2–12 and their records commits, `e3ef639c` to `a1dd1c79` (see `git log origin/main..a1dd1c79`).
   - Gates: decision 2 was approved 2026-12-22 (Needs first). Orders 5 and 6 both have `STATUS: done` reports (After).
   - Commits I made:
     - `1833cc5a` Sprint 1003: JE reciprocal entries report each row once with its partners (grouped pair evidence)
     - `4b77ac0c` Sprint 1004: bank rec same-day transfer pairs report each transaction once with its partners (grouped pair evidence)
     - `b95f4a4e` fix: Sprint 1003 — JE memo reciprocal table date column wide enough for an ISO date
     - The next commit adds this report and ticks the queue row in `tasks/todo.md` (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **How results were kept identical.** Before changing anything I wrote an independent brute-force pair enumerator in the test tree for each item. Each one compares every two lines or transactions directly and uses no engine code. A script outside the repo (`D:/Dev/_order14_scratch/`) saved the old engine's output for every fixture. For 9A it saved distinct rows, `entries_flagged`, flag rate, each row's multiset of (category, cross-account, severity, confidence), every other test's counts, the whole composite (score, tier, severity counts, top findings, score basis) and the memo's preparer figures. For 9B it saved every test's count and severity, the whole composite and the summary. The brute force agreed with the old engine on every saved result. After each change: **9A, 81 of 81 results identical; 9B, 81 of 81 identical.** There was no difference to show you.

2. **FINISH WITH**

| Item | Outcome | Flags (before → after) | Response size | Time | Peak memory (traced) | Files changed | Tests added |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **9A · JE reciprocal entries** (`test_reciprocal_entries`) | **Fixed.** Reproduced: the code matched the description. **150 entries** of one amount | 44,700 → 300 | 29.5 MB → 0.87 MB | 4.6 s → 0.27 s | 111 → 3.6 MiB | engine `services/audit/je_testing/analysis.py`; `shared/test_aggregator.py`; `shared/testing_response_schemas.py`; `je_testing_memo_generator.py`; `routes/export_testing.py`; `shared/csv_export.py`; `shared/export_helpers.py`; frontend `types/jeTesting.ts`, `components/jeTesting/FlaggedEntryTable.tsx`, new `PairGroupsTable.tsx`, `index.ts`, `app/tools/journal-entry-testing/page.tsx`, `components/shared/testing/FlaggedEntriesTable.tsx` (type only); OpenAPI snapshot; 3 sprint819 snapshots | `tests/test_sprint1003_reciprocal_grouped_evidence.py` (72 tests: 24 fixture × configuration runs and 40 random populations checked against the brute force, the 680-line file, two-sided lines, row-level details, composite pair-flag arithmetic, CSV and memo through the routes, row compression); `frontend/src/__tests__/PairGroupsTable.test.tsx` (4); one assertion in `test_je_tier3.py` updated (18 flag objects → 6 rows, 9 pairs) |
| | **The review's 680-line file** (340 entries of $1,250.50 on one date) | 230,520 → 680 | 151 MB (over the 110 MB request limit) → 2.6 MB | 24.1 s → 0.9 s | 562 → 11.3 MiB | | |
| | **1,000 same-amount lines** | 499,000 → 1,000 | 327 MB → 4.6 MB | 53.9 s → 1.8 s | 1,234 → 19.1 MiB | | |
| | **10,000 same-amount lines** (T14 alone; not run before, since it would be about 50 million flag objects) | (49,990,000) → 10,000 | T14 10.0 MB | T14 2.2 s | T14 17.5 MiB | | |
| **9B · Bank same-day transfer pairs** (`_test_interbank_transfers`) | **Fixed.** Reproduced. **300 + 300 rows alternating ±$15,000.13**, the whole pipeline (`reconcile_bank_statement`) | 90,000 → 600 | 23.3 MB → 0.37 MB | 4.7 s → 0.15 s | 97 → 1.8 MiB | `bank_reconciliation.py` (engine, score severity counts, CSV); `bank_reconciliation_memo_generator.py`; `shared/export_schemas.py` (`RecTestInput.pair_groups`); frontend `types/bankRec.ts`, `components/bankRec/BankRecTestsPanel.tsx`; OpenAPI snapshot | `tests/test_sprint1004_transfer_grouped_evidence.py` (80 tests: the 300-row case, threshold/tolerance edges, 72 random runs × 6 settings against the brute force, group splitting, score and severity counts, 10,000 transfers, then analysis + CSV + memo through the API); 2 tests in `BankRecTestsPanel.test.tsx` |
| | **1,000 transfers** | 250,000 → 1,000 | 60.7 MB → 0.44 MB | 13.2 s → 0.1 s | 258 → 1.9 MiB | | |
| | **10,000 transfers** (not run before: 25 million flags) | (25,000,000) → 10,000 | 4.4 MB | 1.05 s | 17.8 MiB | | |

Measurement notes: figures are for the engine plus JSON serialization of its result, measured under `tracemalloc` in one process. For JE that is the whole 19-test battery plus composite. For bank it is the five tests plus composite, except the 300-row row, which is the whole pipeline. These are not the review's container RSS numbers, so the absolute values are lower than the review's. The before and after figures use the same harness. For the large fixtures the counts match the arithmetic exactly: 340 × 339 = 115,260 pairs (230,520 pair flags); 5,000 × 4,999 = 24,995,000 pairs; 5,000² = 25,000,000 transfer pairs.

**Exports on every fixture** (CSV handler and memo generator, called directly on the wire-format payload):
- JE: mixed, categories, ordinary 1,000-row, 150 entries, 680 lines and 1,000 lines all complete. Request bodies run from 30 KB to 4.6 MB and the memos take 0.1–0.2 s. On the 680-line file both routes were also tested through the API (`TestReciprocalExports`).
- JE 10,000 lines: with T14 alone both exports complete (10 MB request, 0.2 s each). **With the whole battery the request is 316 MB and the HTTP export would be refused (413).** The cause is not T14: it is T3 duplicate entries. See "For the owner to read".
- Bank: edge, 300 + 300, 1,000 and 10,000 transfers all complete (CSV ≤ 0.1 s, memo ≈ 0.1 s, request ≤ 4.4 MB). The 300-row files were also run through the API: analysis, CSV and memo.

**How it works now**
- 9A: the engine buckets lines by half-up cent amount, as before. Within a bucket it keeps per-date tallies of debit lines, credit lines and two-sided lines, by account and by entry ID. For each line it walks the dates inside the window and computes partners = lines on that date minus the same entry ID (or minus itself when there is no entry ID). It splits these into same-account and cross-account, and categorises them from the two dates. Each flagged row gets: `partner_count`, `pair_group`, `days_apart` (fewest), `cross_account` (any partner cross-account), `cross_account_partners`, `reversal_category` (of its most severe pairs), `pairs_by_category` (category, cross-account, severity, confidence, pairs) and `pair_flags_by_severity`. The row's severity and confidence are those of its most severe pairs. The result's `pair_groups` holds one group per amount: amount, window, dates, the rule, members (row, side, date, entry ID, account) and the pair count. A bucket with repeated row numbers falls back to the old loop, with the same output format. That doesn't happen for parsed uploads, which number rows uniquely. Row order changes from pair order to file order within each amount.
- 9B: per date, the engine sorts the in-scope debit and credit amounts and counts each transaction's partners by binary search over [amount − tolerance, amount + tolerance]. That is the same Decimal comparison as before (the old dollar-bucket probe was exact too). Groups split wherever two neighbouring amounts are more than the tolerance apart, since no pair can cross such a gap. Each group has a date, lowest and highest amount, threshold, tolerance, the rule, members (source, row, side, amount, description) and a pair count.

**Sample: new JE CSV rows and group sections**
```
Test,Test Key,Tier,Severity,Entry ID,Date,Account,Description,Debit,Credit,Issue,Confidence,Row,Partners,Pair Group
Reciprocal Entries,reciprocal_entries,advanced,high,P1,2025-04-02,Cash,,4000.00,,"Matching pairs: $4,000.00 with 1 partner within 7 days in group R1 (1 same-period cross-account)",0.90,1,1,R1
Reciprocal Entries,reciprocal_entries,advanced,medium,P3,2025-05-02,Cash,,4100.00,,"Matching pairs: $4,100.00 with 1 partner within 7 days in group R2 (1 same-period)",0.70,3,1,R2

RECIPROCAL PAIR GROUPS
Rule,"A debit member and a credit member pair when they are different rows, are not the two sides of one entry (same entry ID), and their dates are at most 7 days apart. A member on both sides pairs either way, once."
Group,Amount,Window (days),First Date,Last Date,Rows,Pairs
R1,4000.00,7,2025-04-02,2025-04-05,2,1
R3,9100.00,7,2025-10-10,2025-10-10,6,6

RECIPROCAL PAIR GROUP ROWS
Group,Row,Side,Date,Entry ID,Account
R3,5,debit,2025-10-10,JE00001,Cash
R3,6,credit,2025-10-10,JE00001,Revenue
```
When groups are present, the summary line reads "Flags Raised (one per flag; a reciprocal row above counts one flag per pair it is in)". The number is the same as before.

**Sample: JE memo section** (High Severity Entry Detail)
```
Reciprocal Entries (16 flagged: 10 entries, 8 pairs in 3 groups)
JE #     Row  Date        Account  Amount     Partners  Group  Most severe pair
P1       1    2025-04-02  Cash     $4,000.00  1         R1     same-period
JE00001  5    2025-10-10  Cash     $9,100.00  2         R3     same-period
...
A debit member and a credit member pair when they are different rows, are not the two sides of one entry (same entry ID), and their
dates are at most 7 days apart. A member on both sides pairs either way, once. Each group's pairs follow from its rows and this rule.
Reciprocal pair groups
Group  Amount     Dates                     Debit rows  Credit rows  Pairs
R1     $4,000.00  2025-04-02 to 2025-04-05  1           2            1
R3     $9,100.00  2025-10-10                5, 7, 9     6, 8, 10     6
```
The entry table keeps the memo's 20-row drill-down limit ("Showing 20 of N flagged entries. See CSV export…"). Row lists are written as ranges and cut at about 240 characters with "… (N rows; the CSV export lists every row)".

**Sample: new bank CSV sections**
```
INTERBANK TRANSFERS: PAIR GROUPS
Rule,"On the group's date, a debit member and a credit member pair when their amounts agree within the tolerance (each side at or above the threshold)."
Group,Date,Lowest Amount,Highest Amount,Tolerance,Transactions,Pairs
T1,2026-03-31,15000.13,15000.50,1.00,5,6
T2,2026-03-31,21999.40,22000.00,1.00,2,1

INTERBANK TRANSFERS: PAIR GROUP TRANSACTIONS
Group,Source,Row,Side,Amount,Partners,Description
T1,bank,1,debit,15000.13,3,B1
T1,bank,2,credit,15000.13,2,B2
T1,ledger,1,credit,15000.13,2,L1
T2,ledger,2,debit,22000.00,1,L2
```

**Sample: bank memo section** (Key Findings)
```
Interbank Transfers (HIGH)
7 item(s) flagged by the Interbank Transfers test.
The 7 pairs are among 7 transactions in 2 groups. On the group's date, a debit member and a credit member pair when their amounts
agree within the tolerance (each side at or above the threshold).
Group  Date        Amounts                    Debits (source rows)  Credits (source rows)  Pairs
T1     2026-03-31  $15,000.13 to $15,000.50   bank 1, 3             bank 2, 4; ledger 1    6
T2     2026-03-31  $21,999.40 to $22,000.00   ledger 2              ledger 3               1
```
At most 20 groups are listed, with "Showing 20 of N groups. See CSV export for complete listing."

**IF A PAIR COUNT FEEDS A FIGURE: every place, all kept identical by computing the pair count**

JE (two flags per pair before, one on each row; now `pair_flags_by_severity` on each row):
1. **Composite severity counts** (`flags_by_severity`). They appear as the memo's High/Medium/Low severity flag lines, the screen's score card, the engagement dashboard's high-severity count and the CSV "Flags Raised" line. The shared aggregator (`shared/test_aggregator.py`) adds each row's pair flags by severity.
2. **The composite score's multi-flag multiplier.** It counts a row as multi-flagged when it carries 3 or more flags. Before this change a row with 3 reciprocal partners and nothing else already counted as "flagged by 3+ tests". The aggregator now adds the row's pair flags to its count, so the multiplier and score are unchanged. **This is the methodology question:** the multiplier is described as rows flagged by several tests, but for T14 it has always counted partners.
3. **The memo's preparer concentration table** ("N of M flagged entries include preparer identification" and each preparer's count and share). A reciprocal row counts as its pair flags (`pair_flag_count`). On the sprint819 fixture it still reads "1518 of 1518".
4. **The memo's T14 table title, "(N flagged)".** N is still the pair-flag count, now followed by entries, pairs and groups: "(16 flagged: 10 entries, 8 pairs in 3 groups)".
5. Not affected: distinct flagged rows, `entries_flagged`, flag rate, top findings and the HIGH-severity floors were already row-based.

Bank (one flag per pair before; `flagged_count` is still the number of pairs):
6. **The test's "Items flagged"**: screen tests table, memo results table, memo finding ("N item(s) flagged"), CSV "Items Flagged".
7. **Composite `total_flagged`** ("Items Flagged (one per flag)" in the CSV, "Total Flags Raised" in the memo, the engagement dashboard) and **`flag_rate` = total_flagged ÷ transactions**. The rate can exceed 100%: on the 300 + 300 file it is 90,000 ÷ 300, i.e. 30,000%. That was already true before and is unchanged.
8. **Composite high-severity count**, from `pair_flags_by_severity`.
9. **Top finding** "Interbank Transfers: N items flagged".
10. Not affected: the bank score itself only checks whether the test flagged anything (+15).

Figures that now count rows instead of pair flags (list lengths, deliberately not kept): the memo's "Showing 20 of N flagged entries" under the T14 table, the screen's "+ N more entries" in the test grid, the flagged-entries table's "X of Y entries", and the number of CSV rows. Each used to count flag objects labelled as entries. They now count the entries they list. The prompt's purpose is one item per row, so keeping these would mean printing counts of items that no longer exist.

**Anything that needs your decision**: nothing blocked the work. The questions are listed under "For the owner to read".

3. **Tests**
- New: `test_sprint1003_reciprocal_grouped_evidence.py` **72 passed**; `test_sprint1004_transfer_grouped_evidence.py` **80 passed**.
- Suites named in the prompt plus related ones (JE tiers/core/engine/memo, 829 round 2, 884 exact amounts, 995 half-up, 996 pair indexes, 998 skipped tests, aggregator, CSV helpers, export routes, 819 snapshots, 889/890 schema checks; bank rec, bank materiality, bank memo, 886 export, 999 wording): all pass. The JE set was 1,173 passed. The bank set (297 tests) passed after the final changes.
- **Full backend suite** (`pytest -n 6`): **14,187 passed, 3 failed, 9 skipped**. The 3 failures are the ones earlier orders recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2, caused by the local git-ignored `backend/_pytest_tmp/`. This run used a separate `--basetemp`.
- Snapshots changed on purpose and were reviewed diff by diff: sprint819 `je` and `column_overrides` (T14 format and row order only; the composite is unchanged; the other tests gained no `pair_groups` key) and `route_testing_exports` (JE CSV's three new columns; JE memo text differs only inside the reciprocal section).
- `ruff check` / `ruff format`: clean (the pre-commit hook ran both). `mypy` reports no errors in the changed code. The errors it still lists in `bank_reconciliation.py` (float amounts in the stale, NSF and high-value tests) were there before.
- Frontend: `npm test` **2,655 / 2,655** (276 suites, run by the commit hook); `npm run build` passed; `tsc --noEmit` and eslint clean.
- OpenAPI snapshot regenerated (`scripts/generate_openapi_snapshot.py`; drift check clean). `responseRequiredKeys.ts` regenerated with no content change.
- Data handling: no new data flow. The groups hold only fields the response already carried (row, date, entry ID, account, amount, a description cut to 40 characters). Nothing is stored.

## Needs the owner

Nothing.

## For the owner to read

- **Methodology question (from the list above): T14 partners feed the multi-flag multiplier.** A row with 3 or more reciprocal partners counts as multi-flagged even if no other test flagged it. It always has, and it still does, because the prompt keeps the score identical. My recommendation: count each test at most once per row in the multiplier. That matches its description ("rows flagged by several tests") and would lower some scores on ledgers with repeated same-amount entries. It needs your decision, so I didn't change it.
- **Bank flag rate above 100%.** `flag_rate` divides pairs by transactions, so 600 transactions can show 30,000%. My recommendation: compute it from distinct flagged transactions per test, and keep the pair count as its own labelled figure. That changes a displayed figure, so it needs your decision.
- **"Items flagged" for the bank transfer test is a count of pairs.** The screen, memo and CSV still say "Items flagged" (number unchanged). The new group table right below it says "N pairs among M transactions". A label like "Pairs flagged" for that one test would be clearer. It is a wording change, so I left it.
- **Noticed, out of scope: T3 duplicate entries is quadratic in the same way.** Each flagged row lists every row of its duplicate group (`details.row_numbers`). In 2,000 identical lines that test alone is 12 MB of the response. In the 10,000-line fixture the whole battery's response is 316 MB, most of it T3, and it took 122 s and 1.16 GiB traced. The HTTP exports for that file would be refused at the 110 MB request limit. The same grouped format (one group listed once, a group ID on each row) would fix it. This could go in order 17 (exports that always fit) or a short prompt of its own.
- **The ordinary 1,000-row ledger** got slightly slower in this harness (0.49 s → 0.54 s for the whole battery) because of the per-date tallies. The response is about the same size.
- **Old exports:** a JE or bank payload saved before this change (per-pair flags, no `pair_groups`) still exports. The memo falls back to the generic table for T14, and the bank memo shows no group table.
- **Scratch files outside the repo:** `D:/Dev/_order14_scratch/` holds the baseline and comparison scripts, the before/after JSON, the export check and the samples script. You can delete it.
- **Stash from an earlier killed run of order 5:** `stash@{0}` (`prelaunch-order5-partial-killed-2026-12-22`) is still there. I didn't touch it.
- **Push:** nothing was pushed. `prelaunch-queue` still has no upstream.
