STATUS: done

# Order 32 · 31 · Settings and features with no effect, hidden

- **Prompt file:** `prompts/32-p31-unused-settings-and-parked-features-hidden.txt`
- **Branch:** `prelaunch-queue`. The branch has no copy on origin, so there is nothing to compare it with there.
- **Two sessions:**
  - **First session (2026-12-23).** Started clean at `7be17d2d`, 64 commits ahead of `origin/main` (orders 2–25, unpushed as expected). Did 32A–32E up to the API-route step. Stopped there, because tests depended on the routes' current answers and the prompt says to ask in that case. That report was committed as a record in `89e5c5c2`.
  - **Second session (2026-12-24),** after your yes on the routes. Started clean at `21955e60`. Other orders (26, 34–37, 39 and 25's follow-up) had landed in between, as expected. Order 34's verified-email requirement on the admin routes is kept. This session did the route step, 32F and 32G.
- **HEAD before:** `7be17d2d` (first session) / `21955e60` (second session)
- **HEAD after:** `3f1478d3` (last work commit), followed by the records commit that holds this report and the `tasks/todo.md` update.
- **Commits made:**
  - `8f8cc920` Sprint 1028: weighted-materiality editor hidden; the stored value is kept (pre-launch order 32, 32A)
  - `c1b9e842` Sprint 1029: engagement risk dashboard engine and memo labelled parked (pre-launch order 32, 32C)
  - `e5e6fcc4` Sprint 1030: adjusting-entry engine labelled parked (pre-launch order 32, 32D)
  - `5a77e834` Sprint 1031: team activity history off the Team Dashboard and the pricing page (pre-launch order 32, 32E part 1)
  - `6f87e4c8` Sprint 1071: team activity routes answer 501 after the access checks (pre-launch order 32, 32E part 2)
  - `3f1478d3` Sprint 1072: intercompany counterparty mappings labelled parked; the sources page stops offering one (pre-launch order 32, 32F)
  - (records) `fix: records — pre-launch order 32 …`: this report and `tasks/todo.md`

## FINISH WITH

| Item | Outcome | Files changed | Tests added or changed |
| --- | --- | --- | --- |
| 32A: weighted-materiality editor | done (Sprint 1028) | `frontend/src/components/settings/MaterialitySection.tsx`, `frontend/src/app/settings/practice/page.tsx`, `frontend/src/app/settings/page.tsx`, `frontend/src/components/sensitivity/WeightedMaterialityEditor.tsx` (label), `backend/practice_settings.py` (label) | added `backend/tests/test_sprint1028_weighted_materiality_hidden.py` (2); changed `PracticeSettingsPage.test.tsx`, `practiceSettingsSaveRejected.test.tsx` |
| 32B: customer surfaces | done (table below; no code of its own) | — | — |
| 32C: engagement dashboard report | done: label only (Sprint 1029) | `backend/engagement_dashboard_engine.py`, `backend/engagement_dashboard_memo.py` | none |
| 32D: adjusting entries | done (Sprint 1030) | `backend/adjusting_entries.py` (label), `frontend/src/content/disclaimers.ts` (comment) | none |
| 32E: team activity history | done (Sprints 1031 + 1071) | `frontend/src/app/settings/admin-dashboard/page.tsx`, `frontend/src/app/settings/page.tsx`, `frontend/src/domain/pricing.ts`, `frontend/src/hooks/useAdminDashboard.ts` (labels), `backend/team_activity_model.py` (label), `backend/routes/admin_dashboard.py`, `backend/shared/organization_schemas.py` (label), `scripts/openapi-snapshot.json`, `backend/tests/snapshots/sprint819/route_admin_activity_csv.json.gz` | added `AdminDashboardPage.test.tsx` (3), 1 test in `PricingPage.test.tsx`, `TestTeamActivityParked` in `test_admin_dashboard_api.py` (5); changed `Sprint891PlanFile.test.ts`, 4 success tests in `test_admin_dashboard_api.py`, `test_sprint1033_admin_dashboard_verified.py`, `test_sprint819_route_snapshots.py` |
| 32F: intercompany counterparty mappings | done (Sprint 1072) | `frontend/src/content/methodology-sources.ts`, `backend/shared/intercompany_resolver.py` (label), `backend/engagement_model.py` (label comment) | none: no test pins the rule text |
| 32G: answers about the clean-up prompts | done (answers below; nothing in `tasks/prelaunch/` edited) | — | — |

### 32A

The finding was accurate. `routes/settings.py` updates `weighted_materiality` only when the key is present, and a new backend test proves it: a stored non-default config survives a PUT of the page's full body without the key, on the response and on read-back.

- Removed: the "Weighted Materiality by Account Type" block (heading, "scrutiny" paragraph, editor) from the practice settings page; the page's state, load and save key; the "Weighted thresholds" bullet on the settings hub.
- Kept exactly as before: the schema field and its validation, the OpenAPI snapshot, `practice_settings.py` logic, `frontend/src/types/settings.ts`, the editor component and its own test file (passes unchanged), and any stored value.
- Labels: the parked line opens the `WeightedMaterialityEditor` and `WeightedMaterialityConfig` docstrings.
- Searched for other text saying the weights affect results: the frontend, tool guides, sources page and `docs/07-user-facing`. Nothing else found; the other "weighted" hits are keyword and severity weights.
- Test changes:
  - `PracticeSettingsPage.test.tsx`: "shows weighted materiality editor" became "does not show the weighted materiality editor or its heading". Added "does not send weighted_materiality when saving, even when one is stored".
  - `practiceSettingsSaveRejected.test.tsx`: the save body is now asserted to contain no `weighted_materiality`.

### 32C / 32D

- **32C:** no route, `main.py` or shared module imports either module; there is nothing in the OpenAPI snapshot and no frontend caller. The trial balance "Risk Dashboard" is untouched.
- **32D:** no route imports `adjusting_entries`, and there is no `/audit/adjustments` operation. `INDEPENDENCE_NOTE` is shown only on the intercompany tool (`DisclaimerBox independence`) and in `FinancialStatementsPreview`, and no adjusting-entries screen exists. So the comment now reads "Intercompany eliminations, book-to-tax, financial statements." The SUM "Passed AJE" source and the "Adjustment Posted" disposition are unchanged.

### 32E

Confirmed: nothing outside tests writes a `TeamActivityLog` row.

- **Team Dashboard:**
  - Removed: the Team Activity section (filters, table, Export CSV) and the "Active (30d)" and "Top Tool" cards.
  - Kept: Total Members, Uploads (30d) and Usage by Member.
  - The page no longer calls the team-activity routes. The subtitle is now "Monitor team usage."
- **Settings hub card:** removed "Tool adoption" and "Activity export".
- **Pricing:** the Professional feature now reads "Admin dashboard"; the "Activity Logs" row is gone; the FAQ answer says "an admin dashboard".
- **Routes (your yes, 2026-12-24):** `GET /admin/team-activity` and `GET /admin/export-activity-csv` now answer **501**, the bulk-upload way: `status_code=501` and `responses={501: {"description": TEAM_ACTIVITY_NOT_AVAILABLE}}` on the decorator, and `HTTPException(501, TEAM_ACTIVITY_NOT_AVAILABLE)`.
  - Message: "Team activity history is not available yet." It reaches the client as `{"code": "HTTP_501", "message": …, "detail": …}`.
  - Order of answers, each one tested:
    - 401 with no session;
    - 403 `EMAIL_NOT_VERIFIED` (order 34's `require_verified_user`, kept);
    - 422 for an invalid `days`;
    - `_get_admin_org` (entitlement 403, role 403, no-organization 404);
    - then 501.
  - Hide, don't delete: the query and CSV code moved unchanged into `_team_activity_rows` and `_team_activity_csv`, each labelled parked. A new test calls them directly, so the kept code stays exercised.
  - `TeamActivityEntryResponse` is kept and labelled. It drops out of the OpenAPI snapshot because no route declares it any more. Nothing in the frontend or scripts referenced it.
- **OpenAPI snapshot regenerated.** The only differences are the two operations (200 replaced by 501, new descriptions) and the removed `TeamActivityEntryResponse` schema. `check_openapi_drift.py`: no drift.
- **Labels:** `team_activity_model.py` docstring; comments above `_team_activity_rows` and `_team_activity_csv`; the hook's `fetchTeamActivity` and `exportActivityCsv`; `TeamActivityEntryResponse`.
- **Unchanged:** the `activity_logs` entitlement, `plans.generated.ts`, and the `/admin/overview` response shape.
- **Test changes:**
  - `test_admin_dashboard_api.py`: `test_team_activity_success` → `test_team_activity_not_available`, `test_team_activity_with_filters` → `…_not_available`, `test_export_csv_success` → `test_export_csv_not_available` (and no `text/csv`), `test_export_csv_with_days_filter` → `…_not_available`. All four expect 501 and the message.
  - New in `test_admin_dashboard_api.py`: 401 and Free-tier 403 come before the 501 for both routes, and the kept helpers still read the log and write the CSV.
  - `test_sprint1033_admin_dashboard_verified.py` (order 34): `test_verified_owner_gets_200` → `test_verified_owner_gets_through`. It expects 501 for the two parked routes and 200 for the other two. The unverified-owner test is unchanged and still passes (403 `EMAIL_NOT_VERIFIED` on all four routes).
  - `test_sprint819_route_snapshots.py::test_admin_activity_csv_unchanged`: the snapshot is regenerated and now pins the 501 response. A comment says why.
  - `Sprint891PlanFile.test.ts`: `row('Activity Logs')` is now expected to be `undefined`.
  - `test_post_audit_2026_04_20_batch2.py` keeps its exemption for `/admin/export-activity-csv`. Its reason (behind `check_admin_dashboard_access`) is still true.

### 32F

Confirmed:
- No route or request schema writes `Engagement.intercompany_counterparties`, and it isn't in the OpenAPI snapshot.
- Nothing outside tests calls `resolve_counterparty_mapping`.
- `audit/pipeline.py` calls `detect_intercompany_imbalances()` with no mapping (lines 231 and 722).

What changed:
- The sources-page rule "Intercompany imbalance (single TB)" now reads: "Intercompany receivable and payable accounts within one trial balance are paired by counterparty (parsed from the account name) and flagged when they do not offset. HIGH when material, otherwise MEDIUM."
- Labels: the first line of the `intercompany_resolver.py` docstring, and a comment above the `engagement_model.py` column.
- Unchanged: the column, the resolver, the parameter and their tests (`test_intercompany_layered_detection.py` passes).
- No test pins the rule text: `test_methodology_sources.py` and `SourcesPage.test.tsx` both pass unchanged.
- The Intercompany Elimination tool's "Counterparty entity" column is untouched.

## Surface table (32B)

| Feature | Surface | What a customer sees or can do there | What I did |
| --- | --- | --- | --- |
| All four | API docs (`backend/main.py`) | `docs_url`, `redoc_url` and `openapi_url` are `None` when `ENV_MODE == "production"`. Confirmed | Nothing needed |
| All four | Command palette (`lib/commandRegistry.ts`), `app/sitemap.ts`, `frontend/public` | No entry for any of the four. Confirmed | Nothing needed |
| Engagement dashboard report | Routes, OpenAPI, frontend, user guide | Nothing | Label only (32C) |
| Adjusting entries | Routes / OpenAPI | Nothing | Label (32D) |
| Adjusting entries | `/data-handling` via `policies.generated.ts` (DATA_HANDLING_ARCHITECTURE.md v3.2 note) | "adjusting entries are saved without their accounts and amounts" | Listed; wording below |
| Adjusting entries | `disclaimers.ts` `INDEPENDENCE_NOTE` comment | Not shown | Corrected (32D) |
| Adjusting entries | `docs/02-technical/API_REFERENCE_GENERATED.md` (10 `/audit/adjustments` mentions), `docs/02-technical/ARCHITECTURE.md:412` (`adjustments.py`) | Not customer-facing | Listed only (both confirmed) |
| Team activity history | Team Dashboard page | Empty table, empty CSV, 0 active members, no top tool | Removed (32E) |
| Team activity history | Settings hub Team Dashboard card | "Tool adoption", "Activity export" | Removed (32E). The 23 December pass missed this |
| Team activity history | Pricing: Professional feature, comparison row, **FAQ answer** | "Admin dashboard & activity logs", "Activity Logs", "admin dashboard with activity logs" | Removed or reworded (32E). The FAQ was missed on 23 December |
| Team activity history | `GET /admin/team-activity`, `GET /admin/export-activity-csv` | API only: an empty list and a header-only CSV | Now 501 after the access checks (32E) |
| Team activity history | `content/storage-statement.ts:87` (WE_KEEP; home, pricing, trust, about, approach, login, register) | "For firms: members, invitations, team activity (tool used and a hash of the file name) and the logo …" | Listed; wording below |
| Team activity history | `FeatureGate.tsx` `activity_logs: 'Activity Logs'` | Shown only by a `FeatureGate feature="activity_logs"`; none exists | Left alone |
| Intercompany mappings | `methodology-sources.ts` (sources page) | "from a mapping you supply, else parsed from the account name" | Corrected (32F) |
| Intercompany mappings | `privacy/page.tsx:167`, `terms/page.tsx:374`, `storage-statement.ts:78`, DATA_HANDLING_ARCHITECTURE.md:46, SECURITY_POLICY.md:35 (the last two via `policies.generated.ts`), `docs/07-user-facing/USER_GUIDE.md:1134` | Stored-data lists name "intercompany (account) mappings" | Listed; wording below. The user guide line was missed on 23 December |
| Weighted materiality | Practice settings page, settings hub | Editor, "Weighted thresholds" | Removed (32A) |

Not these features, so left alone: the TB Risk Dashboard; SUM "Passed AJE" and "Adjustment Posted"; the personal activity history / Activity Logs table (`ActivityLog`); the Intercompany Elimination tool's "Counterparty entity" column.

## Policy and legal passages with proposed wording

Not edited. These are for order 26 (published facts). Line numbers are as of the second session, after order 26's own edits.

**32D. DATA_HANDLING_ARCHITECTURE.md, v3.2 version note (line 8):**
- Now: "v3.2, 2026-11-20: checked against the code — flagged account names are saved with engagement tool runs, not every summary; adjusting entries are saved without their accounts and amounts; the currency tool's rate rows named as the one upload kept; Render Key Value's security counters listed."
- Proposed: in the next version, drop the clause. "…not every summary; the currency tool's rate rows named as the one upload kept; Render Key Value's security counters listed."
- Why: no screen or route creates adjusting entries.

**32E. `storage-statement.ts:87`:**
- Now: "For firms: members, invitations, team activity (tool used and a hash of the file name) and the logo and header and footer text used on PDF memos"
- Proposed: "For firms: members, invitations and the logo and header and footer text used on PDF memos"
- Does a test tie it to the zero-storage disclosure? **No.**
  - `test_zero_storage_disclosure.py` reads only DATA_HANDLING_ARCHITECTURE.md §2.2, for tables with Numeric, `account` or `amount` columns. `team_activity_logs` has none of those.
  - `ApproachPage.test.tsx` renders every `WE_KEEP` item verbatim from the array, so it follows the text.
  - `test_storage_claims.py` bans retired phrases only.
- Caution: the table and its retention delete still exist. If recording comes back, the line comes back with it.

**32F. "intercompany mappings" in stored-data lists.** Proposed: drop it from each, since nothing can write the column:
- `privacy/page.tsx:167`: "Materiality, follow-up notes, analytical expectations (expected and actual values), uncorrected misstatements (account, debit or credit, amount)"
- `terms/page.tsx:374`: "Anything you enter in an engagement, including materiality, follow-up items, analytical expectations (expected and actual values) and uncorrected misstatements (account, debit or credit, amount)"
- `storage-statement.ts:78`: "What you enter in an engagement: materiality, follow-up items, analytical-expectation workpapers (expected and actual values) and misstatement workpapers (account, debit or credit, amount)"
- DATA_HANDLING_ARCHITECTURE.md:46: "**Engagement entries** (materiality, follow-ups, analytical expectations, uncorrected misstatements)"
- SECURITY_POLICY.md:35: "What the user types: materiality, follow-ups, analytical expectations, uncorrected misstatements (with amounts)."
- USER_GUIDE.md:1134: "Materiality, follow-up notes, analytical expectations (expected and actual values) and uncorrected misstatements (account, debit or credit, amount) are workpaper content you enter …"
  - The prompt says to list the stored-data passages, so I listed this one too, although it isn't a policy. It can be edited directly whenever you like.
- Caution, same as 32E: removing a disclosure is safe only while nothing can write the column. Re-add it if the mapping feature returns.

## 32G answers

Read `prompts/30-p28-unused-code-removed-in-stages.txt` and `prompts/31-p30-history-out-of-the-comments.txt`. Edited nothing in `tasks/prelaunch/`.

- **Does order 30's LEAVE ALONE still name all four? Yes, and more.** It now reads: "Parked by decision 18 (2026-12-23), code kept and labeled "parked" by order 32, not deleted: team activity history (TeamActivityLog, check_activity_log_access and its routes), Engagement.intercompany_counterparties, adjusting_entries.py and the adjustment session fields, engagement_dashboard_engine.py and its memo." The same four appear again in its needs-a-decision list.
- **Would any stage remove their code? No, as written.**
  - STAGE 5 row 1 now deletes only `check_format_access` and `check_seat_limit`. It says explicitly: "Don't delete check_activity_log_access … it belongs to team activity history, a parked feature".
  - I checked every STAGE 2–6 item against the four features' imports. None belongs to them: the dashboard memo imports `RISK_SCALE_LEGEND`, `RISK_TIER_DISPLAY`, `MemoContext` and others from `memo_base`, not `validate_risk_tier_coverage`. `RiskFactorResponse` is a TB diagnostic schema.
  - Two edges for order 30, both protected by its "Delete nothing that isn't listed here" rule, but worth knowing so they aren't offered as "other candidates":
    1. Order 32 added `_team_activity_rows`, `_team_activity_csv` (no production caller now that both routes answer 501) and the now route-less `TeamActivityEntryResponse`. All three carry the parked label and fall under "team activity history … and its routes".
    2. `AdjustingEntryResponse` and related models in `backend/shared/diagnostic_response_schemas.py` (around 392–420) belong to the parked adjusting-entry feature. No route uses them, and they are **not** labelled; the prompt only asked for the module label. Recommend they be treated as part of "adjusting_entries.py and the adjustment session fields".
- **Would order 31 strip the labels?**
  - **The reason survives; the date may not.** The labels read "Parked, not offered at launch: … (owner decision, 2026-12-23). Kept on purpose; don't delete as unused."
  - Order 31's third search expression matches the date. Its rule keeps a date only when it "marks an expiry, a regulation, an external dependency's deadline or a required review". An owner-decision date is none of those, so a careful run would rewrite the label to "Parked, not offered at launch: no route or screen uses this (owner decision). Kept on purpose; don't delete as unused." under "keep the reason and drop … the date".
  - The parked meaning and the do-not-delete instruction survive either way. The labels contain no sprint numbers, and none of the second expression's words ("legacy", "previously", "for now", "new" …).
  - If you want the date kept as the pointer to decision 18, add one line to order 31's DON'T TOUCH: "The 'Parked, not offered at launch …' labels, verbatim." I'd recommend that: it costs nothing, and the date is how a later reader finds the decision.
  - A few comments I wrote are explanatory and contain the same date, for example the 501 block in `admin_dashboard.py`. Order 31 would treat those the same way, which is fine.

## Tests run

All runs light: pytest `-n 2` with its own `--basetemp`; Jest `--maxWorkers=2`; one suite at a time.

First session:
- Backend targeted: 32A **52 passed**; 32C/32D **257 passed**; 32E **76 passed**.
- Frontend targeted: 32A **31 passed**; 32E **37 passed**.
- Full Jest (the pre-commit gate): **2,727** and **2,731 passed**.

Second session:
- Route step: `test_admin_dashboard_api.py`, `test_sprint1033_admin_dashboard_verified.py`, `test_sprint819_route_snapshots.py`, `test_sprint1000_safeguards.py`, `test_post_audit_2026_04_20_batch2.py`, `test_bulk_upload*.py`: 78 passed, 1 failed. The failure was my own new helper test reading a `StreamingResponse` the wrong way; I fixed the test and then `test_admin_dashboard_api.py` gave **22 passed**.
- `check_openapi_drift.py`: no drift.
- 32F: `test_methodology_sources.py` and `test_intercompany_layered_detection.py` **61 passed**; `SourcesAndDatesLine`, `SourcesPage` and `TaxFigureSources` **17 passed**.
- Full Jest (the pre-commit gate on Sprint 1072): passed (the commit gate blocks on any failure).
- `npm run build`: passed.
- **Full backend suite** (`pytest tests -n 2`): **16,393 passed, 9 skipped, 3 failed** in 34 min. The 3 failures are not caused by this order and fail without it: `test_sprint_986_no_sync_db_in_async.py::test_no_async_function_does_session_work_in_its_own_body`, `::test_allowlist_entries_still_exist` and `test_sprint_879_xlsx_no_disk.py::test_no_production_code_saves_a_workbook_another_way`. Each walks the backend tree with `ast.parse` and reaches `backend/_pytest_tmp/` (git-ignored, left by an earlier session; order 25's report noted the same two 986 failures). Its eight copies of `shared/entitlements.py` don't parse (`share_ttl_hours = 24`, a SyntaxError). Every unparseable `.py` file under `backend/` (venv excluded) is in that folder. Deleting `backend/_pytest_tmp/` should clear all three; I left it alone because I didn't create it.
- `ruff check` and `ruff format --check` clean on every changed Python file. `tsc --noEmit` and `eslint` clean on the changed frontend files (first session).

## Needs the owner

Nothing. This run stopped for nothing.

## For the owner to read

**Team Dashboard mismatches (32E, list only; confirmed against real responses in the test app in the first session):**

| Frontend expects (`types/adminDashboard.ts`) | Backend returns | Effect on screen |
| --- | --- | --- |
| overview `total_uploads_30d` | `uploads_this_month` | "Uploads (30d)" always shows "—". The backend also counts the calendar month to date, not 30 days |
| overview `top_tool` | `tool_usage` (a dict) | Card removed; would always show "—" |
| member `email`, `uploads_30d`, `last_active`, `top_tool` | `user_id`, `user_name`, `uploads` | Email and Uploads cells blank; Top Tool and Last Active always "—" |
| team activity `?tool=` / `?member=` | the route read `tool_name` / `member_id` | Filters were ignored. Moot now that the route answers 501 |

Order 38 covers this.

**Decisions offered (none blocks the queue):**
- Delete `backend/_pytest_tmp/` (a stale test leftover) so the full backend suite is green again; see Tests run.
- Order 26: the policy and legal wording above (32D, 32E, 32F).
- Order 31: keep the parked labels verbatim (recommended; see 32G).
- Order 30: treat the unlabelled `AdjustingEntryResponse` schemas as part of the parked adjusting-entry feature.

**Noticed and left alone:**
- `frontend/src/app/settings/profile/page.tsx:7` comment still says Practice Settings holds "materiality, weighted config". It's a comment, not shown.
- `backend/routes/__pycache__/adjustments.cpython-312.pyc` and `-313.pyc` are stale bytecode of a route file that no longer exists; untracked and harmless.
- `FeatureGate.tsx` has an unused `activity_logs: 'Activity Logs'` entry.
- `useAdminDashboard`'s `fetchTeamActivity` and `exportActivityCsv` remain (labelled, still covered by `hooks/useAdminDashboard.test.ts`). If anything called them now it would get the 501 message as an error.
- `backend/_pytest_tmp/` (an earlier session's leftover, noted in order 25's report) is untouched.
