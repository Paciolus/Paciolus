# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `e9645ff4`

## START HERE — what the next session should pick up

**1. The START HERE block at the top of `## Active Phase` in `tasks/todo.md`** (updated 2026-12-03). Launch goal is
**2026-12-15** (a goal, not a hard date — the A1 iPhone check decides the shape). Its "CEO asks" list is the CEO's
complete to-do list; `tasks/ceo-actions.md` opens with the same list and links back.

**2. Two dated hazards:**
- **2026-12-08 — `api.paciolus.com`.** The CEO does steps 1–2 of `docs/runbooks/api-domain-cutover.md` (Render custom
  domain + Vercel DNS CNAME, ~15 min); a session then runs `python scripts/check_api_domain.py https://api.paciolus.com`
  (must PASS all 9 checks) and does steps 4–7. Runbook and script are on `main` (#378).
- **2026-12-16 — tax tools.** If neither #336 (2026 tables, needs the CEO's sign-off by 2026-12-12) nor the draft #379
  (Sprint 912 fallback) has merged, W-2 and 1099 answer 403 in production **and every CI run goes red** (the council
  test reads the real date), blocking all merges in launch week.

**3. Open PRs and who merges them:**

| PR | What | Merge |
|----|------|-------|
| #376 | Sprint 910 — CORS outermost (QE-5), TB headline currency (QA-7), unexported-results prompt | **CEO** (runtime + UI) — merge first; branch updated 2026-12-03 ~18:25 UTC, CI re-running. After it merges, a session confirms the Render live deploy SHA equals `main` |
| #377 | Sprint 911 — daily backup on four cron slots with a freshness gate | **Merged** 2026-12-03 (`40e17a62`) — watch the next day's slots |
| #378 | Sprint 868 — `api.paciolus.com` cutover runbook + `check_api_domain.py` | **Merged** 2026-12-03 (`e9645ff4`) |
| #379 (draft) | Sprint 912 — AE-2 fallback, W-2/1099 "Tax year 2025 only" | **CEO**, only if #336 is unsigned on 2026-12-12; else close. `main` merged in 2026-12-03 (`915e0c09`, todo.md conflict: both blocks kept) |
| #336 | Sprint 860 tax tables | CEO sign-off of the 2026 W-2 + 1099 figures before 2026-12-12. Its red CI is fixed: `main` merged in and the two Sprint 819 route snapshots re-recorded (`f75856c1`; only the banner line changed, verified line by line; 206 tax-tool tests pass) |
| #350 / #351 / #343 | stripe 17 / gunicorn 27 / eslint 10 | **Hold** — after Stripe live / after launch / when `eslint-plugin-import` supports eslint 10 |
| `counsel-redline-863` | Privacy + Terms redline | Never before counsel signs off |

#376 merges cleanly with both #336 and #379 (checked with `git merge-tree`). The PRs edit `tasks/todo.md` in separate blocks; after one squash-merges, `gh pr update-branch <n>` on the
others (conflicts, if any, take both sides). `main` is strict (up to date before merge); resolve every Codex thread.

**4. Standing rule (CEO, 2026-11-14):** a claim we cannot prove from the code or a published document is removed,
not reworded. Approved storage wording lives in `frontend/src/content/storage-statement.ts`; guards are
`test_marketing_claims.py`, `test_memo_banned_phrases.py`, `test_storage_claims.py`.

**5. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`, service `srv-d6ie9l56ubrc73c7eq2g`. Live deploy
`7fb08070` (checked 2026-12-02). `WEB_CONCURRENCY=2`. Health-check path still empty — a CEO step. Production has no
`STRIPE_SECRET_KEY` (billing disabled until Phase 4.1).

## This Session — 2026-12-03

- **Backup alarm handled.** Sentry "Outage or missed backup" fired 2026-12-02 19:15 UTC: GitHub had started the daily
  07:15 backup 10–21 h late and skipped the 12-02 slot (~32 h between backups). Backup taken by hand 00:29 UTC (run
  47003688461, success; monitor back to `ok`); root fix in Sprint 911 (#377).
- Sprint 910 (#376), 911 (#377), 868 prep (#378) and 912 (#379, draft) written, tested and opened.
- Checked: the A7 Sentry error-spike alert exists (rule 6437340) — the CEO ask is closed.
- Not done, needs a signed-in account: the post-merge production checks (Sprints 874, 867, 900, 901, 897–899).
- **Later the same day (18:35 UTC):** GitHub ran none of the three backup slots after #377 merged, so a second manual
  backup was taken (run 47175501458, PASS). The scheduled `due` gate is still unobserved; `uptime-check.yml` also runs
  only ~once a day. See the Sprint 911 open item in `tasks/todo.md` — if scheduled runs still don't appear, the
  backup trigger must move off GitHub cron. Until then: if the Sentry "missed backup" alert fires, dispatch
  `backup-pg-dump.yml` by hand.
- Merges guided: #376 updated (CI re-running), #379 conflict fixed, #336 CI fixed — see the PR table.
- Sprint 909's open check: dispatch `neon-pitr-drill.yml` on or after 2026-12-04 01:00 UTC (first `snapshot_at` backup).

## Verification

**Backend tests:** targeted suites on each branch (CORS/middleware/auth/rate-limit/export 258; backup scripts 106;
domain check 12; tax tools 159). The 2 `test_rate_limit_enforcement` failures seen locally come from a stale local
SQLite file and fail identically on `main`. The full suite runs in CI on each PR. Frontend: the full jest suite, `tsc` and
lint passed on both frontend branches (#376, #379); each PR body gives its count.

## Environment notes

- The backend suite takes ~13–20 min locally and can be killed under memory pressure; prefer CI for the full run.
  Use `backend/venv/Scripts/python.exe` explicitly and a unique `--basetemp`. Delete a stale local
  `backend/paciolus.db` (missing columns such as `trial_used_at`) and `backend/_pytest_tmp` if tests fail on them.
- `secrets_manager` caches env reads: stub loaders (e.g. `price_config._load_stripe_price_ids`) rather than
  `monkeypatch.setenv`. `conftest.py` seeds the billing-mode cache so `/health/ready` never calls Stripe in tests.
- The pre-commit secret scan matches Stripe key prefixes; tests that need them live in `tests/test_stripe_*.py`
  (excluded), and code builds the prefix from fragments.
- Snapshot suites: `SPRINT819_UPDATE_SNAPSHOTS=1` / `MEMO_SNAPSHOT_UPDATE=1` re-record; diff old vs new word by word
  and restore memos you did not change (pypdf spacing churn, e.g. accrual completeness).
- An export-schema change needs `python scripts/generate_openapi_snapshot.py` (CI: OpenAPI Schema Drift Check).
- `D:\Dev\Paciolus\backend\venv` is what the nightly uses — re-sync it (`pip install -r requirements-dev.txt`)
  after any dependency bump merges, until Sprint 854 automates it.
- Worktrees need a copied `backend/.env` and a `frontend/node_modules` junction. **`rmdir` the junction before
  `git worktree remove --force`**, or the main checkout's node_modules is deleted. Turbopack cannot build through
  the junction — build from the main checkout.
- `main` protection: strict up-to-date + linear history + conversation resolution.
- `generate_sample_reports.py` rewrites `sample-reports/` — run it deliberately, not by accident.
- Commit-msg hook: `Sprint N:` commits need `tasks/todo.md` staged; hotfix/docs commits use `fix:`.
