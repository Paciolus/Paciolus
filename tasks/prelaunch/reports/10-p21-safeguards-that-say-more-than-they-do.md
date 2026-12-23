STATUS: done

1. **Order 10 · Prompt 21 · Safeguards that say more than they do** (`prompts/10-p21-safeguards-that-say-more-than-they-do.txt`). Run 2026-12-22/23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `ffd01e7c`. The working tree was clean at the start. The branch has no upstream on origin (never pushed), so "matches origin" doesn't apply. It was 19 commits ahead of `origin/main`, all from earlier pre-launch orders (`e3ef639c` … `ffd01e7c`; the order 9 report lists them, plus `ffd01e7c` fix: records — pre-launch order 9 done).
   - Commits I made:
     - `67d16d5d` Sprint 1000: safeguards say what the code does (retention zero refused, verified email on every export, no-op decorator removed, telemetry stub described as one)
     - The next commit adds this report and ticks the queue row in `tasks/todo.md` (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **How each problem was confirmed before the change** (by name and snippet; line numbers had moved):
   - 21A: `retention_cleanup.py` read `RETENTION_DAYS = int(_load_optional("RETENTION_DAYS", "365"))` with no check. Both cleanup functions compute `cutoff = datetime.now(UTC) - timedelta(days=RETENTION_DAYS)` and set `archived_at`/`archive_reason` on rows with `timestamp < cutoff`. With 0, the cutoff is now, so every row is archived. `cleanup_scheduler._job_retention_cleanup` runs the same function. `.env.example` said "deleted at startup … Set to 0 to disable cleanup." The new test (zero refuses to start) failed before the fix.
   - 21B: `export_convergence_csv` declared `Depends(require_current_user)`. `check_export_access` also uses `require_current_user`. The four sibling engagement exports declare `require_verified_user`. `engagements.py` includes the sub-router with no dependencies. The route walk confirmed it was the only report export without `require_verified_user`. The new test (unverified account, real access token) got 200 before the fix.
   - 21C: `enforce_zero_storage` only awaited the wrapped function. `git grep` for both names across the tracked tree (code, tests, scripts, docs) found only the definitions in `backend/security_utils.py` and the prompt file. A second, recursive filesystem grep that included untracked files ran past its time limit and was stopped. The `git grep` result covers everything in the repository.
   - 21D: the route header claimed "NO financial data is ever accepted" and "events are logged server-side (production)". The handler validates types and sizes only and returns 200 with no forwarding or logging. `telemetry.ts` said "Future: send to analytics endpoint / For now, beacon to a simple endpoint if configured". `ANALYTICS_WRITE_KEY` in `backend/config.py` has no reader (left alone, as the prompt asked).

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| **21A · Retention zero** | **Fixed.** `config.py` has `parse_retention_days` and `RETENTION_DAYS`, validated when configuration loads. Zero, a negative value or a non-integer calls `_hard_fail` (exit 1) with the reason, e.g. "RETENTION_DAYS=0 would archive every activity log and diagnostic summary (records older than RETENTION_DAYS are archived). Zero does not disable cleanup. Use a positive number of days (default 365)." `retention_cleanup.py` imports the validated value. `.env.example`: "Records older than RETENTION_DAYS are archived." / "Default 365. Zero and negative values are rejected." | `backend/config.py`, `backend/retention_cleanup.py`, `backend/.env.example` | `TestRetentionDaysAtStartup` (6, in a subprocess): 0, -1, -365 refuse to start and name RETENTION_DAYS; "one year" refuses; unset loads 365; 30 loads 30 (config and cleanup agree). `TestParseRetentionDays` (3): parser cases; cleanup reads config's value; example wording. Existing `test_retention_cleanup.py` and `test_audit_immutability.py` pass unchanged. |
| **21B · Verified email on exports** | **Fixed.** The convergence CSV export declares `require_verified_user`. Other exports that accept an unverified account are listed below. I changed none of them. | `backend/routes/engagements_exports.py`; tests `test_engagements_exports_api.py`, `test_sprint885_convergence_csv.py` (they now override `require_verified_user`; the unused `override_current` fixture removed) | `TestConvergenceExportRequiresVerifiedEmail` (2, real tokens, no auth overrides): unverified gets 403 `EMAIL_NOT_VERIFIED`; verified gets the CSV. `TestEveryExportRequiresVerifiedEmail` (3): walks every API route whose path contains export/download, ends in .csv/.xlsx/.pdf/.zip, or depends on `check_export_access` (65 method+path pairs); fails if any lacks `require_verified_user` in its dependency tree, except six named exemptions with reasons; fails if an exemption no longer exists; guards that the walk finds at least 50. |
| **21C · No-op decorator** | **Fixed.** `enforce_zero_storage` and `ZeroStorageViolation` deleted, with the now-unused `Callable`/`wraps` imports. Nothing else in `security_utils.py` changed. | `backend/security_utils.py` | `test_no_op_zero_storage_decorator_removed` (1) |
| **21D · Telemetry header** | **Fixed (comments only).** Header: "Accepts telemetry beacons, validates their shape and returns an acknowledgement. No downstream analytics delivery is configured." It also says beacons are sent only when `NEXT_PUBLIC_ANALYTICS_WRITE_KEY` is set. The financial-data and logging claims are removed. `telemetry.ts` note: "Beacon to /api/telemetry, which validates the shape and acknowledges it. No downstream analytics delivery is configured." No allowlist, no provider, beacon kept. | `frontend/src/app/api/telemetry/route.ts`, `frontend/src/utils/telemetry.ts` | None (comment-only change; the prompt names no test) |

**21A: places in the repository that set RETENTION_DAYS to 0.** None. I searched every tracked file (`git grep RETENTION_DAYS`). The repository has no `render.yaml` or other hosting config, `docker-compose.yml` doesn't set it, and the Dockerfiles, runbooks and `docs/ops/ENVIRONMENT_VARIABLES.md` don't mention it. The only setting lines are `# RETENTION_DAYS=365` (commented out) in `backend/.env.example` and in the local, git-ignored `backend/.env.test`. That file still has the old "Set to 0 to disable cleanup" comment. It's untracked, so I left it. Other mentions are descriptive (`docs/archive/SECURITY_HARDENING_SUMMARY.md` says "deletes … default 365", which is outdated archive text; `frontend/src/content/storage-statement.ts` comment; `tasks/archive`). You're checking the live value. **If Render has `RETENTION_DAYS=0` or a negative value, the next deploy of this commit will refuse to start**, and Render will keep the old image (see the "verify deploys" memory). Remove the variable or set it to a positive number before deploying.

**21B: every export and download route, with the user dependency it declares** (from the live FastAPI app via `tests/helpers/route_inventory.api_routes`, dependency tree walked):

| Method · Path | Handler | User dependencies |
| --- | --- | --- |
| POST /export/pdf, /export/excel, /export/leadsheets, /export/financial-statements, /export/csv/trial-balance, /export/csv/anomalies, /export/csv/preflight-issues, /export/csv/population-profile, /export/csv/expense-category-analytics, /export/csv/accrual-completeness | `routes.export_diagnostics` | `check_export_access` + `require_verified_user` |
| POST /export/csv/je-testing, ap-testing, payroll-testing, revenue-testing, ar-aging, fixed-assets, inventory, three-way-match, sampling-selection | `routes.export_testing` | `check_export_access` + `require_verified_user` |
| POST /export/{je-testing, ap-testing, payroll-testing, three-way-match, revenue-testing, ar-aging, fixed-asset, inventory, bank-rec, multi-period, currency-conversion, sampling-design, preflight, population-profile, expense-category, accrual-completeness, sampling-evaluation, flux-expectations}-memo | `routes.export_memos` | `check_export_access` + `require_verified_user` |
| POST /export/csv/movements | `routes.multi_period` | `check_export_access` + `require_verified_user` |
| POST /export/csv/bank-rec | `routes.bank_reconciliation` | `check_export_access` + `require_verified_user` |
| POST /audit/loan-amortization/export.csv, .xlsx, .pdf | `routes.loan_amortization` | `check_export_access` + `require_verified_user` |
| POST /audit/cash-flow-projector/export.csv, /audit/book-to-tax/export.csv, /audit/depreciation/export.csv, /audit/lease-accounting/export.csv, /audit/form-1099/export.csv, /audit/account-risk-heatmap/export.csv, /audit/sod/analyze.csv, /audit/w2-reconciliation/export.csv, /audit/intercompany-elimination/export.csv | each tool's route module | `check_export_access` + `require_verified_user` |
| POST /engagements/{id}/export/anomaly-summary, /package, /analytical-expectations, /sum-schedule | `routes.engagements_exports` | `check_export_access` + `require_verified_user` |
| POST /engagements/{id}/export/convergence-csv | `routes.engagements_exports` | **was** `check_export_access` + `require_current_user` → **now** + `require_verified_user` |
| POST /audit/preview-pdf | `routes.audit_preview` | `require_verified_user` |
| POST /export-sharing/create · DELETE /export-sharing/{token} · GET /export-sharing/ | `routes.export_sharing` | `require_verified_user` |
| **GET /auth/account/export** | `routes.auth_routes.export_account_data` | **`require_current_user` only** (unverified accepted) |
| **GET /admin/export-activity-csv** | `routes.admin_dashboard.export_activity_csv` | **`require_current_user` only** (unverified accepted); the handler checks org owner/admin role via `_get_admin_org` |
| GET /export-sharing/{token} · POST /export-sharing/{token}/download | `routes.export_sharing` | none: the share token (and passcode) is the credential |
| GET /templates/{tool}.xlsx · GET /templates/{tool}.csv | `routes.input_templates` | none: blank public input templates |

Those last six are the test's named exemptions. **Two of them accept an unverified signed-in account**, and I did not change them:
- `GET /auth/account/export`: the account's own data as JSON (GDPR Art. 15/20). It isn't a report. **Recommendation: keep it open to unverified accounts.** A person who registered and never verified still has a right to their data, and the route returns only the caller's own records.
- `GET /admin/export-activity-csv`: the organization's team-activity log (dates, member names/emails, actions, tool names). **Recommendation: require a verified user.** It's org data shown to an owner/admin, and the other admin dashboard routes have the same `require_current_user` pattern, so they'd likely change together (a separate small sprint). Reaching it unverified needs an org owner/admin account, and joining an org already needs a verified address (Sprint 872), so the exposure is narrow.

**21D: every `trackEvent` call site, with the event and the properties it sends.** Beacons are sent only when `NEXT_PUBLIC_ANALYTICS_WRITE_KEY` is set at build time. I can't see Vercel's environment from here. The endpoint discards them either way.

| Call site | Event | Properties |
| --- | --- | --- |
| `app/(marketing)/page.tsx:56` (`trackCta`, used at :69, :72) | `hero_cta_click` | `cta`: `'start_trial'` or `'see_tools'` (constants) |
| `app/(marketing)/pricing/page.tsx:59` | `view_pricing_page` | none |
| `app/(marketing)/pricing/page.tsx:81` | `toggle_billing_interval` | `interval`: the selected interval |
| `components/pricing/PricingCard.tsx:45` | `click_plan_cta` | `plan`: tier name, `interval` |
| `components/shared/FeatureGate.tsx:82` | `view_feature_gate` | `feature`, `tier` |
| `components/shared/FeatureGate.tsx:110` | `click_upgrade_from_feature_gate` | `feature`, `tier` |
| `components/shared/UpgradeGate.tsx:52` | `view_upgrade_gate` | `tool`: tool name, `tier` |
| `components/shared/UpgradeGate.tsx:71` | `click_upgrade_from_gate` | `tool`, `tier` |
| `contexts/CommandPaletteContext.tsx:115` | `palette_open` | `source: 'keyboard'` |
| `contexts/CommandPaletteContext.tsx:130` | `palette_open` | `source`: caller-supplied or `'unknown'` |
| `components/shared/CommandPalette/GlobalCommandPalette.tsx:116` | `palette_select` | `command`: command id, `blocked: 'tier'` |
| `GlobalCommandPalette.tsx:123` | `palette_select` | `command`, `blocked: 'unverified'` |
| **`GlobalCommandPalette.tsx:128`** | `palette_select` | `command`, **`query`: the text the user typed** |
| `GlobalCommandPalette.tsx:141` | `palette_dismiss` | `query_length` (a number) |
| **`GlobalCommandPalette.tsx:164`** | `palette_empty_search` | **`query`: the text the user typed** (3+ characters, no match) |

Everything except the two `query` properties is a constant, an id, a plan or tier name, or a number. **The two `query` properties carry free text from a signed-in user's command palette.** Someone could type a client name, an account name or an amount there. Today nothing is delivered anywhere. It matters if analytics is ever connected. **Recommendation: replace `query` with `query_length`** (as `palette_dismiss` already does) before any provider is connected. It's a two-line change. I didn't make it, because the prompt said to list the call sites, not to change them.

3. **Tests**
- New: `backend/tests/test_sprint1000_safeguards.py`: **15 passed**. Before the fix: 11 failed, 4 passed. The 4 were: the non-integer case (the old `int(...)` in `retention_cleanup` already crashed on it), the verified-account CSV, the walk's count guard and the stale-exemption check.
- Targeted: the new file plus `test_engagements_exports_api`, `test_convergence`, `test_firm_owned_records`, `test_sprint819_route_snapshots`, `test_sprint885_convergence_csv`, `test_retention_cleanup`, `test_audit_immutability`, `test_env_mode_allowlist`, `test_db_fixtures`: **179 passed** (3 Sprint 885 convergence tests failed on the first run because they overrode only `require_current_user`; I updated them to also override `require_verified_user`).
- Full backend suite (`pytest -n 6`, run before the commit with the final code): **14,019 passed, 4 failed, 9 skipped** (order 9 recorded 14,005 passed; 15 tests are new here, and the net difference is +14). Three failures are the known local-environment ones orders 1–9 recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2 (they trip on the local, git-ignored `backend/_pytest_tmp/`). The fourth, `test_shell_support::test_the_probe_returns_a_bash_that_actually_runs`, failed because bash exited 0xC000012D (out of commit memory) while jest, the Next build and pytest ran at the same time. It passes on its own: **5 / 5**.
- `check_openapi_drift.py`: no drift (224 paths). `ruff check` and `ruff format`: clean (also run by the pre-commit hook). `mypy` on the three changed modules: no errors on changed lines (the errors it reports are on unchanged lines 258 of `config.py` and 516/520 of `security_utils.py`).
- Frontend: `tsc --noEmit` clean; `eslint` clean on both changed files; full `npm test`: **2,646 / 2,646** (274 suites), run by me and again by the pre-commit hook; `npm run build`: passed.
- `check_state_docs.py`: passed.
- Data handling: no new data flow and nothing new stored. 21A makes a bad setting refuse to start instead of archiving every record. 21B narrows access.

## Needs the owner

Nothing stopped the work. Three decisions are open (recommendations above; none blocks the next prompt):
1. `GET /admin/export-activity-csv` accepts an unverified signed-in owner/admin. Recommendation: require a verified user (with the rest of the admin dashboard routes).
2. `GET /auth/account/export` accepts an unverified account. Recommendation: keep it that way (data-subject access).
3. The command palette's `palette_select` and `palette_empty_search` beacons carry the typed search text. Recommendation: send `query_length` instead, before any analytics is connected.

Before deploying this commit: confirm the live `RETENTION_DAYS` on Render is unset or positive. Zero or a negative value now stops the service at startup.

## For the owner to read

- `backend/config.py` still loads `ANALYTICS_WRITE_KEY`, which nothing reads. `docs/ops/ENVIRONMENT_VARIABLES.md` and `docs/runbooks/backup-restore.md` list it, and the first describes it and `NEXT_PUBLIC_ANALYTICS_WRITE_KEY` as an "analytics pipeline write key". Left alone (the prompt said not to touch analytics). Order 12 (operations documents) may cover it.
- `trackEvent`'s docstring in `telemetry.ts` still says "production integration requires NEXT_PUBLIC_ANALYTICS_WRITE_KEY". That's true of the beacon, but the wording implies a delivery that doesn't exist. I only changed the note the prompt named.
- `check_export_access` (and the other `check_*_access` entitlement dependencies in `shared/entitlement_checks.py`) depend on `require_current_user`. Each export route adds `require_verified_user` itself, and the new route walk now enforces that. Moving verification into `check_export_access` would be a broader change. I didn't make it.
- `docs/archive/SECURITY_HARDENING_SUMMARY.md` says retention cleanup "deletes" records. It's an archived document and is outdated: rows are archived. Left alone.
- The local, untracked `backend/.env.test` still says "Set to 0 to disable cleanup". It's git-ignored, so I left it. A copy made from it with zero would now refuse to start, which is the intended behaviour.
- The other admin dashboard routes (`/admin/overview`, `/admin/team-activity`, `/admin/usage-by-member`) also declare `require_current_user`. They aren't exports, so the walk doesn't cover them.
