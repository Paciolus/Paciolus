STATUS: done

1. **Order 46 · Prompt 45 · Defects the samples show** (`prompts/46-p45-defects-the-samples-show.txt`). Run 2026-12-28, unattended.
   - **Branch:** `prelaunch-queue-2`, nothing pushed. **HEAD before:** `d3ee8520`. **HEAD after:** `fbcf7fae`, plus the records commit that holds this report.
   - **Working tree:** clean after the records commit. The branch is 10 commits ahead of `origin/main`: `d3ee8520` (from before this order), the eight below, and the records commit.
   - **Commits:**
     - `bf74b7d6` Sprint 1126: Pre-flight runs with an engagement linked and reports what it cannot read (items 1 and 12)
     - `5e3f2664` Sprint 1127: memos print what was measured (items 2 to 8, 11, 15)
     - `3cbd58ab` Sprint 1128: accrual checklist, expense memo, singular and plural, cut text (items 9, 10, 13, 14, 16)
     - `7f19bd07` Sprint 1129: flux memo names and signs; statements without a prior period (items 17, 18)
     - `fc19e29b` Sprint 1130: memo covers from the linked engagement (46C)
     - `ec4ee94a` Sprint 1131: citation links and whole-word keyword lists (46D)
     - `5f978c35` Sprint 1132: samples rebuilt (46E)
     - `fbcf7fae` fix: two tests tightened so they fail on the old code

2. **FINISH WITH**

### What changed

Unless another file is named, the tests are in `backend/tests/test_prelaunch46_sample_defects.py`. I ran that file and the pre-flight test file against the code from before the order: 72 and 8 tests failed there. The ones that passed there are controls, such as "Sales Returns is still contra-revenue". The other tests named below I did not run on the old code.

| Item | What changed | Commit | Test that proves it |
|---|---|---|---|
| 1 | Pre-flight no longer answers 500 with an engagement linked. Population profile, expense category and accrual completeness had the same fault and are fixed too | `bf74b7d6` | `test_sprint_1126_preflight_defects.py::test_a_file_diagnostic_runs_with_an_engagement_linked` (4 cases) |
| 2 | The sampling evaluation memo gets the design it was missing: confidence 95%, factor 3.0000, planned size 58. A figure nobody sent reads "Not provided", not 0 | `5e3f2664` | `TestSampling` |
| 3 | Three-way match: completeness is 100%, not 1%; receipts read "Quantities only"; each variance has its vendor, PO and invoice; the match rate no longer says "no concern" beside HIGH | `5e3f2664` | `TestThreeWayMatch` |
| 4 | "Contract" is no longer read as "contra" | `5e3f2664` | `TestRevenue::test_a_contract_is_not_contra_revenue` |
| 5 | No memo clears a test that did not run. The same fault was in the bank reconciliation memo and the engagement dashboard | `5e3f2664` | `test_no_result_is_stated_for_a_test_that_did_not_run`, `TestTestsThatDidNotRun` |
| 6 | AP: same-day payments that together exceed a limit have their own table with the day's total. The empty "Payment 2" column is now "Times Paid" | `5e3f2664` | `TestAccountsPayable` |
| 7 | AR: the "Overall Flag Rate" line says it is not computed and points to each test's own rate | `5e3f2664` | `test_ar_aging_does_not_print_a_zero_flag_rate` |
| 8 | Population profile states the measure that caused the result (mean absolute deviation), not the chi-square | `5e3f2664` | `test_the_population_profile_states_what_was_measured` |
| 9 | Accrual checklist finds Income Taxes Payable. It reads the other payable accounts and matches whole words | `3cbd58ab` | `TestAccruals` |
| 10 | Expense memo: no "changed $0 (N/A)" without a prior period, and no industry ranges | `3cbd58ab` | `TestExpenses` |
| 11 | Payroll: bank accounts show the last four digits, and the total covers all three payments after termination | `5e3f2664` | `TestPayroll` |
| 12 | Pre-flight reports "512866.39 CR" and the three blank names. One assessment is used throughout, and it is never "Ready" with a high-severity issue | `bf74b7d6` | `test_sprint_1126_preflight_defects.py` |
| 13 | The two appendix labels are corrected, and the test no longer allows the old ones | `3cbd58ab` | `test_the_methodology_labels`, `test_sample_reports_current.py` |
| 14 | JE dates stay on one line, and issue texts are printed in full (over 240 characters they are cut at a word) | `3cbd58ab` | `test_journal_entry_dates_and_issues_are_whole` |
| 15 | No literal `<br/>` | `5e3f2664` | `test_the_line_break_is_a_line_break` |
| 16 | "1 entry flagged", "1 item carries". I checked every memo for the same fault | `3cbd58ab` | `test_counts_are_singular_or_plural` (every sample) |
| 17 | Flux memo, page and lead sheet workbook show number and name. The memo and page use the multi-period sign rule, stated once. The workbook keeps debit-positive figures | `7f19bd07` | `TestFlux` |
| 18 | Without a prior year, the cash flow totals and the cash conversion ratio read "Not computed", with the reason, in the PDF, the workbook and the page | `7f19bd07` | `TestStatementsWithoutAPriorPeriod`, `useStatementBuilder.test.ts` |
| 46C | A memo cover takes the client and period from the linked engagement. What the page sends wins; preparer and reviewer stay blank; no engagement keeps the dash | `fc19e29b` | `test_sprint886_reporting_framework.py` (AP and bank reconciliation memos; all 18 share the code), `useMultiPeriodMemoExport.test.ts` |
| 46D 1 | ISA 315 and ISA 540 link to their own IAASB pages. ISA 500, 501, 505, 520 and 530 link to the IAASB's 2025 handbook page. All three addresses answered 200 on 2026-12-28 | `ec4ee94a` | `citations.test.tsx` (offline: no link to `ifac.org/system/files`) |
| 46D 2 | Methodology page and trial balance guide: "or the form of the name" | `ec4ee94a` | `test_sprint1111_trigger_words_not_printed.py` |
| 46D 3 | Fixed asset and revenue pages describe those two tests without listing words | `ec4ee94a` | Same file; the two exceptions are gone |
| 46D 4 | The lead sheet note matches whole words and reads the account name as well as its number. Other lists fixed: suspense, related party, intercompany, round balances, expense categories, non-operating items, executive titles | `ec4ee94a` | `TestKeywordsAreWords` |
| 46E | All samples rebuilt. Reading them showed two more faults, both fixed: the pre-flight breakdown ended in 56.3 beside a score of 56.2, and a garbled confidence factor sentence | `5f978c35` | `test_the_readiness_score_and_its_breakdown_agree`, `test_sample_reports_current.py`, `test_demo_sample_memos.py` |

