# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `c0abc51b`

## START HERE — what the next session should pick up

**1. The START HERE block at the top of `## Active Phase` in `tasks/todo.md`** (updated 2026-12-01). Launch goal is
**2026-12-15** (a goal, not a hard date — the A1 iPhone check decides the shape). Its "CEO asks" list is the CEO's
complete to-do list; `tasks/ceo-actions.md` opens with the same list and links back.

**2. Open PRs and who merges them:**

| PR | What | Merge |
|----|------|-------|
| #362 | Docs-only handoff (this file, `tasks/`) | **Any session**, once green; #365–#368 are stacked on it |
| #365 | Sprint 903 — money path and paywall copy (A3, A5, A6, A8, SC-2, CO-3) | **CEO** (checkout + published copy) |
| #366 | Sprint 905 — observability (A7 log level, GU-2, QP-2, GU-4) | **CEO**; the Sentry alert waits for the recipient |
| #367 | Sprint 904 — memo wording (A4, AE-3, AE-6, AE-4 wording) | **CEO** (memo text) |
| #368 | Sprint 906 — first-session honesty and help (UX-2…UX-7, A1 interim, QA-6) | **CEO** |
| #361 | Sprint 902 — the CEO's 2026-11-30 decisions | **CEO**; then confirm the deploy SHA |
| #350 / #351 / #343 | stripe 17 / gunicorn 27 / eslint 10 | **Hold** — after Stripe live / after launch / when `eslint-plugin-import` supports eslint 10 |
| #336 | Sprint 860 tax tables | CEO sign-off of the 2026 W-2 + 1099 figures before 2026-12-12 (else the AE-2 fallback) |
| #363 / #352 / #347 | Dependabot minor/patch | Next Dependabot batch (#352/#347 floors were not in #359 after all) |
| `counsel-redline-863` | Privacy + Terms redline | Never before counsel signs off |

`main` is strict (up to date before merge): `gh pr update-branch <n>`, wait for green, squash-merge. Resolve every
Codex review thread first. **After #362 squash-merges,** rebase each of #365–#368 with
`git rebase --onto origin/main <old #362 tip> <branch>`; `tasks/todo.md` conflicts take both sides (each sprint
edits only its own block plus one P0 line).

**3. Standing rule (CEO, 2026-11-14):** a claim we cannot prove from the code or a published document is removed,
not reworded. Approved storage wording lives in `frontend/src/content/storage-statement.ts`; guards are
`test_marketing_claims.py`, `test_memo_banned_phrases.py`, `test_storage_claims.py`.

**4. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`, service `srv-d6ie9l56ubrc73c7eq2g`. Live deploy is
#359's `99b5679c` (#345 is test-only). `WEB_CONCURRENCY=2`. Health-check path still empty — a CEO step.

## This Session — 2026-12-01

- Merged #345 (jest-dom 8, CEO pre-approved).
- Sprints 903, 904, 905 and 906 written, tested and opened as #365, #367, #366 and #368. What each left open is in
  its todo block: CO-3's consent flag waits for the Terms URL in Stripe public details; the Sentry error alert waits
  for the CEO to name a recipient; AE-4 regeneration waits for the CEO sample-memo session; UX-5 wants one browser pass.
- Found on the way: the contact page never honoured `?inquiry_type=` (fixed in #368); payroll/FA/inventory
  `ENGINE_CONTRACT.required_columns` disagree with their column detection (left; UX-6 copy follows detection).

## Verification

**Backend tests:** CI on #362 before this file was rewritten — 12,027 passed; the only 2 failures were this
file's own format check (two live test counts, and the missing `Backend tests:` line), fixed here. Each sprint PR
lists its targeted suites; the frontend suite, lint, `tsc` and build passed on every sprint branch.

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
