# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `11e24c97`

## START HERE — what the next session should pick up

**1. The CEO's list** is the "Handoff 2026-12-06" block under START HERE in `tasks/todo.md`, mirrored at the top of
`tasks/ceo-actions.md` ("Do first, in this order"). First item: connect the Stripe (restricted, test mode) and Neon
(read-only) MCP servers. Then **step 5 + A1** (signed-in checks on computer and iPhone) — it decides the launch shape.
Launch goal **2026-12-15**; launch-window merge freeze **2026-12-11 → 12-22** (launch blockers and production defects only).

**2. Session items (no CEO needed):**
- At the start: confirm the Render live deploy SHA equals `main` (`11e24c97` + the docs merge of #390, which does not
  change the backend image's behaviour) and `/health/ready` is healthy on `https://api.paciolus.com`.
- The post-merge production checks listed in todo START HERE (Sprints 914/916/917/860) — signed-in ones need the CEO.
- Sprint 916 follow-ups (minor): the classification validator's naming check and the multi-sheet consolidated
  population profile still get bare-code keys on `Account Number`+`Account Name` files.

**3. Open PRs:** none to merge. Held: #350 stripe 17 (after Stripe live), #351 gunicorn 27 (after launch), #343 eslint
10 (upstream). Branch `counsel-redline-863` never merges before counsel signs off.

**4. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`; API `srv-d6ie9l56ubrc73c7eq2g`, health-check path
`/health/live`; cron `crn-dc91lhec6qcc73arv470` (backup trigger, token expires 2027-12-04). Frontend (Vercel project
`paciolus`, id `prj_OpnF…`, root `frontend`) calls **`https://api.paciolus.com`** (Production); Preview/Development keep
`https://paciolus-api.onrender.com`. Email: **Resend** (`RESEND_API_KEY`; DKIM `resend._domainkey`, CNAMEs `send`/`rsend`);
inbound ImprovMX catch-all → CEO Gmail. Uptime: Sentry monitor 11126252 on `api.paciolus.com/health/ready` → email via
alert rule "Outage or missed backup". No `STRIPE_SECRET_KEY` (billing off until Phase 4.1). `S3_BUCKET_NAME` unset on
purpose (Enterprise logos; set at the Enterprise launch).

## This Session — 2026-12-05/06 (CEO session, then overnight merge chain)

- **Merged + verified live (Render SHA = `main` each time):** #393 handoff; #389 **Sprint 915 Resend** (`722fc4c0`);
  #385 **Sprint 914** (`42fa5487`, migration `f914b2c6d1a3` in the log); #394 **Sprint 917** multi-period fixes
  (`e88a2bec`); #336 **Sprint 860** tax tables, signed off by Collin McGee with user-visible sources (`808ada99`; #379
  closed); #392 **Sprint 916** account-number key (`11e24c97`) after a Codex P1 fix; #390 Sprint 823 report + records.
- **Email restored:** CEO set up Resend (domain records added by Resend's Vercel integration); contact form and a real
  signup (`+signup1205`) tested on production; SendGrid DNS records and env vars removed (the SendGrid API key itself
  needs the CEO's SendGrid sign-in).
- **`api.paciolus.com`:** CEO added the Render domain; session added the CNAME (Vercel CLI), gate PASS, switched
  `NEXT_PUBLIC_API_URL` (Production) and redeployed without build cache; live bundle + CSP verified.
- **CEO decisions:** 7/30-day sign-in limit; multi-period MP-1 rebuilt (not removed), MP-15/MP-13 de minimis floor
  (clearly trivial, else 5% of materiality); W-2/1099 sign-off conditional on visible citations (built); Stripe + Neon
  MCP connections first next session; live-site actions allowed for sessions while pre-launch.
- **Found:** the TB tool's own gross margin was wrong (COGS lines missed, base = total revenue) — fixed in Sprint 917;
  #392 would have made Expense Category / Accrual Completeness classify by bare numbers — caught by Codex, fixed.

## Verification

Every merged PR passed full CI (25 checks incl. backend on 3.11/3.12/PostgreSQL and E2E). Locally: Sprint 916 + 917
suites together 455 passed after both rebased; Sprint 916 fix agent 602 targeted; Sprint 917 agent 3,768 related;
Sprint 860 agent 483 + 187 memo + 2,280 frontend.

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
- **Vercel CLI (v50):** `vercel env rm NAME production` removes the variable from **every** environment; re-add each.
  Preview for all branches: `vercel env add NAME preview "" --value <v> --yes` (the suggested form without `""` loops).
  To rebuild without cache, set `VERCEL_FORCE_NO_BUILD_CACHE=1` (Production) for the redeploy, then remove it.
- The Render MCP cannot delete a single env var (only replace-all); delete in the dashboard.
- Merge chain under strict protection: one PR per ~45 min CI cycle; fold docs-only records into the last docs PR.
