# Session State

_Updated at the end of every Claude Code session. Overwrite the previous state — this is not a history log._

_Format rule (Sprint 857, enforced in CI by `scripts/check_state_docs.py`): keep exactly one line of the form
``**Main SHA:** `<short sha>` `` naming the current `origin/main` commit (`git rev-parse --short origin/main`). It
must be an ancestor of HEAD. Refresh it after every merge._

**Main SHA:** `e21dd983`

## START HERE — what the next session should pick up

**1. The CEO's list** is the "Handoff 2026-12-06" block under START HERE in `tasks/todo.md`, mirrored at the top of
`tasks/ceo-actions.md` ("Do first, in this order"). As of 2026-12-07 evening: **merge #407 (Sprint 920), then #408
(Sprint 921), then this records PR (#405)**; **rerun A1 on the iPhone** now that Sprint 919 is live (Safari already
holds sessions — reload → refresh 200 twice on 12-07; the failure was the upload not renewing, fixed in 919). Stripe +
Neon MCP servers are registered (`claude mcp list`) but need `/mcp` sign-in after a Claude Code restart (Stripe:
sandbox only; Neon: `?readonly=true` + "Allow writes" unchecked). Business bank account applied for 2026-12-07
(details in the private books, not this repo). Launch goal **2026-12-15**; launch-window merge freeze
**2026-12-11 → 12-22** (launch blockers and production defects only).

**2. Session items (no CEO needed):**
- At the start: confirm the Render live deploy SHA equals `main` and `/health/ready` is healthy on
  `https://api.paciolus.com`. 2026-12-07 19:00 UTC: live = `e21dd983` (Sprint 919, #406); frontend bundle carries the
  919 drawer fix (production check: drawer 1,215px tall, was 0).
- After #407 merges: confirm `alembic_version` = `a920c7e1d5b3` (Neon MCP, read-only), then the CEO deletes
  "QA — Sprint 901" in Portfolio (it must vanish, no error). After #408: nothing on production.
- Post-merge production checks done: 860/916/917/900/910/867/901/914(computer), the four Sprint 918 checks. Left: the
  914 cookie-expiry check (CEO, DevTools) and the A1 rerun (CEO, iPhone).
- **Do not open paciolus.com in the session's Chrome while the CEO runs an iPhone check** unless 919 is live (it is now):
  before 919 an old cookie there signed the CEO out everywhere.

**3. Open PRs:** #407 (Sprint 920), #408 (Sprint 921), #405 (records) — merge in that order (strict protection re-runs
CI after each merge). Held: #350 stripe 17 (after Stripe live), #351 gunicorn 27 (after launch), #343 eslint
10 (upstream). Branch `counsel-redline-863` never merges before counsel signs off.

**4. Production.** Render workspace `tea-d6ie7bngi27c738fa2ag`; API `srv-d6ie9l56ubrc73c7eq2g`, health-check path
`/health/live`; cron `crn-dc91lhec6qcc73arv470` (backup trigger, token expires 2027-12-04). Frontend (Vercel project
`paciolus`, id `prj_OpnF…`, root `frontend`) calls **`https://api.paciolus.com`** (Production); Preview/Development keep
`https://paciolus-api.onrender.com`. Email: **Resend** (`RESEND_API_KEY`; DKIM `resend._domainkey`, CNAMEs `send`/`rsend`);
inbound ImprovMX catch-all → CEO Gmail. Uptime: Sentry monitor 11126252 on `api.paciolus.com/health/ready` → email via
alert rule "Outage or missed backup". No `STRIPE_SECRET_KEY` (billing off until Phase 4.1). `S3_BUCKET_NAME` unset on
purpose (Enterprise logos; set at the Enterprise launch).

## This Session — 2026-12-07 (CEO session)

- Render live verified `c7a48372` (918); all four Sprint 918 checks PASS on production (#405 records them).
- **A1 on the iPhone:** Safari keeps the cookie (reload → `/auth/refresh` 200 at 17:02 and 17:10). The 20-minute
  upload failed — `uploadFetch`/`apiDownload` never renewed on 401 (every browser). Also found: the phone menu opened
  at 0px (backdrop-filter containing block) and a stale cookie's reuse detection revoked every session. All three
  fixed in **Sprint 919, #406, merged `e21dd983`, live**. **A1 rerun PASSED** 23:15–23:33 UTC (TB, reload, ~18 min
  idle, TB again, no sign-in prompt); menu opens in portrait. Public launch path.
- **Sprint 920 (#407):** "Delete client" crashed (IntegrityError) for any client with a workspace → now archives
  (`clients.archived_at`, migration `a920c7e1d5b3`); 500s now carry CORS headers. CEO decided both. Codex P2 (dashboard
  active-workspace count) fixed `82eaf4ff`, thread resolved.
- **Sprint 921 (#408):** Sprint 916 follow-ups — classification validator and multi-sheet result read account names.
- CEO: business bank account applied for (private books record it); Stripe + Neon MCP registered (auth after restart).

## Previous Session — 2026-12-05/06 (CEO session, then overnight merge chain)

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

**Backend tests:** every PR merged this session passed full CI (backend on Python 3.11, 3.12 and PostgreSQL 15, plus
E2E); local runs were targeted suites only (per-PR detail in each PR description).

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
