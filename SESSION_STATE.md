# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `2e667f50`

## START HERE — what the next session should pick up

**1. Plan:** `tasks/todo.md` (open items only). CEO-only items: `tasks/ceo-actions.md`.

**2. Production:** at the start of a session, confirm the Render live SHA equals the latest `main` commit touching `backend/`,
and Vercel equals `main`. A failed Render deploy keeps the old image running and is invisible from outside.

**3. Open PRs:** #343 eslint 10 waits upstream. Branch
`counsel-redline-863` never merges before counsel signs off.

**4. Production facts.** Render workspace `tea-d6ie7bngi27c738fa2ag`; API `srv-d6ie9l56ubrc73c7eq2g` (health path
`/health/live`); cron `crn-dc91lhec6qcc73arv470`. Frontend (Vercel `paciolus`, root `frontend`) calls
`https://api.paciolus.com`; Preview/Development keep `https://paciolus-api.onrender.com`. Email: Resend; inbound ImprovMX
→ CEO Gmail. No `STRIPE_SECRET_KEY` until Stripe live. `S3_BUCKET_NAME` unset on purpose (Enterprise logos).

## Last session — 2027-01-02

- Council of 2027-01-01: ready with conditions; its fixes are live (Sprint 1189, #536). #484 and the archive wording in the Privacy Policy and Terms follow it.
- System review of 2026-12-31: all 64 findings fixed and live.
- Sprints 1186–1188: findings show their rule and source, currency summary, completing an engagement from its page, a notice
  when a payment fails, state tax in deferred tax. Nine dependency updates.
- `tasks/todo.md` and `tasks/ceo-actions.md` cut to what is open; the earlier text is in `tasks/archive/`.

## Verification

**Backend tests:** CI runs the full suite on Python 3.12 and PostgreSQL 15 for every pull request, plus the E2E check.

## Environment notes

- The backend suite takes ~13–20 min locally and can be killed under memory pressure; prefer CI for the full run.
  Use `backend/venv/Scripts/python.exe` explicitly and a unique `--basetemp`. Delete a stale local
  `backend/paciolus.db` (missing columns such as `trial_used_at`) and `backend/_pytest_tmp` if tests fail on them.
- `secrets_manager` caches env reads: stub loaders (e.g. `price_config._load_stripe_price_ids`) rather than
  `monkeypatch.setenv`. `conftest.py` seeds the billing-mode cache so `/health/ready` never calls Stripe in tests.
- The pre-commit secret scan matches Stripe key prefixes; tests that need them live in `tests/test_stripe_*.py`
  (excluded), and code builds the prefix from fragments.
- Snapshot suites: `UPDATE_OUTPUT_SNAPSHOTS=1` / `MEMO_SNAPSHOT_UPDATE=1` re-record; diff old vs new word by word
  and restore memos you did not change (pypdf spacing churn, e.g. accrual completeness).
- An export-schema change needs `python scripts/generate_openapi_snapshot.py` (CI: OpenAPI Schema Drift Check).
- `D:\Dev\Paciolus\backend\venv` is what the nightly uses — re-sync it (`pip install -r requirements-dev.txt`)
  after any dependency bump merges, until Sprint 854 automates it.
- Worktrees need a copied `backend/.env`, a copied `frontend/.husky/_` and their own `npm ci` (Turbopack cannot build
  through a node_modules junction). Run one heavy job at a time: an `npm ci` that runs out of memory leaves truncated
  files (seen 2026-12-19: a jsdom file, "Invalid or unexpected token") — re-run `npm ci`.
- `main` protection: strict up-to-date + linear history + conversation resolution.
- `backend/generate_sample_reports.py --images` rewrites `sample-reports/`, the public samples and the two memo images.
  Run it when `test_sample_reports_current.py` fails: any memo, engine setting or app version change can make a sample
  old. Then check the website's statements and the `/demo` page counts. `--out DIR` builds to a scratch folder.
- Commit-msg hook: `Sprint N:` commits need `tasks/todo.md` staged; hotfix/docs commits use `fix:`.
- **Vercel CLI (v50):** `vercel env rm NAME production` removes the variable from **every** environment; re-add each.
  Preview for all branches: `vercel env add NAME preview "" --value <v> --yes` (the suggested form without `""` loops).
  To rebuild without cache, set `VERCEL_FORCE_NO_BUILD_CACHE=1` (Production) for the redeploy, then remove it.
- The Render MCP cannot delete a single env var (only replace-all); delete in the dashboard.
- Merge chain under strict protection: one PR per ~45 min CI cycle; fold docs-only records into the last docs PR.
