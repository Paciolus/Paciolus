STATUS: done

1. **Order 30 · Prompt 28 · Unused code, removed in stages** (`prompts/30-p28-unused-code-removed-in-stages.txt`). Run 2026-12-29/30, unattended.
   - **Branch:** `prelaunch-queue-4`, nothing pushed. **HEAD before:** `c1888f1c`. **HEAD after:** `62082f52`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. At the start the branch was one commit ahead of `origin/main` (`c1888f1c`, "fix: orders 30 and 31 leave the hero files alone and number sprints from 1150").
   - **Commits:**

| Commit | Subject |
|---|---|
| `8a59fe51` | Sprint 1150: commented-out blocks removed (pre-launch order 30, stage 1) |
| `99a8820a` | Sprint 1151: standalone unused declarations removed (pre-launch order 30, stage 2) |
| `79ad711d` | Sprint 1152: unused test helpers removed (pre-launch order 30, stage 3) |
| `b80617e0` | Sprint 1153: disconnected frontend modules removed (pre-launch order 30, stage 4) |
| `e2495d89` | Sprint 1154: format and seat tests use the live checks (pre-launch order 30, stage 5 row 1) |
| `73b2e93e` | Sprint 1155: after-hours tests read the live time parser (pre-launch order 30, stage 5 row 2) |
| `d4b278c0` | Sprint 1156: vendor tests use the live similarity check (pre-launch order 30, stage 5 row 3) |
| `85ac49d9` | Sprint 1157: checkout tests call open_checkout_session (pre-launch order 30, stage 5 row 4) |
| `64854d04` | Sprint 1158: email tests cover real configuration and sending (pre-launch order 30, stage 5 row 5) |
| `b92192fb` | Sprint 1159: dashboard icon data removed (pre-launch order 30, stage 5 row 6) |
| `62082f52` | Sprint 1160: unused configuration removed (pre-launch order 30, stage 6) |

   - **Why it started:** order 50's report still says `needs-owner`, but `tasks/todo.md` records your decision (stay on ESLint 9). Order 13 has not run; the prompt's owner note accepts that.

2. **FINISH WITH**

### Result

Every listed item is gone, and no listed item turned out to be in use. About 2,290 lines were removed and 540 added, most of the added lines being tests. Nothing a customer can reach changed: the API snapshot is identical, and the two test engines I edited are recorded as "no logic change". None of the listed items was in the hero-video files, so nothing there was held back.

Lines below are `added / removed` from Git, including the one-line `tasks/todo.md` update in each commit.

### Stage 1: disabled blocks

| | |
|---|---|
| Removed | The commented-out ReactDOM warning filter in `frontend/jest.setup.js`; the commented-out Redis and PostgreSQL services and their volumes in `docker-compose.yml` |
| Kept | Nothing. No setup guide tells developers to uncomment the services |
| Tests moved | None |
| Backend passed, before → after | 17,217 → 17,217 |
| Jest passed, before → after | 2,828 → 2,828 |
| Lines | 1 / 72 |

### Stage 2: standalone unused declarations

| | |
|---|---|
| Removed, backend | `_PAST_DUE_STATUSES`, `format_percentage`, `format_ratio`, `validate_production_secrets`, `RiskFactorResponse`, `ClearResponse`, `_BCRYPT_ROUNDS`, `_BCRYPT_MAX_BYTES`, `is_multi_sheet_file`, `render_csv`, `_AMBER`, `_NON_MONETARY_KEYWORDS`, `DISPLAY_PRECISION`, `validate_risk_tier_coverage` |
| Removed, scripts | `_AnyDict`, `summarize_metric` |
| Removed, frontend | `FeatureErrorBoundary`, `hasIcon`, `resetUploadCapabilitiesForTests`, `outcomeToLegacyPair` |
| Kept | `INTERNAL_PRECISION` and the bcrypt verification path, as the prompt says |
| Tests added | 3. `config.py` already refuses to start in production with a blank or short JWT key, or on SQLite (which is also what a missing `DATABASE_URL` becomes), but I found no test of it. `test_env_mode_allowlist.py` now has them |
| Backend passed | 17,217 → 17,220 |
| Jest passed | 2,828 → 2,828 |
| Lines | 25 / 241 |

