STATUS: done

1. **Order 31 · Prompt 30 · History out of the comments** (`prompts/31-p30-history-out-of-the-comments.txt`). Run 2026-12-30/31, unattended.
   - **Branch:** `prelaunch-queue-5`, nothing pushed. **HEAD before:** `ec27c4a6`. **HEAD after:** `eb097986`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch started one commit ahead of `origin/main` (`e8cda84a`): `ec27c4a6`, "fix: order 31 first-run report settled by the owner, kept for its tables".
   - **Commits:**

| Commit | Subject |
|---|---|
| `bf347fde` | Sprint 1170: comments in backend/services say what the code does, not its history |
| `e9022282` | Sprint 1171: comments in backend/shared say what the code does, not its history |
| `aabb743d` | Sprint 1172: comments in backend/routes say what the code does, not its history |
| `e86da310` | Sprint 1173: comments in the rest of the backend say what the code does, not its history |
| `801b4f3b` | Sprint 1174: comments in backend/tests say what a test protects, not its history |
| `6b60535f` | Sprint 1175: comments in frontend/src/app say what the code does, not its history |
| `ef5436bf` | Sprint 1176: comments in frontend/src/components say what the code does, not its history |
| `d0067d0b` | Sprint 1177: comments in the rest of the frontend say what the code does, not its history |
| `78ec00f8` | Sprint 1178: comments in scripts say what the code does, not its history |
| `eb097986` | Sprint 1179: comments in .github say what the code does; CI refuses new sprint-number comments |

2. **FINISH WITH**

### Result

Comment lines that start with a sprint number went from 2,544 to 2, not counting migrations, documents and the records under `tasks/` and `reports/`. The two left are headers of generated files. Lines that mention a sprint anywhere went from about 7,040 to about 390. Nearly all of those are file names, test names and strings, which the prompt leaves alone.

### The batches

| Batch | Commit | Files | Comment lines removed | Comment lines rewritten | Proof | Backend tests passed |
|---|---|---|---|---|---|---|
| backend/services | `bf347fde` | 24 | 119 | 459 | Pass (24 Python) | 17,292 |
| backend/shared | `e9022282` | 138 | 293 | 1,027 | Pass (136 Python, 2 other) | 17,292 |
| backend/routes | `aabb743d` | 59 | 91 | 481 | Pass (59 Python) | 17,292 |
| rest of backend outside tests | `e86da310` | 211 | 828 | 2,719 | Pass (200 Python, 11 other) | 17,292 |
| backend/tests | `801b4f3b` | 641 | 913 | 3,291 | Pass (641 Python) | 17,292 |
| frontend/src/app | `6b60535f` | 106 | 81 | 385 | Pass (97 TS/JS, 9 CSS) | 17,291 + 1 failed (see "One failure under load") |
| frontend/src/components | `ef5436bf` | 215 | 83 | 443 | Pass (213 TS/JS, 2 CSS) | 17,292 |
| rest of frontend | `d0067d0b` | 436 | 206 | 1,042 | Pass (431 TS/JS, 4 other), except the one string you named | 17,292 |
| scripts | `78ec00f8` | 68 | 121 | 317 | Pass (59 Python, 9 other) | 17,292 |
| .github | `eb097986` | 14 | 69 | 135 | Pass (12 other). Only the new CI step differs | 17,317 |
| **Total** | | **1,912** | **2,804** | **10,299** | | |

- **Line counts** come from Git: a changed block's old lines count as rewritten up to the number of new lines, and as removed beyond that. Blank lines inside comments are included, and the API snapshot and `tasks/todo.md` are not.
- **Files changed twice:** the fourth batch includes 25 files in `backend/services` and `backend/shared`. While the second batch was being tested I found wording I had missed ("Extracted from audit.py", "Replaces 13 near-identical functions", old fix tags such as `BUG-006`). The files total counts them twice.
- **The proof:** Python by syntax tree without docstrings; TypeScript and JavaScript by compiler output without comments; everything else by a diff that shows comment lines only. "Other" is YAML, shell, Dockerfiles and similar.
- **Layout only:** the commit hook's formatter reformatted code in 20 backend files that were not in its style. The proof shows the code is the same.
- **API description:** `scripts/openapi-snapshot.json` was regenerated in the three commits that changed it. Only descriptions changed.
- **Your named exception:** `// Export sharing (Sprint 1038)` and the string in `test_sprint1038_share_create_flow.py` changed together. Every other wording in tables A and B of the first-run report is kept.

