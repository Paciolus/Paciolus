STATUS: done

# Order 23 · 25 · Test counts taken from the registry

- **Prompt file:** `prompts/23-p25-test-counts-taken-from-the-registry.txt`
- **Branch:** `prelaunch-queue` (working tree clean at start; not on origin. 53 commits ahead of `origin/main` at start, earlier pre-launch orders, unpushed as expected)
- **HEAD before:** `6a54ae9f` (fix: records — pre-launch order 21 …)
- **HEAD after:** the records commit that adds this report, on top of `d6a3e21a`
- **Commits made:**
  - `d6a3e21a` Sprint 1021: test counts and information cards read the registry's declared battery
  - the records commit (`fix: records — pre-launch order 23 …`) adds this report and the todo SHA
- **Not mine:** `b6a6eb2d` (fix: pre-launch runner — test runs limited to 2 workers) landed on the branch during this session (Collin, 20:51). It sits between HEAD-before and my commit.

## FINISH WITH

### Count table

Engine counts: I ran every battery builder myself and listed the keys, names and tiers it returns. JE 19 (5 structural / 9 statistical / 5 advanced). AP 14 (6/5/3). Revenue 18 (5/5/4 + 4 contract). AR 12 slots (5/5/2). Payroll up to 13 (6/3/4; PR-T4, T5, T10 and T11 are omitted when their column is missing). Fixed assets 11 (4/4/3). Inventory 10 (3/4/3). Every mismatch the review reported is confirmed, and no tool was skipped.

| Tool | Place | Before | After | Reads registry |
| --- | --- | --- | --- | --- |
| JE | page info cards (`tools/journal-entry-testing/page.tsx`) | 5 + 3 + 10 = 18 | 5 + 9 + 5 = 19 | yes |
| JE | page loading text | "19-test" typed | 19 | yes (`testCountFor`) |
| JE | registry `summary` / `dashboard_description` (→ generated catalog, ledger summary) | "19-test" typed | 19 | yes (`len(JE_BATTERY)`; ledger uses `registryTestCount`) |
| JE | tool guide (2 passages), tool-io, welcome modal | 19 typed | 19 | yes |
| AP | page header comment | 13 | removed | n/a |
| AP | page info cards | 5 + 5 + 3 = 13 | 6 + 5 + 3 = 14 | yes |
| AP | backend `run_ap_test_battery` docstring | "14 tests" | removed | n/a |
| AP | tool guide (2), tool-io | 14 typed | 14 | yes |
| AR | backend module header | "Runs 11 tests", "TB-only: 4 tests", "all 11 tests" | removed (states TB-only runs AR01/02/07/09 and the slots stay the same) | n/a |
| AR | `run_ar_test_battery` docstring | "full 11-test" | removed | n/a |
| AR | `routes/ar_aging.py` header | "4 tests … all 11 tests" | removed | n/a |
| AR | page header comment | 11 | removed | n/a |
| AR | page info cards | 4 + 5 + "AR-10 to AR-11" = 11 | 5 + 5 + 2 = 12 | yes |
| AR | run-button text (TB-only) | "4 structural tests" | "4 trial-balance checks: AR Balance Sign Anomalies, Missing Contra-Account, Allowance Adequacy Ratio, DSO Trend Variance" | yes (registry tests with no `requires`) |
| AR | loading text (TB-only) | "4-test" | 4 | yes |
| AR | skipped-tests notice | "upload a sub-ledger … full 12-test coverage" (shown even when a sub-ledger was uploaded) | names the skipped count; mentions the sub-ledger only for sub-ledger tests | yes |
| AR | tool guide (3 passages), tool-io | 12 / "four" typed | 12 / 4 | yes |
| Payroll | page header comment | 11 | removed | n/a |
| Payroll | page info cards | 5 + 3 + 3 = 11 | 6 + 3 + 4 = 13 | yes |
| Payroll | page subtitle / loading text | "13-test battery" | "up to 13-test battery" | yes |
| Payroll | tool guide (2), tool-io | 13 typed ("runs 13") | up to 13 | yes |
| Fixed assets | backend module header | 10 | removed | n/a |
| Fixed assets | `run_fa_test_battery` docstring | "11 tests" | removed | n/a |
| Fixed assets | page header comment | 9 | removed | n/a |
| Fixed assets | page info cards | 4 + 3 + 2 = 9 | 4 + 4 + 3 = 11 | yes |
| Fixed assets | tool guide (2), tool-io | 11 typed | 11 | yes |
| Inventory | backend module header | 9 | removed | n/a |
| Inventory | `run_inv_test_battery` docstring; LCM docstring | "10 tests"; "10-test count" | removed | n/a |
| Inventory | page header comment | 9 | removed | n/a |
| Inventory | page subtitle | "10-test" typed | 10 | yes |
| Inventory | page info cards | 3 + 4 + 2 = 9 | 3 + 4 + 3 = 10 | yes |
| Inventory | tool guide (2), tool-io | 10 typed | 10 | yes |
| Revenue | backend module header | 12 | removed | n/a |
| Revenue | `run_revenue_test_battery` docstring | "12 core + up to 4" | removed | n/a |
| Revenue | page header comment | 16 | removed | n/a |
| Revenue | page info cards | 5 + 4 + 3 + 4 = 16 | 5 + 5 + 4 + 4 = 18 | yes |
| Revenue | tool guide (2) | 18 typed | 18 | yes |
| Revenue | tool-io | "18 tests, four of which use the optional contract fields" | "18 tests, 5 of which …" (RT-17 also skips without contract columns) | yes |
| All | `tool-ledger.ts` `testCount` (18 entries) | typed literals | `registryTestCount(id)` from the generated catalog | yes |

