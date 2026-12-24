STATUS: done

- **Order:** 35 · AR credit memos and payroll shared-account evidence (`prompts/35-p34-ar-credit-memos-and-payroll-shared-evidence.txt`). Run 2026-12-24, unattended.
- **Branch:** `prelaunch-queue`. The working tree was clean at the start. The branch has no upstream on origin (never pushed), so "matches origin" doesn't apply. It was 75 commits ahead of `origin/main` before this run: orders 2–34 and their records commits, `e3ef639c` … `5a350c1d`, all listed in earlier reports, none pushed.
- **Gates:** Needs first: "Approved 2026-12-23". After: order 17, whose report is `STATUS: done`.
- **HEAD before:** `5a350c1d` (fix: records — pre-launch order 34 …)
- **HEAD after:** the records commit that adds this report (on top of `f1226d17`)
- **Commits:**
  - `909ac150` Sprint 1036: a credit memo in the AR sub-ledger no longer fails the analysis (pre-launch order 35, 35A)
  - `9356e020` fix: Sprint 1036 — sprint819 AR output snapshot carries the AR-01b entry shape
  - `f1226d17` Sprint 1037: payroll lists each shared bank account once (pre-launch order 35, 35B)
  - records commit: this report + `tasks/todo.md`

`9356e020` exists because `test_sprint819_output_snapshots.py` wasn't on 35A's list of existing tests, so I first ran it during 35B. Before regenerating the golden I checked it: with the old AR-01b entries put back, the new output equals the old golden on all four cases (iso/us/eu: 6 AR-01b flags each; tb_only: none).

## FINISH WITH

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 35A AR credit memo → 500 | **Fixed.** Reproduced first with a route test (500). | `backend/services/audit/ar_aging/analysis.py` (AR-01b entry built through `_sl_to_entry`); `frontend/src/types/arAging.ts` (`entry_source` has 4 values); `backend/tests/snapshots/sprint819/ar_aging.json.gz` | New `backend/tests/test_sprint1036_ar_credit_memo_entries.py` (24 tests): the route test; `test_every_flag_entry_validates` over all 12 AR test keys on 4 fixtures (TB only and TB + sub-ledger, with credit memos including one above 10,000, blank customer names, missing dates, a negative age with no due date); `test_ar01b_flag_carries_the_subledger_entry_shape`; `test_the_key_list_is_the_engine_battery`; and `test_every_tool_answers_200_on_hostile_input` for 9 tools |
| 35B Payroll shared-account evidence | **Fixed.** Reproduced: the code matched the description. | `backend/services/audit/payroll_testing/analysis.py`; `backend/shared/testing_response_schemas.py`; `backend/shared/export_compact.py`; `backend/generate_sample_reports.py`; `frontend/src/types/payrollTesting.ts`; `frontend/src/utils/exportSpecs.generated.ts`; `scripts/openapi-snapshot.json`; `backend/tests/snapshots/sprint819/payroll.json.gz`; `backend/tests/test_sprint1008_similar_pairs_index.py` | New `backend/tests/test_sprint1037_payroll_shared_account_groups.py` (88 tests): a hand fixture with exact groups and flags; 80 random populations checked against the pre-order-15 reference with the old lists rebuilt from the groups; no unmasked account in any group; address flags carry no list; memo text and CSV bytes identical from the old and the new format through the export routes; compact requests leave the groups out and still export; 2,000 vs 4,000 rows on one account. `test_sprint1008` now rebuilds the old lists from the groups (see below). |

### 35A

**The failing route test before the fix** (`test_credit_memo_in_subledger_returns_200_with_the_flag`: a TB plus a 4-row sub-ledger with one −2,500.00 credit memo, as of 2025-12-31):

```
E       AssertionError: {"code":"INTERNAL_ERROR","message":"Internal server error","request_id":"fa9af8b3d5be","detail":"Internal server error"}
E       assert 500 == 200
exception: ResponseValidationError at fastapi.routing:serialize_response:359
ERROR    main:main.py:341 Unhandled exception on POST /audit/ar-aging [request_id=fa9af8b3d5be]
```

At the engine level, the parametrized test failed only for `ar_sl_negative_invoice` (`entry_source: Field required`). All 11 other keys flagged and validated before the fix.