### Kept from coming back

`scripts/check_comment_history.py` fails when a comment line starts with a sprint number. It runs in the "Lint Baseline Gate" job, which already blocks merges. It skips migrations, historical records, generated files and documents. `backend/tests/test_check_comment_history.py` has 25 tests for it.

No instruction in `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md` or the sprint checklist tells a session to tag comments with a sprint, so none was changed.

### Comments I left

| Comment | Why |
|---|---|
| `frontend/Dockerfile`: `# pinned 2026-…` on the base image lines | It may be there to prompt a review of the pin; I couldn't tell |
| `scripts/overnight/tests/test_overnight_timeouts.py` and `agents/qa_warden.py`: timings measured at 9,126 tests | The suite now has about 17,300 tests, so the figures look out of date. New ones would need a measurement |
| `.github/workflows/ci.yml`, gate manifest: `docker-image-boot` listed as advisory, "SHOULD BE REQUIRED" | Out of date: GitHub already requires "Backend Docker Image Boots". A test reads this list, so moving the entry is more than a comment change |
| `scripts/overnight/` and `lint_engine_base_adoption.py`: `BUG-001` to `BUG-007` | Names the scripts use for the defects they look for |
| `backend/tests/conftest.py`: two `# noqa: F401 — AUDIT-06 …` lines | Comments a tool reads |
| `QP-1`, `MP-1` to `MP-15`, `CO-1` to `CO-6`, `DH-01` and similar | Labels for a decision or requirement, each next to its explanation |
| "CEO-approved wording" in `storage-statement.ts`; the pointer to `tasks/ceo-actions.md` in `backend/config.py` | They say who may change the text or setting |
| Dates on which a tax table or standard was read from its source | Needed for review |
| Generated files that name a sprint (5 files) | The text is a string in the generator script, which counts as code |

### Report only: proposed test file names

241 files are named after a sprint, a date or a phase. Nothing was renamed. No proposed name is used twice in a folder or already taken. Other tests, scripts and comments refer to some of these files by name, so a rename has to update those too.

<details>
<summary>All proposed names</summary>