- The API snapshot didn't change at all: the two removed response classes were never in it.
- The first full run had 3 failures, all in the design-token lint. Removing `FeatureErrorBoundary` left two old contrast findings in that file instead of three, and the lint requires its recorded number to drop. I lowered it with the lint's own script. Its tests then passed, and so did the next full run.

### Stage 3: unused test infrastructure

| | |
|---|---|
| Removed, backend | `test_dialect`, `override_auth_b` (two files), `mixed_numbers_csv`, `override_auth_unverified`, the local `small_balanced_csv`, `override_auth` (two files), the `extract_pdf_text` fixture, `anomaly_framework/fixtures/meridian_loader.py`, `get_generator`, `assert_returns_dict_with`, `_apply_patches`, `_COMMON_PATCHES`, `_balanced_tb`, `_renamed`, `_SentryCapture`, `_patch_bucket` |
| Removed, frontend | `sampleAuditResult`, `test-utils/motionAssertions.ts` |
| Kept | `db_engine`, both `user_b` fixtures, `_extract_pdf_text`, `_FakeR2`, the QA CSV inputs and the other `small_balanced_csv`, as the prompt says |
| Already done | The Solo bulk-upload test. Order 29 (Sprint 1058) added it: `test_bulk_upload_api.py` checks the 501 answer for a Solo and an Enterprise account |
| Tests moved | None; 17,229 tests collected before and after |
| Backend passed | 17,220 → 17,220 |
| Jest passed | 2,828 → 2,828 |
| Lines | 2 / 327 |

### Stage 4: disconnected frontend modules

| | |
|---|---|
| Removed | `components/comparison/index.ts`, `components/comparison/ComparisonTable.tsx`, `types/priorPeriod.ts`, `types/index.ts`, `components/ui/motionClient.tsx`, `data/demoData.ts`; the comment in `lib/motion.ts` that named `motionClient` |
| Kept | Every type module the barrel re-exported, except `priorPeriod.ts`; the live comparison in `components/multiPeriod/` |
| Tests moved | None |
| Backend passed | 17,220 → 17,220 |
| Jest passed | 2,828 → 2,828 |
| Lines | 2 / 1,004 |

**Smoke test:** I ran a local production build against a local backend with a throwaway database, in Edge. `/demo` rendered. On `/tools/multi-period`, a signed-in user uploaded two trial balances and got the right comparison (+20% on each account). There were no page errors, and nothing contacted a host outside this PC.

### Stage 5: tests moved to the live code

| Row | Removed | Tests now use | Test change | Lines |
|---|---|---|---|---|
| 1 | `check_format_access`, `check_seat_limit` | `enforce_format_access`, `check_seat_limit_for_org` | −4 | 85 / 235 |
| 2 | `_extract_hour`, `_extract_hour_uncached` | `_extract_time` and the after-hours test itself | +3 | 191 / 101 |
| 3 | `_vendor_similarity` | `_vendor_similarity_at_least` and a real match | +6 | 44 / 18 |
| 4 | `create_checkout_session` | `open_checkout_session` | 0 | 83 / 107 |
| 5 | `get_service_status` | A real send with the configured sender and key; an empty key sends nothing | +1 | 27 / 17 |
| 6 | `dashboard_icon` (18 entries), its generated field, `DashboardToolIconKey`, `components/dashboard/ToolIcon.tsx` | The rendered dashboard, compared with the tool registry | −1 backend, +2 Jest | 75 / 140 |

- **Backend passed:** 17,220 → 17,225. **Jest passed:** 2,828 → 2,830.
- **Kept:** `check_activity_log_access`, `check_diagnostic_limit`, and the separate `ToolIcon` in `engagement/ToolStatusGrid.tsx`.
- **Row 1:** two more references than the review listed, in `test_pricing_launch_validation.py` and in comments of two other files. They are updated too.
- **Row 2:** the test file was also reformatted by the commit hook, which accounts for much of its line count.
- **Row 4:** exactly the 74 references the review counted. Attempt identifier, expiry, idempotency, rollback and promo codes stay covered by `test_sprint1137_stripe_wire_contract.py`, `test_sprint_881_checkout_admission.py` and `test_checkout_saga.py`.

### Stage 6: configuration

