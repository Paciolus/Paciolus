# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `736c363e`

## START HERE — what the next session should pick up

**1. Plan:** the START HERE block in `tasks/todo.md` (launch in the new year; Stripe live waits on the CEO's pre-Stripe
items, the bank account step and counsel). CEO-only items: `tasks/ceo-actions.md`.

**2. Production (verified 2026-12-19 02:39 UTC):** Render live `dfd7373e` (Sprint 980), `/health/ready` healthy;
Vercel production on `dfd7373e`. At the start of a session, confirm Render live SHA == the latest `main` commit touching
`backend/` and Vercel == `main`.

**3. Open PRs:** none from this session. Held: #350 stripe 17 (Sprint 947, before Stripe live), #343 eslint 10 (upstream).
Branch `counsel-redline-863` never merges before counsel signs off.

**4. Open engineering (no CEO needed):** Sprint 949 leftovers (each finding shows its rule/threshold/source; lead-sheet
card colours and truncation; engagement details on the PDF cover) — the first touches wording, so CEO review. Freeze
is cancelled (2026-12-11): C-04 (blocking DB work in `async def`) is the best next performance item; Sprint 821's index
migration and O-5 want a session with the CEO awake (production migrations).

**5. Production facts.** Render workspace `tea-d6ie7bngi27c738fa2ag`; API `srv-d6ie9l56ubrc73c7eq2g` (health path
`/health/live`); cron `crn-dc91lhec6qcc73arv470`. Frontend (Vercel `paciolus`, root `frontend`) calls
`https://api.paciolus.com`; Preview/Development keep `https://paciolus-api.onrender.com`. Email: Resend; inbound ImprovMX
→ CEO Gmail. No `STRIPE_SECRET_KEY` until Phase 4.1. `S3_BUCKET_NAME` unset on purpose (Enterprise logos).

## This Session — 2026-12-18/19 (overnight, no CEO)

- #475 (records: P3 materiality-default note) merged `1b665a5e`. Old worktrees for 973–976, 978 and the 12-09 records
  copy removed; two orphaned `next start` servers (ports 3000/3001) from earlier sessions stopped.
- Sprint 924 post-merge checks on production **PASS** (focus ring on the TB drop zone; PDF button under the totals).
- **Sprint 979** (#476, `c2e54c5d`): a materiality default no longer starts the TB audit when a file is picked.
- **Sprint 980** (#477, `dfd7373e`, live on Render): export filenames drop the upload's extension.
- **Sprint 981** (#478, `736c363e`, live on Vercel, production check passed): financial statements readable on the light theme.
- Sprints 924, 976, 978 archived to `tasks/archive/sprints-924-976-978-details.md`.

## Verification

**Backend tests:** every PR merged this session passed full CI (backend on Python 3.12 and PostgreSQL 15, plus E2E)
and a full local backend run before each push (all passed, 8 skipped).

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
