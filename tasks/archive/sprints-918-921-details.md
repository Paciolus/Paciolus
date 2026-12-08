# Sprints 918–921 — completed 2026-12-07

Archived verbatim from `tasks/todo.md` Active Phase (session 2026-12-07). All merged and live; post-merge checks passed
(A1 on the iPhone, the 914 cookie check, the QA client delete). Open follow-ups moved to Sprint 922.

### Sprint 918: Fixes from the 2026-12-06 post-merge checks on production
**Status:** COMPLETE (2026-12-07) — merged as `c7a48372` (PR #395), live on Render; post-merge checks passed on production. **Priority:** P1 (CPA-visible
defects found on production). **Freeze:** CEO approved the repairs 2026-12-07 ("I trust in your ability to repair
them"). **Agents:** Executor, Critic (Accounting Expert for item 2).
- [x] **1. Dropped TOTAL row shown on screen.** The pipeline reported `data_quality.totals_rows_excluded` /
      `totals_row_labels` (Sprint 917 MP-11) but no frontend code read them; the results summary now says
      "1 summary row ("TOTAL") left out of the totals". (`AuditResultsPanel.tsx`)
- [x] **2. "2450 Deposits" was an asset.** "deposit" (0.70) outvoted the 2000–2999 liability range (0.30), so a
      customer-deposit liability was flagged as an abnormal credit and the balance sheet netted it against 1450.
      `AMBIGUOUS_KEYWORDS` ("deposit(s)"): when it is the only name match, the number range decides at 0.5 (review),
      and the lead sheet follows the category (H). New unambiguous phrases: security / utility deposit, deposit in
      transit (asset). **Methodology change — CEO confirmed 2026-12-07.** PR review fix: liability qualifiers win — "Security/Utility Deposits Payable", "Tenant (Security) Deposits", "Deposits Held" → liability, sheet H; the asset phrases now weigh 0.10, enough to mark the name qualified without outvoting "payable". (`classification_rules.py`,
      `account_classifier.py`, `lead_sheet_mapping.py`)
- [x] **3. Column mapping can name the account-name column.** A generic-header file mapped to the code alone flagged
      every account as suspense (no names). Optional `account_name_column` in the modal and `ColumnMapping`.
      (`ColumnMappingModal.tsx`, `column_detector.py`, `streaming_auditor.py`)
- [x] **4. "-$0.00"** on empty credit-side statement lines: `formatCurrency` prints anything that rounds to zero as
      `$0.00`. (`utils/formatting.ts`; backend Decimal exports were not affected)
- [x] **5. Portfolio card stale after "New Workspace".** POST `/engagements` now also clears the cached
      `/clients/with-engagement-summary`; an open card reloads its workspace list when the count changes.
- [x] **6. "Sign in to get started" flashed on reload** while the silent refresh was in flight: `GuestCTA` holds a
      placeholder while the session is loading (all 17+ tool pages).
- [x] Verification 2026-12-07: frontend tsc, eslint, jest 2,297/2,297, `npm run build` pass. Backend 12,268 passed;
      37 failed locally and the same 37 fail on `main` (36 = stale local `paciolus.db` schema, 1 = leftover
      `_pytest_tmp/` copies read by the Sprint 879 source scan) — CI runs a fresh DB. 14 new Sprint 918 tests.
      Commit `b074ec19`.
- [x] **PASS 2026-12-07** (Render live `c7a48372`; CEO's Chrome, signed in) CEO merges; post-merge on production: rerun the 916 file (2450 → Liability, sheet H, no abnormal flag), a
      TOTAL-row TB (the note shows), the generic-header file with Col B mapped as the name, and New Workspace on the
      portfolio card. Results: 2450 alone on sheet H ($6.0K credit), liabilities $21,000, no anomaly flags; TOTAL-row TB
      totals $145,000 with "1 summary row ("TOTAL") left out of the totals"; Col A–D file → "1000 — Cash", "6000 —
      Salaries Expense", COA quality 100%, no suspense; New Workspace → card shows "2 active workspaces" and the new
      FY2026 row at once (second workspace left on the "QA — Sprint 901" test client).
- Seen during the checks (P3; **moved to Sprint 922** items 2–3): (a) after a manual column mapping the
      pre-mapping pre-flight panel (3 HIGH issues, "Debit: Not found", a second "Proceed to Full Analysis") stays above
      the correct results; (b) "New Workspace" on a client card opens the dialog with the client unselected.

### Sprint 919: Phone menu at 0px; uploads/exports after 15 idle minutes; a stale cookie ended other sessions
**Status:** COMPLETE (2026-12-07) — #406 merged `e21dd983`, live; post-merge checks passed. **Priority:** P1 (both found on
production during the A1 iPhone check; launch-visible). **Freeze:** before 2026-12-11. **Agents:** Executor, Guardian (auth).
- [x] **1. Mobile menu invisible.** The CEO's iPhone (portrait): the menu button did nothing. The toolbar `<nav>` has
      `backdrop-blur-lg`; a backdrop-filter makes it the containing block for `position: fixed` descendants, so the
      drawer's `top: 56px; bottom: 0` resolved inside the 56px bar — measured on production: 0px tall with the blur,
      1,215px without. Every phone browser in portrait; the drawer is the only way to Dashboard/Portfolio/History/
      Settings there. The drawer now renders outside the `<nav>` as its own `Mobile navigation` landmark with
      `aria-controls`. (`UnifiedToolbar.tsx`; `UnifiedToolbarMobileDrawer.test.tsx` — 2 of 3 fail on the old component)
- [x] **2. A stale refresh cookie signed the user out everywhere.** Render log 2026-12-07: password reset on the
      iPhone 17:00:46 (revoke-all, correct) → new iPhone sign-in → 17:05:30 an old Chrome cookie presented a token the
      reset had revoked → `refresh_token_reuse_detected` → the iPhone's new session revoked. Reuse detection now
      escalates only for a token that was **rotated** (`replaced_by_hash` set) — the theft signal. A token ended by
      sign-out, password reset or "sign out everywhere" gets a plain 401 ("Sign in again") and a new
      `refresh_token_revoked_presented` security event; the compare-and-swap loser path makes the same distinction.
      Theft response unchanged. (`auth.py`, `security_utils.py`; `test_sprint_919_stale_refresh_token.py` — 6 tests,
      4 fail on the old code, the 2 theft-path tests pass on both)
- [x] **3. Uploads and exports said "Please sign in" after 15 idle minutes (every browser).** A1 rerun, Render log:
      sign-in 17:10, TB run, reload → refresh 200; after 20 idle minutes `POST /audit/preflight` 401 at 17:35:14 and no
      `/auth/refresh` followed — the page showed "Please sign in to run pre-flight checks". `apiFetch` renews on 401;
      `uploadFetch` (preflight, TB run, every testing tool, sampling, batch) and `apiDownload` (every PDF/Excel/CSV
      export) did not. New `renewSessionAfter401()` (`authMiddleware.ts`) reuses the single-flight refresh; uploads
      and downloads renew once and retry once. The 2026-12-07 145-minute Chrome pass used an `apiFetch` action, so it
      did not cover this. (`uploadTransport.ts`, `downloadAdapter.ts`; `Sprint919RenewOn401.test.ts` — 4 of 6 fail
      on the old code)
- [x] Verification 2026-12-07: frontend tsc, eslint, jest 2,306/2,306, `npm run build` pass. Backend 12,280 passed,
      37 failed locally — the same 37 that fail on `main` (stale local `paciolus.db` schema: `no such column:
      users.trial_used_at`; leftover `_pytest_tmp/`); the lockout/registration ones checked against `main`'s `auth.py`.
      9 new Sprint 919 tests (6 backend, 3 + 6 frontend).
- [x] CEO merged (#406, `e21dd983`, live). Post-merge PASS 2026-12-07: iPhone menu opens in portrait; A1 rerun passed
      (23:15–23:33 UTC, Render log). On wake the tab re-renewed on load (refresh 200, then upload 200), so the in-page
      401 → renew → retry path was not hit on the phone; it is covered by the 919 frontend tests. Original plan:
      the iPhone menu opens in portrait; **A1 rerun** — sign in, run a TB,
      reload, idle 20 minutes, upload again → "Balanced" (Render log shows 401 → refresh 200 → retry 200); (optional)
      reset the password on one device, then open the site on another with an old session — only that device is
      signed out.

### Sprint 920: "Delete client" crashed for any client with a workspace; 500s showed as "Load failed"
**Status:** COMPLETE (2026-12-07) — #407, `6c34908f`, live 23:14 UTC; migration `f914b2c6d1a3 → a920c7e1d5b3` ran (Render deploy log). **Priority:** P1 (found on
production by the CEO deleting the "QA — Sprint 901" client). **Freeze:** before 2026-12-11. **Agents:** Executor,
Guardian (data handling). **CEO decisions 2026-12-07:** delete archives the client; fix the 500 CORS gap in this sprint.
- [x] **1. Delete client → IntegrityError.** Render log 18:19–18:20: ~12 × `DELETE /clients/1` → `IntegrityError`.
      `db.delete(client)` made SQLAlchemy null `engagements.client_id` / `diagnostic_summaries.client_id` (NOT NULL;
      engagements RESTRICT by design). Engagements are archived, never deleted, so any client that ever had a
      workspace or a saved analysis could not be deleted. "Delete client" now sets `clients.archived_at`
      (migration `a920c7e1d5b3`); `client_scope` and `can_access_client` exclude archived clients, so the client, its
      engagements and their records leave every list, read and count; the client-limit, usage and dashboard counts
      skip archived clients. Account erasure and the data export query by user, so archived clients are still
      exported and still physically removed. Only the empty-client case was tested before; the role-gate matrix
      now also deletes a client with an engagement and workpaper records. (`models.py`, `client_manager.py`,
      `shared/client_access.py`, `billing/usage_service.py`, `shared/entitlement_checks.py`, `routes/activity.py`)
- [x] **2. Every unhandled 500 reached the browser without CORS headers** — the catch-all handler runs in
      Starlette's ServerErrorMiddleware, outside CORSMiddleware — so Safari said "Load failed" and Chrome "Failed to
      fetch" instead of an error. The handler now echoes an allowed `Origin` (same allow-list) with credentials and
      `Vary: Origin`; other origins get nothing. (`main.py`)
- [x] **PR #407 review (Codex P2):** the dashboard "active workspaces" count filtered engagements by creator and
      status only, so a deleted client's ACTIVE workspaces were still counted. It now joins the client and skips
      archived ones (`routes/activity.py`; the archive test asserts `active_workspaces == 0`).
- [x] **3. Copy + published policy.** Delete dialog: "Its workspaces and saved history are archived with it, not
      erased. Deleting your account removes them." Data Handling Architecture v3.3: "delete client" archives, like
      "delete engagement" (`policies.generated.ts` regenerated; compliance README version row was stale at 3.1).
- [x] Verification 2026-12-07: `test_sprint_920_client_archive.py` (5) + role-gate matrix (+2 rows); 5 fail on the
      old code. Migration/schema/storage-claims/policy/erasure/entitlement tests 528 passed (5 PostgreSQL-only
      skipped locally). Frontend tsc, eslint, jest 2,297/2,297, `npm run build` pass. Full backend 12,283 passed; the
      same 37 local failures as `main` (stale local `paciolus.db`, leftover `_pytest_tmp/`), identical list.
- [x] Merged + live 2026-12-07; migration ran (Render log, 23:13:57). CEO deleted "QA — Sprint 901" 2026-12-07: it vanished, no error. Post-merge on production: verify the migration ran (`alembic_version` = `a920c7e1d5b3`, via the
      Neon MCP); delete "QA — Sprint 901" in Portfolio → it disappears, no error.

### Sprint 921: Sprint 916 follow-ups — the validator and the multi-sheet result read account names
**Status:** COMPLETE (2026-12-07) — #408, `7e63130d`. **Priority:** P2 (CPA-visible on
`Account Number` + `Account Name` files; queued since Sprint 916). **Freeze:** before 2026-12-11. **Agents:** Executor.
- [x] **1. Classification validator got bare codes** (single sheet). It ran before the pipeline built its
      '{code} — {name}' labels, so CV-5 "inconsistent naming" had no names to compare on a code + name file. It now
      runs on the display labels like every other name-reading engine since Sprint 916; issue rows read
      "6300 — Travel costs". One-column files unchanged.
