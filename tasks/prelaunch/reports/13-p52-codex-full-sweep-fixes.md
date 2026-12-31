STATUS: done

1. **Order 13 · Prompt 52 · Codex full-sweep fixes** (`prompts/13-p52-codex-full-sweep-fixes.txt`). Run 2026-12-30, unattended.
   - **Branch:** `prelaunch-queue-4`, nothing pushed. **HEAD before:** `ea94bcaf`. **HEAD after:** `c75e788f`, plus the records commit that holds this report.
   - **Working tree:** clean at the start.
   - **Against origin:** the branch has no remote copy of its own. At the start it was 14 commits ahead of `origin/main` (`c1888f1c` through `ea94bcaf`: order 30's Sprints 1150–1160 and queue records) and 10 behind (#513 python-dotenv, #516 phone hero video). I did not merge main.
   - **Commit:** `c75e788f` Sprint 1161: monetary decisions stay exact; checkout analytics reads the base plan (pre-launch order 13)

2. **FINISH WITH**

### Results

| Item | Outcome | Files changed | Tests added | Methodology record | What changed in output |
|---|---|---|---|---|---|
| F-001 sign-change test | Fixed | `tests/test_flag_regressions.py` | 1 rewritten, 1 control | None (test only) | Nothing |
| F-002 depreciation (FA-T11) | Fixed | `services/audit/fixed_asset_testing/analysis.py` | Boundaries, fractional years, salvage cap, convention choice | Logic change, `FA-r1-625e9a1c` → `FA-r2-625e9a1c` | Flags exactly on a cut-off, see below |
| F-003 checkout analytics | Fixed; the empty-list crash was not reproduced | `billing/subscription_manager.py`, `billing/webhook_handler.py` | Item order, empty, seat-only, missing interval, annual and monthly | Not a tool | Analytics interval only |
| F-004 Dr / Cr marker | Fixed | `pdf/sections/diagnostic.py` | 14 cases | None: this file is not a methodology source | The marker on near-equal very large balances |
| Multi-period thresholds | Money, fixed | `multi_period_comparison.py` | 4 | Logic change, `MP-r1-2ec3429d` → `MP-r2-2ec3429d` | Flags exactly on a cut-off and one-cent movements, see below |
| Population memo quartiles | Money shown, fixed | `population_profile_memo.py` | 1 | None: not a methodology source | Interquartile range on balances in the trillions |
| Adjusted equity | Money shown, fixed | `pdf/sections/ratios.py` | 1 | None: not a methodology source | Unclosed-earnings note on balances in the trillions |

The new tests are in `tests/test_sprint1161_exact_decisions.py` (52). Before the fixes I ran the 50 written by then: 28 failed and 22 passed. Of the 28, 13 called a helper that did not exist yet, so they prove the new code but not the old fault. One more used an unsuitable purchase date; I replaced it with a case the old formula gets wrong.

**F-001 was worse than reported.** The test's rows used CSV headings (`Account`, `Debit`), and the comparison engine reads `account` and `debit`. Every balance was zero, so no reversal was ever compared. With the classification disabled, the old test passed and the new one fails. I restored the classification afterwards.

**F-002 method.** Python's Decimal does have a fractional power, contrary to the prompt. I used it at 50 digits instead of `exp` and `ln`, because it is exact for whole years. With `exp`/`ln`, a variance of exactly 15% at four years could still land a hair over the line. The expected amount stays an undivided fraction until the comparison, so 2,000 over 6 years also compares exactly.

**F-003, what I did.** `billing_events.interval` allows an empty value, so a missing interval is recorded as missing and logged as a warning. The checkout completes. An empty or seat-only item list never reached the crashing line: with no base plan the handler cannot tell the tier, logs an error and returns before any analytics. That is unchanged. The stored subscription still defaults to monthly when Stripe states no interval, as before.

### What changed, old beside new

| Case | Old | New |
|---|---|---|
| FA-T11: cost 10,000, 5-year 150% declining, 4 years, reported 6,459.15 (exactly 15%) | Flagged, medium | Not flagged |
| Same asset, reported 5,699.25 (exactly 25%) | High | Medium |
| Multi-period: 60,100.87 to 70,100.87, threshold 10,000 | Change 9,999.999999999993, below the threshold | Change 10,000.00, meets it |
| Multi-period: 183,495.85 to 183,495.86 | "unchanged", 0.00 | "increase", 0.01 |
| De minimis floor on materiality 4,655.80 | 232.79000000000002 | 232.79 |
| Population memo: quartiles 7,179,412,317,397.77 and 319,541,132,366,050.60 | range $312,361,720,048,652.88 | range $312,361,720,048,652.83 |
| Statements PDF: unclosed earnings 500,000,000,000,000.07 | …000.06 | …000.07 |
| Ledger row: debit 1000000000000000.01, credit 1000000000000000.00 | no marker | Dr |

I ran the old and new engines side by side:

- **Depreciation:** 20,000 random assets, 16,447 flagged by both. No flag, severity or message differed.
- **Multi-period:** 20,000 accounts, with many changes placed deliberately on a cut-off. 154 moved from minor to significant, all in the sample I looked at sitting exactly on a threshold. 1,739 one-cent movements moved from "unchanged" to "increase". The second effect can appear on ordinary files; whether a one-cent movement was reported used to depend on binary rounding.

**Snapshots and samples.** Four Sprint 819 snapshots were regenerated. Apart from the version string, the only change is `expected_accum`, an unrounded detail field, in its 16th digit (15 values). Samples `08_fixed_asset_testing.pdf` and `12_multi_period_comparison.pdf` were rebuilt; only the methodology version differs. The five PDFs on the website did not change.

### The three reviewed candidates

1. **Multi-period thresholds: money.** The floor, the change between periods and the variance against budget were computed in float and compared with materiality. They are now Decimal. The percentage change is a ratio and stays float.
2. **Population memo quartiles: a statistic, but printed in dollars.** The subtraction is now Decimal. The engine's quartiles, mean and fence are statistics and stay float.
3. **Adjusted equity: money.** It fed a ratio, and also the note that prints unclosed earnings in dollars. Both amounts are now Decimal; debt-to-equity itself stays a float.

### Other candidates in the report's inventory (not changed)

| Location | Money? |
|---|---|
| `account_risk_heatmap_engine.py:73` | No: a logarithm inside a risk score |
| `pdf/sections/loan_amortization.py:48` | No: an interest rate shown as a percentage |
| `ratio_engine.py:2518` | No: standard deviation for a trend's confidence |
| `revenue_testing_memo_generator.py:344, 361` | No: shares of the amount tested |
| `shared/testing_enums.py:178, 180, 183` | No: standard deviation and z-scores |
| `sample_report_data.py:590–591, 598` | Made-up amounts for the sample files only |
| `fixed_asset_testing/analysis.py:1107` | No: confidence from a z-score |
| `flux/analysis.py:225` | No: a percentage; the amount beside it is Decimal |
| `inventory_testing/analysis.py:965` | No: confidence from a z-score |
| `payroll_testing/analysis.py:1475` | No: a z-score |
| `revenue_testing/analysis.py:1341` | No: confidence from a z-score |
| `revenue_testing/analysis.py:1385` | No: a percentage change, though it decides a flag |

3. **Tests**

| Check | Result |
|---|---|
| Backend, full suite, 2 workers | 17,272 passed, 9 skipped, 5 failed: the snapshots and samples above |
| Those three files after the refresh | 75 passed. Only snapshots and two sample PDFs changed in between, so I did not repeat the full suite |
| Jest, 2 workers | 2,830 passed |
| `npm run build` | Passed |
| Accounting policy guard | 5 of 5 rules pass |
| mypy | 222 errors, baseline 1,011 |

The local environment runs Python 3.12; production uses 3.15. CI covers that on the pull request.

## Needs the owner

Nothing.

## For the owner to read

Noticed and left alone:

- **Two more RPT-02 tests compare zeros.** `test_rpt02_trillion_multi_period` and `test_rpt02_no_overlap_multi_period` use the same unread headings as F-001. They pass without testing large or unmatched balances. I recommend fixing both.
- **Internal revenue metrics read a missing interval as monthly** (`billing/internal_metrics.py`, four places). An event recorded without an interval is still priced as monthly there. It is only reachable if Stripe sends a plan with no interval.
- **Lead sheet totals in multi-period comparison are summed in float,** then rounded to the cent. This matters only on very large balances.
- **The loan amortization PDF formats its amounts through float** (`_fmt_money`), and the revenue memo's concentration amount is a float product. Same limit.
- **The base plan item is picked by two copies of the same rule:** `_find_base_plan_item` in the webhook handler and `_find_base_item` in the subscription manager. They agree today.
- **The register parser reads a useful life of `$inf` as infinity.** FA-T11 skips such a row, as it did in effect before.