| | |
|---|---|
| Removed | `psutil>=5.9.0` in `requirements-dev.txt` (`requirements.txt` has `>=7.0.0`); `PRICING_V2_ENABLED`; the stale note in `routes/billing.py`; the module-level coupon ID loads in `config.py` |
| Kept | The coupon environment variable names, now described in a comment; `billing/price_config.py` reads them |
| Tests moved | The two schema checks are now `test_checkout_request_accepts_promo_code` and `test_checkout_request_accepts_seat_count` |
| Backend passed | 17,225 → 17,224 |
| Jest passed | 2,830 → 2,830 |
| Lines | 12 / 40 |

| Named check | Result |
|---|---|
| Cold dependency install (new environment, no cache) | Installed; `pip check` found no broken requirements; psutil 7.2.2 |
| Production image build | Built; booted on Python 3.15.3; `/health/live` answered after about 12 seconds |
| Dependency audit | No known vulnerabilities in 72 packages, with CI's one existing exception (CVE-2026-137940, pillow) |
| Application startup (from the cold install) | Healthy; `/upload/capabilities` answers |
| Format capability tests, with the checkout tests | 1,347 passed, 1 skipped |

### Every test removed or replaced on purpose

| File | Removed | Replaced by |
|---|---|---|
| `test_entitlement_checks_unit.py` | 8 `check_format_access` tests (Professional any format; Free csv, xlsx; Free blocked from ods; Solo pdf, iif, ods; soft mode) | The same 8 cases on `enforce_format_access` |
| `test_entitlement_checks_unit.py` | 6 `check_seat_limit` tests: `test_solo_tier_skipped`, `test_free_tier_skipped`, `test_professional_no_subscription_skipped`, `test_professional_valid_subscription_passes`, `test_professional_negative_additional_seats_soft_mode_does_not_raise`, `test_professional_no_org_skips_seat_check` | 2 tests of the live check. In all six the user had no organization, so they only covered the old helper's shortcut |
| `test_pricing_integration.py` | `test_check_seat_limit_contract` | `test_check_seat_limit_for_org_contract` |
| `test_pricing_launch_validation.py` | `test_check_format_access_returns_a_usable_dependency` | `test_enforce_format_access_contract` |
| `test_je_tier2.py` | The 9 `_extract_hour` tests | The same 9 inputs on `_extract_time`, plus 3 tests of the after-hours test |
| `test_three_way_match.py` | The `_vendor_similarity` tests | Tests of the live function and a real match |
| `test_resend_sender.py` | `test_get_service_status_names_resend` | 2 tests of configuration and sending |
| `test_sprint_891_tool_catalog.py` | `test_dashboard_icons_exist` | 2 tests in `DashboardPage.test.tsx` |
| `test_pricing_integration.py` | `test_pricing_always_enabled` | Nothing: `test_pricing_launch_validation.py` builds the same request |

3. **Tests run**

| Point | Backend, full (2 workers) | Jest, full | Type check, lint | Production build |
|---|---|---|---|---|
| Baseline | 17,217 passed, 9 skipped | 293 suites, 2,828 passed | Pass | Pass |
| After stage 1 | 17,217 passed, 9 skipped | 2,828 passed | Not run: no `src` file changed | Not run |
| After stage 2 | 17,217 passed, 3 failed, 9 skipped; the 3 passed after the fix described above | 2,828 passed | Pass (lint on the edited files) | Not run |
| After stage 3 | 17,220 passed, 9 skipped | 2,828 passed | Pass | Not run |
| After stage 4 | 17,220 passed, 9 skipped | 2,828 passed | Pass | Pass |
| After stage 5 | 17,225 passed, 9 skipped | 2,830 passed | Pass | Pass |
| After stage 6 | 17,224 passed, 9 skipped | 2,830 passed | Not run: no frontend file changed | Not run |

   Also passed: API snapshot check, state-document check, and mypy (222 errors, limit 1,011) after stage 2. In stage 5 the full suites ran once after row 6; each row had its own focused tests before and after its deletion.

## Needs the owner

Nothing

## For the owner to read

### LIST, DON'T DELETE: what refers to each file

| File | What refers to it |
|---|---|
| `PaciolusLogo.jpg` (root) | Nothing. `frontend/public/` has a copy, which nothing refers to either |
| `PaciolusLogo_DarkBG.png` (root) | No code. The app uses the copies in `backend/assets/` (memo PDFs) and `frontend/public/` (site header, footer, contact email). `docs/02-technical/ARCHITECTURE.md:249` lists the file name in a folder tree |
| `PaciolusLogo_LightBG.png` (root) | No code. The app uses the copies in `backend/assets/` (memo PDFs) and `frontend/public/` (page icons, profile menu) |
| `images/TILO.jpeg`, `images/TILO_enhanced.png` | Nothing |
| `frontend/public/screenshots/je-memo-proof-summary.png`, `tb-flagged-accounts.png`, `tb-upload-columns.png` | Only old task records. The site uses the files with the same names in `frontend/public/marketing/` |

