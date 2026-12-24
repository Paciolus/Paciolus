STATUS: needs-owner

# Order 32 · 31 · Settings and features with no effect, hidden

- **Prompt file:** `prompts/32-p31-unused-settings-and-parked-features-hidden.txt`
- **Branch:** `prelaunch-queue`. The working tree was clean at the start. The branch has no copy on origin, so there is nothing to compare it with there. At the start it was 64 commits ahead of `origin/main`: the earlier pre-launch orders 2–25, unpushed as expected (the newest is `7be17d2d fix: records — pre-launch order 25 stopped for the owner at 27B …`).
- **HEAD before:** `7be17d2d`
- **HEAD after:** `5a77e834`
- **Commits made:**
  - `8f8cc920` Sprint 1028: weighted-materiality editor hidden; the stored value is kept (pre-launch order 32, 32A)
  - `c1b9e842` Sprint 1029: engagement risk dashboard engine and memo labelled parked (pre-launch order 32, 32C)
  - `e5e6fcc4` Sprint 1030: adjusting-entry engine labelled parked (pre-launch order 32, 32D)
  - `5a77e834` Sprint 1031: team activity history off the Team Dashboard and the pricing page (pre-launch order 32, 32E part 1)
- **Where it stopped:** item 32E, at "API routes". The prompt allows the 501 change only if no live caller or test depends on the routes' current answers. Tests do depend on them (listed below), so the prompt says to leave both routes as they are and stop and ask. Both routes are unchanged. **32F and 32G were not started.**
- **Uncommitted:** only this report, as RUNNER.md asks for a `needs-owner` stop. Everything finished is committed. `tasks/todo.md` (committed with Sprint 1031) shows order 32 as in progress, with the stop recorded.
- **32E commit note:** Sprint 1031 holds 32E's page, settings-hub, pricing and label changes. They are finished, tested, and the same whichever way you answer on the routes, so I committed them. Only the route step is open.

## FINISH WITH

| Item | Outcome | Files changed | Tests added or changed |
| --- | --- | --- | --- |
| 32A: weighted-materiality editor | done (Sprint 1028, `8f8cc920`) | `frontend/src/components/settings/MaterialitySection.tsx`, `frontend/src/app/settings/practice/page.tsx`, `frontend/src/app/settings/page.tsx`, `frontend/src/components/sensitivity/WeightedMaterialityEditor.tsx` (label), `backend/practice_settings.py` (label) | added `backend/tests/test_sprint1028_weighted_materiality_hidden.py` (2 tests); changed `PracticeSettingsPage.test.tsx` and `practiceSettingsSaveRejected.test.tsx` (see below) |
| 32B: customer surfaces | done (no code of its own; its findings fed 32D and 32E) | — | — |
| 32C: engagement dashboard report | done: label only (Sprint 1029, `c1b9e842`) | `backend/engagement_dashboard_engine.py`, `backend/engagement_dashboard_memo.py` | none |
| 32D: adjusting entries | done (Sprint 1030, `e5e6fcc4`) | `backend/adjusting_entries.py` (label), `frontend/src/content/disclaimers.ts` (comment) | none |
| 32E: team activity history | **partly done: stopped at the API-route step** (Sprint 1031, `5a77e834`) | `frontend/src/app/settings/admin-dashboard/page.tsx`, `frontend/src/app/settings/page.tsx`, `frontend/src/domain/pricing.ts`, `frontend/src/hooks/useAdminDashboard.ts` (labels), `backend/team_activity_model.py` (label), `backend/routes/admin_dashboard.py` (label comments only) | added `AdminDashboardPage.test.tsx` (3 tests); changed `PricingPage.test.tsx` (1 test added) and `Sprint891PlanFile.test.ts` |
| 32F: intercompany counterparty mappings | **not started** (stopped at 32E) | — | — |
| 32G: answers about the clean-up prompt | **not started** (stopped at 32E) | — | — |

### 32A: what changed

The finding was accurate. `routes/settings.py` updates `weighted_materiality` only when the key is present (`if settings_input.weighted_materiality is not None` → `if weighted is not None: current_settings.weighted_materiality = weighted`). A new backend test confirms it: a stored non-default config survives a PUT of the page's full body with the key left out, and survives on read-back.

