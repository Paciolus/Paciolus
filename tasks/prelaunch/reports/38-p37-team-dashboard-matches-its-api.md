STATUS: done

1. **Order 38 · Prompt 37 · Team Dashboard that matches its API** (`prompts/38-p37-team-dashboard-matches-its-api.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `9be9f151`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 38 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 138 commits ahead of `origin/main` (earlier pre-launch orders and their records, `git log origin/main..9be9f151`).
   - **Gates:** order 32's report says `STATUS: done`. Order 34 has run and also says `STATUS: done`. The DEFINITION block is filled in.
     - Order 32 hid the Team Activity section and two cards, labelled the hook's parked functions, and made the two activity routes answer 501. All of that is unchanged.
     - Order 34 made all four `/admin` routes require a verified email. That is unchanged.
   - **Commits I made:**
     - `b22eca12` Sprint 1079: the Team Dashboard's member column shows the name the API sends (38B)
     - `4852c9d7` Sprint 1080: the Team Dashboard shows metered uploads and analyses run (38A + 38C)
     - `4dd7f915` Sprint 1081: every firm member has a row on the Team Dashboard (38D)
     - `5a8aa721` Sprint 1082: the Team Dashboard is checked end to end for a seeded firm (38E)
     - The records commit (this report).

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added or changed |
| --- | --- | --- | --- |
| 38A contract test | **done**, committed with 38C, which turned it green | `backend/tests/test_sprint_890_frontend_wire_types.py` | 2 type cases, 1 test of the hook's paths and query parameters, 1 test of the parked type |
| 38B member column | **fixed** | `types/adminDashboard.ts`, `admin-dashboard/page.tsx` | `AdminDashboardPage.test.tsx` now runs the real hook (1 test added, 3 changed); `useAdminDashboard.test.ts`: 2 changed (`fetchOverview…`, `fetchUsageByMember…`) |
| 38C what "uploads" means | **fixed**, to your definition | `routes/admin_dashboard.py`, `shared/organization_schemas.py`, `shared/entitlement_checks.py` (new `upload_window_start_for`), the page, the types, `scripts/openapi-snapshot.json` | `test_sprint1080_team_dashboard_figures.py` (11); 3 page tests added; the same 2 hook tests changed again; `test_admin_dashboard_api.py` overview keys |
| 38D members with no runs | **fixed** | `routes/admin_dashboard.py` | 3 in `test_sprint1080_…`; 1 page test |
| 38E end to end | **done**, browser spec included | `scripts/seed_e2e_user.py` (opt-in `E2E_FIRM_USER`), `.github/workflows/ci.yml` | `test_sprint1082_team_dashboard_end_to_end.py` (2), fixture `team-dashboard-responses.json`, 1 page test, `frontend/e2e/team-dashboard.spec.ts` |

The hook test for the parked team-activity parameters (`fetchTeamActivity passes filter params`) is as order 32 left it.

**OpenAPI difference**
- `AdminOverviewResponse`: `uploads_this_month` removed; `uploads_this_period` and `uploads_limit` added (both required integers).
- `UsageByMemberResponse`: `uploads` removed; `analyses_run` (required integer), `top_tool` (string or null) and `last_active` (date-time or null) added.
- The descriptions of `GET /admin/overview` and `GET /admin/usage-by-member` changed to match. Nothing else differs, and the drift check passes.

**The 38A contract test before the fixes** (2 failed)

```text
AdminOverview.organization_name: sent by the backend, not declared in AdminOverview
AdminOverview.tool_usage: sent by the backend, not declared in AdminOverview
AdminOverview.uploads_this_month: sent by the backend, not declared in AdminOverview
AdminOverview.top_tool: declared in AdminOverview, not in the backend schema AdminOverviewResponse
AdminOverview.total_uploads_30d: declared in AdminOverview, not in the backend schema AdminOverviewResponse

MemberUsage.uploads: sent by the backend, not declared in MemberUsage
MemberUsage.user_name: sent by the backend, not declared in MemberUsage
MemberUsage.email: declared in MemberUsage, not in the backend schema UsageByMemberResponse
MemberUsage.last_active: declared in MemberUsage, not in the backend schema UsageByMemberResponse
MemberUsage.top_tool: declared in MemberUsage, not in the backend schema UsageByMemberResponse
MemberUsage.uploads_30d: declared in MemberUsage, not in the backend schema UsageByMemberResponse
```

The query-parameter test passed from the start, because the only mismatch is the parked one. The allowlist holds the exact mismatch, so fixing any part of it fails the test until the entry is updated or removed. The parked row schema is no longer in the published snapshot (its route answers 501), so the test compares the `TeamActivity` type with the kept Pydantic model.

**What the old figures counted** (measured before the change, with a temporary test)

| Seeded | Old overview and member figure |
| --- | --- |
| One trial balance diagnostic, logged by the browser | 1 |
| The same row after "Clear history" | 1 (still counted) |
| A run of another tool | 0 |
| A run on the last day of the previous month | 0 |

**Field by field**

| Endpoint | Field | Frontend before | Backend before | Decision | After (both sides) |
| --- | --- | --- | --- | --- | --- |
| overview | members | `total_members` | `total_members` | keep | `total_members`, "Total Members" |
| overview | uploads | `total_uploads_30d` | `uploads_this_month` | metered count | `uploads_this_period`, "Uploads this period" |
| overview | allowance | none | none | added for your definition | `uploads_limit` (0 = unlimited): "123 of 500", or "123" on Enterprise |
| overview | active members | `active_members_30d` | `active_members_30d` | keep; not shown (order 32) | unchanged |
| overview | tool usage | none | `tool_usage` | declare; not shown | `tool_usage` |
| overview | firm name | none | `organization_name` | declare; not shown | `organization_name` |
| overview | top tool | `top_tool` | none | removed; its card was hidden by order 32 | none |
| members | ID | `user_id` | `user_id` | keep | `user_id` |
| members | name | `email` | `user_name` | frontend to the API | `user_name`, "Member" |
| members | runs | `uploads_30d` | `uploads` | ToolActivity rows | `analyses_run`, "Analyses run" |
| members | top tool | `top_tool` | none | from the same rows | `top_tool`, "Top tool" |
| members | last active | `last_active` | none | from the same rows | `last_active`, "Last active" |

Details I settled inside your definition:
- `top_tool` is sent as the display label ("AP Testing"), from the same table the activity feed uses. A tie goes to the tool used last.
- `last_active` is marked as UTC, so a browser shows the right local date.
- The note under the table: "Runs in the current allowance period, including failed runs, so these numbers won't add up to Uploads this period."

**38E browser run:** passed, against a real local backend on a throwaway SQLite file and a production build pointed at `localhost:8000`.

```text
npx playwright test e2e/smoke.spec.ts e2e/trial-balance-mapping.spec.ts e2e/team-dashboard.spec.ts
  ✓  4 e2e\team-dashboard.spec.ts › Team Dashboard › shows the firm its uploads and each member their runs (2.9s)
  6 passed (24.2s)
```

The backend end-to-end test fails on the pre-order code (`uploads_this_month: 0` where it expects 4 of 500) and passes now. It overrides only the database session, not authentication. The seed addition is about 45 lines, slightly over your 40.

**Checks you asked for on the page**
- **Shared `isLoading` and `error`:** still true, in a narrower form. An error is cleared when another call *starts*, not when it succeeds. The page starts both calls together, so today neither hides the other's error. The first call to finish does turn "Loading..." off, so the table can briefly say "No usage data yet." If the usage call fails, the table says the same under the error banner.
- **Settings card "Activity export" and FAQ "with activity logs":** no longer true. Order 32 removed both. The card says "Team usage metrics" and the FAQ says "an admin dashboard".
- **Naive columns compared with timezone-aware values:** the live figures no longer do this; the member window is naive UTC. Three places still do, all on `TeamActivityLog.created_at`: the overview's `active_members_30d` and `tool_usage`, and the parked helpers. On SQLite the offset is dropped, so UTC is compared with UTC. On Postgres the result depends on the session time zone. Production's is GMT (read live, read-only, 2026-12-24), so both behave the same today.
- **Other descriptions of the dashboard's figures:** none found. The user guide's plan table, the Terms, the pricing page and the upgrade dialog name an "admin dashboard" without describing its figures. `docs/02-technical/API_REFERENCE_GENERATED.md` has the old route summaries, but it is already marked out of date.

**Lead: which tools write ToolActivity** (from reading the routes)
- All 18 tools do, and so does flux analysis. The trial balance diagnostic writes both: ToolActivity on the server and ActivityLog from the browser.
- Failed runs aren't the only reason the two figures differ:
  - Multi-period comparisons and sampling evaluations write a row but use no upload.
  - A journal entry sampling run uses an upload but writes no row.

3. **Tests run**
   - **Frontend:** full Jest suite in the pre-commit hook of each sprint, last **2,779 passed**. Type check and production build pass.
   - **Full backend suite** (`-n 2`, 34 min, on `5a8aa721`): **16,515 passed, 9 skipped, 4 failed.**
     - Three are the known ones on this PC (`test_sprint_879_xlsx_no_disk` one, `test_sprint_986_no_sync_db_in_async` two), caused by leftover files in the git-ignored `backend/_pytest_tmp/`. All three pass in a clean checkout of `5a8aa721`.
     - The fourth is a timing test (`test_sprint1045_tb_prebuilt_response`: a stall of 0.54 s against a limit of 0.53 s). It passed twice when run alone, and this order doesn't touch that code.
   - **PostgreSQL 15** in a local container (removed afterwards): the dashboard tests, **46 passed**.
   - The OpenAPI drift check and `ruff` pass. `mypy` reports no error in `routes/admin_dashboard.py`.

## Needs the owner

Nothing.

## For the owner to read

1. **Login limit in the browser job.** Logins are limited to 5 a minute per IP. The three specs now use exactly 5, and locally all five fell within 15 seconds. A clean run passes, but if CI retries one test, a later login may be refused and fail too. *Recommendation:* have the smoke spec sign in once instead of three times, as the mapping spec does.
2. **Runs made before someone joined the firm.** A member's row counts all their runs in the period, including any made before they joined. *Recommendation:* count only from the join date. It's a small change, best made before the first Professional sale.
3. **`active_members_30d` and `tool_usage` are always 0 and empty**, because nothing writes the team activity log. The page doesn't show them. *Recommendation:* leave them until team activity history comes back.
4. **`POST /activity/tool`** lets a signed-in user add a ToolActivity row for themselves, which would raise their own "Analyses run". No screen calls it. *Recommendation:* remove it with order 30 (unused code).
5. **Loading state** (above). *Recommendation:* give each call its own loading and error state. Low priority.
6. **Left on this PC:** `frontend/.next` now holds a build that points at `localhost:8000`. It's git-ignored and the next build replaces it.