"Up to {count} checks. Checks requiring unavailable source fields or supporting files are identified separately." now appears under the info cards of every tool with a test that needs an optional input: JE, AP, revenue, AR, payroll and inventory. Fixed assets declares none. Under that sentence, the note names each optional input and the tests that need it.

Item 4 (AR): **four checks run from a trial balance alone**: AR-01 sign anomalies and AR-02 missing allowance (structural), plus AR-07 allowance adequacy and AR-09 DSO trend (statistical). DSO trend also needs a prior-period DSO, an optional field on the page, and skips without one. The other eight tests return skipped slots ("Requires sub-ledger file"). The page used to call the four "structural"; it now names them from the registry.

Item 3 and payroll: payroll *omits* PR-T4, T5, T10 and T11 when their column is missing, so the "identified separately" sentence would have been untrue for payroll. The payroll results now show a notice (`OmittedChecksNotice`). It compares the returned keys with the registry's battery and names each check not run and the column it needs. This is display only; execution and result keys are unchanged.

### Files changed

- Registry and generator: `backend/tools_registry.py` (`BatteryTest`, seven batteries, a `battery` field on `Tool`, import-time check `test_count == len(battery)`, JE summary via `len(JE_BATTERY)`); `scripts/generate_tool_catalog_ts.py` (emits `testCount` + `battery`); `frontend/src/content/tool-catalog.generated.ts` (regenerated with the script, not hand-edited).
- Backend headers and docstrings: `services/audit/{ap_testing,ar_aging,fixed_asset_testing,inventory_testing,revenue_testing}/analysis.py`, `routes/ar_aging.py`.
- Frontend: `content/tool-ledger.ts` (`registryTestCount`, `batteryFor`), new `components/shared/testing/BatteryInfoCards.tsx` and `OmittedChecksNotice.tsx`, the seven `app/tools/*/page.tsx`, the seven `content/tool-guides/*.ts`, `content/tool-io.ts`, `components/shared/WelcomeModal.tsx`.
- Tests: `backend/tests/test_pricing_copy_consistency.py` (the ledger must derive every count; used to sum typed literals), `frontend/src/__tests__/ToolIO.test.ts` (accepts "Runs up to N tests"), `frontend/src/__tests__/PayrollTestingPage.test.tsx` (loading text "up to").
- Records: `tasks/todo.md`, `tasks/lessons.md`.

### Tests added

- `backend/tests/test_battery_registry_contract.py` (60 cases): runs every battery builder and compares keys, names and tiers, in order, with the declaration. Optional-input cases covered: AP with and without a PO column; AR with and without a sub-ledger, plus the four TB-only checks; revenue with no contract evidence and with full evidence; payroll with every optional column, with none, and with each one alone; inventory without a selling price. A generic check confirms every declared `requires` test is skipped (or omitted, for payroll) when its input is missing. Registry self-checks: `test_count == len(battery)`, unique keys, valid tiers.
- `frontend/src/__tests__/BatteryInfoCards.test.tsx` (25 cases): for each tool, the per-tier card counts and names match the registry and add up to `testCountFor`. The "Up to" note appears exactly when a test needs an optional input, using the prescribed sentence. Each page renders `<BatteryInfoCards>` and types no "N Tests" or "N-test battery". The payroll omitted-checks notice is tested both ways.

### Screenshots and sample reports that now show an old count

- `frontend/public/screenshots/je-memo-proof-summary.png` shows "Tests Applied 19 / Tests Executed 19", which is correct. The other two screenshots are trial-balance views with no test count.
- `frontend/public/samples/paciolus-sample-ap-payment-testing.pdf`: "13 of 13 tests executed" (the battery is 14).
- `frontend/public/samples/paciolus-sample-revenue-testing.pdf`: "14 of 16 tests executed" (the battery is 18).
- `frontend/public/samples/paciolus-sample-je-testing-memo.pdf`: "8 of 9 tests executed". This reflects the sample data, not a stale total.
- `sample-reports/04_ap_payment_testing.pdf` "13 of 13", `05_payroll_testing.pdf` "9 of 11", `06_revenue_testing.pdf` "14 of 16", `07_ar_aging_analysis.pdf` "8 of 11", `08_fixed_asset_testing.pdf` "8 of 10", `09_inventory_testing.pdf` "9 of 9". These samples are built from hand-made fixtures with the old batteries. Regenerating them belongs to order 27 (Public sample reports), so I left them.