- `MaterialitySection.tsx`: the "Weighted Materiality by Account Type" block, its "scrutiny" paragraph and the `WeightedMaterialityEditor` are removed, along with the two props that fed them.
- `settings/practice/page.tsx`: the state, the load and `weighted_materiality` in the save body are removed. The page header comment now says "testing thresholds" in place of "weighted thresholds".
- `settings/page.tsx`: the "Weighted thresholds" bullet is removed from the Practice Settings card.
- Labels: the parked line opens the `WeightedMaterialityEditor` docstring and the `WeightedMaterialityConfig` docstring.
- Kept exactly as before: the schema field and its validation, the OpenAPI snapshot (not touched), `practice_settings.py` logic, `frontend/src/types/settings.ts`, the editor component and its test file (`WeightedMaterialityEditor.test.tsx`, which passes unchanged), and any stored value.
- Searched for other text saying the weights affect results: the frontend, the tool guides, the sources page (`methodology-sources.ts`) and `docs/07-user-facing`. Nothing else found. The "weighted" hits there are keyword weights and severity weights, which are different things.

Test changes:
- `PracticeSettingsPage.test.tsx`: "shows weighted materiality editor" became "does not show the weighted materiality editor or its heading" (no editor, no heading, no "scrutiny" text). Added "does not send weighted_materiality when saving, even when one is stored". The file header comment is updated.
- `practiceSettingsSaveRejected.test.tsx`: the save-body check no longer expects `weighted_materiality`. It now asserts the key is absent.

### 32C / 32D: what was confirmed

- **32C:** no route, `main.py` or shared module imports `engagement_dashboard_engine` or `engagement_dashboard_memo`. The OpenAPI snapshot has nothing for either, and the frontend has no caller. The trial balance "Risk Dashboard" is untouched.
- **32D:** no route imports `adjusting_entries`, and the OpenAPI snapshot has no `/audit/adjustments` operation (its only "adjusting" entries are the SUM `adjusting_entry_passed` source type). The `INDEPENDENCE_NOTE` is shown by `DisclaimerBox independence` (intercompany tool page) and `FinancialStatementsPreview`, and no adjusting-entries screen exists. So I corrected the comment to "Intercompany eliminations, book-to-tax, financial statements." The SUM "Passed AJE" source type and the "Adjustment Posted" follow-up disposition are unchanged.

### 32E: what changed, and where it stopped

Confirmed: outside tests, nothing writes a `TeamActivityLog` row. The only references are the routes, the retention delete in `cleanup_scheduler.py`, and the migrations.

- **Team Dashboard** (`settings/admin-dashboard/page.tsx`):
  - Removed: the Team Activity section (days/tool/member filters, Apply, the activity table, Export CSV) and the "Active (30d)" and "Top Tool" overview cards.
  - Kept: Total Members, Uploads (30d) and the Usage by Member table.
  - The page no longer calls `fetchTeamActivity` or `exportActivityCsv`.
  - The subtitle "Monitor team usage, activity, and tool adoption." became "Monitor team usage."
- **Settings hub Team Dashboard card** (missed by the 23 December pass): removed the "Tool adoption" and "Activity export" bullets. Both described what the team activity log fed. "Team usage metrics" stays.
- **Pricing** (`domain/pricing.ts`):
  - The Professional feature now reads "Admin dashboard".
  - The "Activity Logs" comparison row is removed.
  - The FAQ answer "an admin dashboard with activity logs" became "an admin dashboard". The 23 December pass missed this one.
- **Labels:**
  - The `team_activity_model.py` docstring opens with the parked line.
  - The parked line is a comment above `get_team_activity` and above `export_activity_csv`, and above `fetchTeamActivity` and `exportActivityCsv` in the hook.
- **Unchanged:** the `activity_logs` entitlement in `backend/shared/entitlements.py` and `plans.generated.ts`, and the `/admin/overview` response shape.
- `Sprint891PlanFile.test.ts`: `row('Activity Logs')` was expected to be Professional/Enterprise `true`. It is now expected to be `undefined`.

