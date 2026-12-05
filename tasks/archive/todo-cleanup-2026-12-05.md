# Todo cleanup — 2026-12-05

Items removed from `tasks/todo.md` because they were done, verified, superseded or had no open item. Each keeps its
original text; the **Closed** line says why.

## Hotfix entries (merged)

> - [2026-12-04] (this PR): pin `opentelemetry-api<1.46.0` — 1.46.0 (published 2026-12-04 17:20 UTC) changed
>   `get_logger()`, and fastapi 0.162.0's native telemetry then raises TypeError on every request (all 500s; the app still
>   boots). Render builds with no cache and has no health-check path, so the next backend deploy would have gone live
>   broken. Caught by CI "Backend Docker Image Boots" on #387 (backend/requirements.txt).
> - [2026-11-30] (this PR): `main` red after #342 — not #342: CI installed pypdf 7.2.0 (local 7.1.1), which changes the
>   spaces it reconstructs between glyphs (e.g. between adjacent table cells) for unchanged PDFs. The memo-render and
>   Sprint 819 route snapshots now compare extracted text with whitespace removed (positions, fonts and content streams
>   still pinned); re-recorded under 7.1.1, pass under 7.1.1 and 7.2.0; a disclaimer wording change still fails.
> - [2026-12-01] (this PR): launch-readiness review (`reports/launch-readiness-2026-11-30.md`) lined up — Sprints
>   903–906, CEO asks, post-launch quick wins; CEO decisions 2026-12-01 recorded (goal date, 30-day refund at launch)
>   (`tasks/todo.md`, `tasks/ceo-actions.md`, `tasks/EXECUTIVE_BLOCKERS.md`).
> - [2026-12-01] #372: Dependabot batch — @sentry/nextjs 11.20.0, recharts 3.11.2, lint-staged 17.6.3, pypdf>=7.2.0,
>   hypothesis>=6.170.23 (replaces #364, #352, #347).
> - [2026-12-04] (this PR): CEO session — backup token done, A2 DNS done, SendGrid 401 found → Sprint 915 Resend
>   (`tasks/todo.md`, `tasks/ceo-actions.md`).
> - [2026-12-03] (this PR): failed-run triage (Sprint 913 backup trigger, #374, stale DR issues, expected-red
>   #350/#343) and the business bank account CEO action (`tasks/todo.md`, `tasks/ceo-actions.md`).

## START HERE and backlog items

> **Failed-run triage 2026-12-03 22:56 UTC** (from Gmail `Paciolus/Alerts` + `gh run list`; latest run per
> workflow/branch since 2026-11-20). Everything else that failed in that window has a newer green run on the same branch.
> - [x] **Sprint 913 (P0) — move the backup trigger off GitHub cron.** Merged 2026-12-04 (#383); waits only on the CEO
>       token (morning list item 1). GitHub started *none* of the 2026-12-03 slots
>       (01:41, 07:41, 13:41, 19:41 UTC); the only backups since 2026-12-02 04:33 are the two manual runs. **Until 913
>       ships, take a manual backup every session** (`gh workflow run backup-pg-dump.yml`): the latest manual backup
>       (run 47232696390, started 2026-12-04 00:01 UTC) leaves the 26 h freshness window at about **2026-12-05 02:00 UTC**,
>       and the Sentry cron monitor may alarm before that. See Sprint 911.
> - [x] **Issue #374 — closed 2026-12-04:** manual DR test PASS (run 47234236094). Was: DR Test FAIL 2026-12 (run 46786667253). Only `r2_latest_backup` failed (newest dump 29.06 h old,
>       limit 26 h) — the same missed-cron cause; Neon PITR and the restore drill **passed**. Close #374 after 913 ships
>       and a manual `dr-test` run passes.
> - [x] **Closed 2026-12-04 as superseded: stale DR issues #130, #131, #152, #153, #159–#164** (May–Sep 2026, the outage era): superseded by the restored
>       backups and Sprint 909's PASS. Close as superseded (one comment pointing at #374 / Sprint 909).
> - Expected red, no action: **#350 stripe 17** (`test_stripe_sdk_contract.py` pins SDK 16 and API `2026-09-30.endive` —
>   HOLD per the Dependabot decision below) and **#343 eslint 10** (`ERESOLVE`: `eslint-plugin-import@2.32.0` peers
>   eslint ≤9; also the source of the Vercel "Preview deployment failed" emails). Closed dependabot branches with red
>   last runs (python docker, npm/pip minor-and-patch 11-30) need nothing.