| File now | Proposed name |
|---|---|
| `backend/tests/sprint1015_round_data.py` | `round_amount_listing_data.py` |
| `backend/tests/test_migration_baseline_sprint_901.py` | `test_migration_baseline_matches_orm.py` |
| `backend/tests/test_phase1_bug_fixes.py` | `test_billing_webhooks_seats_and_invites.py` |
| `backend/tests/test_post_audit_2026_04_20_batch2.py` | `test_upload_limits_and_logo_integrity.py` |
| `backend/tests/test_prelaunch20_no_hardcoded_row_limits.py` | `test_no_hardcoded_row_limits.py` |
| `backend/tests/test_prelaunch20_row_limits.py` | `test_row_limits.py` |
| `backend/tests/test_prelaunch46_sample_defects.py` | `test_memo_figures_and_workpaper_links.py` |
| `backend/tests/test_prelaunch47_tax_year.py` | `test_tax_year_selection_and_sign_off.py` |
| `backend/tests/test_prelaunch48_deletion_job_alarm.py` | `test_deletion_job_alarm.py` |
| `backend/tests/test_prelaunch48_one_run_per_interval.py` | `test_one_run_per_interval.py` |
| `backend/tests/test_refactor_2026_04_20.py` | `test_shared_helpers_and_org_policy.py` |
| `backend/tests/test_remediation_2026_04_20.py` | `test_twm_tolerances_and_risk_levels.py` |
| `backend/tests/test_security_hardening_2026_04_20.py` | `test_passcode_kdf_and_token_transport.py` |
| `backend/tests/test_sprint1000_safeguards.py` | `test_retention_config_and_safeguards.py` |
| `backend/tests/test_sprint1001_admin_billing_actions.py` | `test_admin_billing_actions.py` |
| `backend/tests/test_sprint1003_reciprocal_grouped_evidence.py` | `test_reciprocal_grouped_evidence.py` |
| `backend/tests/test_sprint1004_transfer_grouped_evidence.py` | `test_transfer_grouped_evidence.py` |
| `backend/tests/test_sprint1005_twm_fuzzy_index.py` | `test_twm_fuzzy_index.py` |
| `backend/tests/test_sprint1006_bank_match_index.py` | `test_bank_match_index.py` |
| `backend/tests/test_sprint1007_bank_split_index.py` | `test_bank_split_index.py` |
| `backend/tests/test_sprint1008_similar_pairs_index.py` | `test_similar_pairs_index.py` |
| `backend/tests/test_sprint1009_prebuilt_responses.py` | `test_prebuilt_responses.py` |
| `backend/tests/test_sprint1010_compact_exports.py` | `test_compact_exports.py` |
| `backend/tests/test_sprint1013_heavy_admission.py` | `test_heavy_admission.py` |
| `backend/tests/test_sprint1015_round_listing.py` | `test_round_listing.py` |
| `backend/tests/test_sprint1016_composite_population.py` | `test_composite_population.py` |
| `backend/tests/test_sprint1017_revenue_high_severity_amount.py` | `test_revenue_high_severity_amount.py` |
| `backend/tests/test_sprint1018_high_severity_detail.py` | `test_high_severity_detail.py` |
| `backend/tests/test_sprint1019_representative_entries.py` | `test_representative_entries.py` |
| `backend/tests/test_sprint1020_cut_lists_and_pointers.py` | `test_cut_lists_and_pointers.py` |
| `backend/tests/test_sprint1028_weighted_materiality_hidden.py` | `test_weighted_materiality_hidden.py` |
| `backend/tests/test_sprint1032_skipped_out_of_score.py` | `test_skipped_out_of_score.py` |
| `backend/tests/test_sprint1033_admin_dashboard_verified.py` | `test_admin_dashboard_verified.py` |
| `backend/tests/test_sprint1036_ar_credit_memo_entries.py` | `test_ar_credit_memo_entries.py` |
| `backend/tests/test_sprint1037_payroll_shared_account_groups.py` | `test_payroll_shared_account_groups.py` |
| `backend/tests/test_sprint1038_share_create_flow.py` | `test_share_create_flow.py` |
| `backend/tests/test_sprint1040_share_revoke_by_id.py` | `test_share_revoke_by_id.py` |
| `backend/tests/test_sprint1042_share_times_utc.py` | `test_share_times_utc.py` |
| `backend/tests/test_sprint1043_share_data_handling.py` | `test_share_data_handling.py` |
| `backend/tests/test_sprint1044_metered_delivery.py` | `test_metered_delivery.py` |
| `backend/tests/test_sprint1045_tb_prebuilt_response.py` | `test_tb_prebuilt_response.py` |
| `backend/tests/test_sprint1046_single_encode.py` | `test_single_encode.py` |
| `backend/tests/test_sprint1047_gunicorn_recycle.py` | `test_gunicorn_recycle.py` |
| `backend/tests/test_sprint1049_dockerignore.py` | `test_dockerignore.py` |
| `backend/tests/test_sprint1050_dockerfile_install_fails_loudly.py` | `test_dockerfile_install_fails_loudly.py` |
| `backend/tests/test_sprint1051_init_script_failures.py` | `test_init_script_failures.py` |
| `backend/tests/test_sprint1052_audit_exceptions.py` | `test_audit_exceptions.py` |
| `backend/tests/test_sprint1060_termination_columns.py` | `test_termination_columns.py` |
| `backend/tests/test_sprint1061_terminate_route.py` | `test_terminate_route.py` |
| `backend/tests/test_sprint1062_account_deletion_job.py` | `test_account_deletion_job.py` |
| `backend/tests/test_sprint1063_erasure_reaches_every_table.py` | `test_erasure_reaches_every_table.py` |
| `backend/tests/test_sprint1068_published_facts.py` | `test_published_facts.py` |
| `backend/tests/test_sprint1069_published_fact_guard.py` | `test_published_fact_guard.py` |
| `backend/tests/test_sprint1074_piecewise_responses.py` | `test_piecewise_responses.py` |
| `backend/tests/test_sprint1077_unverified_accounts.py` | `test_unverified_accounts.py` |
| `backend/tests/test_sprint1080_team_dashboard_figures.py` | `test_team_dashboard_figures.py` |
| `backend/tests/test_sprint1082_team_dashboard_end_to_end.py` | `test_team_dashboard_end_to_end.py` |
| `backend/tests/test_sprint1087_approved_legal_figures.py` | `test_approved_legal_figures.py` |
| `backend/tests/test_sprint1088_methodology_record.py` | `test_methodology_record.py` |
| `backend/tests/test_sprint1090_framework_references.py` | `test_framework_references.py` |
| `backend/tests/test_sprint1107_tb_methodology.py` | `test_tb_methodology.py` |
| `backend/tests/test_sprint1111_trigger_words_not_printed.py` | `test_trigger_words_not_printed.py` |
| `backend/tests/test_sprint1112_combined_sheets_out_of_balance.py` | `test_combined_sheets_out_of_balance.py` |
| `backend/tests/test_sprint1113_memo_text_states_run_values.py` | `test_memo_text_states_run_values.py` |
| `backend/tests/test_sprint1114_classification_not_run.py` | `test_classification_not_run.py` |
| `backend/tests/test_sprint1115_holiday_procedure_attribution.py` | `test_holiday_procedure_attribution.py` |
| `backend/tests/test_sprint1116_no_sprint_numbers_shown.py` | `test_no_sprint_numbers_shown.py` |
| `backend/tests/test_sprint1125_deletion_reinstatement_race.py` | `test_deletion_reinstatement_race.py` |
| `backend/tests/test_sprint1137_stripe_wire_contract.py` | `test_stripe_wire_contract.py` |
| `backend/tests/test_sprint1141_strptime_prefilter.py` | `test_strptime_prefilter.py` |
| `backend/tests/test_sprint1143_first_run_after_startup.py` | `test_first_run_after_startup.py` |
| `backend/tests/test_sprint1161_exact_decisions.py` | `test_exact_decimal_decisions.py` |
| `backend/tests/test_sprint201_cleanup.py` | `test_refresh_token_cleanup_and_jti.py` |
| `backend/tests/test_sprint202_cleanup.py` | `test_verification_token_cleanup.py` |
| `backend/tests/test_sprint539_remediation.py` | `test_billing_entitlement_lifecycle.py` |
| `backend/tests/test_sprint819_output_snapshots.py` | `test_engine_output_snapshots.py` |
| `backend/tests/test_sprint819_route_snapshots.py` | `test_route_response_snapshots.py` |
| `backend/tests/test_sprint860_fetcher.py` | `test_tax_table_fetcher.py` |
| `backend/tests/test_sprint860_figure_sources.py` | `test_tax_figure_sources.py` |
| `backend/tests/test_sprint860_tax_tables.py` | `test_tax_tables.py` |
| `backend/tests/test_sprint870_proxy_chain.py` | `test_proxy_chain.py` |
| `backend/tests/test_sprint884_currency_rounding.py` | `test_currency_rounding.py` |
| `backend/tests/test_sprint884_detail_totals.py` | `test_detail_totals.py` |
| `backend/tests/test_sprint884_exact_amounts.py` | `test_exact_amounts.py` |
| `backend/tests/test_sprint884_loan_totals.py` | `test_loan_totals.py` |
| `backend/tests/test_sprint884_revenue_high_risk.py` | `test_revenue_high_risk.py` |
| `backend/tests/test_sprint884_tb_export.py` | `test_tb_export_full_ledger.py` |
| `backend/tests/test_sprint885_analytical_table_fit.py` | `test_analytical_table_fit.py` |
| `backend/tests/test_sprint885_branding_text_fit.py` | `test_branding_text_fit.py` |
| `backend/tests/test_sprint885_convergence_csv.py` | `test_convergence_csv.py` |
| `backend/tests/test_sprint885_csv_text_by_column.py` | `test_csv_text_by_column.py` |
| `backend/tests/test_sprint885_document_properties.py` | `test_document_properties.py` |
| `backend/tests/test_sprint885_download_filenames.py` | `test_download_filenames.py` |
| `backend/tests/test_sprint885_excel_typed_cells.py` | `test_excel_typed_cells.py` |
| `backend/tests/test_sprint885_pdf_fonts.py` | `test_pdf_fonts_non_latin_text.py` |
| `backend/tests/test_sprint885_pdf_markup_escape.py` | `test_pdf_markup_escape.py` |
| `backend/tests/test_sprint886_ar_column_confidence.py` | `test_ar_column_confidence.py` |
| `backend/tests/test_sprint886_bank_rec_export.py` | `test_bank_rec_export.py` |
| `backend/tests/test_sprint886_fixed_asset_sections.py` | `test_fixed_asset_sections.py` |
| `backend/tests/test_sprint886_labels_and_units.py` | `test_labels_and_units.py` |
| `backend/tests/test_sprint886_materiality_origin.py` | `test_materiality_origin.py` |
| `backend/tests/test_sprint886_multi_period_detail.py` | `test_multi_period_detail.py` |
| `backend/tests/test_sprint886_payroll_completeness_scale.py` | `test_payroll_completeness_scale.py` |
| `backend/tests/test_sprint886_reporting_framework.py` | `test_reporting_framework.py` |
| `backend/tests/test_sprint886_supplemental_schedules.py` | `test_supplemental_schedules.py` |
| `backend/tests/test_sprint886_tb_export_fidelity.py` | `test_tb_export_fidelity.py` |
| `backend/tests/test_sprint886_twm_classification.py` | `test_twm_classification.py` |
| `backend/tests/test_sprint887_accrual_threshold_wording.py` | `test_accrual_threshold_wording.py` |
| `backend/tests/test_sprint887_anomaly_summary_states.py` | `test_anomaly_summary_states.py` |
| `backend/tests/test_sprint887_citations.py` | `test_citation_titles_and_periods.py` |
| `backend/tests/test_sprint887_expense_category_bands.py` | `test_expense_category_bands.py` |
| `backend/tests/test_sprint887_follow_up_points.py` | `test_follow_up_points.py` |
| `backend/tests/test_sprint887_multi_period_summary.py` | `test_multi_period_summary.py` |
| `backend/tests/test_sprint887_population_statistics.py` | `test_population_statistics.py` |
| `backend/tests/test_sprint887_procedure_identifiers.py` | `test_procedure_identifiers.py` |
| `backend/tests/test_sprint887_signoff_off_by_default.py` | `test_signoff_off_by_default.py` |
| `backend/tests/test_sprint887_testing_memo_summary.py` | `test_testing_memo_summary.py` |
| `backend/tests/test_sprint896_erasure_firm_clients.py` | `test_erasure_firm_clients.py` |
| `backend/tests/test_sprint896_share_and_identity.py` | `test_share_and_identity.py` |
| `backend/tests/test_sprint898_methodology.py` | `test_poisson_factor_and_covenant_sign.py` |
| `backend/tests/test_sprint898_period_basis_note.py` | `test_period_basis_note.py` |
| `backend/tests/test_sprint917_multi_period_fixes.py` | `test_multi_period_basis_and_direction.py` |
| `backend/tests/test_sprint925_cors_idempotency_key.py` | `test_cors_idempotency_key.py` |
| `backend/tests/test_sprint925_utf16_text_uploads.py` | `test_utf16_text_uploads.py` |
| `backend/tests/test_sprint926_checkout_confirmation_email.py` | `test_checkout_confirmation_email.py` |
| `backend/tests/test_sprint927_tb_report_consistency.py` | `test_tb_report_consistency.py` |
| `backend/tests/test_sprint928_classifier_expense_names.py` | `test_classifier_expense_names.py` |
| `backend/tests/test_sprint929_blank_name_cells.py` | `test_blank_name_cells.py` |
| `backend/tests/test_sprint930_current_buckets_multisheet.py` | `test_current_buckets_multisheet.py` |
| `backend/tests/test_sprint931_gc_unclassified.py` | `test_gc_unclassified.py` |
| `backend/tests/test_sprint932_classifier_names.py` | `test_classifier_names.py` |
| `backend/tests/test_sprint933_current_bucket_names.py` | `test_current_bucket_names.py` |
| `backend/tests/test_sprint934_tb_pdf_fixes.py` | `test_tb_pdf_matches_analysis.py` |
| `backend/tests/test_sprint935_anomaly_rules.py` | `test_anomaly_rules.py` |
| `backend/tests/test_sprint936_ratios_data_quality.py` | `test_ratios_data_quality.py` |
| `backend/tests/test_sprint937_intake_duplicates_totals.py` | `test_intake_duplicates_totals.py` |
| `backend/tests/test_sprint938_statements_follow_classifier.py` | `test_statements_follow_classifier.py` |
| `backend/tests/test_sprint943_subtotal_rows.py` | `test_subtotal_rows.py` |
| `backend/tests/test_sprint944_multisheet_duplicate_numbers.py` | `test_multisheet_duplicate_numbers.py` |
| `backend/tests/test_sprint945_multi_period_follows_classifier.py` | `test_multi_period_follows_classifier.py` |
| `backend/tests/test_sprint969_bank_rec_bridge.py` | `test_bank_rec_bridge.py` |
| `backend/tests/test_sprint969_export_scope.py` | `test_export_scope.py` |
| `backend/tests/test_sprint974_tb_size_cap.py` | `test_tb_size_cap.py` |
| `backend/tests/test_sprint980_download_filename_extension.py` | `test_download_filename_extension.py` |
| `backend/tests/test_sprint983_pdf_cover_details.py` | `test_pdf_cover_details.py` |
| `backend/tests/test_sprint993_exact_text_row_count.py` | `test_exact_text_row_count.py` |
| `backend/tests/test_sprint994_practice_settings_save.py` | `test_practice_settings_save.py` |
| `backend/tests/test_sprint995_half_up_buckets.py` | `test_half_up_buckets.py` |
| `backend/tests/test_sprint996_pair_indexes.py` | `test_pair_indexes.py` |
| `backend/tests/test_sprint997_billing_promises.py` | `test_billing_promises.py` |
| `backend/tests/test_sprint998_revenue_labels.py` | `test_revenue_labels.py` |
| `backend/tests/test_sprint998_skipped_tests.py` | `test_skipped_tests.py` |
| `backend/tests/test_sprint999_engine_wording.py` | `test_engine_wording.py` |
| `backend/tests/test_sprint_1126_preflight_defects.py` | `test_preflight_readiness_and_unreadable_amounts.py` |
| `backend/tests/test_sprint_292_language_fixes.py` | `test_concentration_subtypes_and_wording.py` |
| `backend/tests/test_sprint_611_r2_export_share.py` | `test_r2_export_share.py` |
| `backend/tests/test_sprint_713_sentry_sweep.py` | `test_sentry_receives_only_real_errors.py` |
| `backend/tests/test_sprint_735_require_client_owner.py` | `test_require_client_owner.py` |
| `backend/tests/test_sprint_790_upload_metering.py` | `test_upload_metering.py` |
| `backend/tests/test_sprint_814_upload_error_handling.py` | `test_upload_error_handling.py` |
| `backend/tests/test_sprint_815_parse_memo.py` | `test_parse_memo.py` |
| `backend/tests/test_sprint_816_reference_date.py` | `test_reference_date.py` |
| `backend/tests/test_sprint_819_export_no_store.py` | `test_export_no_store.py` |
| `backend/tests/test_sprint_821_concurrency_guards.py` | `test_check_then_act_concurrency.py` |
| `backend/tests/test_sprint_821_subscription_queries.py` | `test_subscription_queries.py` |
| `backend/tests/test_sprint_826_w1_w2_catchup.py` | `test_w1_w2_catchup.py` |
| `backend/tests/test_sprint_826_w2.py` | `test_w2_reconciliation_rules.py` |
| `backend/tests/test_sprint_827_engine_findings.py` | `test_consolidation_sod_depreciation_cash_flow_rules.py` |
| `backend/tests/test_sprint_829_round2.py` | `test_revenue_ar_inventory_edge_inputs.py` |
| `backend/tests/test_sprint_831_methodology.py` | `test_je_severity_floors_and_holidays.py` |
| `backend/tests/test_sprint_832_effective_equity.py` | `test_effective_equity.py` |
| `backend/tests/test_sprint_836_saved_thresholds.py` | `test_saved_thresholds.py` |
| `backend/tests/test_sprint_839_ui_inputs.py` | `test_api_inputs_reachable_from_app.py` |
| `backend/tests/test_sprint_849_org_member_entitlements.py` | `test_org_member_entitlements.py` |
| `backend/tests/test_sprint_855_cash_flow.py` | `test_cash_flow_projector_buckets.py` |
| `backend/tests/test_sprint_855_fixed_asset_findings.py` | `test_fixed_asset_dates_lives_conventions.py` |
| `backend/tests/test_sprint_855_w2.py` | `test_w2_missing_drafts_and_quarters.py` |
| `backend/tests/test_sprint_867_preclosing_equity.py` | `test_preclosing_equity.py` |
| `backend/tests/test_sprint_871_dispute_customer.py` | `test_dispute_customer.py` |
| `backend/tests/test_sprint_875_lockout_claim.py` | `test_lockout_claim.py` |
| `backend/tests/test_sprint_876_ratios_engagement_scope.py` | `test_ratios_engagement_scope.py` |
| `backend/tests/test_sprint_877_impersonation_revocation.py` | `test_impersonation_revocation.py` |
| `backend/tests/test_sprint_878_export_gates.py` | `test_csv_exports_require_export_access.py` |
| `backend/tests/test_sprint_878_je_sampling_gate.py` | `test_je_sampling_gate.py` |
| `backend/tests/test_sprint_878_preview_format_gate.py` | `test_preview_format_gate.py` |
| `backend/tests/test_sprint_878_upload_ledger.py` | `test_upload_ledger.py` |
| `backend/tests/test_sprint_878_workspace_entitlement.py` | `test_workspace_entitlement.py` |
| `backend/tests/test_sprint_879_activity_summary.py` | `test_activity_summary.py` |
| `backend/tests/test_sprint_879_expectation_capture.py` | `test_expectation_capture.py` |
| `backend/tests/test_sprint_879_log_redaction.py` | `test_log_redaction.py` |
| `backend/tests/test_sprint_879_preview_cache.py` | `test_preview_cache.py` |
| `backend/tests/test_sprint_879_xlsx_no_disk.py` | `test_xlsx_no_disk.py` |
| `backend/tests/test_sprint_880_share_lifecycle.py` | `test_share_lifecycle.py` |
| `backend/tests/test_sprint_881_batched_queries.py` | `test_batched_queries.py` |
| `backend/tests/test_sprint_881_checkout_admission.py` | `test_checkout_admission.py` |
| `backend/tests/test_sprint_881_checkout_race_pg.py` | `test_checkout_race_pg.py` |
| `backend/tests/test_sprint_881_inactive_seats.py` | `test_inactive_seats.py` |
| `backend/tests/test_sprint_881_seat_limits.py` | `test_seat_limits.py` |
| `backend/tests/test_sprint_881_seat_lock_pg.py` | `test_seat_lock_pg.py` |
| `backend/tests/test_sprint_881_seats.py` | `test_included_seats_from_plan.py` |
| `backend/tests/test_sprint_881_trial_promo.py` | `test_trial_and_promo_once_per_account.py` |
| `backend/tests/test_sprint_888_logs_carry_no_upload_content.py` | `test_logs_carry_no_upload_content.py` |
| `backend/tests/test_sprint_888_payment_failure.py` | `test_payment_failure.py` |
| `backend/tests/test_sprint_888_plan_facts.py` | `test_plan_facts.py` |
| `backend/tests/test_sprint_889_book_to_tax_loss_year.py` | `test_book_to_tax_loss_year.py` |
| `backend/tests/test_sprint_889_ci_runs_every_e2e_spec.py` | `test_ci_runs_every_e2e_spec.py` |
| `backend/tests/test_sprint_889_frontend_fixtures_match_schemas.py` | `test_frontend_fixtures_match_schemas.py` |
| `backend/tests/test_sprint_890_event_loop_probes.py` | `test_event_loop_probes.py` |
| `backend/tests/test_sprint_890_frontend_wire_types.py` | `test_frontend_wire_types.py` |
| `backend/tests/test_sprint_890_lead_sheets_grouped_once.py` | `test_lead_sheets_grouped_once.py` |
| `backend/tests/test_sprint_890_multi_sheet_route.py` | `test_multi_sheet_route.py` |
| `backend/tests/test_sprint_890_promoted_tool_response_models.py` | `test_promoted_tool_response_models.py` |
| `backend/tests/test_sprint_890_response_required_keys.py` | `test_response_required_keys.py` |
| `backend/tests/test_sprint_890_tb_currency_conversion.py` | `test_tb_currency_conversion.py` |
| `backend/tests/test_sprint_890_tb_wire_format.py` | `test_tb_wire_format.py` |
| `backend/tests/test_sprint_890_upload_capabilities.py` | `test_upload_capabilities.py` |
| `backend/tests/test_sprint_891_entry_docs.py` | `test_entry_docs.py` |
| `backend/tests/test_sprint_891_plan_file.py` | `test_plan_file_single_source.py` |
| `backend/tests/test_sprint_891_tool_catalog.py` | `test_tool_catalog.py` |
| `backend/tests/test_sprint_892_excel_reads.py` | `test_excel_reads.py` |
| `backend/tests/test_sprint_893_preflight_sweep.py` | `test_unused_preview_released_after_ttl.py` |
| `backend/tests/test_sprint_898_methodology_rest.py` | `test_memo_and_going_concern_wording.py` |
| `backend/tests/test_sprint_900_upload_responses_validate.py` | `test_upload_responses_validate.py` |
| `backend/tests/test_sprint_914_auth_leftovers.py` | `test_reauth_limits_and_session_chain.py` |
| `backend/tests/test_sprint_916_account_number_column.py` | `test_account_number_column.py` |
| `backend/tests/test_sprint_918_ambiguous_deposits.py` | `test_ambiguous_deposits.py` |
| `backend/tests/test_sprint_919_stale_refresh_token.py` | `test_stale_refresh_token.py` |
| `backend/tests/test_sprint_920_client_archive.py` | `test_client_archive.py` |
| `backend/tests/test_sprint_921_code_name_followups.py` | `test_account_code_and_name_columns.py` |
| `backend/tests/test_sprint_970_dunning_and_dedup.py` | `test_dunning_cancel_and_tb_dedup.py` |
| `backend/tests/test_sprint_986_no_sync_db_in_async.py` | `test_no_sync_db_in_async.py` |
| `backend/tests/test_sprint_986_session_scope_releases_auth_connection.py` | `test_session_scope_releases_auth_connection.py` |
| `backend/tests/test_sprint_987_duplicate_indexes.py` | `test_duplicate_indexes.py` |
| `backend/tests/test_sprint_989_sentry_pii_defaults.py` | `test_sentry_pii_defaults.py` |
| `frontend/src/__tests__/MultiPeriodSprint917.test.tsx` | `MultiPeriodDisplay.test.tsx` |
| `frontend/src/__tests__/Sprint890CheckedUploadResponse.test.ts` | `CheckedUploadResponse.test.ts` |
| `frontend/src/__tests__/Sprint890FailedSavesAndExports.test.ts` | `FailedSavesAndExports.test.ts` |
| `frontend/src/__tests__/Sprint891PlanFile.test.ts` | `PlanFile.test.ts` |
| `frontend/src/__tests__/Sprint891ToolCatalog.test.ts` | `ToolCatalog.test.ts` |
| `frontend/src/__tests__/Sprint919RenewOn401.test.ts` | `RenewSessionOn401.test.ts` |
| `frontend/src/__tests__/Sprint969Overlays.test.tsx` | `Overlays.test.tsx` |