**Why type checking didn't catch it.** mypy does catch it: `services/audit/ar_aging/analysis.py:1209:31: error: Argument "entry" to "FlaggedAR" has incompatible type "ARSubledgerEntry"; expected "AREntry" [arg-type]`. But the CI job (`ci.yml` mypy-check) only fails when the error count goes above the baseline in `.github/lint-baseline.json` (1,011). This error was one of the errors inside that baseline, so it never failed a build. The fix removes it, so the count is now one lower than before. The baseline could be lowered to lock that in; I didn't touch it.

**Behaviour kept.** On every engine fixture, the full result with the old AR-01b entries put back is identical to the result before the fix: flags, severity (HIGH above 10,000 in absolute value), issue text, details, confidence, the composite score and every other test. Example entry:
- before: `{"customer_name": "Acme Corp", "customer_id": "C1", "invoice_number": "CM-1", "invoice_date": "2025-08-01", "due_date": null, "amount": "-12000.00", "aging_days": 152, "aging_bucket": "over_120", "credit_limit": "50000.00", "row_number": 3}`
- after: `{"account_name": null, "account_number": null, "customer_name": "Acme Corp", "invoice_number": "CM-1", "date": "2025-08-01", "amount": "-12000.00", "aging_days": 152, "row_number": 3, "entry_source": "subledger"}`

**Memo:** identical text on both route fixtures. I compared the old-format body against the new one through `/export/ar-aging-memo`.

**CSV difference:** the only difference is the Date column on AR-01b rows, which was blank before. Every other byte is identical:
```
-AR Sub-ledger Negative Invoice,ar_sl_negative_invoice,structural,medium,,Acme Corp,CM-7,,-2500.00,41,"Sub-ledger invoice has negative amount -2,500.00 — …",1.00
+AR Sub-ledger Negative Invoice,ar_sl_negative_invoice,structural,medium,,Acme Corp,CM-7,2025-11-20,-2500.00,41,"Sub-ledger invoice has negative amount -2,500.00 — …",1.00
```
On an uploaded credit-memo row with no dates and no customer name, the Date cell now reads `nan` (the Customer cell already did). That is an existing parsing issue; see "For the owner to read".

**Cross-tool check:** no other tool failed. JE, AP, payroll, revenue, AR, fixed assets, inventory, bank reconciliation and three-way match each answer 200 through their routes. For each one I took the standard fixture from `test_sprint1009` and, on some rows, negated amounts (credits, refunds, reversals), and on others blanked every optional field plus the required name fields. JE also got 20 reversing entries. AR uses the hard sub-ledger. Before writing the test I checked that the flags really contain these rows: JE 94 flags with a blank `account`, AP 63 with a blank `vendor_name`, payroll 58 with a blank `employee_name`, plus 64–148 negative-amount flags per tool, and bank flags with a blank `description`. A blank name reaches the schema as `""`, which is still a string, so `JournalEntryResponse.account`, `APPaymentResponse.vendor_name`, `PayrollEntryResponse.employee_name` and `TransactionResponse.description` validate. Each tool must also raise at least one flag, or the test fails.

### 35B

**Format.** The PR-T10 test result gains `shared_account_groups`, which is present only when at least one shared account was found:
```json
{"group_id": "B2", "match_type": "bank_account", "account_masked": "abcd****",
 "employees": ["ann fry", "joe park", "tom hale"], "employee_count": 3, "flagged_rows": 9,
 "rule": "Rows whose bank account matches exactly, after trimming and lower-casing, where more than one employee name uses the account."}
```
A sample flag before and after (hand fixture, row 14):
- before: `"details": {"match_type": "bank_account", "shared_employees": ["david chen", "lisa chen"], "account_masked": "0001****"}`
- after: `"details": {"match_type": "bank_account", "account_masked": "0001****", "account_group": "B1", "employee_count": 2}`

Issue (`Bank account shared by 2 employees`), severity `high` and confidence 0.9 are unchanged. Groups are numbered in the order their flags appear, and each group's flags are contiguous, as they were before. A group holds only the masked account (`account_masked`, exactly as before) and the lower-cased names the flags used to carry.

**Kept exactly.** For the comparison I saved the full route response, the memo text (workpaper reference and generated-at minute masked, as order 17 did) and the CSV bytes from the old code on 6 fixtures:
- order 17's generator at 1,000 rows (big amounts) and at 5,000 rows
- a hand fixture (whitespace and case variants of one account, a blank-name row on a shared account, the same name on two cases of one account, a 3-name account, address near-duplicates)
- order 17's generator with shared tax IDs at 1,000 rows
- 200 rows on one account
- the repo's standard 200-row payroll fixture