**API routes: not changed. This is the stop.** The prompt allows the bulk-upload 501 pattern only if no live caller or test depends on the current answer. These tests do:
- `backend/tests/test_admin_dashboard_api.py`: `test_team_activity_success`, `test_team_activity_with_filters`, `test_export_csv_success` and `test_export_csv_with_days_filter` all assert 200 and the body, and `test_export_csv_invalid_days_param` asserts 422.
- `backend/tests/test_sprint819_route_snapshots.py` and `test_sprint1000_safeguards.py` both name `/admin/export-activity-csv`.
- `test_post_audit_2026_04_20_batch2.py` exempts it from the export-gate walk.

No frontend caller is left: only the hook functions, and the page no longer calls them.

## Surface table (32B)

| Feature | Surface | What a customer sees or can do there | What I did |
| --- | --- | --- | --- |
| All four | API docs (`backend/main.py`) | `docs_url`, `redoc_url` and `openapi_url` are `None` when `ENV_MODE == "production"`. Confirmed. | Nothing needed |
| All four | Command palette (`lib/commandRegistry.ts`), `app/sitemap.ts`, `frontend/public` | No entry for any of the four. Confirmed. | Nothing needed |
| Engagement dashboard report | Routes, OpenAPI snapshot, frontend, user guide | Nothing | Label only (32C) |
| Adjusting entries | Routes / OpenAPI | Nothing (no `/audit/adjustments`) | Label (32D) |
| Adjusting entries | `/data-handling` via `policies.generated.ts` (DATA_HANDLING_ARCHITECTURE.md v3.2 note) | "adjusting entries are saved without their accounts and amounts" | Listed; wording below. Not edited |
| Adjusting entries | `content/disclaimers.ts` `INDEPENDENCE_NOTE` comment | Not shown (code comment) | Corrected (32D) |
| Adjusting entries | `docs/02-technical/API_REFERENCE_GENERATED.md` (10 `/audit/adjustments` mentions), `docs/02-technical/ARCHITECTURE.md:412` (`adjustments.py # Adjusting entries`) | Not customer-facing | Listed only. Both confirmed |
| Team activity history | Team Dashboard page (Professional/Enterprise) | Empty activity table, empty CSV, 0 active members, no top tool | Removed (32E) |
| Team activity history | Settings hub, Team Dashboard card | "Tool adoption", "Activity export" bullets | Removed (32E). The 23 December pass missed this |
| Team activity history | Pricing page: Professional feature, comparison row, **FAQ answer** | "Admin dashboard & activity logs", "Activity Logs" row, "admin dashboard with activity logs" | Removed or reworded (32E). The FAQ answer was missed on 23 December |
| Team activity history | `GET /admin/team-activity`, `GET /admin/export-activity-csv` | API only: an empty list and a header-only CSV (confirmed against real responses) | **Unchanged. Waiting for your answer** |
| Team activity history | `content/storage-statement.ts:78` (WE_KEEP), shown on home, pricing, trust, about, approach, login and register | "For firms: members, invitations, team activity (tool used and a hash of the file name) and the logo …" | Listed; wording below. Not edited |
| Team activity history | `components/shared/FeatureGate.tsx` `activity_logs: 'Activity Logs'` | Only shown if a `FeatureGate feature="activity_logs"` exists. None does | Left alone |
| Intercompany mappings | `content/methodology-sources.ts:1209` (sources page) | "paired by counterparty (from a mapping you supply, else parsed from the account name)" | **Not changed: 32F not started** |
| Intercompany mappings | `(marketing)/privacy/page.tsx:167`, `(marketing)/terms/page.tsx:374`, `content/storage-statement.ts:69`, DATA_HANDLING_ARCHITECTURE.md:45 and SECURITY_POLICY.md:31 (both via `policies.generated.ts`) | Stored-data lists name "intercompany (account) mappings" as an engagement entry | Not changed (32F not started). Wording below for when 32F runs |
| Intercompany mappings | `docs/07-user-facing/USER_GUIDE.md:1128` | "intercompany account mappings" in the retained-data list. The 23 December pass missed this | Not changed (32F not started) |
| Weighted materiality | Practice settings page, settings hub | Editor and the "Weighted thresholds" bullet | Removed (32A) |

