# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `99b5679c`

## START HERE — what the next session should pick up

**1. The START HERE block at the top of `## Active Phase` in `tasks/todo.md`** (updated 2026-11-30). Launch is
**2026-12-15**. Its "CEO asks" list is the CEO's complete to-do list; `tasks/ceo-actions.md` opens with the same
list and links back.

**2. Open PRs and who merges them (CEO, 2026-11-30):**

| PR | What | Merge |
|----|------|-------|
| #361 | Sprint 902 — the CEO's 2026-11-30 decisions (JE combo minimum 300, revenue memo shares, ratio period note, backups 30 daily + 3 monthly) | **CEO** reviews and merges; then confirm the deploy SHA |
| #359 | Dependabot minor/patch batch + Docker base image | **Merged 2026-11-30** as `99b5679c`; deploy live 00:24 UTC, `/health/ready` healthy |
| #345 | `@testing-library/jest-dom` 8 (test-only) | **Any session**, once checks are green (CEO approved) |
| #350 / #351 / #343 | stripe 17 / gunicorn 27 / eslint 10 | **Hold** — after Stripe live / after launch / when `eslint-plugin-import` supports eslint 10 |
| #336 | Sprint 860 tax tables | CEO sign-off of the 2026 W-2 + 1099 figures before 2026-12-15 |
| `counsel-redline-863` | Privacy + Terms redline | Never before counsel signs off |

`main` is strict (up to date before merge): `gh pr update-branch <n>`, wait for green, squash-merge. Resolve every
Codex review thread first (conversation resolution is required).

**3. Standing rule (CEO, 2026-11-14):** a claim we cannot prove from the code or a published document is removed,
not reworded. Approved storage wording lives in `frontend/src/content/storage-statement.ts`; guards are
`test_marketing_claims.py`, `test_memo_banned_phrases.py`, `test_storage_claims.py`.

**4. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`, service `srv-d6ie9l56ubrc73c7eq2g`. Live deploy =
`b973ccf5` (then `99b5679c`, #359) (Sprint 901: log shows `Running upgrade d881b3c5e7f9 -> e901a4c7b2d8`). `WEB_CONCURRENCY=2` set
2026-11-30 (two workers boot). Health check path still empty — a CEO step (the Render MCP cannot set it).

## This Session — 2026-11-30

- Merged: #342 (Sprint 900), #357 (pypdf 7.2 snapshot drift — `main` green), #358 (Sentry cron alarm on the daily
  backup), #360 (todo cleanup), #356 (Sprint 901 migration baseline + production enum fix). E2E is a required check.
- CEO approved every recommendation on the pending decisions; recorded in `tasks/todo.md` (each marked
  "CEO 2026-11-30") and `tasks/EXECUTIVE_BLOCKERS.md` → Resolved Decisions. Code for them is PR #361.
- Archived: Sprints 901 and 869, H12 → `tasks/archive/todo-cleanup-2026-11-30.md`.

## Verification

PR #361 locally: JE + snapshot suites 1,449 passed; revenue 400; ratio 1,032; claims + backup 387; mypy count
unchanged; `tsc` clean. CI was still running at the end of the session.

## Environment notes

- The backend suite takes ~13–20 min locally and can be killed under memory pressure; prefer CI for the full run.
  Use `backend/venv/Scripts/python.exe` explicitly and a unique `--basetemp`. Delete a stale local
  `backend/paciolus.db` (missing `uploads_window_start`) and `backend/_pytest_tmp` if tests fail on them.
- Snapshot suites: `SPRINT819_UPDATE_SNAPSHOTS=1` / `MEMO_SNAPSHOT_UPDATE=1` re-record; diff old vs new before
  committing — text comparisons ignore whitespace (pypdf spacing varies by version).
- An export-schema change needs `python scripts/generate_openapi_snapshot.py` (CI: OpenAPI Schema Drift Check).
- `D:\Dev\Paciolus\backend\venv` is what the nightly uses — re-sync it (`pip install -r requirements-dev.txt`)
  after any dependency bump merges, until Sprint 854 automates it.
- Worktrees need a copied `backend/.env` and a `frontend/node_modules` junction. **`rmdir` the junction before
  `git worktree remove --force`**, or the main checkout's node_modules is deleted. Turbopack cannot build through
  the junction — build from the main checkout.
- `main` protection: strict up-to-date + linear history + conversation resolution. Batch PRs into one linear
  chain and run CI once; resolve every Codex review thread (fix, reply with SHA, resolve).
- `generate_sample_reports.py` rewrites `sample-reports/` — run it deliberately, not by accident.
- Commit-msg hook: `Sprint N:` commits need `tasks/todo.md` staged; hotfix/docs commits use `fix:`.
