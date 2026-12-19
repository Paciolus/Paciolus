# Sprints 924, 976 and 978 — archived 2026-12-19

Moved verbatim from `tasks/todo.md` Active Phase (Sprint 924 updated with its 2026-12-19 production check).

### Sprint 924: Trial balance and upload error messages (launch review quick wins)
**Status:** COMPLETE — merged 2026-12-09 (`62427cbb`, #414; frontend only, live on Vercel); post-merge checks passed 2026-12-13 and 2026-12-19. **Priority:** P3 (QE-2, QE-3, QE-4, QE-11, QA-8 from the 2026-11-30 review).
**Agents:** Executor, Designer. Branch `sprint-924-tb-upload-errors`. Frontend only, no backend or API change.
- [x] **QE-2** — TB "Download PDF" sits right under the totals (was below the lead sheets and the FS preview);
      `AuditResultsPanel.tsx`. Test: `AuditResultsPanel` "puts the report download right under the totals…".
- [x] **QE-3** — a file of the wrong type, or over the size limit, is refused before upload with a message under the
      drop zone, on the 8 tools that ignored it silently (AP, payroll, fixed assets, inventory via the shared shell; JE,
      revenue, AR aging, statistical sampling) and on the TB (pre-flight no longer uploads it). New
      `uploadFileProblem` (`utils/fileFormats.ts`), `useUploadFileCheck`, `FileProblemNotice`. Tests:
      `UploadFileCheck.test.tsx`, `useTrialBalanceFileCheck.test.ts`, the AP/JE/revenue page tests.
- [x] **QE-4** — TB upload failures 413/415/429/5xx/network use the testing tools' copy (`getActionableError`, moved to
      `utils/uploadErrors.ts`) instead of "Failed to analyze file (500)". Test: `trialBalanceUpload.test.ts`.
- [x] **QE-11** — TB drop zone shows a sage focus ring when its file input has keyboard focus (WCAG 2.4.7); the input is
      named "Upload a trial balance file". Test: `TrialBalancePage` "shows keyboard focus on the drop zone…".
