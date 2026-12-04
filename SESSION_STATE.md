# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `e171fe2d`

## START HERE — what the next session should pick up

**1. The CEO's morning list** is the first block under START HERE in `tasks/todo.md` ("CEO morning list
2026-12-04"), mirrored at the top of `tasks/ceo-actions.md`. Launch goal **2026-12-15** (a goal, not a hard date).

**2. Session items (no CEO needed):**
- **On or after 2026-12-04 18:40 UTC:** `gh workflow run neon-pitr-drill.yml` — the first drill against a backup that
  records `snapshot_at` (`paciolus-20261203T183537Z`). The 2026-12-04 01:01 run passed but had to use the 12-02
  backup: daily retention keeps the newest backup per day, so the 12-03 00:29 backup was deleted by the 18:35 run.
  Record the verdict under Sprint 909.
- **Until the CEO sets `GITHUB_DISPATCH_TOKEN`:** check `gh run list --workflow=backup-pg-dump.yml -L 3`; if the newest
  backup is ≥ 20 h old, `gh workflow run backup-pg-dump.yml`. Latest: 2026-12-04 00:01 UTC (fresh until ~12-05 02:00).
- **After the CEO merges #385 (Sprint 914):** confirm the Render live deploy SHA equals `main` and the migration
  `f914b2c6d1a3` line is in the Render log.

**3. Two dated hazards** (unchanged): **2026-12-08** `api.paciolus.com` (CEO steps 1–2 of
`docs/runbooks/api-domain-cutover.md`, then a session runs `scripts/check_api_domain.py` and steps 4–7);
**2026-12-16** if neither #336 nor #379 has merged, W-2/1099 answer 403 and every CI run goes red.

**4. Open PRs and who merges them:**

| PR | What | Merge |
|----|------|-------|
| #385 | Sprint 914 — re-auth lockout, impersonation revocation fails closed, sign-in maximum (7 d / 30 d with Remember me); migration `f914b2c6d1a3` | **CEO** (auth behaviour). Green 2026-12-04 |
| #336 | Sprint 860 tax tables | CEO sign-off of the 2026 W-2 + 1099 figures before 2026-12-12 |
| #379 (draft) | Sprint 912 AE-2 fallback | CEO, only if #336 is unsigned on 2026-12-12; else close |
| #350 / #351 / #343 | stripe 17 / gunicorn 27 / eslint 10 | **Hold** (after Stripe live / after launch / upstream) |
| `counsel-redline-863` | Privacy + Terms redline | Never before counsel signs off |

`main` is strict (up to date before merge); after one PR squash-merges, `gh pr update-branch <n>` on the others
(CI ~40 min). Resolve every Codex thread.

**5. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`; API `srv-d6ie9l56ubrc73c7eq2g`; new cron job
`crn-dc91lhec6qcc73arv470` (`paciolus-backup-trigger`, Sprint 913). `WEB_CONCURRENCY=2`. Health-check path still
empty (CEO). No `STRIPE_SECRET_KEY` (billing off until Phase 4.1).

## This Session — 2026-12-03/04 overnight (CEO: "do everything you can without me")

- **Merged:** #376 Sprint 910 (other session; live `fb7e00e1`), #383 **Sprint 913** (`adc94807`, backup trigger on a
  Render cron job), #382 failed-run triage (`6413a548`), #384 CO-5 account-deletion runbook + `set_superadmin.py`
  fix (`e171fe2d`).
- **Render cron `paciolus-backup-trigger` created** (virginia, starter ~$1/mo, CEO-approved). First run 02:17 UTC
  logged `UNVERIFIED — GITHUB_DISPATCH_TOKEN is not set` and exited 2, as designed — it fails every 6 h (Render
  failure emails) until the CEO adds the token.
- **Opened #385 Sprint 914** (Sprint 875's three Low auth findings) — CEO merges.
- **DR:** manual DR test PASS (run 47234236094) → #374 closed; ten outage-era DR issues (#130–#164) closed as
  superseded; Neon PITR drill PASS (run 47240068092, 12-02 backup, estimated restore point).
- **Found:** `set_superadmin.py` crashed mapping `Engagement` (stale hand-kept imports) — fixed in #384.
- **Not done (freeze or needs the CEO):** QP-12 (`Idempotency-Key` in CORS headers — latent, not a security defect;
  waits for the freeze to lift), the signed-in production checks, the 100 MB load test.

## Verification

**Backend tests:** `test_backup_scripts.py` 97 passed (Sprint 913); Sprint 914's suites 916 passed locally (agent) + full CI
green; every merged PR passed the full CI. The account-deletion flow was run end to end on a local backend.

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