**Recommendation:** all eight can be deleted. The three screenshots are publicly reachable at their own addresses, so check first that nobody has linked to them.

### Other unused code I noticed (nothing deleted)

These names appear once in the code, scripts and tests: where they are defined.

- **Worth a look first:** `PAYROLL_SUSPICIOUS_KEYWORDS` in `backend/services/audit/payroll_testing/analysis.py`. It is a list of words such as "terminated" and "contractor" with weights, and no payroll test reads it. Decide whether a test was meant to use it before deleting it.
- **Backend:** `DEFAULT_STATEMENT_WEIGHTS` (`practice_settings.py`); in `shared/`: `KNOWN_TOOLS` (`activity_summary.py`), `reset_all_for_tests` (`bulk_job_store.py`, parked bulk upload), `SOURCE_MANUAL` (`expectation_capture.py`), `csv_lists_every_entry` (`high_severity_detail.py`), `_QUOTE` (`json_response_builder.py`), `CLAIMED_ORIGINS` (`materiality_resolver.py`), `BulkUploadStartResponse` (`organization_schemas.py`, parked), `enforce_tool_row_limit` (`row_limits.py`; the limits are enforced by other functions there).
- **Frontend, `types/`:** `SUPPORTED_FILE_TYPES` (`batch.ts`, parked); `parseClientPreferences`, `stringifyClientPreferences` (`client.ts`); the risk-tier and severity color and label maps in `fixedAssetTesting.ts` and `inventoryTesting.ts` (three each); `getLeadSheetColors` (`leadSheet.ts`); `MAPPING_STORAGE_KEY` (`mapping.ts`); eight helpers and lists in `metrics.ts`; `FREQUENCY_LABELS`, `DEFAULT_WEIGHTED_MATERIALITY` (`settings.ts`).
- **Frontend, elsewhere:** `TESTING_TOOL_COUNT` (`content/tool-ledger.ts`); `FLOW_STAGES`, `accentClasses` (`content/trust.ts`); `personas`, `featureOptions`, `teamOptions`, `getRecommendedTier`, `calculateSeatCost`, `getSeatCalculatorDescription` (`domain/pricing.ts`); `peekPendingPlanSelection` (`lib/authFlowState.ts`); `marketingFadeUpAt`, `marketingFadeUpSoft` (`lib/motion.ts`); `CHART_SHADOWS` (`utils/chartTheme.ts`); five `ANALYSIS_*` constants (`utils/constants.ts`).

This was a quick name search, not a full review. Repeat the search before deleting any of them. The two unused billing gauges are on your LEAVE ALONE list.

### Documents that are now a little out of date

- `features/status.json` ("docker-deployment") still mentions optional PostgreSQL services.
- `docs/02-technical/DEPLOYMENT_ARCHITECTURE.md` §6.2 shows an older compose file of its own. The document is already marked partly outdated.
- `docs/runbooks/billing-launch.md` and `pricing-rollback.md` still name `PRICING_V2_ENABLED`. Both are already marked superseded.

### A mistake I made

During stage 1 I tried to rehearse later stages in a copy of the repository. Making the copy failed, a folder change failed with it, and four rehearsal commits landed on this branch without running the commit hooks. Nothing was pushed. I checked that they held only my own edits, removed them with `git reset`, and restored the stage 1 work. The backend run that was in progress was not valid, so I repeated it in full. The commits (`ca3a8eff`, `ca1551cb`, `a64075c9`, `c7e5fb83`) remain only in Git's local history log and expire on their own. Every commit in the table above went through the hooks. The rule is in `tasks/lessons.md`.

### On this PC

- I started Docker Desktop for the image check and stopped it afterwards. The first build was stopped by a memory guard I had set (0.28 GB free); a build with a lower memory cap worked. I removed the image, container and builder I created. Your images and volumes are untouched.
- The commit hook also reformatted a few lines in `backend/format_utils.py` and `backend/shared/response_schemas.py`, with no change in behavior.
