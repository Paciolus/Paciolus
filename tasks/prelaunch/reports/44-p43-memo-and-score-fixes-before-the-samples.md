STATUS: done

1. **Order 44 · Prompt 43 · Memo and score fixes before the samples** (`prompts/44-p43-memo-and-score-fixes-before-the-samples.txt`). Run 2026-12-27, unattended.
   - **Branch:** `prelaunch-queue`, nothing pushed. **HEAD before:** `5e8fc0a4`. **HEAD after:** `39690bff`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was 136 commits ahead of `origin/main` at the start (`git log origin/main..5e8fc0a4`, earlier pre-launch orders) and is 142 ahead at `39690bff`.
   - **Commits:**
     - `7441f2b3` Sprint 1112: An out-of-balance combined sheet counts like a single sheet (44B)
     - `131607e1` Sprint 1113: Memo text prints the values the run used (44C)
     - `312400fd` Sprint 1114: A classification check that did not run shows no score (44A)
     - `58a8fe07` Sprint 1115: The holiday follow-up procedure cites no standard (44D)
     - `91f62b30` Sprint 1116: No sprint number in text users read (44E)
     - `39690bff` fix: the multi-period summary test expects the percent as set, 10% (44C, test only)

2. **FINISH WITH**

### Items

| Item | What changed | Commit | Test that proves it |
|---|---|---|---|
| 44A | When sheets are combined, or the classification analysis fails, the response has no quality score and no issue count. It says the check did not run and why. The page shows "Not run" with the reason; the PDF prints "Not run when the analysis combines selected sheets". | `312400fd` | `test_sprint1114_classification_not_run.py`, `ClassificationQualityNotRun.test.tsx` |
| 44B | An out-of-balance combined sheet gets the same exception row as a single sheet (first, high severity, material) and the same 60 points. One function builds the row for both. | `7441f2b3` | `test_sprint1112_combined_sheets_out_of_balance.py` |
| 44C | Test descriptions in memos print the settings the run used, taken from its methodology record, instead of default numbers written into the text. | `131607e1`, `39690bff` | `test_sprint1113_memo_text_states_run_values.py` |
| 44D | The holiday-posting procedure no longer says "ISA 240 journal entry fraud risk indicator". The procedure is kept. The methodology page's note that the memo disagreed is removed. | `58a8fe07` | `test_sprint1115_holiday_procedure_attribution.py` |
| 44E | "Sprint NNN" removed from the Reciprocal Entries description, the fixed asset memo (depreciation recalculation, "Sprint 682"), the published subprocessor list (three change-log lines) and the internal typography page. | `91f62b30` | `test_sprint1116_no_sprint_numbers_shown.py`, which reads every backend string, the published policies and the frontend text |

The tests for 44A, 44B, 44D and 44E were run against the old code and failed there. The 44C tests were not run separately against the old code; the memo snapshot differences show the old text and the new.

### Memos changed under 44C

The four named in the prompt:

| Memo | What now follows the run |
|---|---|
| Three-way match | Amount tolerance, price variance and date window. Three descriptions also said something the engine does not do (for example, the date window was described from the PO date; it runs from the expected delivery date) and were corrected. The Scope section no longer rounds the price threshold. |
| AP | Duplicate window, distance below an approval limit, the approval limits, round-amount threshold. |
| Fixed assets | Useful-life bounds, cost z-score, age concentration, residual-value limit (also in its follow-up procedure). |
| Inventory | Value tolerances, both z-scores, slow-moving days, category concentration. |

Others with the same pattern:

| Memo | What now follows the run |
|---|---|
| AR aging | Bucket share, allowance range, DSO change. One description said 70% where the setting is 60%. |
| Revenue | Large-entry amount, trend percentage, cut-off days, year-end days. |
| Payroll | PR-T3 minimum amount. |
| Journal entries | Round-amount threshold (its description was filed under a key the engine does not use, so it was never printed). Two engine descriptions no longer round the setting. |
| Accrual completeness | The threshold is no longer rounded. |
| Multi-period | The significance percentage is no longer rounded ("10%", not "10.0%"). |

**One wrong figure found and fixed.** The AP memo's "Just-Below-Threshold" table always printed a $10,000 limit, whatever limit the payment was compared with, and worked out the "below" column from it. It read a field the engine never writes. It now prints the limit the engine used.

### Methodology versions

| Tool | Version | Why |
|---|---|---|
| Trial balance | **r1 → r2** (`TB-r2-8083f866`) | 44B changes the exceptions and the score of an out-of-balance combined sheet. |
| Trial balance (44A) | stays r2 | Recorded as no logic change: no flag, severity or risk score differs, only how a check that did not run is reported. |
| Journal entries (44C, 44E) | stays `JE-r1-28925f92` | Description text only. |

No other tool's version changed. 44D touches no recorded source.

3. **Tests run**

| Run | Result |
|---|---|
| Full backend suite, `-m "not slow"`, 2 workers, at `91f62b30` | **16,833 passed, 2 failed, 9 skipped** (32 min) |
| Failure 1, `test_sprint887_multi_period_summary.py`: expected the old "10.0%" | Caused by 44C. Expectation updated in `39690bff`; that file and the 44C tests: 29 passed |
| Failure 2, `test_sprint1045_tb_prebuilt_response.py`, event-loop timing | 0.605 s against a limit of 0.603 s under load. Passed when run again with one worker; not changed |
| Frontend tests, 2 workers (commit hook of `91f62b30`, the last frontend change) | **2,781 passed**, 290 suites |
| `npm run build` | Passed |

The full backend suite was not repeated after `39690bff`, which changes one test line. Slow-marked tests were not run. Both memo snapshot sets were re-recorded after I read the differences: intended wording, page reflow and the corrected AP limit only.

## Needs the owner

Nothing.

## For the owner to read

- **Samples:** the sample PDFs were not rebuilt, as the prompt asks. Order 27 does it. `generate_sample_reports.py` had payload keys that no longer matched and was corrected, so order 27 will print the right values.
- **Three-way match table:** the per-test description table prints only when the request carries test results. The real export does not send them, so users see that table in samples but not in their own memo. Left alone.
- **Rounded thresholds in findings:** the AR, revenue, fixed asset and inventory engines still round percentages to whole numbers in some finding text. I found no way for a user to save fractional settings for those tools, so I left them.
- **Internal notes that still name a sprint:** contract descriptions, provenance and tax-table notes in eight backend files. I found no route, memo or export that prints them. The new test lists them, so an added one fails until someone looks at it. API docstrings also name sprints; the API docs pages are off in production.
- **Archive file names:** the published security policy and subprocessor list link to archived versions whose file names contain "pre-sprint-845". Renaming them would change the archive, so I left them.
- **Typography page:** `/internal/typography-preview` has no sign-in check. I changed only its text. Its decision is an old one, so the page may be ready to delete.
- **Holiday calendar docstring:** `shared/holiday_calendar.py` still calls holiday postings an ISA 240 indicator in a code comment. That is order 31's.