For item 46C, I filled the cover on the server and not in each page, because every testing page already sends the engagement and the server already checks access to it.

### Methodology versions

| Tool | Before | After | Why |
|---|---|---|---|
| Trial balance | r2 | r4 | r3: accrual matching. r4: whole-word lists |
| Revenue testing | r1 | r2 | Contra-revenue by whole word |
| Payroll testing | r1 | r2 | Executive titles by whole word |

AP, fixed assets, three-way match and the other tools whose files changed are recorded as "no logic change": wording, layout or extra printed detail. No threshold changed.

**Results can differ from before for the same file.** Examples: "Cleveland" no longer excuses a round balance as "land", "Taxi" is no longer a tax expense, and "Contractor" is no longer an executive ("cto").

### Samples and page counts

- All 21 samples and the five public copies are rebuilt. The two website images did not change.
- **`/demo` page counts:** 17, 15, 12, 11 and 8. They were already right, because order 45 had updated them; the prompt's "17, 14, 11, 11, 8" was from order 27.
- **Other page counts that changed:** three-way match 6 to 7, sampling design 6 to 7, pre-flight 3 to 4, expense 11 to 10.
- **Website statements:** no statement about the samples was edited, and the images they describe are the same files. Order 27's exception about cover fields now applies only to preparer, reviewer and source title, or when no engagement is linked.

### Found and left alone

**Data the page does not have (46C)**

| Place | Why |
|---|---|
| Bank reconciliation: ending-balance section and AR reference | The page never asks for the ending balances, and nothing links it to an AR run |
| Financial statements: prior year | The trial balance page holds one period |
| Three-way match: methodology section by test | The tool has no list of tests to print |
| Trial balance PDF and financial statements covers | They read the page's own Engagement Details panel, not the linked engagement |

**Keyword lists that still match letters (46D 4)**

| List | Why |
|---|---|
| Journal entry suspicious words | Matching letters also catches "manually" and "reclassified". Whole words could hide entries |
| Account classification and lead sheet mapping | Weighted scoring over many lists; a change would move accounts between statements |
| Contra accounts, cost of goods sold, operating expenses, equity, cut-off and lease lists | They sort accounts, or are long phrases. "Rent" also finds "Rental" |

**Other**
- The lead sheet workbook shows the variance as debit-positive, so that prior plus variance equals current.
- When no prior period is given, the statement data behind the page still holds a cash flow number. Every place that prints it now says "Not computed".
- Some amounts in memo tables sit left under a right-aligned heading. This is older than this order.

3. **Tests run**

| Run | Result |
|---|---|
| Full backend suite without slow tests, 2 workers, eight parts one after another | 17,063 passed, 9 skipped, 0 failed |
| Full frontend tests, 2 workers | 2,803 passed (291 suites) |
| `npm run build` | Passed |
| TypeScript, ESLint, ruff, API snapshot, methodology versions | No errors; nothing unrecorded |
| mypy | 233 lines of output against a limit of 1,011; the ones in the parts I changed are about older code |

I did not run the slow-marked backend tests or the browser tests. The commit hook ran the frontend tests with 2 workers on each commit.

## Needs the owner

Nothing blocks. These are the choices I made where the prompt left the method open. Each is the more cautious option, and I recommend keeping them.

1. **Pre-flight and the three other file diagnostics** appear in the engagement's activity feed, not in its workpaper index. Putting them in the index needs a database change.
2. **Expense memo ranges are gone, not replaced.** They had no source, and the memo does not know the client's industry.
3. **Payroll bank accounts** show the last four digits, as the column heading says. Accounts of four characters or fewer stay hidden.

## For the owner to read

- Run the same client file again after release and some flags will differ, because of the whole-word matching. The memo prints the new methodology version.
- The IAASB may replace its 2025 handbook page with a new edition. Five citation links point to it, so check them when that happens.
