STATUS: done

- **Order:** 34 · Three safeguard decisions (`prompts/34-p33-three-safeguard-decisions.txt`)
- **Branch:** `prelaunch-queue` (working tree clean at start; no upstream branch on origin, so "matches origin" means: 71 commits ahead of `origin/main`, all earlier pre-launch orders, none pushed)
- **HEAD before:** `f63aaf1b` (fix: records — pre-launch order 33 (Sprint 1032, 3049d474) done; report added)
- **HEAD after:** the records commit that adds this report (on top of `bf65bee2`)
- **Commits:**
  - `163a693b` Sprint 1033: team dashboard routes require a verified email (pre-launch order 34, 34A)
  - `67065a89` Sprint 1034: account data export pinned open to unverified accounts (pre-launch order 34, 34B)
  - `bf65bee2` Sprint 1035: command palette beacons carry the search length, not the search (pre-launch order 34, 34C)
  - records commit: this report + `tasks/todo.md`

Commits ahead of `origin/main` before this run (not pushed): `e3ef639c` … `f63aaf1b`, the 71 commits for orders 2–33 already listed in earlier reports.

## FINISH WITH

| Item | Outcome | Files changed | Tests added or changed |
| --- | --- | --- | --- |
| 34A Team dashboard routes require a verified email | Fixed. A test showed that an unverified Professional owner got 200 from all four routes. | `backend/routes/admin_dashboard.py` | Added `backend/tests/test_sprint1033_admin_dashboard_verified.py` (an unverified owner gets 403 `EMAIL_NOT_VERIFIED` and a verified owner gets 200, on each of the 4 routes, using real tokens and no auth overrides). Changed `test_sprint1000_safeguards.py` (removed the exemption). Changed `test_admin_dashboard_api.py` (the `override_admin`, `override_member` and `override_free` fixtures now also override `require_verified_user`). Changed `test_sprint819_route_snapshots.py` (`test_admin_activity_csv_unchanged` now overrides `require_verified_user`; the snapshot is unchanged). |
| 34B Account data export stays open to unverified accounts | Pinned. Behaviour is unchanged. The route already did what the decision asks. The new test fails (403 instead of 200) when the dependency is switched to `require_verified_user`. I checked this and then reverted the switch. | `backend/routes/auth_routes.py` (comment only) | Added `TestAccountExportOpenToUnverified::test_unverified_account_can_download_its_own_data` to `test_sprint1000_safeguards.py` (real token for an unverified account: 200, `application/json`, `attachment; filename="paciolus-account-export.json"`, and only that account's user row and client, with a second account's client present in the DB). The `_EXEMPT` reason now names the decision and this test. |
| 34C Palette beacons carry the length, not the text | Fixed. A test showed that both beacons sent the typed text. | `frontend/src/components/shared/CommandPalette/GlobalCommandPalette.tsx` | Added `frontend/src/__tests__/GlobalCommandPalette.test.tsx` (3 tests: `palette_select` sends `{command, query_length}` with no `query`; `palette_empty_search` sends `{query_length}` with no `query`; the typed string appears in no beacon; under 3 characters sends no empty-search beacon). |

For 34A, order 32 had **not** changed `/admin/team-activity` or `/admin/export-activity-csv` to answer "not available". Its report stopped on that question. Both routes still return their old 200 answers to a verified owner, and they now refuse an unverified account first. The tier-gate list `APP_EXEMPT` in `test_post_audit_2026_04_20_batch2.py` is untouched.

### Export walk exemption table after 34A

| Route | Reason |
| --- | --- |
| `GET /auth/account/export` | data-subject access: an account may download its own data before verifying (owner decision 2026-12-23; pinned by test_unverified_account_can_download_its_own_data) |
| `GET /templates/{tool}.xlsx` | blank public input template, no account data |
| `GET /templates/{tool}.csv` | blank public input template, no account data |
| `GET /export-sharing/{token}` | shared-link download: the share token (and passcode) is the credential |
| `POST /export-sharing/{token}/download` | shared-link download with passcode: the token is the credential |

### trackEvent call sites (after 34C)

There are 15 call sites. The prompt's count of 16 most likely also counted the `trackEvent` definition in `utils/telemetry.ts`. No call site was removed by earlier orders: the last change to any of them was Sprint 950–955.