</details>

3. **Tests run**

Every suite ran by itself with 2 workers. After each batch: backend, type check, lint, Jest and the production build.

| Check | Baseline | After the last batch |
|---|---|---|
| Backend, full | 17,292 passed, 9 skipped | 17,317 passed, 9 skipped (25 new tests) |
| Frontend type check and lint | Pass | Pass |
| Jest, full | 293 suites, 2,835 passed | 293 suites, 2,835 passed |
| Production build | Pass | Pass |
| Overnight agents' own tests (`scripts/overnight/tests`) | Not run | 77 passed |

- **One failure under load:** after the `frontend/src/app` batch, `test_building_a_large_tb_response_leaves_the_loop_free` failed. It is a timing test that allows 75% of the old path's stall, and it measured 77%. That batch changed only frontend comments. The test file then passed three times by itself, so I committed without repeating the full backend run. The test passed in every full run after that.
- **One failure I caused:** in the `.github` batch a rewrapped comment left the word "coverage" alone on a line of the gate manifest, and `test_ci_gate_manifest.py` read it as a job name. I fixed the comment, repeated all the suites, and committed after they passed.

## Needs the owner

Nothing blocks the next order. Two decisions can wait:

1. **Rename the test files?** Recommendation: yes, but after launch and in one commit of its own. It changes no behavior, and it would clash with any other open branch.
2. **Correct the gate manifest in `ci.yml`?** Recommendation: yes. Move `docker-image-boot` to the REQUIRED list, and add the four other "SHOULD BE REQUIRED" jobs to branch protection or say why not: `openapi-drift-check`, `accounting-policy`, `doc-consistency` and `report-standards`. Today a pull request can merge while any of those four is red.

## For the owner to read

- **Sprints 1170–1179** are used. The next free number is 1180.
- **GitHub:** I read the list of required checks on `main` once, to see whether two reminders I had removed from `ci.yml` were still open. Both are done. Nothing on GitHub was changed.
- **Pull request size:** about 1,900 files. The proof matters more than reading the diff; to spot-check, read one commit at a time.
