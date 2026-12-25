STATUS: done

1. **Order 6 · Prompt 5 · AP duplicate pairs and journal account pairs** (`prompts/06-p05-ap-duplicate-pairs-and-journal-account-pairs.txt`). Run 2026-12-22, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `2efeaeb8`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. It is 10 commits ahead of `origin/main`:
     - `2efeaeb8` fix: records — pre-launch order 5 (Sprint 995, 7c7afbfb) done; report added
     - `7c7afbfb` Sprint 995: half-up cent rounding in matching buckets and sampling outputs
     - `1075e0fe` fix: records — pre-launch order 4 (Sprint 994, ee766168) done; report added
     - `ee766168` Sprint 994: practice settings API saves the five methodology settings the screen sends
     - `43bddbc8` fix: records — pre-launch order 3 (Sprint 993, 3ba1dbaf) done; report added
     - `3ba1dbaf` Sprint 993: exact row counts for CSV/TSV/TXT uploads; XLSX limit counts data rows
     - `7b2fe312` fix: pre-launch manifest — decisions 2 and 17 approved, Docker available; orders 14, 17, 19 runnable in batch
     - `33713e93` fix: records — pre-launch order 2 (Sprint 992, 8e226440) done; report added
     - `8e226440` Sprint 992: agent instructions match the code; sprint:verify cannot report a push that didn't happen
     - `e3ef639c` fix: pre-launch prompt queue added (tasks/prelaunch)
   - Commits I made:
     - `111da858` Sprint 996: AP fuzzy duplicates and JE account pairs without the pair blow-ups
     - The next commit adds this report and ticks the queue row in `tasks/todo.md` (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **How results were kept identical.** Before changing anything, a script outside the repo (`D:/Dev/_order6_scratch/harness.py`) saved the complete serialized result of the old code: every field of every flag, in order. It covered all the prompt's fixtures, each under several configurations (tolerance 0.01 / 0 / 1 / 0.005 / 250 / −0.01, window 30 / 7 / 90 / 0). It also saved `_recurring_rows` per vendor, the full AP battery, and `compute_duplicate_payment_summary`, which reads `matched_row`. That makes **78 saved results**. After each change, **all 78 were identical**. No difference came up, so there was nothing to show you.

2. **FINISH WITH**

| Item | Outcome | Time and peak memory, before → after | Files changed | Tests added | Needs your decision |
| --- | --- | --- | --- | --- | --- |
| **5A · AP fuzzy duplicate payments** (`test_fuzzy_duplicate_payments`, `_recurring_rows`) | **Fixed.** The code matched the description: all pairs were compared, two flags were built per qualifying pair, the first flag per row was kept afterwards, and the anchor was found by a linear `next(...)` scan. Reproduced: 1,500 equal payments built about 1.1 million flags to keep 1,500. **Change:** a row's first flag in the old loop order comes from the pair with its lowest-index qualifying partner. The new helper `_first_fuzzy_partners` finds that partner using an index of the vendor's payments by amount bucket (`amount // tolerance`, probing the bucket on each side) and by payment date (a bisect over the date window). It builds one flag per row and sorts them into the old order `(i, j, a before b)`. The exact Decimal tolerance, the recurring exclusion, the different-date and window checks, severity (from the pair's first payment, as before) and `matched_row` are unchanged. `_recurring_rows` indexes anchors by the same bucket and still takes the first anchor in creation order. If `amount // tolerance` overflows the Decimal context (a tolerance like 1e-20), it falls back to one bucket. That is still correct, just slower. | **1,500 equal payments, one vendor, two adjacent dates:** 5.44 s → 0.02 s; peak 569.6 MiB → 1.6 MiB (under tracemalloc). **10,000 unrelated payments, one vendor:** 22.27 s → 0.08 s; peak 1.6 MiB → 6.4 MiB (the index; see below). The whole comparison script went from 2 min 17 s to 10 s. | `backend/services/audit/ap_testing/analysis.py` | In `test_sprint996_pair_indexes.py`: 120 randomized cases against the old loop kept verbatim as a reference (mixed vendors and case/space variants, half-cent and across-zero amounts, bad and missing dates, duplicate row numbers, recurring and irregular series, 7 tolerances incl. negative, 6 windows incl. 0 and negative); 300 `_recurring_rows` cases against the linear anchor scan; anchor order; just inside / just outside tolerance; huge-quotient fallback; **1,500 payments build exactly 1,500 flags** (this fails on the old code); and the monthly rent series. | No |
| **5B · JE unusual account combinations** (`test_unusual_account_combinations`) | **Fixed.** Reproduced: with 300 ordinary journals, a 100-line compound journal peaked at 2.5 MiB and a 500-line one at 250.5 MiB. Five times the lines took 100 times the memory, which is the cubic growth described. **Change:** each pair stores the journal IDs it appears in (`pair_groups`), and lines are resolved from `id_groups` only for pairs that pass the rarity threshold. A journal that has already been fully visited is skipped. That is exact, because all its rows are already in `flagged_rows`, so a later visit could add nothing. Pair frequencies, distinct rows, severity, pair traversal order and the first rare pairing reported are unchanged. | **100-line journal:** 0.01 s → 0.00 s; 2.5 → 0.7 MiB. **500-line:** 1.75 s → 0.08 s; 250.5 → 14.0 MiB. **1,000-line (after only):** 0.37 s; 55.1 MiB. I did not run the old code at 1,000 lines for the benchmark, because it extrapolates to about 2 GiB. The old code did fail the new memory-bound test at 1,000 lines. | `backend/services/audit/je_testing/analysis.py` | 15 randomized cases against the old code kept verbatim (299 / 300 / 450 journals, compound journals, account-case variants, padded IDs, blank accounts, duplicate row numbers, max frequency 0/1/2/5); identical results at 100 and 500 lines; **1,000-line journal peak < 150 MiB** (measured 55; fails on the old code). | No |

3. **Tests**
- New file `backend/tests/test_sprint996_pair_indexes.py`: **443 passed**. On the old engine code, the flag-count test and the 1,000-line memory test fail. The reference comparisons pass on both, as they should, since the reference *is* the old code.
- Suites named in the prompt plus the related ones (`test_ap_tier2`, `test_ap_tier3`, `test_ap_testing_engine`, `test_sprint_829_round2`, `test_ap_testing_memo`, `test_ap_core`, `test_je_tier3`, `test_je_testing_engine`, `test_sprint_831_methodology`, `test_je_core`, `test_je_tier2`, `test_je_tier1_statistical`, `test_je_tier1_structural`, `test_je_testing_memo`, `test_sprint995_half_up_buckets`): **617 passed**, with no existing test changed. Together with the new file: 1,060 passed.
- **Full backend suite** (`pytest -n 6`): **13,889 passed, 3 failed, 9 skipped**. Order 5 had 13,445 passed with 4 failures; the difference is the 443 new tests plus the alembic parity test, which passed this time. The 3 failures are the ones orders 1–5 already recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2 (caused by the local, git-ignored `backend/_pytest_tmp/`).
  - My first full run used `-n auto` and stopped at collection: one worker raised `MemoryError` collecting `tests/qa/test_activity_recent.py` while another process was using memory. I re-ran with `-n 6` and got the result above.
- `ruff check` / `ruff format --check`: clean (the pre-commit hook ran both). `mypy` on both engine files: no errors in the changed code. The two it reports are not mine: `shared/benford.py:184` and the unused `type: ignore` at `ap_testing/analysis.py:2068` (was line 1977).
- Frontend: `npm test` **2,622 / 2,622** (271 suites); `npm run build` passed. No frontend files changed.
- Data handling: no new data flow. Only the in-memory matching inside two existing tests changed.

## Needs the owner

Nothing.

## For the owner to read

- **Out of scope, as instructed:** `test_reciprocal_entries` (JE) and the bank interbank-transfer test were not touched.
- **Behaviour I noticed and left alone (unchanged, now pinned by a test):**
  - **One extra payment removes a whole series' recurring exemption.** `_recurring_rows` only exempts a series if *every* gap is at least 25 days. Twelve monthly rent payments plus one extra on 15 March therefore lose the exemption together, and 11 rows are flagged: the extra one and every regular month within 30 days of another. A narrower rule (exempt the on-schedule payments, test only the extra one against them) would flag just the extra payment and its neighbour. That is a methodology choice for you, not part of this prompt.
  - **The AP-T6 window is "within 30 days" by date difference,** so January → February (31 days) is outside it and March → April (31) is too. Months 30 days apart are inside it. This is unchanged and only affects which months appear in the case above.
- **Memory of the new index:** for 10,000 unrelated payments to one vendor, peak traced memory went up from 1.6 to 6.4 MiB, because of the per-vendor bucket and date index. It is linear in the vendor's payment count. The time saved is 22 s → 0.08 s.
- **JE pair index is still quadratic in journal width, by design of the test:** a g-line compound journal has about g²/4 debit/credit account pairs, and each one is still counted. That is the test's definition, and the prompt keeps the pair frequencies. At 1,000 lines that is 250,000 pairs and 55 MiB. A 4,000-line journal would be about 4 million pairs, roughly 0.9 GiB. If such journals are realistic, the next step would be to cap or sample pairs per journal, which changes results and needs your decision.
- **Pre-existing mypy note:** `ap_testing/analysis.py:2068`, `# type: ignore[arg-type]` in `compute_duplicate_payment_summary`, is reported as unused. I left it alone.
- **Scratch files outside the repo:** `D:/Dev/_order6_scratch/` holds the comparison script, the before/after JSON and the benchmark scripts. You can delete it.
- **Stash from an earlier killed run of order 5:** `stash@{0}` (`prelaunch-order5-partial-killed-2026-12-22`) is still there, as order 5's report described. I didn't touch it.
- **Push:** nothing was pushed. `prelaunch-queue` still has no upstream.