| # | File | Event | Properties | Typed text? |
| --- | --- | --- | --- | --- |
| 1 | `app/(marketing)/page.tsx` | `hero_cta_click` | `cta` (`'start_trial'` / `'see_tools'` constants) | No |
| 2 | `app/(marketing)/pricing/page.tsx` | `view_pricing_page` | none | No |
| 3 | `app/(marketing)/pricing/page.tsx` | `toggle_billing_interval` | `interval` (toggle value) | No |
| 4 | `components/pricing/PricingCard.tsx` | `click_plan_cta` | `plan` (tier name), `interval` | No |
| 5 | `GlobalCommandPalette.tsx` | `palette_select` (tier-blocked) | `command` (command id), `blocked: 'tier'` | No |
| 6 | `GlobalCommandPalette.tsx` | `palette_select` (unverified) | `command`, `blocked: 'unverified'` | No |
| 7 | `GlobalCommandPalette.tsx` | `palette_select` | `command`, `query_length` (was `query`) | No (was yes) |
| 8 | `GlobalCommandPalette.tsx` | `palette_dismiss` | `query_length` | No |
| 9 | `GlobalCommandPalette.tsx` | `palette_empty_search` | `query_length` (was `query`) | No (was yes) |
| 10 | `components/shared/FeatureGate.tsx` | `view_feature_gate` | `feature` (prop identifier), `tier` | No |
| 11 | `components/shared/FeatureGate.tsx` | `click_upgrade_from_feature_gate` | `feature`, `tier` | No |
| 12 | `components/shared/UpgradeGate.tsx` | `view_upgrade_gate` | `tool` (tool name prop), `tier` | No |
| 13 | `components/shared/UpgradeGate.tsx` | `click_upgrade_from_gate` | `tool`, `tier` | No |
| 14 | `contexts/CommandPaletteContext.tsx` | `palette_open` | `source: 'keyboard'` | No |
| 15 | `contexts/CommandPaletteContext.tsx` | `palette_open` | `source` (caller-supplied source label or `'unknown'`) | No |

Other senders: only `utils/telemetry.ts` calls `navigator.sendBeacon` or posts to `/api/telemetry`. It sends `{event, properties, timestamp}`, and only when `NEXT_PUBLIC_ANALYTICS_WRITE_KEY` is set. Nothing else in `frontend/src` uses `sendBeacon`, `keepalive` or `/api/telemetry`. The word "telemetry" in `apiClient` refers to its in-memory cache hit/miss counters, which make no network call.

### Related problems noticed and left alone

- When analytics is off and `NODE_ENV === 'development'`, `trackEvent` logs the event and its properties with `console.debug`. This happens only on a local machine, and since 34C it carries no typed text anyway.
- An unverified owner who opens the Admin Dashboard page (`/settings/admin-dashboard`) now sees the API's verification message ("Email verification required. Please check your inbox…") in the page's error box. There is no redirect to `/verification-pending`. The message is accurate, and the site-wide `VerificationBanner` already prompts verification. I didn't change the page.
- Order 32's open question still stands: whether `/admin/team-activity` and `/admin/export-activity-csv` should answer 501.

### Needs my decision (from the prompt)

Nothing new.

## Tests run

- Item tests before each fix: 34A failed 4 of 8 (unverified got 200). 34C failed 2 of 3 (`query` sent). 34B passed, and failed as expected with the dependency temporarily tightened.
- Backend, targeted (`-n 2`): admin dashboard, safeguards, route snapshots, batch2, entitlement checks: 158 passed + 1 snapshot fixed → 11/11. Safeguards + account erasure: 39 passed. Doc consistency, wire types, storage claims: 87 passed. `scripts/check_openapi_drift.py`: no drift.
- Backend, full suite (`pytest -n 2`): **15,899 passed, 3 failed, 9 skipped** (24 min). The 3 failures are the same local-environment ones that earlier reports (orders 1–33) recorded. They are `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async::test_no_async_function_does_session_work_in_its_own_body` / `test_allowlist_entries_still_exist`. Each is a `SyntaxError` from parsing stale fixture copies of `shared/entitlements.py` under the git-ignored `backend/_pytest_tmp/`, which dates from April 2026. I re-ran them alone and got the same cause. They are unrelated to this change, and I didn't delete the directory.
- Frontend, full Jest (`--maxWorkers=2`): 283 suites, 2,734 tests passed.
- Frontend `npm run build`: passed.

## Needs the owner

Nothing.

## For the owner to read

- The exemption table and the trackEvent list are above.
- Order 38 (Team Dashboard that matches its API) lists 34 under "After". That condition is now met once this report is committed.
