STATUS: done

1. **Order 29 · Prompt 29 · Tests and guards that check what they claim** (`prompts/29-p29-tests-and-guards-that-check-what-they-claim.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `653c53cf`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 29 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 99 commits ahead of `origin/main` (earlier pre-launch orders and their records, `git log origin/main..653c53cf`). This order adds 7 more.
   - **Gates:** Needs first: empty. After: empty.
   - **Commits I made** (one per item, in prompt order):
     - `58ccf0fa` Sprint 1054: the documentation guard reads live prices and share lifetimes (pre-launch order 29, 29A)
     - `8fe9151a` Sprint 1055: two tests that skipped now assert (pre-launch order 29, 29B)
     - `9283a635` Sprint 1056: the contract meta-test header describes what it enforces (pre-launch order 29, 29C)
     - `04930977` Sprint 1057: the temp-directory test is named for what it checks (pre-launch order 29, 29D)
     - `a4ad3112` Sprint 1058: bulk-upload tests describe the placeholder that exists (pre-launch order 29, 29E)
     - `c2c7e439` Sprint 1059: PDF tests cover messy and scanned documents (pre-launch order 29, 29F)
     - The records commit (this report and `tasks/todo.md`).
   - No production code changed. The guard (`backend/guards/doc_consistency_guard.py`) is a CI check, not application code.

2. **FINISH WITH**

| Item | Outcome | What the check proves now that it didn't before | Files changed |
| --- | --- | --- | --- |
| 29A documentation guard | **fixed** | Published prices, seat prices and share-link lifetimes on the Terms page, in the user guide and in the pricing data equal `backend/shared/plans.json`. A missing or empty source fails instead of passing. Before, the guard compared nothing and passed. | `backend/guards/doc_consistency_guard.py`, `backend/tests/test_doc_consistency_guard.py` |
| 29B two skipping tests | **fixed** | A successful parse of `1.234,50` must give 1,234.50. A statement is out of balance by exactly the one unclassified account, and the note says so. Before, both tests skipped on a wrong result. | `backend/tests/test_sprint917_multi_period_fixes.py`, `backend/tests/test_sprint938_statements_follow_classifier.py` |
| 29C contract test header | **fixed** | The header and CONTRIBUTING describe what the test enforces: declared violations fail, unannotated pairs are skipped. The assertions are unchanged, as the decision says. | `backend/tests/anomaly_framework/test_contract_compliance.py`, `CONTRIBUTING.md` |
| 29D temp-file test | **fixed** (rename and description) | Nothing new. The test is now named and described for what it already checked, and the description states what it can't see. | `backend/tests/test_audit_core.py` |
| 29E bulk-upload tests | **fixed** | The 501 refusal is asserted for Solo and Enterprise, not only Enterprise. New: an unverified account gets 403 `EMAIL_NOT_VERIFIED` (real token, no auth override). The descriptions no longer promise a 403 below Enterprise. | `backend/tests/test_bulk_upload_api.py`, `backend/tests/test_post_audit_2026_04_20_batch2.py` |
| 29F PDF tests | **fixed** | A messy table is extracted: header read, missing cells as `""`, text kept, accepted. A genuinely image-only page (no characters, one image, no rulings) yields no table, a hint naming scanned content, and a 422 from `parse_pdf`. Before, neither helper was called. | `backend/tests/test_pdf_parser.py` |

**How each gap was confirmed before changing anything**
- **29A:**
  - On the real repository, `_parse_price_table` returned `{}` and `_parse_share_ttl` returned `{}`.
  - I made a temporary copy with Solo at $150/$1,500 on the Terms page, Solo at $150 in the guide, "up to 96 hours" on the Terms page and "72 hours on Professional" in the guide. The old guard printed `ALL CHECKS PASSED`.
  - The new guard reports 7 violations on the same copy (with one more plant in `pricing.ts`), one per planted value.
  - All three parts of the lead were accurate:
    - prices now come from `plans.json` through `price_config.py`;
    - `TERMS_OF_SERVICE.md` is a pointer to the Terms page;
    - `_parse_share_ttl` was never called.
- **29B:**
  - A scratch test fed the old bodies a wrong result. One was a "successful" parse reading `1.234,50` as 1.23. The other was a statement forced to balance.
  - Both **skipped**. Against the new tests, both fail, and a correct read passes.
  - Today the parser refuses that file (`all_amounts_zero`), so the refusal branch is the one that runs.
- **29C:** the header said "report-only mode during Sprints B–D … Sprint E will flip this to strict mode". `test_generator_engine_contracts_strict` already calls `pytest.fail` on any violation. Two more comments promised Sprint E would turn the skip into a failure, and I corrected them too.
- **29D:** a scratch analysis left `leak.parquet` in the temp directory and created then deleted a `.csv`. The old test passed.
- **29E:** the module docstring listed "Entitlement enforcement (403 for non-Enterprise)". No test asserted a 403. `POST /upload/bulk` depends only on `require_verified_user` and always raises 501.
- **29F:**
  - `_make_messy_table_pdf` and `_make_image_only_pdf` had no callers.
  - pdfplumber reads the old image-only page as 30 characters and 0 images, so it was a text page.

**29A: what the guard does now**
- **Source:** `backend/shared/plans.json`, read with `json`. It fails (`plan_source`) when the file is missing, isn't valid JSON, has no tiers, or a tier lacks `price_cents` or `share_ttl_hours`. The guard is still stdlib-only, so the CI job needs no dependencies.
- **Terms page** (`frontend/src/app/(marketing)/terms/page.tsx`):
  - Each 8.1 table row's price cell (monthly and annual, or `$0`) is compared, and every tier in `plans.json` must have a row.
  - The share line ("up to 48 hours") must equal the longest `share_ttl_hours`.
  - A Terms page with no share lifetime fails.
- **User guide:**
  - The 21.1 table's `Price (monthly)` / `Price (annual)` rows are read per column, using the header to map columns to tiers.
  - The additional-seat lines are compared with `seat_price_cents`.
  - Lines about sharing are read for lifetimes. Forms like "24 hours on Professional" and "48 on Enterprise" must equal that plan's value. Other stated hours must be a value some plan has.
  - Each of these must yield records, or the guard fails.
- **Pricing data:**
  - `frontend/src/content/plans.generated.ts` must carry the same prices, seat prices and lifetimes as `plans.json`.
  - The FAQ prose in `frontend/src/domain/pricing.ts` ("after 24 or 48 hours", "up to 24 hours (Professional) or 48 hours (Enterprise)") is read the same way.
  - Its prices come from `PLANS`, so it has no literal price to compare.
- **Removed:** `_parse_price_table`, `_parse_share_ttl`, `_check_pricing_in_doc`, and the tests that rebuilt the old file layout. `test_run_checks_missing_docs_is_safe` became `test_run_checks_missing_sources_fail_instead_of_passing`, because a tree with no plan file must now fail.
- **New tests:**
  - The guard runs on the real repository.
  - The guard's reading of `plans.json` equals `billing.price_config.PRICE_TABLE` and `TIER_ENTITLEMENTS`.
  - Copies of the real Terms page, guide and `pricing.ts` each have a wrong price or lifetime planted, and each must fail on that file only.
  - A changed `plans.json` must fail on the Terms page, the guide and `plans.generated.ts`.
  - Missing-source cases and drift in the generated file are covered too.
  - `test_doc_consistency_guard.py`: 105 tests.
- **CI:** `ci.yml` already ran `python -m guards.doc_consistency_guard` as a blocking step, and it is unchanged. The corrected guard found no mismatch, so there was nothing to stop for before making it blocking.

**Failures a corrected test exposed:** none. Every corrected test passed against the current code. No production code was changed and no test was weakened.

**Mismatches from 29A:** none. The Terms page, the user guide, `plans.generated.ts` and the `pricing.ts` FAQ all agree with `plans.json`:
- Solo $100/$1,000, Professional $500/$5,000, Enterprise $1,000/$10,000.
- Seats $65/$650 (Professional) and $45/$450 (Enterprise).
- Share links 24 h (Professional) and 48 h (Enterprise).

**List from 29C: unannotated pairs (skipped by the meta-test, permitted by decision)**
- **Checked today:** 11 annotated generator/engine pairs, across currency, revenue, payroll, AR aging, fixed assets and inventory.
- **Engines with no `ENGINE_CONTRACT`:** `ap`, `bank_reconciliation`, `je`, `multi_period`, `sampling`, `three_way_match`. Every pair with these engines is skipped.
- **Registry generators with no `PRODUCES_EVIDENCE` (75):**
  - **ap (13):** ap_exact_duplicate, ap_missing_fields, ap_check_number_gap, ap_round_dollar, ap_payment_before_invoice, ap_fuzzy_duplicate, ap_invoice_reuse, ap_unusual_amount, ap_weekend_payment, ap_high_frequency_vendor, ap_vendor_name_variation, ap_just_below_threshold, ap_suspicious_description
  - **ar_aging (10):** ar_missing_allowance, ar_negative_aging, ar_unreconciled_detail, ar_bucket_concentration, ar_past_due_concentration, ar_customer_concentration, ar_allowance_adequacy, ar_dso_trend, ar_roll_forward, ar_credit_limit
  - **fixed_asset (8):** fa_fully_depreciated, fa_missing_fields, fa_negative_values, fa_over_depreciation, fa_useful_life_outliers, fa_cost_zscore_outliers, fa_age_concentration, fa_residual_value_anomalies
  - **inventory (7):** inv_negative_values, inv_extended_value_mismatch, inv_unit_cost_outliers, inv_quantity_outliers, inv_slow_moving, inv_category_concentration, inv_zero_value_items
  - **je (12):** je_unbalanced_entry, je_missing_fields, je_duplicate_entry, je_round_amount, je_weekend_posting, je_suspicious_keyword, je_just_below_threshold, je_backdated_entry, je_numbering_gap, je_holiday_posting, je_unusual_amount, je_after_hours
  - **payroll (10):** duplicate_employee_ids, round_salary_amounts, pay_after_termination, check_number_gaps, unusual_pay_amounts, pay_frequency_anomalies, benford_analysis, ghost_employee_indicators, duplicate_bank_accounts, duplicate_tax_ids
  - **revenue (15):** revenue_large_manual_entry, revenue_year_end_concentration, revenue_round_amount, revenue_sign_anomaly, revenue_unclassified_entry, revenue_concentration_risk, revenue_cutoff_risk, revenue_duplicate_entry, revenue_recognition_before_satisfaction, revenue_missing_obligation_linkage, revenue_modification_treatment_mismatch, revenue_allocation_inconsistency, revenue_zscore_outlier, revenue_trend_variance, revenue_benford_law
- **Generator modules the meta-test doesn't walk at all.** Its registry map lists only ap, ar, currency, fa, inv, je, payroll and revenue. Not walked:
  - `bank_rec_generators`, `book_to_tax_generators`, `cash_flow_generators`, `form_1099_generators`, `intercompany_generators`, `multi_period_generators`, `sampling_generators`, `sod_generators`, `twm_generators`, `w2_generators`;
  - the trial-balance generators (`abnormal_balance`, `asset_concentration`, `balance_sheet_imbalance`, `duplicate_entry`, `equity_signal`, `expense_concentration`, `liability_concentration`, `missing_offset`, `related_party_activity`, `revenue_concentration`, `round_number`, `suspense_account`, `weekend_posting`).

**Needs your decision:** nothing blocks. Optional items are under "For the owner to read".

3. **Tests run**
   - **Backend, full suite** (`pytest tests -n 2`, own `--basetemp`), on `c2c7e439`: **16,143 passed, 9 skipped, 4 failed** (25.5 min). They are the same four that order 28 reported, and none is from this order:
     - `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and two in `test_sprint_986_no_sync_db_in_async` (`test_no_async_function_does_session_work_in_its_own_body`, `test_allowlist_entries_still_exist`). These are machine-only: the stale, git-ignored `backend/_pytest_tmp/` holds a copy of `shared/entitlements.py` that doesn't parse (`SyntaxError` at `share_ttl_hours = 24`), and the repo-wide AST scans trip on it. I didn't delete it, because I didn't create it.
     - `test_sprint1045_tb_prebuilt_response::test_building_a_large_tb_response_leaves_the_loop_free`, the load-sensitive timing test. It failed under the parallel run and passed alone (that file: 7 passed).
   - **Backend, targeted** (each at the time of its commit):
     - `test_doc_consistency_guard.py`: 105 passed.
     - `test_sprint917_multi_period_fixes.py` + `test_sprint938_statements_follow_classifier.py`: 67 passed.
     - `anomaly_framework/test_contract_compliance.py`: 2 passed. `test_sprint_891_entry_docs.py`: 5 passed.
     - `test_audit_core.py -k ZeroStorage`: 4 passed.
     - `test_bulk_upload_api.py` + `test_post_audit_2026_04_20_batch2.py`: 22 passed.
     - `test_pdf_parser.py`: 57 passed, 1 skipped. The skip predates this order: `RLIMIT_AS` doesn't exist on Windows.
   - **Scratch checks** (not committed): the old 29B, 29D and 29A code passed or skipped on planted wrong inputs. The new 29B tests fail on them.
   - **Frontend, full Jest** (`--maxWorkers=2`): 289 suites, **2,768 passed**, 0 failed. No frontend file changed in this order.
   - **Frontend build:** `npm run build` passes.
   - **Lint:** ruff check and format are clean on every changed Python file (the pre-commit hook ran them again).
   - **Docs guard:** `scripts/check_state_docs.py` passed. `python -m guards.doc_consistency_guard`: `ALL CHECKS PASSED`.

## Needs the owner

Nothing.

## For the owner to read

- **Share-lifetime statements the guard doesn't read.** The prompt named three surfaces: the Terms page, the user guide and the pricing data. Other pages state the same lifetimes, and all agree with `plans.json` today:
  - the privacy page ("Up to 48 hours, then deleted" at line 183, "up to 48 hours" at line 373);
  - the approach page;
  - `frontend/src/content/storage-statement.ts` (also shown by `DataFlowDiagram`);
  - `policies.generated.ts`.

  Adding them is a small change to `_check_plan_facts`. The privacy table cell at line 183 doesn't say "share" on the same line, so it would need the table-row context rather than the line rule.
- **The Terms page 8.1 row for Enterprise lists "bulk upload".** Bulk upload is unavailable: the route answers 501. This isn't a price or lifetime, so the guard doesn't read it, and I didn't edit legal text. Order 26's Terms wording table is the natural place for it.
- **`check_bulk_upload_access` (`backend/shared/entitlement_checks.py:633`) has no route caller.** Only its unit tests in `test_entitlement_checks_unit.py` call it, and their header still says "tier gate (Enterprise only)". That's for order 30 (unused code). I left it alone.
- **mypy on the guard** reports two errors at the tier-subcount `pending["tiers"].append` line, from code that predates this order (the same two errors on `653c53cf`). I left them.
- **29B success branch:** today the European-format file is refused, so the success assertions only run if the parser starts reading that format. A scratch run showed they pass on a correct read and fail on a wrong one.
- **One slip, undone:** while building the 29A demonstration copy, a malformed `sed` command rewrote `docs/07-user-facing/USER_GUIDE.md` in place, with no content change (empty diff, line endings only). I restored it with `git checkout` before any commit. No commit contains it.
