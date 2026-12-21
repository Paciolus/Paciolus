# Sprints 979–990 Details

> Archived from `tasks/todo.md` Active Phase on 2026-12-21.

---

### Sprint 979: A materiality default no longer starts the TB audit when a file is picked (P3)
**Status:** COMPLETE — merged 2026-12-19 (#476, `c2e54c5d`), live on Vercel. **Agents:** Executor, Critic. Frontend only. Found 2026-12-08 (note kept under
Sprint 924 by #475).
- [x] `useTrialBalanceUpload.ts`: the debounced recalculation re-runs a file only after a run of that file exists
      (`lastRunRef.current?.file === selectedFile`). Before, the effect returned early while no file was picked, so its
      previous threshold stayed at 500; a firm default (`default_materiality`) or engagement performance materiality
      applied before the pick then read as a change, and `runAudit` started 300 ms after the pick, racing pre-flight.
      Chosen over "record the threshold in the early return" because that leaves two cases open: a default that
      arrives after the pick, and a slider move before the first run.
- [x] Test `useTrialBalanceUploadDefaultRace.test.ts` (5): firm default + pick → no upload; engagement PM + pick → no
      upload; slider before the first run → no upload; slider after a run → one re-run at 300 ms with the new
      threshold; a new file does not re-run on the old file's run. 4 of 5 fail with the fix reverted.
- [x] tsc, eslint, jest 2,588/2,588, `npm run build`; full backend suite.
- [ ] After merge (production, optional): with a firm default set, pick a TB → only pre-flight runs (Network: one
      `/audit/preflight`, no `/audit/trial-balance` until "Proceed").


---

### Sprint 980: Export filenames drop the uploaded file's extension (Sprint 949 item, P3)
**Status:** COMPLETE — merged 2026-12-19 (#477, `dfd7373e`). **Agents:** Executor, Critic. Backend only, no migration.
- [x] `shared/filenames.safe_download_filename` removes one trailing upload extension (every extension in
      `file_formats.FORMAT_PROFILES`, any case) before building the name: `sample_tb_demo.xlsx` →
      `sample_tb_demo_Diagnostic_<timestamp>.pdf` (was `sample_tb_demo.xlsx_Diagnostic_…`). Every export that names
      itself after the upload goes through this function (`export/transport.py`, memo PDFs, CSV exports, bank rec).
      Other dots are kept (`tb.v2.final.xlsx` → `tb.v2.final_…`); a name without an upload extension is unchanged.
- [x] Test `test_sprint980_download_filename_extension.py` (9; 7 fail on the old code); the 61 injection tests pass.
- [x] Full backend suite 13,291 passed; tsc, eslint, jest 2,583, build.
- [ ] After merge (production, optional): download a TB diagnostic PDF → the name has no `.xlsx_`/`.csv_`.


---

### Sprint 982: Lead-sheet cards readable (Sprint 949 item, P2)
**Status:** COMPLETE — PR #487 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). **Agents:** Designer, Executor. **Priority:** P2. Frontend
only. Closes the Sprint 949 lead-sheet item (found with the Northwind Supply sample file).
- [x] Colour by section: new `leadSheetSections.ts` maps the backend's category text ("Current Assets", "Cost of
      Sales", …) to a section. Balance-sheet sections get a solid letter badge and matching top rule (assets sage-700,
      liabilities clay-700, equity obsidian-800, oatmeal-50 text); income-statement sections an outlined badge in the
      same hues (revenue sage, expenses clay, text via `theme-success-text` / `theme-error-text`); Other/Unclassified
      neutral (`border-theme-hover`, `content-secondary`). Oat & Obsidian tokens only; design-token lint passes.
- [x] Amounts in full: the card totals were abbreviated (`$1.2M`); now `$12,345,678.90`, `font-mono tabular-nums`, one
      row each (label left, amount right; a long amount wraps under its label, never cut). Card no longer
      `overflow-hidden`; framer `layout` dropped (it scaled the card while the list opened).
- [x] Expanded list not clipped: removed the `max-h-64` scroll box; the list grows with its accounts. Account names
      wrap instead of `truncate max-w-[200px]`; amount cells don't wrap. Header has `aria-expanded`.
- [x] Section filter fixed in passing: it compared the category to `'asset'` / `'liability'` / `'expense'` exactly, so
      those three filters showed nothing for any upload. Now filters by the same section mapping.
- [x] Test `LeadSheetCard.test.tsx` (21; 7 fail on the old components). Checked visually on a local dev build with a
      temporary preview page (not committed): colours, full amounts, 24-account list fully shown.
- After merge: open the TB tool with the sample file on paciolus.com, check the cards and expand one long sheet.


---

### Sprint 981: Financial statements readable on the light theme (Sprint 949 item, P2)
**Status:** COMPLETE — merged 2026-12-19 (#478, `736c363e`), live on Vercel; production check passed. **Agents:**
Designer, Executor. Frontend only. Closes the Sprint 949 light-theme contrast item.
- [x] `StatementTable.tsx` and `CashFlowTable.tsx` sit on a theme-aware card (`bg-surface-card`) but used fixed
      dark-theme text (`oatmeal-100/200/300`, headers `oatmeal-500/600`) and `obsidian-500/600` rules. Now the theme's
      tokens: totals and subtotals `content-primary`, line items `content-secondary`, headers and lead-sheet refs
      `content-tertiary`, rules `border-theme` / `border-theme-hover`. Same classes the rest of the app uses on both
      themes; no generic Tailwind colours.
- [x] Each amount cell has one text colour: a negative line item carried both `text-oatmeal-300` and `text-clay-700`
      (CSS order decided). Negatives and the UNRECONCILED badge use `text-theme-error-text`, as the preview's other
      error text does.
- [x] Test `FinancialStatementsThemeColors.test.tsx` (3; all fail on the old components).
- [x] tsc, eslint, jest 2,586/2,586, `npm run build`; full backend suite 13,282 passed.
- [x] After merge (production): a TB run → Financial Statements preview → Balance Sheet, Income Statement and Cash
      Flow readable on the light theme (subtotals not faint). **PASS 2026-12-19** (session, `tests/qa/paciolus_test_tb_fy2025.csv`).


---

### Sprint 983: Engagement details reach the PDF cover (Sprint 949 item, P2)
**Status:** COMPLETE — PR #483 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). **Agents:** Executor, Critic. **Priority:** P2. Backend +
frontend, no migration.
- [x] Cause: the TB page kept the Engagement Details panel in page state and never sent it. `AuditResultInput`
      declared only `prepared_by`/`reviewed_by`, so even a sent client name would have been dropped; the cover read "—".
- [x] TB Diagnostic Summary (`/export/pdf`): `AuditResultInput` gains `client_name`, `fiscal_year_end`,
      `engagement_period` (max 200 each) and `report_status` (`Draft`|`Final`); `prepared_by`/`reviewed_by` capped at
      200. `generate_audit_report` puts them on the cover. The signoff block still needs `include_signoff` (unchanged).
- [x] Same gap on the other TB-page PDFs, fixed: financial statements PDF (`entity_name`, `period_end`, `prepared_by`,
      `reviewed_by`, new `report_status`; cover printed "—" for preparer/reviewer and "Financial Statements" as the
      client when blank — now "—"); pre-flight, population profile, expense category and accrual completeness memos
      (requests now carry client/FYE/period/preparer/reviewer; their covers now print preparer and reviewer, as the
      testing memos already do).
- [x] Frontend: `utils/engagementCoverFields.ts` maps the panel to each request (trimmed, blanks left out → "—");
      `DownloadReportButton`, `FinancialStatementsPreview`, `useTrialBalanceExports` (via `useTrialBalanceAudit`)
      send them. Panel inputs get `maxLength=200`.
- [x] Not changed: `/export/excel` has no caller on the TB page. Memo covers still always read "Status: Draft" — the
      memo request model has no status field (adding one touches all 18 memo generators; left for a follow-up).
- [x] Tests: `test_sprint983_pdf_cover_details.py` (24; cover text read back with pypdf: TB PDF incl. a route round
      trip, FS PDF, the four memos, 200-char caps, status values) and `EngagementCoverFields.test.tsx` (8; request
      bodies, blanks left out, `maxLength`). Re-recorded, cover-only changes: `memo_render_snapshot.json` (5 cases ×
      2 brandings, page 1 now prints preparer/reviewer) and sprint819 `route_export_pipeline` (FS cover "Client —").
- [x] Backend: the new file + 25 PDF/memo/export test files (915 passed) + 28 files touching these models or the
      sprint819 snapshots (689 passed); ruff. Frontend: tsc, eslint, jest 2,599/2,599 (269 suites), `npm run build`.
- [ ] After merge (production, optional): fill Engagement Details on the TB page, run a TB, download the Diagnostic
      Summary PDF → the cover shows the client, FYE, period, preparer, reviewer and status entered.


---

### Sprint 986: No blocking database work on the event loop (council 2026-11-25 C-04)
**Status:** COMPLETE — PR #482 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). **Agents:** Executor, Guardian (a session is never
shared across threads), Critic (no behaviour change). **Priority:** P2 (performance; CEO lifted the hold).
Finishes Sprint 890 (15E): same pattern — `session_scope: SessionScope = Depends(get_session_scope)` and each
database unit a synchronous function with its own session, run through `asyncio.to_thread`.
- [x] `POST /audit/trial-balance` (`routes/audit_pipeline.py`): format gate + dedup reservation one unit; materiality
      lookup; currency conversion + run recording in the analysis thread (session opened after the engine); failure
      recording and the C-08 dedup release in the thread pool.
- [x] `ar_aging`, `bank_reconciliation`, `three_way_match`, `sampling` (design + evaluate): tier/quota gate and run
      recording (success and failure) off the loop. `audit_flux`: gates + materiality one unit; recording + ISA 520
      expectation proposals one unit. `currency` upload: tier gate and rate-table save.
- [x] Found by the sweep (same pattern, fixed): `POST /audit/inspect-workbook` and `POST /audit/preview-pdf` ran the
      format gate (an entitlement read) on the loop. No other `async def` in the backend does session work; the only
      exception is `main.lifespan` startup cleanup (runs before serving; allow-listed in the guard).
- [x] `shared/tool_run_recorder.record_failed_run(session_scope, …)` for the error paths.
- [x] Tests `test_sprint_986_no_sync_db_in_async.py` (17): AST guard over every backend `async def` (no `Session`
      parameter, no `session_scope()`/`SessionLocal()`/`get_db()` call, no `db.*` call or `db` argument in its own
      body; allow-list checked for staleness; self-test of the guard), plus event-loop probes for each route's gate,
      the TB/flux recording, the TB materiality lookup and the rate-table save. All 15 probes + guard fail on `main`.
- [ ] Not changed, for the CEO: `POST /audit/sampling/design` answers **500** when the population has fewer than 5
      non-zero items (the `insufficient_population` result fails `SamplingDesignResponse`). Pre-existing on `main`;
      a separate fix.
- [ ] After merge (production): one TB run (with a re-run of the same file → 409, then `force_resubmit`) and one
      testing-tool run complete as before; Sentry shows no new errors on these routes.


---

### Sprint 989: sentry-sdk 2 → 3 with the PII defaults reviewed (supersedes Dependabot #444)
**Status:** COMPLETE — PR #486 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). **Agents:** Guardian (no new PII), Executor.
**Priority:** P2 (#444 alone would crash the backend at startup: 3.x rejects four of our `init` options).
- [x] `sentry-sdk==3.1.0` (cherry-picked #444; `[fastapi]` extra dropped — 3.x has no per-integration extras).
- [x] `shared/sentry_scrubber.py`: `send_default_pii` / `include_local_variables` / `include_source_context` →
      `data_collection` with **every** category set explicitly (no user/IP, cookies off, headers allow-listed to the
      five safe ones, no bodies, no query strings, no SQL params, no frame locals or source lines, GraphQL/GenAI/MCP
      off); `attach_stacktrace=False` (3.x default flipped to True); `max_request_body_size="never"`; Sentry Logs
      dropped (`before_send_log`). `before_send` also drops `request.env` and `user`.
- [x] `before_send_transaction` → `before_send_span` (3.x sends spans): strips query strings, client address,
      `user.*`, cookie attributes and non-allow-listed header attributes.
- [x] Logging integration is no longer on by default in 3.x: `sentry_integrations()` adds it back for ERROR
      events only (`level=None` = no Sentry Logs, no breadcrumbs), so logged errors still reach Sentry as before.
- [x] `shared/memory_budget.py`: `push_scope` (removed in 3.x) → `new_scope`.
- [x] Tests: `test_sprint_989_sentry_pii_defaults.py` (5) — resolved options keep PII off; every `data_collection`
      category named; 2.x-equivalent options; logging integration events-only; a real FastAPI request with cookie,
      auth, IP, X-Forwarded-For, referer, query string and JSON body → none of it in the captured envelopes, and the
      error + ERROR log still arrive. Updated: `test_sentry_integration.py`, `test_memo_memory_budget.py`,
      `test_sprint_879_log_redaction.py`. Docs: SDK version/PII lines in two internal docs.
- [ ] After merge (production): Render deploy live with the merge SHA (a bad option would fail startup); check the
      next real error event in Sentry — exception type kept, message
      `[redacted]`, no user/IP/cookies; performance view shows spans (3.x streams spans instead of transactions,
      so dashboards built on transaction names may need a look).


---

### Sprint 990: framer-motion 14 → 15
**Status:** COMPLETE — PR #488 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). Supersedes Dependabot #449 (not closed). **Agents:**
Executor, Guardian. **Priority:** P3 (dependency currency; the Sprint 947 "later" list).
- [x] Cherry-picked #449 (`661e6274`, `git cherry-pick -x`): framer-motion 14.14.0 → 15.0.2, motion-dom 15.0.2,
      motion-utils 15.0.0. Lockfile from Dependabot, not regenerated; `npm ci` clean.
- [x] v15 breaking changes checked against our code: SVG values written as styles / `pathSpacing` default (no
      `motion.<svg>` elements, no `pathOffset`/`pathSpacing`); `layout`/`drag` now load on demand (22 files use
      `layout`, none use `drag`; the lazy chunks are bundled and load from `'self'`, allowed by the
      `'strict-dynamic'` CSP); exiting elements get `inert`; `opacity: 0` mounts as `0.001`. No code change needed.
- [x] Jest framer mocks unchanged; full jest, build, lint and `tsc` pass. Production build served locally: home
      page animates, no console errors.
- After merge: on paciolus.com check an animated page (home, TB tool results) for console/CSP errors and that
      layout animations (e.g. expanding cards) still run.


---

### Sprint 987: Drop duplicate indexes (Sprint 821 item 1)
**Status:** COMPLETE — PR #480 merged 2026-12-21 via #498 (`45d68d2f`); live on Render + Vercel (verified 2026-12-21). Migration `b987c4d2e1f0` applied on Neon (checked: head, 2 new indexes, 0 duplicate PK indexes). **Agents:** Executor, Guardian, Critic. **Priority:** P3
(write cost and disk; no behaviour change). Backend + one Alembic migration (`b987c4d2e1f0`, runs on production at deploy).
- [x] Re-count against the chain at head (`a920c7e1d5b3`): **28** (not 26) `primary_key=True, index=True` columns, each
      a non-unique `ix_<table>_id` beside the primary key's own unique index; all 28 exist in the baseline.
- [x] **10** (not 2) single-column indexes whose column leads a composite index or unique constraint on the same table:
      `ix_tool_activities_user_id`, `ix_team_activity_logs_organization_id`, plus `analytical_expectations`,
      `follow_up_items`, `tool_runs`, `uncorrected_misstatements` (`engagement_id`), `follow_up_item_comments`
      (`follow_up_item_id`), `dunning_episodes` (`subscription_id`), `promo_redemptions` and `tool_sessions` (`user_id`,
      covered by their unique constraints). Every one is a foreign key; each keeps its covering composite, so no foreign
      key loses its index (asserted by a test).
- [x] `index=True` removed in 13 model files; migration drops the 38 (`DROP INDEX IF EXISTS`, one transaction,
      `SET LOCAL lock_timeout = '5s'` on PostgreSQL). No `CONCURRENTLY` (no precedent; cannot run in env.py's
      transaction; tables are small). Downgrade recreates all 38 with the baseline's names.
- [x] Found while adding an index-parity guard: the models declare `ix_analytical_expectations_archived_at` and
      `ix_uncorrected_misstatements_archived_at` (`SoftDeleteMixin`) and the chain never built them, so production lacks
      both. The migration creates them (additive); downgrade drops them.
- [x] Test `test_sprint_987_duplicate_indexes.py` (7): no PK double index and no composite-prefix duplicate in the models;
      each covering composite still exists; **chain-vs-ORM index parity** on SQLite (Sprint 737/797 guards compare
      tables, columns and FKs only); up → down → up on SQLite; the same on PostgreSQL (`backend-tests-postgres` job only;
      no local PostgreSQL). The prefix and parity tests fail with one `index=True` put back.
- [x] Guards: `test_alembic_models_parity.py`, `test_migration_baseline_sprint_901.py`, `test_destructive_migration_guard.py`,
      `test_model_registry.py` pass; 32 model/route test files touching the changed tables: 635 passed.
- [ ] Before merge: if Sprint 988 (impersonation revocations, also a migration off `a920c7e1d5b3`) merges first,
      re-point this revision's `down_revision` to 988's revision (or add a merge revision).
- [ ] After merge (production): Render deploy log shows `Running upgrade a920c7e1d5b3 -> b987c4d2e1f0` (or from 988's
      revision); `/health/ready` 200; Render live SHA = the merge commit.


---