Not these features, so left alone: the trial balance Risk Dashboard; the SUM "Passed AJE" source and the "Adjustment Posted" disposition; the personal "activity history" / Activity Logs table (`ActivityLog`, a live feature); and the Intercompany Elimination tool's "Counterparty entity" column.

## Policy and legal passages with proposed wording

Not edited. These are for order 26 (published facts).

**32D. DATA_HANDLING_ARCHITECTURE.md, v3.2 note (published on `/data-handling`):**
- Now: "v3.2, 2026-11-20: checked against the code — flagged account names are saved with engagement tool runs, not every summary; adjusting entries are saved without their accounts and amounts; the currency tool's rate rows named as the one upload kept; Render Key Value's security counters listed."
- Proposed (in the next version, v3.4): drop the clause. "v3.2, 2026-11-20: checked against the code — flagged account names are saved with engagement tool runs, not every summary; the currency tool's rate rows named as the one upload kept; Render Key Value's security counters listed."
- Why: no screen or route creates adjusting entries, so the note describes storage a customer can't cause.

**32E. `frontend/src/content/storage-statement.ts:78`:**
- Now: "For firms: members, invitations, team activity (tool used and a hash of the file name) and the logo and header and footer text used on PDF memos"
- Proposed: "For firms: members, invitations and the logo and header and footer text used on PDF memos"
- Does a test tie it to the zero-storage disclosure? **No.**
  - `backend/tests/test_zero_storage_disclosure.py` reads only DATA_HANDLING_ARCHITECTURE.md §2.2, and only for tables with Numeric, `account` or `amount` columns. `team_activity_logs` has none of those, so it isn't required there and isn't listed there.
  - `frontend/src/__tests__/ApproachPage.test.tsx` renders every `WE_KEEP` item verbatim. It reads the array, so it follows whatever the line says.
  - `test_storage_claims.py` bans retired phrases only.
- Caution: the table still exists and the retention delete still runs. If team activity recording comes back, this line has to come back with it.

**32F (found by the 32B search; the item itself was not started).** Proposed: drop "intercompany mappings" from each list, because nothing can write `Engagement.intercompany_counterparties`:
- `privacy/page.tsx:167`: "Materiality, follow-up notes, analytical expectations (expected and actual values), uncorrected misstatements (account, debit or credit, amount)"
- `terms/page.tsx:374`: "Anything you enter in an engagement, including materiality, follow-up items, analytical expectations (expected and actual values) and uncorrected misstatements (account, debit or credit, amount) …" (the rest unchanged)
- `storage-statement.ts:69`: "What you enter in an engagement: materiality, follow-up items, analytical-expectation workpapers (expected and actual values) and misstatement workpapers (account, debit or credit, amount)"
- DATA_HANDLING_ARCHITECTURE.md:45: "**Engagement entries** (materiality, follow-ups, analytical expectations, uncorrected misstatements)"
- SECURITY_POLICY.md:31: "What the user types: materiality, follow-ups, analytical expectations, uncorrected misstatements (with amounts)."
- USER_GUIDE.md:1128: same deletion. This one isn't a policy, so 32F can make it directly.
- The sources-page rule change is 32F's own edit, still to do: "…are paired by counterparty (parsed from the account name) and flagged when they do not offset…"

## 32G

Not started (stopped at 32E).

## Tests run

All runs light: pytest `-n 2` with its own `--basetemp`; Jest `--maxWorkers=2`; one suite at a time.

- Backend, 32A: `test_sprint1028_weighted_materiality_hidden.py`, `test_sprint994_practice_settings_save.py`, `test_weighted_materiality.py`: **52 passed**.
- Backend, 32C/32D: `test_engagement_dashboard_memo.py`, `test_adjusting_entries.py`, `test_accounting_policy_guard.py`, `test_memo_render_equivalence.py`, `test_api_contracts.py`: **257 passed**.
- Backend, 32E: `test_admin_dashboard_api.py`, `test_marketing_claims.py`, `test_storage_claims.py`, `test_sprint1000_safeguards.py`, `test_sprint819_route_snapshots.py`, `test_post_audit_2026_04_20_batch2.py`, `test_zero_storage_disclosure.py`: **76 passed**.
- Frontend targeted:
  - 32A: `PracticeSettingsPage`, `practiceSettingsSaveRejected`, `WeightedMaterialityEditor`: **31 passed**.
  - 32E: `AdminDashboardPage`, `PricingPage`, `Sprint891PlanFile`, `hooks/useAdminDashboard`, `PricingSingleSource`: **37 passed**.