### Needs your decision

Nothing blocks. The listed items are below.

## Tests run

- Backend, full suite (`-n 6`): **15,757 passed, 9 skipped, 3 failed.** The 3 failures (`test_sprint_879…another_way`, `test_sprint_986…own_body`, `test_sprint_986…allowlist_entries_still_exist`) are the known environmental ones from order 21's report. They parse a broken `entitlements.py` copy (`share_ttl_hours = 24` SyntaxError) in the git-ignored `backend/_pytest_tmp/`, which isn't mine and which I left alone.
- Backend, after the final registry changes and ruff's reformat: contract + catalog + pricing + tool-catalog tests **125 passed**. `generate_tool_catalog_ts.py --check` passes; `check_state_docs.py` passes.
- Frontend: `tsc --noEmit` clean; eslint clean on changed files; `npm run build` passes; full Jest **281 suites, 2,726 passed** (also run by the pre-commit hook).
- **Machine limits:** `RUNNER.md` gained a "Machine limits" section (at most 2 backend workers, Jest `--maxWorkers=2`, one suite at a time) at 20:51, during this run, and I didn't read it until after testing. My first backend run, started at 20:20 with `-n auto`, overlapped the frontend build and full Jest. It hung with idle workers, and I stopped it. The re-run used `-n 6`. Both exceed the new limit. I ran no further heavy suites after reading the section.

## Needs the owner

Nothing.

## For the owner to read

**Markdown and docs that can't read the registry** (I listed them as the prompt asks and didn't edit them):

| File | Passage | Correct |
| --- | --- | --- |
| `docs/07-user-facing/USER_GUIDE.md` l.420 | "Automated payroll register analysis with 11 tests" | up to 13 |
| same, l.499 | "Automated revenue transaction analysis with 16 tests" | 18 |
| same, l.558 | "AR aging analysis with 11 automated tests" | 12 (4 from a trial balance alone) |
| same, l.601 | "PP&E testing with 9 automated tests" | 11 |
| same, l.640 | "Inventory analysis with 9 automated tests" | 10 |
| same, JE tiers l.268–282 | Structural 5 / Statistical 5 / Advanced 9 | engine: 5 / 9 / 5 (T9–T13 and T19 are tagged statistical) |
| same, payroll tiers l.428–446 | Structural 7 / Statistical 3 / Fraud 3 | engine: 6 / 3 / 4 (PR-T12 is tagged advanced) |
| same, revenue l.524–536 | RT-17 under Tier 3, contract tier "4 tests, optional" | correct; RT-17 also skips without contract columns, as the guide says |
| `docs/01-product/USER_PERSONAS.md` l.266 | "AP Payment Testing — 13-test duplicate detection battery" | 14 |
| `docs/01-product/PRODUCT_VISION.md` l.123–129 | 19 / 14 / 18 / 12 / 13 / 11 / 10 | all correct (l.129 still cites ISA 501 for inventory, which Sprint 837 dropped from the registry; a separate issue) |
| `docs/02-technical/ARCHITECTURE.md` l.472–473 | JE 19, AP 14 | correct |

The user-guide guard (`doc_consistency_guard._check_tool_test_counts_in_guide`) checks only the tier headings' sum. That is why the wrong "Purpose" lines above pass CI. A follow-up could extend the guard to the Purpose lines.

**Groupings:**
- JE's info cards grouped T9–T13 and T19 with T14–T18 as "Advanced (10)". The engine tags T9–T13 and T19 as statistical, and the results grid on the same page groups by the engine tier. That card was also the one missing T19 (18 vs 19), so I judged it stale rather than deliberate. The cards now follow the engine tiers (5/9/5). If the old grouping was intended, say so and it can be restored as a page-level label map.
- AP and payroll keep their page heading "Fraud Indicators" for the advanced tier, passed through `tierLabels`, the same label as their result grids.
- Result-grid grouping, result keys, execution and scoring are unchanged.

**How `requires` is defined:** a test is marked as needing an optional input when its engine names a specific supporting file or column it needs. The marked tests are:
- AR: the eight sub-ledger tests.
- Payroll: PR-T4, T5, T10, T11 and T13.
- Revenue: RT-13 to RT-17.
- AP: AP-T3, T5 and T14.
- Inventory: IN-T10.
- JE: posted-by, posting-time, entry-ID, dual-date and description tests.

Tests that skip because they are switched off in settings, or because the population is too small, are not declared; the docstring says so.

**Noticed and left alone:**
- `frontend/src/content/tool-guides/revenue-testing.ts` l.85 says "With none, the four contract-aware tests (RT-13 to RT-16) show as skipped". That is true, but RT-17 also skips with no contract columns.
- Comment examples with a typed count in `SingleFileTestingPage.tsx` ("Running 11-test …") and `types/proof.ts` ("19 tests on …") are illustrations, not statements.
