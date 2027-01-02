STATUS: done

1. **Order 37 · Prompt 36 · Closed-account data deleted on schedule** (`prompts/37-p36-closed-account-data-deleted-on-schedule.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `620d3db5`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 37 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 106 commits ahead of `origin/main` (earlier pre-launch orders and their records). This order adds 8 more.
   - **Gates:** Needs first: "Approved 2026-12-23. Ships in dry run; asks before deleting from a tamper-evident audit chain". The approval is recorded and the job ships in dry run, so nothing blocked the start. After: empty.
   - **Baseline:** `test_account_erasure.py`, `test_sprint896_erasure_firm_clients.py`, `test_sprint969_export_scope.py`, `test_sprint_880_share_lifecycle.py`, `test_backup_scripts.py`, `test_cleanup_scheduler.py`, `test_internal_admin.py`: **233 passed**.
   - **Commits I made** (one per item, plus one follow-up for 37B):
     - `8bd38b1d` Sprint 1060: the account records when it was terminated (pre-launch order 37, 37A)
     - `8a8bbca5` Sprint 1061: a superadmin can record, list and undo a termination (pre-launch order 37, 37B)
     - `0810d8b5` Sprint 1062: terminated accounts are erased on schedule, shipped in dry run (pre-launch order 37, 37C)
     - `7893ce99` Sprint 1063: a test proves erasure reaches every user-linked column (pre-launch order 37, 37D)
     - `5a7ea406` Sprint 1064: the backup maximum is proven by simulation (pre-launch order 37, 37E)
     - `2f352125` Sprint 1065: the deletion runbook describes the scheduled flow (pre-launch order 37, 37F)
     - `24b29e9f` Sprint 1061: the enum-label test follows labels added after the baseline (pre-launch order 37, 37B follow-up). The full-suite run found that `test_migration_baseline_sprint_901.py`'s static label check only modelled the baseline, so the two new `adminactiontype` labels failed it. Details under 37B.
     - The records commit (this report and `tasks/todo.md`).
   - The Terms, the Privacy Policy, the DPA, the trust and storage content and `docs/04-compliance/` were not touched. `accounting_policy.toml` was not touched. The guard justification and `account_erasure`'s docstring were not reworded.

2. **FINISH WITH**

**If anything exceeds 90 days:** **Measured from termination, a terminated account can stay in the R2 backups for about 92.5 days (29.5 days until the job erases it, plus 63 days in R2). That is over 90. Measured from the deletion itself, R2 keeps it for at most 63 days.**

**Where a user's data lives, and what erasure does to it**

| Place | What erasure does | Proven by |
| --- | --- | --- |
| `users` (row, `email`, `pending_email`, verification timestamps, `organization_id`) | deleted | `test_sprint1063…::test_erasure_leaves_nothing_pointing_at_the_account` (3 shapes) |
| `clients` | personal clients and every client of a firm the user owns: deleted. A client in a firm the user doesn't own passes to the firm owner (`user_id` reassigned) | `test_sprint1063…` (erasure + `test_the_members_firm_client_passes_to_the_firm_owner`), `test_sprint896_erasure_firm_clients.py` |
| `engagements`, `tool_runs`, `follow_up_items`, `analytical_expectations`, `uncorrected_misstatements`, `tool_activities` | deleted under the user's clients. Entries in someone else's engagement: erasure refused (`ERASURE_FOREIGN_ENTRIES` / `ERASURE_FOREIGN_ENGAGEMENTS`) | `test_sprint1063…`, `test_account_erasure.py` |
| `follow_up_item_comments`, `activity_logs`, `diagnostic_summaries`, `tool_sessions`, `refresh_tokens`, `email_verification_tokens`, `password_reset_tokens`, `team_activity_logs`, `organization_members`, `upload_usage_events`, `subscriptions`, `dunning_episodes` | deleted | `test_sprint1063…` |
| `export_shares` + R2 share objects | deleted (object first, then row, one share at a time) | `test_sprint1063…`, `test_account_erasure.py::TestPartialProviderCleanup`, `test_sprint1062…::test_partial_r2_failure_is_retried_and_completes_next_run` |
| Owned firm: `organizations`, `organization_invites`, `firm_branding` + S3 logo | deleted (refused while the firm has other members) | `test_sprint1063…` (firm-owner shape), `test_account_erasure.py` |
| `checkout_attempts`, `promo_redemptions` | deleted by the database's ON DELETE CASCADE only. The test database enforces foreign keys (SQLite `PRAGMA foreign_keys=ON`; the CI Postgres job too), and the rows are gone there, so no explicit delete was added | `test_sprint1063…::test_cascade_only_tables_are_emptied_in_the_test_database` |
| `_NULLABLE_USER_REFS` columns (`archived_by`, `updated_by`, `actual_captured_by`, `completed_by`, `assigned_to`, invite and member `invited_by`/`accepted_by`) | nulled, row kept | `test_sprint1063…` (rows survive, nothing points at the user) |
| `billing_events.user_id` | nulled, row kept (revenue history) | `test_sprint1063…`, `test_account_erasure.py` |
| `security_events.user_id` | nulled by ON DELETE SET NULL, row kept 365 days. Masked emails may appear in `details` | `test_sprint1063…` |
| `admin_audit_logs` | kept: append-only and protected. `target_user_id` is an integer with no FK. `admin_user_id` has an FK, but only superadmins act and erasure refuses superadmins | classified in `test_sprint1063…`; `test_account_erasure.py` refusal tests |
| `organization_invites.invitee_email` in a firm the user doesn't own | kept (left in place) | classified in `test_sprint1063…` |
| `waitlist_signups.email` | kept, not linked to an account | classified in `test_sprint1063…` |
| `preview_purge_requests.user_id` | expires on its own (erasure itself writes one, to purge previews) | classified in `test_sprint1063…` |
| `upload_dedup` (key embeds user ID and file hash) | expires on its own: 5-minute TTL, purged hourly | read in code (`routes/audit_pipeline.py`) |
| Redis (rate-limit windows, `ipfail:`, `bulkjob:`, `impersonation:revoked:`) | expires on its own (all keys have TTLs) | the prompt's trace. Not re-tested here |
| In-memory preview cache | purged by `request_purge` during erasure | existing code (Sprint 879d) |
| Stripe customer, invoices, payment methods | held by a third party. Erasure cancels a live subscription and deletes no Stripe record | `test_account_erasure.py::TestStripeLinkage` |
| Resend send logs, Sentry events, Render and Loki logs | held by third parties / their own retention | listed only |
| R2 backups | removed by retention within 63 days of the deletion (healthy daily backups) | `test_backup_scripts.py::test_a_deleted_record_leaves_r2_within_the_published_figure` |
| Neon history (PITR) | 7 days (`history_retention_seconds` = 604800, read live 2026-12-24) | read through the read-only Neon MCP, see 37E |

**The exact clock start**
- `terminated_at` is set, in UTC, when `POST /internal/admin/users/{id}/terminate` records the termination. That is the clock start. The same call sets `is_active=False` and revokes every session.
- The job erases an account once `terminated_at` is 29.5 days old. It runs hourly with up to 60 s jitter, so each account is erased between 29.5 days and about 29.54 days. The deadline is 30 days.
- Self-service deletion and the admin erase route are immediate. No clock.
- Every non-termination path leaves the account open on Free with `terminated_at` NULL and no clock: subscription cancellation, an unpaid/non-entitled update, dunning expiry, a dispute, admin force cancel, removal from a firm. Tested in `test_sprint1060_termination_columns.py`.
- **While `ACCOUNT_DELETION_JOB_MODE` is `dry_run` (the default) nothing is erased automatically.** The runbook makes the weekly hand erase the control until the job is switched on.

**The backup maximum**

| Store | From the deletion | From the termination |
| --- | --- | --- |
| R2 (`pg_dump`, 30 daily + 3 monthly) | **63 days** (worst case: a deletion just after the last backup of a 30-day month, e.g. 30 June, survives in that month's monthly copy until the 1 September backup) | **about 92.5 days** (29.5 + 63, plus at most an hour) |
| Neon history | 7 days (read live 2026-12-24) | about 36.5 days (29.5 + 7) |

Conditions: one healthy backup a day. Retention runs only after a successful backup and counts days that have a backup. While backups fail, nothing ages out, and both R2 figures grow by the length of the outage. The simulation confirms your reading exactly.

**For order 26**

True sentences today, with their conditions:
- "When you delete your account, your stored data is deleted immediately." (Self-service.)
- "When an account is terminated, access ends immediately." (The terminate route sets `is_active=False` and revokes all sessions. A token issued later also gets 403.)
- "Stored data of a terminated account is deleted within 30 days." **True only once the job is switched to `on`**, or while the weekly hand erase in the runbook is done. Today the job is in `dry_run`.
- "Deleted data is removed from our backups within 63 days of deletion" / "within 90 days of deletion". True with healthy daily backups.
- "Removed from backups within 90 days **of termination**" is **not** true today: up to about 92.5 days.

What it would take for "removed from backups within 90" to hold from termination. These come from the same simulation, with the "from termination" figure = 29.5 + R2 maximum:

| Retention | R2 max from deletion | From termination |
| --- | --- | --- |
| 30 daily + 3 monthly (today) | 63 days | ~92.5 days |
| **30 daily + 2 monthly** | 32 days | ~61.5 days |
| 30 daily + 1 monthly | 30 days | ~59.5 days |
| 45 daily + 1 monthly | 45 days | ~74.5 days |

**Recommendation:** have order 26 publish the clock from the *deletion*: "deleted within 30 days of termination; removed from backups within 90 days of deletion". That is true today with margin (63 days), keeps the 3-month restore depth, and leaves room for about four weeks of failed backups. If you want the sentence measured from termination, change `DEFAULT_KEEP_MONTHLY` (and the workflow input default) to 2. That gives about 61.5 days, but restore depth drops from about three months to two. `test_backup_scripts.py` would then need `R2_MAX_DAYS_AFTER_DELETION = 32`. Either way, "within 30 days" needs the job switched on.

**Item table**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 37A termination record | **fixed** | `backend/models.py` (`TerminationReason`, `User.terminated_at`, `User.termination_reason`), migration `c1060a7e5d21_user_terminated_at_sprint_1060.py` | `tests/test_sprint1060_termination_columns.py` (10) |
| 37B terminate / list / reinstate | **fixed** | `services/account_termination.py` (new), `routes/internal_admin.py`, `schemas/admin_customer_schemas.py`, `admin_audit_model.py` (`ACCOUNT_TERMINATED`, `ACCOUNT_REINSTATED`), migration `c1061b4f8e30_termination_admin_actions_sprint_1061.py`, `scripts/openapi-snapshot.json`, `tests/test_migration_baseline_sprint_901.py` (follow-up) | `tests/test_sprint1061_terminate_route.py` (15) |
| 37C scheduled job | **fixed** (ships in `dry_run`) | `cleanup_scheduler.py`, `config.py`, `services/account_erasure.py` (event detail only), `shared/parser_metrics.py`, `backend/scripts/purge_terminated_accounts.py` (new), `backend/scripts/README.md`, `backend/.env.example`, `docs/ops/ENVIRONMENT_VARIABLES.md`, `tasks/ceo-actions.md` (6b) | `tests/test_sprint1062_account_deletion_job.py` (29) |
| 37D every-table test | **fixed** (test only; no treatment changed; cascade gap not reproduced) | none outside the test | `tests/test_sprint1063_erasure_reaches_every_table.py` (8) |
| 37E backup maximum | **fixed** (proof + doc; retention unchanged) | `docs/runbooks/backup-restore.md` | 2 tests in `tests/test_backup_scripts.py` |
| 37F runbook | **fixed** | `docs/runbooks/account-deletion.md` | none (no runbook guard exists; the docs guards pass) |

**How each gap was confirmed before changing anything**
- **37A:** the test file failed at collection (`TerminationReason` and the columns did not exist). The lead was accurate: no column recorded the end of an account, and outside dev scripts no code sets `is_active=False`.
- **37B:** with the new code set aside, the route tests failed: 404 on all three routes (14 failed; only the unknown-user 404 test passed). `erase_user` and `force_cancel` matched the description.
- **37C:** the test file failed at import (`purge_terminated_accounts` did not exist). `_run_cleanup_job`, `_EXPECTED_INTERVALS` and `purge_expired_export_shares` matched the description.
- **37D:** the new test passed against the existing code. Every treatment in your map is confirmed. The cascade-only tables are emptied in the test database, so there was nothing to fix. A scratch table with `owner_user_id` and `contact_email` made the walk fail ("decide what erasure does with: …").
- **37E:** the simulation gave exactly 63 days, at 30 June / 30 November backups.
- **37F:** the runbook said "no job deletes anything" and described a hand erase only.

**37B details**
- **Terminate:**
  - It checks `check_erasable` and then the live-subscription rule before recording anything. A 409 carries `{"code", "message"}`, using the erasure codes or `TERMINATION_LIVE_SUBSCRIPTION`.
  - "Live" means a subscription row with a `stripe_subscription_id` whose status isn't canceled. That is the same case erasure would try to cancel.
  - A second terminate returns 200 with `changed: false` and writes no audit entry.
  - Sessions end through `services.auth.sessions.revoke_all_user_sessions`: `sessions_revoked_at` is set and refresh tokens are revoked. That is what "revoke all sessions" does.
  - The audit entry stores `{"reason": <code>}` with `target_user_id`.
- **List:** user ID, `terminated_at`, `due_at` (+30 days) and reason, oldest first.
- **Reinstate:** clears both columns, sets `is_active=True` and writes an audit entry. Reinstating an open account changes nothing.
- **Login of a terminated account:** login **issues tokens**, and the next authenticated request answers **403 "User account is deactivated"**. `authenticate_user` doesn't check `is_active`. Pinned by `TestLoginOfATerminatedAccount` and not changed.
- **Follow-up `24b29e9f`:**
  - `test_migration_baseline_sprint_901.py::test_migration_labels_equal_the_labels_the_orm_binds` built the expected labels from the baseline plus the label fix only, so the two new labels failed it. Mine are the first labels added after the baseline.
  - Later revisions now declare `ADDED_ENUM_LABELS`, which the test applies in chain order. `test_the_label_fix_is_needed_against_the_baseline` subtracts them.
  - The Postgres test `test_productions_path_reaches_the_same_labels` downgrades to the baseline and expects the baseline's labels. So the downgrade can't be a no-op like Sprint 844's. On PostgreSQL it rebuilds `adminactiontype` without the two labels, and refuses while an audit entry uses one.
  - **The PostgreSQL-only migration tests are skipped locally (no `TEST_DATABASE_URL`). That downgrade path is unverified until the CI `backend-tests-postgres` job runs it.**

**37C details**
- **Selection:**
  - `terminated_at <= now − 29 days 12 hours`, oldest first.
  - Keyset batches of 20.
  - No new erasure starts after 300 s, half the scheduler lock's 600 s TTL; what is left waits for the next hour.
  - Each account goes through `erase_account`.
- **Errors:** `ErasureBlocked` and `ErasureProviderError` are counted by code and the run carries on.
- **Log:** one line, `account_deletion: mode=… due=… erased=… would_erase=… failed=… errors=CODE=n overdue=… oldest_seconds=… budget_exhausted=…`. It is at ERROR when an account is past 30 days or anything failed, at INFO otherwise.
- **Security event:** `erase_account(…, scheduled_termination_at=…)` makes its existing `account_erased` event read `Account erased; source=scheduled termination; erased_user_id=N; terminated_at=YYYY-MM-DD`. Other callers' messages are unchanged.
- **Gauge:** `paciolus_terminated_account_oldest_seconds`, the age of the oldest terminated account still present, 0 when none.
- **Scheduling:** in `_EXPECTED_INTERVALS` (1 h); scheduler job id `account_deletion`, hourly.
- **Sentry cron monitor:** `account-deletion-hourly`, interval 1 h, margin 180 min, max runtime 30 min. It checks in when `SENTRY_DSN` is set, with `error` when anything failed or is overdue.
- **Modes:**
  - `off` returns before taking the lock.
  - `dry_run` runs `check_erasable` only. A test compares every table in the metadata before and after, and asserts R2 delete and Stripe are never called.
  - An unknown value stops startup.
  - `on` is set nowhere, and a test scans `.env.example`, `render.yaml`, `config.py` and the runbook for it.

3. **Tests run**
- Baseline (7 files named in the prompt + scheduler + admin): 233 passed.
- New files: 1060 (10), 1061 (15), 1062 (29), 1063 (8), plus 2 in `test_backup_scripts.py` (107 passed in that file).
- Related suites after each item:
  - admin, rate-limit and CSRF coverage;
  - erasure, share lifecycle and metrics;
  - migration parity, destructive-migration guard, baseline labels;
  - doc consistency guard (`ALL CHECKS PASSED`), `check_state_docs.py` (passed), `test_state_docs_check.py` (16).
  - All green.
- **Full backend suite** (`pytest -n 2`, after `24b29e9f`): **16207 passed, 9 skipped, 3 failed** in 31.5 min. The 3 failures are environmental, not from this order:
  - The failing tests are `test_sprint_879_xlsx_no_disk.py::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async.py` (two tests). Each parses every `*.py` under `backend/`.
  - The files they choke on are in `backend/_pytest_tmp/`, an ignored temp directory a test run left on 2026-04-23. Its copies of `shared/entitlements.py` (from the guard tests that 29A replaced) are not valid Python.
  - Those are the only unparseable files in the tree. With the directory set aside, the two files pass: 33 passed.
  - I put the directory back and didn't delete it, because I didn't create it. Deleting `backend/_pytest_tmp/` clears these failures on this PC. CI never has it.
- The first full run (with `-x`) stopped at the migration-label failure fixed in `24b29e9f`: 1 failed, 6936 passed.
- OpenAPI: snapshot regenerated (268 lines added, no other drift); `check_openapi_drift.py`: no drift.
- Frontend: not run. No frontend file changed.

## Needs the owner

These don't stop the work. The job ships in `dry_run` and nothing is switched on. They have to be answered before anyone switches it on, or for order 26.

1. **Does the 2026-10-24 approval cover erasure after a termination the user didn't ask for?** The approval covers erasing `activity_logs`, `diagnostic_summaries`, `tool_runs`, `follow_up_items` and their comments "on the user's own request". The question is terms violation and nonpayment.
   - **Recommendation: yes, extend it explicitly, and then switch the job on.**
   - The Terms already promise deletion within 30 days of *any* termination, so keeping these rows would break a published promise.
   - The rows are the user's own records. The HMAC chain is per user, so erasing one user's rows doesn't break anyone else's chain.
   - The one exception is pre-Sprint-845 rows that link across users. There are no customers and no production data from that era that belongs to a customer, so it is theoretical today.
   - When you approve, someone should update the guard justification and `account_erasure`'s docstring to name terminations as well. Then set `ACCOUNT_DELETION_JOB_MODE=on` on Render (`tasks/ceo-actions.md` 6b).
   - If you'd rather not extend it: keep the job in `dry_run` and keep the weekly hand erase. The same erasure code runs either way, so the hand erase raises the same question.
2. **Accounts that never verify their email.** No cleanup exists today; only the tokens expire.
   - **Recommendation: erase an account that is still unverified 30 days after sign-up**, through the same job and `erase_account`, with a reminder email at day 23.
   - Such an account can hold no paid data, and verification gates the tools. Keeping it holds an unconfirmed email for no purpose.
   - A small sprint; it needs a wording line in the Privacy Policy (order 26 or later).
3. **Should a firm owner's termination terminate the firm's members?** Today it can't happen silently: terminate answers 409 `ERASURE_ORG_HAS_MEMBERS` while the firm has other members.
   - **Recommendation: no automatic cascade.** Members are separate customers with their own Terms relationship and their own work.
   - Keep the 409. Transfer ownership, or remove the members (which drops them to Free, open, with no clock). Then terminate the owner.
   - Terminate a member only if they are also in breach.
4. **Metadata-test findings with no obvious treatment:** none. Everything it found has a treatment (see "For the owner to read").

## For the owner to read

- **What the metadata walk found beyond your map.** All of it is already handled; nothing changed.
  - `analytical_expectations.actual_captured_by`, `organization_members.invited_by_user_id` and `follow_up_item_comments.archived_by` are nulled (they are in `_NULLABLE_USER_REFS`). Your map summarised them.
  - `users.email_verification_sent_at` and `users.email_verified_at` match the `*email*` rule. They are timestamps, deleted with the row.
  - `admin_audit_logs.admin_user_id` has a real FK to `users.id`. It is kept, and is safe only because erasure refuses superadmins.
  - `engagements.created_by`, `analytical_expectations.created_by` and `uncorrected_misstatements.created_by` are deleted inside the user's scope and refused outside it.
  - `upload_dedup.dedup_key` embeds the user ID and a file hash. 5-minute TTL, purged hourly.
- **Neon PITR window:**
  - `NEON_API_KEY` and `NEON_PROJECT_ID` are not in this environment, so `verify_backup_integrity.py --only neon_pitr_window` was not run.
  - I read the project through the read-only Neon MCP instead: `history_retention_seconds: 604800` (7 days) on 2026-12-24. That matches the recorded figure.
  - Treat it as verified by a live read, not by the script.
- **Noticed and left alone:**
  - The security logger line that `log_secure_operation` writes for a scheduled `account_erased` event includes `erased_user_id`, because the persisted event carries it as asked. The job's own log line has no ID.
  - `POST /internal/admin/users/{id}/erase` still answers 409 with a plain string detail. Terminate and self-service delete answer with `{code, message}`.
  - The admin audit-log page's filter list (`frontend/src/app/internal/admin/audit-log/page.tsx`) has no `account_erased`, `account_terminated` or `account_reinstated` entries.
  - There is no admin UI for terminate, list or reinstate. The runbook uses `curl`.
  - The customer search still lists active users only, so terminated accounts drop out of it. They appear in the new terminations list.
  - Reinstate restores access, not the plan: the account comes back on whatever tier it has (normally Free).
  - Login of a terminated account issues tokens that then get 403, rather than refusing at sign-in.
  - In `dry_run`, an account left past 30 days logs at ERROR every hour. That is intended as the alarm.
  - The runbook's `API=` line still points at `paciolus-api.onrender.com`, with the existing comment about `api.paciolus.com`.
- **What is not committed:** nothing. The working tree is clean after the records commit.