**Closed 2026-12-05:** every item done — Sprint 913 merged and live (CEO token set 2026-12-04, Render-triggered backups succeeding), #374 and the stale DR issues closed. The expected-red Dependabot notes live under the Dependabot decision.

> - [x] **Sprint 903** — money path and paywall copy (A3, A5, A6, A8, SC-2, CO-3). Merged 2026-12-01 (#365, `33f361fb`).
>       Its cutover steps are in Phase 4.1 below. Found 2026-12-01: production has **no `STRIPE_SECRET_KEY` at all**
>       (boot log "Billing features disabled"), so `/health/ready` shows no `billing` entry and no test-mode checkout can
>       run on production until the key is set — the Phase 4.1 key swap is the first time billing runs there.
  **Closed 2026-12-05:** merged 2026-12-01 (#365); its cutover steps are under Phase 4.1.

> - [x] **Sprint 904** — memo wording a CPA would challenge (A4 first; AE-3, AE-4, AE-6). Merged 2026-12-01 (#367,
>       `db0a7e92`); still open: the AE-4 sample regeneration (CEO session) and the AE-2 fallback (only if #336 is
>       unsigned on 2026-12-12).
  **Closed 2026-12-05:** merged 2026-12-01 (#367); AE-4 regeneration is the CEO ask "Public JE sample memo"; the AE-2 fallback is #379 (dated item, 12-12).

> - [x] **Sprint 905** — launch observability and change control (A7, GU-2, GU-4). Merged 2026-12-01 (#366, `5723da34`);
>       Sentry alerts set up the same day (backup cron alert, error-volume alert).
  **Closed 2026-12-05:** merged 2026-12-01 (#366); Sentry alerts set up the same day.

> - [ ] **Sprint 906** (P1, before public launch) — first-session honesty and help (UX-2…UX-7). Merged 2026-12-01 (#368,
>       `913304cc`); UX-5 browser pass done 2026-12-02 (local, fresh DB): signup pushes
>       `/verification-pending` first and the register redirect effect never fires — the `justRegisteredRef` guard holds.
>       (Locally the page then moves on to `/dashboard` because development auto-verifies without SendGrid; production
>       keeps the user unverified.) The optional `beforeunload` prompt shipped in Sprint 910.
  **Closed 2026-12-05:** merged 2026-12-01 (#368); UX-5 browser pass done 2026-12-02; beforeunload shipped in Sprint 910 (#376).

> - Also merged 2026-12-01: Sprint 907 R2 boto3 (#369, `33ad622a`) and Sprint 908 QP-1 (#370, `7fb08070`). Details of
>   903–908: [`archive/sprints-903-908-details.md`](archive/sprints-903-908-details.md). Live deploy = `7fb08070`
>   (Render, checked 2026-12-02 00:06 UTC).
  **Closed 2026-12-05:** detail in archive/sprints-903-908-details.md; live deploy is now 630769e2 (2026-12-05).

> - [x] Sprint 859: the daily Render log line reads `tls=pooler-skip, sslmode=require` (verified 2026-11-30 03:01 UTC).
  **Closed 2026-12-05:** verified 2026-11-30.

> - [x] **Sprint 902 — PR #361** merged 2026-12-02 (CEO decisions 2026-11-30): JE unusual-combinations minimum
>       300, revenue memo shares bounded, "not annualized" ratio note, backup retention 30 daily + 3 monthly. Changes
>       runtime behaviour and published retention, so the CEO merges it; then confirm the deploy SHA.
  **Closed 2026-12-05:** merged 2026-12-02; its one follow-up moved to the quick-wins backlog.

> - [x] **Sprint 909** — Neon point-in-time restore drill, automated as `neon-pitr-drill.yml`; merged #373
>       (`c2cd5f24`), first run PASS 2026-12-02. One open check below (first run on a `snapshot_at` backup).
  **Closed 2026-12-05:** the open check is done — run 47463358124 (2026-12-05 01:45 UTC) PASS on all 7 checks on `paciolus-20261203T183537Z`, the first backup with `snapshot_at` (exact restore point, row counts match).

> - [x] **A7 — Sentry alert recipient:** done 2026-12-01 — "Error spike: an issue >10 events in 5 min (production)" emails
>       the account owner (checked in Sentry 2026-12-03, rule 6437340). Nothing left for the CEO.
  **Closed 2026-12-05:** done 2026-12-01.

> - [x] **QP-1 — decided (CEO 2026-12-01): keep paid access while Stripe retries;** drop to Free only at cancellation
>       (dunning: 7 days after the third failure). Sprint 908 implements it (`PAID_ACCESS_STATUSES`, FAQ + dunning emails).
  **Closed 2026-12-05:** implemented in Sprint 908 (#370).

> - [x] Confirm the four `R2_EXPORTS_*` env vars on Render — checked 2026-12-01: set, but the image lacked boto3, so R2
>       was never used (Sprint 907 fixes it; engineering, no CEO step left).
  **Closed 2026-12-05:** done 2026-12-01; Sprint 907 fixed boto3.

>       - #345 **@testing-library/jest-dom 8:** merged 2026-12-01.
  **Closed 2026-12-05:** merged 2026-12-01.

> - [x] Sprint 907: `/health/r2` → `"r2":"reachable"`, bucket `paciolus-exports` (checked 2026-12-02 00:31 UTC). Left: one
>       share round-trip on a Professional test account when one exists.
  **Closed 2026-12-05:** R2 reachability checked 2026-12-02; the share round-trip stays open.

> 1. ~~**Backup token**~~ **Done 2026-12-04 19:27 UTC.** `GITHUB_DISPATCH_TOKEN` set on `paciolus-backup-trigger`;
>    manual run successful, dispatched backup run 47408496983 succeeded. Backups now start from Render every 6 h. Open:
>    write the token's expiry date into `docs/runbooks/backup-restore.md` (credential table) once the CEO reads it off GitHub.
  **Closed 2026-12-05:** done; only the expiry date remains (kept in the list).

- [x] QA-7 (S) — done in Sprint 910. TB headline card uses `formatCurrency` ("$1,412,330.8", "$-12.5" today — `AuditResultsPanel.tsx:128-136`).
  **Closed 2026-12-05:** done in Sprint 910 (#376).

- [x] QE-5 (S) — done in Sprint 910. `CORSMiddleware` outermost so 403/413/429 reach the browser (`backend/main.py:239` vs `:274/280/297`; noted under Sprint 874).
  **Closed 2026-12-05:** done in Sprint 910 (#376).

- [x] CO-5 (S, before 2027-02-01) Weekly manual deletion runbook — `docs/runbooks/account-deletion.md` (2026-12-04; erase
      flow verified on a local backend; `scripts/set_superadmin.py` fixed — it crashed mapping `Engagement`). The CEO
      runs it every Monday (see CEO asks); a job replaces it once accounts carry a termination date (Sprint 888).
  **Closed 2026-12-05:** done 2026-12-04 (#384); the Monday chore is in the CEO list.

- [x] Related: `CORSMiddleware` sat inside `CSRFMiddleware`, so CSRF 403s carried no CORS headers — fixed in Sprint 910
      (QE-5, CORS outermost).
  **Closed 2026-12-05:** fixed in Sprint 910 (#376).

- [x] G. 14G: moved to Sprint 901 (CEO 2026-11-30: the recommended baseline, production's labels).
  **Closed 2026-12-05:** moved to Sprint 901 (merged).

## Sprint 910: Launch defects a first user meets — error responses, headline numbers, lost results

**Closed 2026-12-05:** merged 2026-12-04 (#376, `fb7e00e1`); the post-merge 429 check passed 2026-12-05 (listed under post-merge checks).

**Status:** IN PROGRESS — PR open 2026-12-03 (branch `sprint-910-launch-defects`). **Priority:** P1 (freeze-exempt:
defects a CPA hits; CEO 2026-12-02 "go ahead with any items you can do right now"). **Agents:** executor, guardian.
**Complexity:** 3/10.
- [x] **QE-5 — CORS outermost** (`backend/main.py`): `CORSMiddleware` is now added last, so CSRF/impersonation 403,
      body-size 413 and default rate-limit 429 responses carry `Access-Control-Allow-Origin` and the browser shows the
      real message instead of "Unable to connect to server" (also the Sprint 874 related note). Preflights are answered
      before rate limiting. Unchanged: a bare unhandled 500 is answered by Starlette's `ServerErrorMiddleware`, which
      always sits outside user middleware, so it still has no CORS headers. `tests/test_cors_outermost.py` (6; the four
      403/413/429/order tests fail on the old order).
- [x] **QA-7 — headline numbers** (`AuditResultsPanel.tsx`): Total Debits/Credits/Difference through `formatCurrency`
      ("$1,412,330.80", "-$12.50", not "$1,412,330.8" / "$-12.5"); rows analyzed grouped ("14,327"). Same raw
      `toLocaleString()` money fixed in the TB "unclassified accounts" note (`KeyMetricsSection.tsx`) and the multi-period
      account rows (`CategoryMovementSection.tsx`). Left as is: whole-dollar thresholds the user picks (materiality
      slider, pricing estimator).
- [x] **UX-2 optional — `beforeunload` prompt** (`lib/unexportedResults.ts`): while a result is on screen and no file
      has been saved since it appeared, a reload or tab close asks first. Wired into `useAuditUpload` (every testing and
      JSON tool), `useTrialBalanceUpload`, `useMultiPeriodComparison` and `useStatisticalSampling`; `downloadBlob` marks
      the export. A re-run arms it again. Nothing is stored. Client-side navigation inside the app is not caught (no
      unload). `__tests__/unexportedResults.test.tsx` (6).
- [x] Verification: frontend jest 247 suites / 2,270 tests, `tsc`, lint clean; backend full suite (see Review).
- [ ] After merge: on production, a cross-origin 429 (61 quick calls to `/benchmarks/industries` from the app) shows
      "Too many requests…" rather than "Unable to connect"; reload with TB results on screen → the browser asks.

**Commit SHA:** `8307cc97` (branch; the squash-merge SHA replaces it).
**Review:** backend — `test_cors_outermost` 6/6 and 258 middleware/auth/rate-limit/export-sharing tests pass
locally; the 2 `test_rate_limit_enforcement` failures come from this machine's stale SQLite file and fail identically
on `main`. The full backend suite runs in CI (a local serial run takes hours).

## Sprint 909: Neon point-in-time restore drill (Sprint 778 remainder)

**Closed 2026-12-05:** the last open check passed — run 47463358124, 2026-12-05 01:45 UTC, all 7 checks PASS on the first `snapshot_at` backup.

**Status:** MERGED 2026-12-02 — PR #373 (`c2cd5f24`). **Agents:** guardian, executor. Ops verification only;
no runtime change (freeze-exempt as launch readiness: GU-4's rollback page relies on PITR to a branch).
The monthly DR test restores the R2 dump and reads Neon's PITR *window*, but nothing had ever restored *from* it.
- [x] `scripts/neon_pitr_drill.py`: picks an R2 backup 24–120 h old, branches production at that backup's snapshot
      time (Neon API, read-write compute on the child only), reads it as `backup_ro`, compares tables, exact row
      counts, schema fingerprint and alembic revision with the manifest (`pg_backup.compare_restore`), deletes the
      branch in `finally`; leftovers from a crashed run are removed first. PASS/FAIL/UNVERIFIED as the DR test.
- [x] `.github/workflows/neon-pitr-drill.yml`: 2nd of each month 06:00 UTC + manual; `dr-failure` issue on non-PASS.
- [x] `backend/tests/test_neon_pitr_drill.py` (17); runbook §1 table + §3 drill section rewritten.
- [x] Codex review (2026-12-02): the backup manifest now records `snapshot_at` (`clock_timestamp()` right after
      `pg_export_snapshot()`), and the drill restores to it; older manifests give an estimated point whose row-count
      difference is UNVERIFIED, not FAIL. `run_drill` never raises, so a failed branch deletion after a crash is kept.
- [ ] The first run with a `snapshot_at` backup needs one daily backup after merge plus 24 h (the band's lower edge).
      The first such backup was taken 2026-12-03 00:29 UTC (manual run 47003688461, Sprint 911), so dispatch
      `neon-pitr-drill.yml` on or after 2026-12-04 01:00 UTC. **Update 2026-12-04:** run 47240068092 (01:01 UTC) PASS on
      all checks but used the 12-02 backup (estimated point): daily retention keeps the newest backup per day, so the
      12-03 00:29 backup was removed by the 18:35 run. Re-dispatch **on or after 2026-12-04 18:40 UTC** to drill
      `paciolus-20261203T183537Z` (first with `snapshot_at`).
- [x] After merge: ran once by hand 2026-12-02 (run 46944222565) — **PASS** on all 7 checks: backup
      `paciolus-20261130T201853Z` (35 tables, pre-`snapshot_at`, estimated restore point), branch ready in 10 s,
      tables / row counts / schema fingerprint `88c1725a74b859e7` / alembic `d881b3c5e7f9` match, branch deleted.

## Sprint 913: The daily backup no longer depends on GitHub's scheduler

**Closed 2026-12-05:** merged 2026-12-04 (#383); CEO token set 2026-12-04 19:27 UTC, Render-triggered backups succeed (runs 47408496983, 2026-12-04 20:17).

**Status:** MERGED 2026-12-04 — PR #383 (`adc94807`); activation waits on the CEO token. **Priority:** P0 (freeze-exempt: backup path, as Sprint 911). **Agents:** guardian, executor.
**Complexity:** 2/10.
**Why:** after Sprint 911 merged, GitHub started *none* of the four 2026-12-03 backup slots; every backup since
2026-12-02 04:33 UTC was a manual run. (The weekly/monthly DR workflows start hours late but do start.)
- [x] `scripts/dispatch_backup.py` (stdlib only): POSTs `workflow_dispatch` for `backup-pg-dump.yml` on `main` with
      `gate=true`. Exit 0 PASS, 1 FAIL (HTTP error with a hint per 401/403/404/422, or network), 2 UNVERIFIED (no
      token — nothing sent). The token is never printed.
- [x] `backup-pg-dump.yml`: new boolean input `gate` (default false). The due-gate runs on `schedule` or `gate`;
      the dump step runs unless the gate said `false`, so a plain manual run still always backs up.
- [x] Runbook `backup-restore.md`: §1 (two triggers), §2 (how to create the token), §5 alert paragraph, §6 inventory.
- [x] Tests: `test_backup_scripts.py` +8 (no token sends nothing; request shape; four HTTP errors; network error;
      runs standalone under `python -I`), gating test updated. 97 passed; ruff + mypy clean.
- [x] Merged 2026-12-04 (#383, `adc94807`). Created the Render cron job `paciolus-backup-trigger` (`crn-dc91lhec6qcc73arv470`); first
      run 02:17 UTC logged `UNVERIFIED — GITHUB_DISPATCH_TOKEN is not set`, exit 2, as designed. Spec: — region virginia, plan starter
      (~$1/month, CEO approved 2026-12-03), runtime python, build `echo no-build`, start
      `python scripts/dispatch_backup.py`, schedule `17 2,8,14,20 * * *`.
- [ ] **CEO:** create the fine-grained token (runbook §2, ~3 minutes) and paste it into the cron job's
      `GITHUB_DISPATCH_TOKEN`; then Render → Trigger Run → log ends `PASS`.
- [x] #374 closed 2026-12-04 after a manual `dr-test-monthly.yml` run passed (47234236094).

## Sprint 911: The daily backup started 10–21 hours late, then not at all

**Closed 2026-12-05:** superseded by Sprint 913 (the Render cron trigger).

**Status:** MERGED 2026-12-03 — PR #377 (`40e17a62`). **Priority:** P0 (freeze-exempt:
backup path, as Sprint 905 GU-2). **Agents:** guardian, executor. **Complexity:** 3/10.
**Found 2026-12-03 00:20 UTC:** the Sentry alert "Outage or missed backup" fired at 2026-12-02 19:15 UTC (cron monitor
`backup-pg-dump-daily`: `missed`). GitHub started the single `15 7 * * *` slot 10–11 h late through late November, the
2026-12-01 slot at 2026-12-02 04:33 (21 h late), and the 2026-12-02 slot had not started by 2026-12-03 00:29 — about
32 h between the 2026-11-30 20:18 and 2026-12-02 04:33 backups, which only the Monday integrity check would have seen.
- [x] Backup taken by hand 2026-12-03 00:29 UTC (run 47003688461, success) — back inside the 26 h freshness window.
- [x] `scripts/pg_backup.py due`: a scheduled run takes a backup only when the newest *complete* backup (dump +
      manifest) is ≥ 20 h old or none exists; when it cannot list R2 it answers "due", so the backup step runs and
      reports the real verdict (UNVERIFIED for a missing secret). Always exits 0.
- [x] `backup-pg-dump.yml`: four slots `41 1,7,13,19 * * *` (off the hour and quarter-hour, where GitHub's queue is
      busiest); the gate runs on schedule only, a manual run always backs up; a failed backup is retried by the next
      slot. Skip runs cost ~1 minute (relevant once the repo goes private — QP-13). Sentry check-in schedule moved to
      `41 7 * * *` (margin 720 min); a skip run checks in `ok` because it verified a fresh backup exists.
- [x] Runbook `backup-restore.md` §1 table and the cron-monitor paragraph (what to do when the alert fires).
- [x] Tests: `test_backup_scripts.py` +10 (due thresholds, incomplete backups ignored, CLI without secrets / with R2 /
      listing error, workflow gating).
- [ ] After merge: the next four slots show one backup and three skips (or fewer runs, if GitHub drops slots); the
      Sentry monitor shows schedule `41 7 * * *` after the first check-in.
      **2026-12-03 18:35 UTC check:** GitHub had started *none* of the 01:41, 07:41 or 13:41 slots, so the scheduled `due`
      gate has never run. Backup taken by hand (run 47175501458, PASS, `paciolus-20261203T183537Z.dump`) before the
      Sentry monitor's 19:41 deadline. **Superseded by Sprint 913** (Render cron trigger), 2026-12-04. Same symptom on
      `uptime-check.yml` (every 15 min on paper; ran 2026-12-01 10:00, 12-02 07:55, 12-03 09:33) — the Sentry uptime
      monitor is the real availability alarm.

**Commit SHA:** `40e17a62` (squash merge of #377). Verification: `test_backup_scripts.py` +
`test_neon_pitr_drill.py` 106 passed; ruff clean.

## Sprint 902: CEO decisions 2026-11-30 (freeze-exempt: defects a CPA would see + legal accuracy)

**Closed 2026-12-05:** merged 2026-12-02 (#361); the docker-boot follow-up moved to the quick-wins backlog.

**Status:** MERGED 2026-12-02 — PR #361. **Agents:** executor, critic (each change has a failing-first test).

- [x] Sprint 869: JE "Unusual account combinations" runs from 300 journal entries (was 20) — the Benford minimum this
      tool already uses; below it the test reports "Not run: population too small … found N". Snapshot: only T18 changed.
- [x] Sprint 884: revenue memo "Revenue Quality Indicators" take the engine's `total_revenue` (gross, normal side) and
      `amount_tested` (every entry's |amount|); shares of flagged amounts are "of amount tested" and cannot pass 100%.
      Route snapshot on real engine output: was "Total Revenue $6,842,772.29 / High-Risk 144.1% of total", now
      "Gross Revenue $10,319,409.65 / 95.4% of amount tested". Without engine totals the section is omitted.
- [x] Sprint 898 A-F5: ROA, ROE, DSO, DPO, DIO, CCC and the turnovers (core + industry) append "Assumes the trial
      balance covers 12 months; not annualized." (`ratio_engine.PERIOD_SENSITIVE_RATIOS`).
- [x] Backup retention 30 daily + 3 monthly (was 12 monthly): workflow, `pg_backup.py`, runbook, Security Policy,
      Data Handling, Subprocessor List, Approach/Trust pages and the storage statement ("up to about 90 days").
- [ ] Sprint 901 follow-up: `docker-image-boot` could boot against PostgreSQL now; production holds a few server
      defaults and nullabilities the models do not declare (documented in `test_alembic_models_parity.py`).

## Sprint 900: Three production 500s and an unreachable mapping step, found by the E2E job

**Closed 2026-12-05:** merged 2026-11-30 (#342); its production check is in the post-merge list.

**Status:** in review — branch `sprint-900-tb-column-mapping` (freeze-exempt: production defects).
The Sprint 889 E2E job was red on `main` since 2026-11-20. Running it against a local backend found:
1. `/audit/trial-balance` answered **500 on every out-of-balance trial balance** since Sprint 667 (2026-04-15): the
   synthetic "Trial Balance — Overall" anomaly lacked six fields `AbnormalBalanceResponse` requires. Fixed in
   `audit/pipeline.py`.
2. `/audit/preflight` answered **500 on every file whose columns were inferred** (generic headers, no header row)
   since Sprint 668: the "inferred" status was missing from the response schema and the frontend type.
3. The TB **column-mapping modal had not opened since Sprint 519** (2026-03-09): the split hooks left nothing setting
   it, and the upload helper turned the backend's `failed` + `requires_mapping` answer into an error first. Now a
   `mapping_required` outcome opens the modal; `runAudit` records its inputs so the debounce does not re-run it.
4. The Sprint 734 spec mocked responses that had drifted from the contract and never clicked through pre-flight. It
   now runs against the real backend, counts uploads, and logs in once per worker (login: 5/minute).
Tests: `test_sprint_900_upload_responses_validate.py` (both routes; the OOB test fails without the fix),
`test_preflight.py` schema-vs-engine status check, `trialBalanceUpload.test.ts` (4). E2E: 5/5 twice locally, no retries.
- [x] CEO: review and merge the PR — merged 2026-11-30 as `0d42b194` (#342).
- [ ] Post-merge on production: upload a TB with generic headers → pre-flight shows, the mapping modal opens, the
      mapped run shows results; upload an out-of-balance TB → results with the out-of-balance exception first.

## Sprint 893: Fixes for what Sprints 888–892 found

**Closed 2026-12-05:** its only item moved to Sprint 901 (merged).

**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

## Sprint 856: First run, public-page accessibility, and one look in a browser

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PENDING. **Priority:** P1 (Phase 1 — before the first Sprint 781 CPA session). **Source:** 2026-10-28 council (Designer, Accounting Expert, Executor).

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 856).

## Sprint 814: Upload routes — one scaffold, gating in one place

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PARTIAL — items 1–4 fixed (each reproduced or measured first; item 1 had a third
case the review missed, item 2 a root cause in the shared parser). Item 5 (one scaffold) remains,
and belongs with Sprint 790.
**Priority:** **P1** — item 1 is a paywall gap; items 2–3 are live inconsistencies.
**Source:** Code health review 2026-10-23, routes + frontend passes.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 814).

## Sprint 815: Engine performance — parse once, prune pairs

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PARTIAL — items 1, 3, 4, 5 done with identical outputs; item 2 still blocked on CEO decision 2.
**Priority:** **P1** — a 100k-row GL takes up to 113s today.
**Source:** Code health review 2026-10-23, engines pass. Measured on synthetic data.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 815).

## Sprint 817: Dead-code sweep

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PARTIAL — items 1, 2, 5, 6 done (5 with two findings left for a product call, see
"Delivered 2026-10-27"); items 3–4 await CEO decisions.
**Priority:** P2 — ~7,000 lines with no runtime effect except bundle size and reader cost.
**Source:** Code health review 2026-10-23. Every item grep-verified repo-wide; re-grep before deleting.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 817).

## Sprint 819: Backend deduplication

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PARTIAL — items 3–10 done 2026-10-27 (branch `sprint-819-backend-dedup`, pending CI + merge); items 1 and 2 (result base classes, `.empty()`/`.from_flags()`) not started — see below.
**Priority:** P2.
**Source:** Code health review 2026-10-23, engines + routes + exports passes.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 819).

## Sprint 820: Frontend consolidation and bundle weight

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** PARTIAL — items 2–7 done (3 and 5 earlier, 2/4/6/7 and the rest of 3 on 2026-10-27, branch `sprint-820-frontend-consolidation`, pending CI + merge); item 1 (`TestingToolPage` shell) not started — see below.
**Priority:** P2.
**Source:** Code health review 2026-10-23, frontend pass.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 820).

## Sprint 793: Both tax tools apply one fixed set of statutory limits to every year

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** SPLIT — **793a COMPLETE** (the W-2 overrides the API never exposed), **793b PENDING**
(the year-keyed tables, which need practitioner-confirmed figures).
**Priority:** **P1** — the two tools that touch IRS filings produce materially wrong output for any
year whose figures differ from the hardcoded set, and both were documented and inventoried as
complete until the PR #184 review.
**Source:** PR #184 review, 2026-10-21. Two P1 findings, both verified against the code.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 793).

## Sprint 741c: Enum labels disagree between the Alembic chain and the ORM

**Closed 2026-12-05:** resolved by Sprint 901 (#356): the migration chain was rebuilt from production's schema (the ORM's NAME labels, incl. `FLUX_ANALYSIS`), `e901a4c7b2d8` renamed the five lowercase types, and the PostgreSQL CI job checks every enum label against the models.

**Status:** PENDING.
**Priority:** P1 — one instance is a live production defect; the rest is a schema-truth problem.
**Source:** PR #177 review + PR #174 review, 2026-10-21.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 741c).

## Sprint 786: Dependency currency (replaces Sprints 760 and 761)

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** SPLIT — **786a COMPLETE** (venv reconciled, resolution now recorded in CI),
**786b step 2 COMPLETE** (the patch batch), **786b steps 3-4 PARTIAL** — merged: `stripe` 16,
`fastapi` 0.162, SQLAlchemy 2.1 + Alembic 1.20, `jest-dom` 7; `framer-motion` 14 in PR #269;
**`@types/node` 26 is not on `main`** (lockfile still resolves 22.20.5, though the note below calls it
done); **`typescript` 7 BLOCKED** until typescript-eslint supports it (see "typescript 6 → 7").
**Priority:** P2 — the only RED agent in the 2026-10-20 nightly, and 5 of the outdated packages are security-relevant.
**Source:** `reports/next-actions-2026-10-20.md` B-c / B-d. Supersedes Sprints 760 and 761, both written in April and now wrong in their specifics.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 786).

## Sprint 782: Lock in what has already been won

**Closed 2026-12-05:** no unchecked items; listed in the todo's "Parked partial sprints" table.

**Status:** SPLIT — **782a COMPLETE** (design-token gate), **782b PENDING** (external monitor, needs CEO signup).
**Priority:** P2 — cheap regression insurance on two hard-won zero states.
**Source:** `reports/launch-readiness-assessment-2026-10-19.md` §D, plus the lesson of the AS 1215 drift.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 782).


## Refactor Intake row

| Postgres enum-case drift (Alembic vs prod) | Production Postgres enum types store **uppercase** values (`FREE, SOLO, PROFESSIONAL, ENTERPRISE`); every Alembic migration in `backend/migrations/alembic/versions/` references **lowercase** literals. No user impact today (SQLAlchemy reads/writes consistently), but: (1) future migrations touching enum literals fail on prod with `22P02` (observed during 2026-04-22 CEO Phase 3 tier upgrade — `UPDATE users SET tier = 'enterprise'` was rejected); (2) `alembic upgrade head` against a fresh DB emits lowercase, so DR rebuild produces an enum shape the app can't populate; (3) same drift likely exists on every Postgres enum (`subscription_tier`, `userrole`, `subscriptionstatus`, etc.). Sprint scope when triggered: enumerate prod enums, decide canonical direction (`values_callable=[e.name]` vs `[e.value]`), one-shot reconciliation migration + rollback path, drift-guard pytest. Originally filed as PR #99 (closed — slot stale; Sprint 715 was actually used for SendGrid 403 investigation). | 2026-04-22 production tier-upgrade incident |

**Closed 2026-12-05:** resolved by Sprint 901 (same as Sprint 741c above).