- Frontend full Jest (the pre-commit gate, on each commit): **2,727 passed** at Sprint 1030 and **2,731 passed** at Sprint 1031.
- `tsc --noEmit` clean. `eslint` clean on the changed files. `ruff check` and `ruff format --check` clean on every changed Python file.
- The response-shape check (32E "list, don't fix") used a throwaway test against the real routes. It was deleted after the run.
- Not run: `npm run build`. The directive isn't complete; the protocol asks for the build before marking it complete.

## Needs the owner

1. **Should `GET /admin/team-activity` and `GET /admin/export-activity-csv` answer 501 "not available", or stay as they are?** Today they return an empty list and a header-only CSV to a Professional/Enterprise owner or admin. No screen calls them any more. The prompt allows 501 only if no test depends on the current answer, and four tests in `test_admin_dashboard_api.py` (plus the route-snapshot and safeguard tables) do. So I left both routes unchanged and stopped.
   - **My recommendation: make both answer 501** with a `TEAM_ACTIVITY_NOT_AVAILABLE` message, the bulk-upload way.
   - Keep `_get_admin_org` first, so 401/403 still come before the 501.
   - Change the four success tests to expect 501 and the message, and regenerate the OpenAPI snapshot for the new `responses` entry.
   - Reasons: a parked feature shouldn't answer as if it works, and it is a few lines per route.
   - Order 34 is written to keep a "not available" answer if 32 adds one, so either answer works with it.
   - If you'd rather leave them, nothing else changes.
   - After you answer, the rest of order 32 (the route step, 32F, 32G) can run. Change nothing else in the prompt.

## For the owner to read

**Team Dashboard mismatches (32E, list only; confirmed against real responses in the test app):**

| Frontend expects (`types/adminDashboard.ts`) | Backend returns | Effect on screen |
| --- | --- | --- |
| overview `total_uploads_30d` | `uploads_this_month` (`{"total_members":1,"uploads_this_month":1,"active_members_30d":0,"tool_usage":{},…}`) | "Uploads (30d)" card always shows "—". It also counts calendar month to date, not 30 days |
| overview `top_tool` | `tool_usage` (a dict) | Card now removed; would always show "—" |
| member `email`, `uploads_30d`, `last_active`, `top_tool` | `user_id`, `user_name`, `uploads` (`[{"user_id":1,"user_name":"Admin User","uploads":1}]`) | Email and Uploads cells are blank; Top Tool and Last Active always "—" |
| team activity query `?tool=` / `?member=` | the route reads `tool_name` / `member_id` | Filters ignored: with one seeded row, `?tool=other` returned 1 row and `?tool_name=other` returned 0 |

These are order 38's subject (it has a DEFINITION block for you).

**Noticed and left alone:**
- `frontend/src/app/settings/profile/page.tsx:7` comment still says Practice Settings holds "materiality, weighted config". It's a comment, not shown.
- `backend/shared/diagnostic_response_schemas.py` (around 392–420) has `AdjustingEntryResponse` and related adjusting-entry response models. No route uses them, and they aren't in the OpenAPI snapshot; only `test_api_contracts.py` and `test_sprint884_exact_amounts.py` read them. They belong to the parked adjusting-entry feature but aren't labelled. Order 30 may want to remove them; recommend labelling them with the rest of the feature.
- `backend/routes/__pycache__/adjustments.cpython-312.pyc` and `-313.pyc` are stale bytecode of a route file that no longer exists. They are untracked and harmless.
- `FeatureGate.tsx` keeps an `activity_logs: 'Activity Logs'` entry that no gate uses.
- `backend/_pytest_tmp/` (an earlier session's leftover, noted in order 25's report) is still there; I didn't touch it.