- [x] **QA-8** — dashboard says "Welcome" (not "Welcome back") until the account has a client or a tool run; the
      activity list says "Summary only — re-upload to see detail." and the rows no longer have a hover lift that looked
      clickable. Test: `DashboardWelcome.test.tsx` (separate from `DashboardPage.test.tsx`, which #413 edits).
- Checks: all 25 new behaviour tests fail with the source changes reverted; tsc, eslint, jest 2,342/2,342 and
  `npm run build` pass.
- [x] CEO merges (after #413 — both touch `dashboard/page.tsx` in different places; merge checked clean); post-merge on
      production: drop a `.png` on the TB and on AP testing → the message, no upload; Tab to the TB drop zone → ring;
      TB results show "Download PDF" under the totals.
      **PASS:** `.png` refused before upload (2026-12-13, CEO). 2026-12-19 (session, production, CEO's signed-in Chrome):
      Tab from "Engagement Details" lands on the file input "Upload a trial balance file" with `:focus-visible` and the
      drop zone shows the sage-700 outline; after a run of `tests/qa/paciolus_test_tb_fy2025.csv` (Balanced, 117 rows)
      the PDF button sits right under the totals — now labelled "Export Diagnostic Summary" (renamed by a later sprint).
- [x] P3 (found 2026-12-08; note only, not fixed; still present 2026-12-18): a firm or engagement **materiality default
      can start the TB audit ~300 ms after a file is picked**, alongside pre-flight. `useTrialBalanceUpload.ts`, the
      debounced recalculation effect (~line 313) returns early while no file is selected, so `prevThresholdRef` keeps
      the initial threshold when the default (`practiceSettings.default_materiality`) is applied. Picking a file then
      reads as a threshold change and schedules `runAudit` 300 ms later, racing pre-flight. Likely fix: record the
      threshold in the early-return path (or skip recalculation until a first run exists); test: set a default, pick a
      file → only pre-flight runs.
      **Fixed in Sprint 979** (see `tasks/todo.md`).

#### Sprint 976: Follow-ups from Sprints 969–975 (P2) — Complexity 3/10
**Status:** COMPLETE — merged 2026-12-17 (#471, `4ea2f16d`), live on Render and Vercel. **Agents:** Executor, Designer, Critic.
- [x] `/login` and `/register` accessibility: the "Remember me" and terms boxes were `div role="checkbox"` with no
      name, and clicking their text did nothing → native checkboxes (`sr-only peer`) inside the label; submit buttons
      obsidian-900 on sage-500 (failed contrast) → oatmeal-50 on sage-700 (palette tokens only, per review). axe at 1440/390: 0 violations; label click toggles.
- [x] Token refresh on a 429. **Correction:** the "retry every ~1.5 s" was the sweep's own page loads (one refresh per
      full load), not an app loop. The real issue: one 429 signed the user out with a "session ended" notice.
      `refreshAccessToken` now waits (Retry-After, else 2 s, max 10 s) and retries once; a second 429 never ends the
      session — a signed-in user stays signed in, a page load just stops loading (PR #471 Codex review: Retry-After is
      not readable cross-origin and the auth window is a minute). `authRefresh429.test.tsx`.
- [x] Workspace footer year: "2025 Paciolus." → "© {current year} Paciolus LLC." (as the marketing footer).
- [x] JE and TB guides: **no change** — both engines use three tiers ($100k / $50k / $10k; `ROUND_AMOUNT_PATTERNS_3TIER`,
      `classification_rules.ROUNDING_PATTERNS`); only AP, payroll and revenue use the $25k tier. The guides were right.
- [x] Sampling memo step 3: "the period under examination" → "the period tested" (L-12).
- [x] Samples regenerated (all 21 in `sample-reports/`); the five /demo PDFs copied from them, so each carries the
      Sources and dates line. The old JE public sample (no source left to regenerate it) is replaced by the generated
      one (8 → 6 pages; TB 7 → 8); /demo page counts updated.
- Not code: L-14, L-15, L-19 stay with counsel (Sprint 863). The Data Handling v3.2 history note is a dated record of
  that version and stays as written.

### Sprint 978: Workers give memory back after a large parse (load-test finding, CEO OK 2026-12-18)
**Status:** COMPLETE — merged 2026-12-18 (#473, `16e4afdb`), live on Render. **Agents:** Executor, Guardian.

- [x] `shared/parse_concurrency.py`: when the last parse slot in a process is released, `gc.collect()` +
      glibc `malloc_trim(0)` (skipped where there is no glibc; never raises). Not run while another parse still holds
      a slot, so a busy worker is not slowed.
- [x] `backend/Dockerfile`: `MALLOC_ARENA_MAX=2` as an image default (versioned instead of a dashboard-only env var;
      a Render env var still overrides it).
- [x] Tests: trim once when the last slot frees, only at the outermost nested slot, also after a failed parse;
      no-glibc path; the Dockerfile setting.
- [x] Re-run 2026-12-18 18:19–18:30 UTC on `16e4afdb` (two different 96.9 MiB TBs, both tabs at once): all four
      requests 200, one instance, no restart. Memory: baseline 429 MB → pre-flight peak 1.29 GB, **fell back to
      ~810 MB** → full-run peak **1.58 GB** (was 1.73) → **settled at ~913 MB** (was 1.71 GB and held). Request times
      (67 s pre-flight, 161 s full) include the browser upload — CPU sat near zero while the bodies arrived — so they
      are not comparable with the earlier run. A 161 s request returned 200: with UvicornWorker the 120 s
      `GUNICORN_TIMEOUT` is a worker-heartbeat limit, not a request limit, so finding (2) below is not a cutoff.