After the change, on all 6: the response with the old lists rebuilt from the groups equals the saved response (every test's flags in order, issue, severity, confidence, details, counts, flag rate, composite score and its parts), the memo text is identical, and the CSV bytes are identical. One caveat: all 6 fixtures score 100, so the composite comparison is weaker than it looks, although its parts and top findings are compared in full. The address half of PR-T10 carries `name_a` / `name_b` / `similarity`, with no list, as the prompt said; it is unchanged, and a test pins it. Each payroll test result in the API response now also carries `"shared_account_groups": null` when there are no groups, like `listing` already does (29 bytes per test).

**test_sprint1008.** The reference still writes `shared_employees`, so the comparison wasn't loosened. `to_old_format` rebuilds each flag's old list from its group, in the old key order, and checks the groups on the way: exact key set, B1… numbering in first-appearance order, contiguous flags, `employee_count` = names, `flagged_rows` = flags, sorted distinct names, the masked shape and the rule. The whole serialization is then compared as a string, as before.

**Exports.** Neither export reads the groups. The payroll memo and CSV compact specs drop `shared_account_groups` (`_testing_spec(result_drop=…)`, using the existing `drop` grammar that the browser encoder already supports), so the groups never travel to the export routes. `exportSpecs.generated.ts` was regenerated; the golden fixture is unchanged. The OpenAPI snapshot was regenerated, and `check_openapi_drift.py`, the export-specs check and the required-keys check pass. `responseRequiredKeys.ts` didn't change. The screen reads nothing from PR-T10 details, so it shows the same as before.

**Response size, time and peak memory.** These go through the real route in one process each: response bytes, request wall time, and the process's peak working set. Order 17's payroll generator was still in `D:/Dev/_order17_scratch/`. 100,000 rows fit in memory.

| Fixture | Response before | Response after | Time before → after | Peak memory before → after |
| --- | --- | --- | --- | --- |
| Order 17 generator, 1,000 rows (83 employees, 50 accounts) | 1.59 MB (1,591 B/row; PR-T10 628 KB) | 1.59 MB (1,594 B/row; PR-T10 631 KB; 33 groups) | 0.47 → 0.46 s | 218 → 218 MiB |
| Order 17 generator, 100,000 rows (8,333 employees, 50 accounts) | **423.1 MB** (4,231 B/row; PR-T10 325.0 MB) | **161.0 MB** (1,610 B/row; PR-T10 62.9 MB; 50 groups) | 24.7 → 14.9 s | 2,275 → 1,626 MiB |
| 2,000 rows on one account (1,000 names) | 32.3 MB | 2.57 MB | 1.66 → 0.54 s | 302 → 227 MiB |
| 4,000 rows on one account (2,000 names) | 128.6 MB (×3.98) | 5.14 MB (**×2.00**) | 5.59 → 0.78 s | 552 → 251 MiB |

At 1,000 rows the size doesn't drop: each account there has only about two names, so a group pointer costs about what the short list did. What changed is the growth. The response per row is now about the same at 100,000 rows as at 1,000, where before it grew 2.7×. The test `test_response_grows_with_rows_not_employees_per_account` pins the doubling (2,000 → 4,000 rows on one account: ratio between 1.8 and 2.2).

**PR-T11 measured, not changed.** Same generator with tax IDs shared like the bank accounts (`emp % 50`):
- 1,000 rows: 796 flags, PR-T11 is **490 KB** of a 2.09 MB response.
- 100,000 rows: 100,000 flags, PR-T11 is **569.4 MB** of a **730.4 MB** response, 33.2 s, peak **3,530 MiB**.

Every PR-T11 flag carries `shared_employees`, and its issue text joins every name, so it has the same rows × employees shape. With order 17's own generator (one tax ID per employee) PR-T11 flags nothing.

### Out of scope (lists only)

**Amount fields that still reach responses as floats.** Confirmed through the routes with the `test_sprint1009` fixtures' amount above 2⁵³ cents (`90071992547409.93`), each of which comes back as `…409.94`:
- AP: `test_results[].flagged_entries[].entry.amount`. Also `details.amount` and `details.combined_amount`; the engine writes `float(p.amount)`, for example at `ap_testing/analysis.py:1966`.
- Bank reconciliation: `summary.matches[].bank_txn.amount` / `ledger_txn.amount`, `rec_tests[].flagged_items[].amount`, and `rec_tests[].pair_groups[].amount_min` / `amount_max` / `members[].amount`.
- Three-way match: `full_matches[].po.total_amount` / `invoice.total_amount`, and `variances[].po_value` / `variance_amount`, which also appear under `full_matches[].variances[]`. The engine stores `variance_amount: float`.
- Also seen in code and not checked through a route: fixed-asset details (`cost`, `accumulated_depreciation`, `nbv`, `expected_accum`, `reported_accum`), inventory details (`unit_cost`, `selling_price`), JE details (`amount`, `threshold`) and payroll details (`gross_pay`, `net_pay`, `deductions`, `expected_net`, `variance`, `amount`) are written with `float(...)`.
- Summary totals weren't judged by this check. `test_endpoint_amounts_above_2_53_cents_keep_their_digits` already pins three-way match's `total_po_amount` as exact.

**The payroll memo's "Bank Account (last 4)" column.** Confirmed: it always prints `****`. `account_masked` is the first four characters plus `****`, and the column prints its last four. Seen in the hand fixture's memo, for example "E1 Lisa Chen ****". Not changed here.

**Needs your decision:**
1. PR-T11 has the same shape and is 569 MB at 100,000 rows on a shared-tax-ID file. Recommendation: the same grouped treatment as 35B (one group per shared tax ID, flags pointing at it). The issue text should stop joining every name, but that changes the memo and CSV, so it needs your wording.
2. Masking is cosmetic. Every payroll flag's `entry` already carries the full `bank_account`, `tax_id` and `address`, so `account_masked` / `tax_id_masked` hide nothing in the response. Recommendation: decide whether the analysis response should mask those entry fields, or whether the masked detail fields should be removed as redundant.

## Tests run

- 35A before the fix: the route test failed (500, above), and `test_every_flag_entry_validates[ar_sl_negative_invoice]` and the shape test failed. After: 24/24. The existing tests the prompt names (`test_ar_aging`, `test_ar_aging_engine`, `test_ar_aging_memo`, `test_tool_anomaly_detection`, `test_sprint886_ar_column_confidence`, `test_sprint1010_compact_exports`, `test_sprint_890_frontend_wire_types`, `test_api_contracts`) plus the new file: **460 passed**.
- 35B: the named tests (`test_payroll_tier3`, `test_payroll_core`, `test_payroll_testing_engine`, `test_payroll_testing_memo`, `test_sprint1008_similar_pairs_index`, `test_sprint1010_compact_exports`, `test_sprint819_output_snapshots`, `test_sprint819_route_snapshots`, `test_sprint_890_response_required_keys`) plus `test_memo_page_chrome`, `test_memo_render_equivalence`, `test_api_contracts` and the new file: **859 passed**. That is after regenerating the two sprint819 output snapshots, which first failed on exactly the intended changes. The route snapshots didn't change.
- `scripts/check_openapi_drift.py`: no drift. `generate_export_specs_ts.py --check` and `generate_response_required_keys.py --check`: current.
- Backend full suite (`pytest -n 2`): **16,010 passed, 3 failed, 9 skipped** (28 min). The 3 failures are the same local-environment ones every earlier report records: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async::test_no_async_function_does_session_work_in_its_own_body` / `test_allowlist_entries_still_exist`. They come from stale fixture copies under the git-ignored `backend/_pytest_tmp/` and are unrelated to this change.
- Frontend Jest (`--maxWorkers=2`): **283 suites, 2,734 tests passed**. The commit hook's Jest gate also passed on both sprint commits.
- Frontend `npm run build`: passed.

## Needs the owner

Nothing. The two decisions above don't block anything.

## For the owner to read

- The two decisions under "Needs your decision" (PR-T11 grouping; cosmetic masking in payroll responses).
- **Blank cells in an uploaded AR sub-ledger become the text `nan`** (`parse_sl_entries`: `str(raw).strip()` on a pandas NaN, and the same for dates through `_parse_date_to_str`). A blank customer name shows as "nan" in flags and CSV rows. It probably also groups all blank-customer rows as one customer called "nan" in concentration and credit-limit tests (not checked). It existed before 35A; I left it alone.
- The mypy baseline (1,011) could drop by one now that 35A removes an error. Lowering it would stop another error taking that slot unnoticed.
- `account_masked` keeps the account's *first* four characters (often bank routing digits), not the last four.
- Scratch scripts and saved before/after data are in `D:/Dev/_order35_scratch/` (outside the repo).