- [x] **2. Multi-sheet consolidated result keyed on bare codes** — wider than the note said: the account list and
      lead-sheet grouping classified "1000" (not "1000 — Cash") and showed no names, and the population profile had
      neither names nor classifications. Consolidation still sums by account code; names are collected per sheet
      and the list, lead sheets and profile use '{code} — {name}' with one classification pass. (`audit/pipeline.py`)
- [x] Verification 2026-12-07: `test_sprint_921_code_name_followups.py` (5; 3 fail on the old pipeline, the 2
      one-column/consolidation invariants pass on both). ruff clean; mypy: no errors in `pipeline.py`. Full backend 12,284 passed; the same 37
      local failures as `main` (stale local `paciolus.db`, leftover `_pytest_tmp/`).
- [x] **Codex review (#408, P2):** the consolidated classification ignored a supplied Account Type column, so the
      profile could call a typed-Asset "Director loan" a liability while the category totals said asset. It now uses
      `resolve_category` with the per-sheet supplied types, as each sheet does. +2 tests (both fail on the previous
      commit); 746 related backend tests pass.
- [x] CEO merged 2026-12-07 (`7e63130d`); post-merge: none required on production (covered by tests); optional — a two-sheet workbook with
      Account Number + Account Name shows "1000 — Cash" in the lead sheets.
