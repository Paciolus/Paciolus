# Paciolus Development Roadmap

> **Protocol:** See [`tasks/PROTOCOL.md`](PROTOCOL.md) for lifecycle rules, post-sprint checklist, and archival thresholds.
>
> **Completed eras:** See [`tasks/COMPLETED_ERAS.md`](COMPLETED_ERAS.md) for all historical phase summaries.
>
> **Executive blockers:** See [`tasks/EXECUTIVE_BLOCKERS.md`](EXECUTIVE_BLOCKERS.md) for CEO/legal/security pending decisions.
>
> **CEO actions:** All pending items requiring your direct action are tracked in [`tasks/ceo-actions.md`](ceo-actions.md).

---

## Hotfixes

> Non-sprint commits that fix accuracy, typos, or copy issues without new features or architectural changes. One line per entry: `- [date] commit-sha: description (files touched)`.
>
> Pre-April 2026 entries archived to [`tasks/archive/hotfix-log-pre-april-2026.md`](archive/hotfix-log-pre-april-2026.md).

> Completed entries are archived (CEO 2026-11-25: this file lists pending items only): 2026-10-26 → 2026-11-25 in
> [`archive/hotfix-log-2026-10-to-2026-11.md`](archive/hotfix-log-2026-10-to-2026-11.md); older entries: [`archive/hotfix-log-2026-04-to-2026-10.md`](archive/hotfix-log-2026-04-to-2026-10.md).
>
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

## Deferred Items

| Item | Reason | Source |
|------|--------|--------|
| Preflight cache Redis migration | In-memory cache is not cluster-safe; will break preview→audit flow under horizontal scaling. Migrate to Redis when scaling beyond single worker. | Security Review 2026-03-24 |
| `PeriodFileDropZone.tsx` deferred type migration | TODO open for 3+ consecutive audit cycles. Benign incomplete type migration, not a hack. Revisit when touching the upload surface for another reason. | Project-Auditor Audit 35 (2026-04-14) |
| `useTrialBalanceUpload` decomposition into composable hooks | Hook's state machine (progress indicator, recalc debounce, mapping-required preflight handoff) is tightly coupled to consumer semantics. Not a drop-in extraction — needs Playwright coverage of the mapping-required flow before a split is safe. | Refactor Pass 2026-04-20 |
| `routes/auth_routes.py` cookie/CSRF helper extraction | Module is already reasonably thin; cookie/token primitives (`_set_refresh_cookie`, `_set_access_cookie`, etc.) are security-critical. Touching them without a specific bug or audit finding is net-negative. Revisit only if a follow-up auth/CSRF audit produces an actionable finding. | Refactor Pass 2026-04-20 |
| PDF fonts for Chinese, Japanese and Korean (lowest priority) | Sprint 885 (10G) embeds openly licensed fonts for Latin with accents, Greek and Cyrillic; other scripts print a visible replacement character with a note in the document. CJK fonts are large (10–20 MB each) and deferred by CEO decision 2026-11-18. | Sprint 885 / review OUT-25 |

---

## Refactor Intake

> Visible landing zone for new architectural-debt findings between
> initiatives. Surface via the advisory CI lints, the quarterly arch
> health review, or organic discovery during product work. Reviewed
> quarterly; items reaching critical mass (e.g., 5+ targeting the same
> surface) roll up into a sprint entry under `## Active Phase`.
>
> Same shape as the `## Deferred Items` table above — the discipline
> is that intake is visible and gets reviewed.

| Item | Reason | Source |
|------|--------|--------|
| Postgres enum-case drift (Alembic vs prod) | Production Postgres enum types store **uppercase** values (`FREE, SOLO, PROFESSIONAL, ENTERPRISE`); every Alembic migration in `backend/migrations/alembic/versions/` references **lowercase** literals. No user impact today (SQLAlchemy reads/writes consistently), but: (1) future migrations touching enum literals fail on prod with `22P02` (observed during 2026-04-22 CEO Phase 3 tier upgrade — `UPDATE users SET tier = 'enterprise'` was rejected); (2) `alembic upgrade head` against a fresh DB emits lowercase, so DR rebuild produces an enum shape the app can't populate; (3) same drift likely exists on every Postgres enum (`subscription_tier`, `userrole`, `subscriptionstatus`, etc.). Sprint scope when triggered: enumerate prod enums, decide canonical direction (`values_callable=[e.name]` vs `[e.value]`), one-shot reconciliation migration + rollback path, drift-guard pytest. Originally filed as PR #99 (closed — slot stale; Sprint 715 was actually used for SendGrid 403 investigation). | 2026-04-22 production tier-upgrade incident |
| ~22 engines awaiting per-tool relocation per ADR-018 | 10 relocated total (recon + flux + cutoff_risk + 7 testing engines AP/AR/FA/Inv/JE/Payroll/Revenue). Remaining are mostly calculators/indicators where ADR-018 says "default keep flat" — per-tool relocation justified only when reorganization adds clear value beyond a shim. | `lint_domain_relocation.py` (advisory CI) — count 22 |
| 16 route handlers still importing engine orchestration symbols | Engine relocations alone don't fix this. Each route needs a service-layer extraction (`services/audit/<tool>/service.py` with orchestrator + thin route delegate) per ADR-015. Heavier per-tool refactor work; pattern is established by Sprint 745 (`activity.py`) + Sprint 746 (auth services). | `lint_route_layer_purity.py` (advisory CI) — count 16 |
| 9 testing engines not subclassing `AuditEngineBase` | Pre-existing backlog from Sprint 726 | `lint_engine_base_adoption.py` (advisory CI) |

---

## Active Phase
> **▶ START HERE — LAUNCH GOAL 2026-12-15.** Rewritten 2026-11-15; updated 2026-12-01 (launch-readiness review
> [`reports/launch-readiness-2026-11-30.md`](../reports/launch-readiness-2026-11-30.md) lined up as Sprints 903–906, CEO
> asks and a post-launch quick-win list — IDs such as A1, CO-7 and QE-3 refer to that report). See "CEO asks" for
> everything only the CEO can do. The older plan blocks (2026-10-20 worklist, 2026-10-24
> claims review, 2026-10-27 security review, 2026-10-28 council action plan) are archived verbatim in
> [`archive/plans-2026-10-to-11.md`](archive/plans-2026-10-to-11.md); their CEO decisions still apply unless superseded here.
> Long sprint histories are in [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) and
> [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md) — this file lists **pending items only**
> (CEO 2026-11-25); everything completed is archived.
>
> **▶ CEO morning list 2026-12-04** (overnight session; everything engineering could do without you is done — see
> SESSION_STATE.md). In order:
> 1. ~~**Backup token**~~ **Done 2026-12-04 19:27 UTC.** `GITHUB_DISPATCH_TOKEN` set on `paciolus-backup-trigger`;
>    manual run successful, dispatched backup run 47408496983 succeeded. Backups now start from Render every 6 h. Open:
>    write the token's expiry date into `docs/runbooks/backup-restore.md` (credential table) once the CEO reads it off GitHub.
> 2. **Review and merge #385 (Sprint 914)** — re-entered passwords count toward the lockout, impersonation revocation
>    fails closed, and sign-ins end after 7 days (30 with "Remember me", which now survives a restart). Product
>    decision inside: a daily user without "Remember me" is signed out weekly. One additive migration. Green.
> 3. **The dated items:** `api.paciolus.com` steps 1–2 by **12-08**; #336 W-2/1099 sign-off by **12-12** (else #379).
> 4. **The P0 asks below:** A1 iPhone check, A2 finish (DNS done 12-04), **A7 → Resend setup (Sprint 915 — all
>    outbound email is down)**, Render health-check path, uptime monitor, business bank account.
> 5. **New standing chore — every Monday:** `docs/runbooks/account-deletion.md` (CO-5). Nothing is due until the first
>    closure request or termination; requests can only arrive once A2 is done. One-time setup: make your login a
>    superadmin (Render Shell: `python scripts/set_superadmin.py --email <you>` — fixed overnight; it crashed before).
>
> **Held by the freeze or until after launch — no action now:** QP-12 (`Idempotency-Key` in CORS headers, latent);
> the quick-wins backlog (QA-*, QE-*, QP-*, SC-5); C-04 async DB work; Sprint 876 guard; O-5 revocations to Postgres;
> #350 stripe 17 (after Stripe live), #351 gunicorn 27 and #343 eslint 10 (after launch / upstream).
>
> **Standing decisions**
> - **Claims (CEO, 2026-11-14):** a claim we cannot prove from the code or a published document is removed, not
>   reworded. Guards: `test_marketing_claims.py` (site + app), `test_memo_banned_phrases.py` (PDFs), `test_storage_claims.py`.
> - **Launch scope (Q1):** Solo purchasable; Professional/Enterprise "Contact us" until Sprint 853.
> - **Legal entity:** Paciolus LLC. **Repository:** public until launch, then revisit (GitHub Team or a CI diet).
> - **Tax tables:** per-tax-year rule with an annual CEO sign-off (Sprint 860). "Independent assurance" is never claimed.
> - **Freeze:** no new refactor, dedup, perf or feature sprints until Sprint 781 reports or 30 days after Phase 3
>   completes, whichever first. Exempt: security defects, launch blockers, and any defect a CPA hits in a Sprint 781
>   session. Tracked risk: `slowapi==0.1.10` is unmaintained and sits on the rate-limit path (see Sprint 870).
> - **Launch date (CEO, 2026-12-01):** 2026-12-15 is a goal, not a hard date. The A1 iPhone check decides the shape:
>   if sessions hold → public launch once the P0s below are done; if not → private beta (10–25 hand-invited CPAs,
>   comped Solo) and take money once `api.paciolus.com` has run about two weeks. Hard checkpoint for Phase 4.3:
>   **2026-12-08** — no two production cutovers in the final week.
> - **Refund policy at launch (CEO, 2026-12-01):** the live Terms' 30-day money-back guarantee for first-time paid
>   subscribers stands. The 2026-11-30 narrower policy goes to counsel for a later Terms version (30 days' notice, §13).
> - **Launch-window merge freeze:** 2026-12-11 → 2026-12-22, only launch blockers and production defects merge
>   (holds for #350 stripe 17 and #351 gunicorn 27 already decided).
>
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
>
> **P0 before launch — in order**
> - [ ] **A1 (CEO, 10 min):** on the iPhone — sign in, run a TB, reload, idle 20 minutes, run again. CEO 2026-12-01:
>       sign-in works on iPhone; the code predicts the *first data call or reload* is where a third-party-cookie
>       block shows, so that is what decides. Record the result here; it picks the launch shape above.
> - [ ] **A2 (CEO):** MX record — **DNS done 2026-12-04** (ImprovMX catch-all `*@paciolus.com` → CEO Gmail; MX + SPF
>       live in Vercel DNS, ImprovMX checks green). Open: confirm the ImprovMX account email; one test mail that arrives
>       (blocked by Sprint 915 — the contact form is the only non-Gmail sender available); DMARC `rua=`; support@ auto-reply.
> - [ ] **Sprint 915 (P0) — replace SendGrid with Resend.** Found 2026-12-04: the SendGrid 60-day trial ended and the
>       production `SENDGRID_API_KEY` returns **401** (Render log 19:44 UTC, contact form). **Every outbound email is
>       down** — signup verification, password reset, contact form — so a new user cannot verify. CEO decision
>       2026-12-04: switch to Resend's free tier (3,000/month, 100/day) before launch rather than pay SendGrid
>       Essentials (~$20/month). Engineering (a session): swap the sender in `backend/email_service.py` (keep
>       `EmailResult`, the dev-mode skip and the `safe_background_email` ERROR log), `RESEND_API_KEY` in `config.py`,
>       drop `sendgrid` from requirements, update the ~34 test files that mention SendGrid; name Resend in place of SendGrid
>       on the Privacy page (`frontend/src/app/(marketing)/privacy/page.tsx`, `policies.generated.ts`), the
>       Subprocessor List and the other `docs/04-compliance` docs + runbooks that name it (flag the Privacy change in
>       the counsel package). Production test: one real signup end to end and one contact-form submission
>       arriving in the CEO's Gmail. CEO part: see CEO asks → "A7 — email sending". Cancel nothing at SendGrid
>       until Resend is verified live; then delete the SendGrid API key and the SendGrid DNS records.
> - [x] **Sprint 903** — money path and paywall copy (A3, A5, A6, A8, SC-2, CO-3). Merged 2026-12-01 (#365, `33f361fb`).
>       Its cutover steps are in Phase 4.1 below. Found 2026-12-01: production has **no `STRIPE_SECRET_KEY` at all**
>       (boot log "Billing features disabled"), so `/health/ready` shows no `billing` entry and no test-mode checkout can
>       run on production until the key is set — the Phase 4.1 key swap is the first time billing runs there.
> - [x] **Sprint 904** — memo wording a CPA would challenge (A4 first; AE-3, AE-4, AE-6). Merged 2026-12-01 (#367,
>       `db0a7e92`); still open: the AE-4 sample regeneration (CEO session) and the AE-2 fallback (only if #336 is
>       unsigned on 2026-12-12).
> - [x] **Sprint 905** — launch observability and change control (A7, GU-2, GU-4). Merged 2026-12-01 (#366, `5723da34`);
>       Sentry alerts set up the same day (backup cron alert, error-volume alert).
> - [ ] **Sprint 860** — PR #336 awaits the CEO's sign-off of the 2026 W-2 and 1099 figures. Fallback if not signed by
>       2026-12-12: label W-2 and 1099 "Tax year 2025 only" in the UI and catalog (Sprint 904).
> - [ ] **Sprint 868 / Phase 4.3** — `api.paciolus.com` on Render, by 2026-12-08 (re-scoped 2026-12-01, see the sprint).
>       Runbook ready 2026-12-03: `docs/runbooks/api-domain-cutover.md`; the CEO's part is steps 1–2 (~15 minutes).
>       `api.paciolus.com` is also the Stripe webhook target.
> - [ ] **Phase 4.1 / Sprint 447** — Stripe live at Pricing v3, Solo only; one real-money checkout verified, then refunded.
>       Blocked on 4.3 (Sprint 871 is merged). If A1 passes and 4.3 misses 2026-12-08, register the live webhook on
>       `paciolus-api.onrender.com` instead and add the `api.` endpoint later (report T-1). Cutover checklist additions:
>       Sprint 903 A5 merged first; live `MONTHLY20` coupon created; Terms URL in Stripe public details; confirm the live
>       deploy SHA after the key swap; live charge → webhook → tier → refund → cancel on the CEO's card. From Sprint 903:
>       create the live `ANNUAL10` coupon too (the pricing page names it); Terms URL in Stripe public details (test mode
>       first), then `STRIPE_TERMS_CONSENT_REQUIRED=true` on Render; after the key swap `/health/ready` must show
>       `billing: healthy`.
> - [ ] **Sprint 863** — Privacy/Terms redline (`counsel-redline-863`) merges only after counsel signs off. Conditional
>       blocker: if counsel slips, launch under today's live Terms (Sprint 903 A3 makes the refund terms visible).
> - [ ] **Sprint 906** (P1, before public launch) — first-session honesty and help (UX-2…UX-7). Merged 2026-12-01 (#368,
>       `913304cc`); UX-5 browser pass done 2026-12-02 (local, fresh DB): signup pushes
>       `/verification-pending` first and the register redirect effect never fires — the `justRegisteredRef` guard holds.
>       (Locally the page then moves on to `/dashboard` because development auto-verifies without SendGrid; production
>       keeps the user unverified.) The optional `beforeunload` prompt shipped in Sprint 910.
> - Also merged 2026-12-01: Sprint 907 R2 boto3 (#369, `33ad622a`) and Sprint 908 QP-1 (#370, `7fb08070`). Details of
>   903–908: [`archive/sprints-903-908-details.md`](archive/sprints-903-908-details.md). Live deploy = `7fb08070`
>   (Render, checked 2026-12-02 00:06 UTC).
>
> **Post-merge checks on production (from merged sprints)**
> - [ ] Sprint 874: sign in, reload twice, idle 20 minutes, act — still signed in.
> - [ ] Sprint 867: the 2026-11-15 pre-closing TB shows a balanced balance sheet (current-period earnings in equity).
> - [x] Sprint 907: `/health/r2` → `"r2":"reachable"`, bucket `paciolus-exports` (checked 2026-12-02 00:31 UTC). Left: one
>       share round-trip on a Professional test account when one exists.
> - [ ] Sprint 908: no production step until billing is live; at Phase 4.1, a test-mode failed renewal keeps the plan.
> - [x] Sprint 859: the daily Render log line reads `tls=pooler-skip, sslmode=require` (verified 2026-11-30 03:01 UTC).
> - [ ] Sprint 900 (merged 2026-11-30, `0d42b194`): the two production checks listed under the sprint.
> - [ ] Sprint 901 (merged 2026-11-30, `b973ccf5`; migration verified in the Render log): signed in, add one analytical
>       expectation and one uncorrected misstatement to an engagement — both save.
> - [ ] Sprints 897–899 (PR for branch `council-2026-11-25-remaining`): the Render steps under Sprint 897; a test-mode
>       checkout lands on `/checkout/success` and shows "Your new plan is active" only once the webhook has run.
>
> **Then (C)**
> - [x] **Sprint 902 — PR #361** merged 2026-12-02 (CEO decisions 2026-11-30): JE unusual-combinations minimum
>       300, revenue memo shares bounded, "not annualized" ratio note, backup retention 30 daily + 3 monthly. Changes
>       runtime behaviour and published retention, so the CEO merges it; then confirm the deploy SHA.
> - [ ] **Dependabot majors — decided (CEO 2026-11-30):**
>       - #350 **stripe 16 → 17:** HOLD until Stripe live (Phase 4.1) is verified; then pin `stripe.api_version`
>         explicitly and upgrade as its own change with a test-mode checkout (17.1 moves billing to `2026-11-18.endive`).
>       - #351 **gunicorn 23 → 27:** after launch (stricter HTTP parsing; eventlet worker gone — unused).
>       - #343 **eslint 10:** wait for `eslint-plugin-import` to accept eslint 10 (`ERESOLVE` today).
>       - #345 **@testing-library/jest-dom 8:** merged 2026-12-01.
> - [x] **Sprint 909** — Neon point-in-time restore drill, automated as `neon-pitr-drill.yml`; merged #373
>       (`c2cd5f24`), first run PASS 2026-12-02. One open check below (first run on a `snapshot_at` backup).
> - Partial sprints parked by the freeze are listed below with their open items.
>
> **CEO asks**
> - [ ] **Sprint 781 demand validation:** the `waitlist_signups` count; unguided CPA sessions on their own TB; the
>       price question. Success: ≥1 Solo checkout paid by someone outside the CEO's network within 30 days of Stripe going live.
> - [ ] **Render:** Settings → Health Checks → path `/health/live` (the Render MCP cannot set it; Sprint 897).
> - [ ] **Uptime monitor (O-3):** sign up for a free keyword monitor on `https://paciolus-api.onrender.com/health/ready`
>       that alerts unless the body contains `"status":"healthy"` (a degraded service still answers 200). Better Stack's
>       free tier also gives a public status page (QA-5). Launch review A7 promotes this and the Render health check to P0.
> - [ ] **A2 — email (P0):** `paciolus.com` has no MX record, so support@, privacy@, security@, legal@, contact@ and
>       sales@ all bounce. Recommended: a free forwarder (ImprovMX or ForwardEmail) — its MX + SPF records in Vercel
>       DNS, all six addresses forwarded to you, one test mail to each; reply through the forwarder's SMTP (Gmail "send
>       as" fails DMARC `p=quarantine`). Confirm `CONTACT_EMAIL` on Render (the contact form sends there; default
>       `contact@paciolus.com`). Same sitting: add `rua=` reporting to `_dmarc` (QP-3) and an auto-reply on support@
>       restating "1–2 business days" (QE-13).
> - [x] **A7 — Sentry alert recipient:** done 2026-12-01 — "Error spike: an issue >10 events in 5 min (production)" emails
>       the account owner (checked in Sentry 2026-12-03, rule 6437340). Nothing left for the CEO.
> - [ ] **A7 — email sending (P0) → Resend (Sprint 915).** SendGrid trial ended; its key returns 401 (2026-12-04). CEO,
>       ~15 minutes: (1) sign up at resend.com (free); (2) **Domains → Add Domain** → `paciolus.com` → add the DNS
>       records it shows (DKIM TXT, plus MX + SPF TXT on the `send` subdomain) in Vercel DNS — leave the root MX/SPF
>       (ImprovMX) and `_dmarc` untouched — and wait for **Verified**; (3) **API Keys → Create** → *Sending access*,
>       domain `paciolus.com` → paste into Render → `paciolus-api` → Environment → `RESEND_API_KEY`. Order: the CEO part
>       can happen before or after the Sprint 915 code merges; the switch is live only when both are. Then one real
>       signup end to end on production (email arrives, verify, run a TB).
> - [ ] **CO-7 — business address:** a registered-agent or virtual-mailbox address for Terms, Privacy, Contact and Stripe
>       public details; ask counsel whether the Terms' Delaware governing law matches the LLC's formation state.
> - [ ] **CO-6 — US-only at launch:** Stripe Radar rule blocking non-US cards; counsel adds an eligibility clause and
>       strikes the Privacy SCC sentence until provider agreements are confirmed.
> - [ ] **CO-4 — sales tax:** an accountant confirms whether the home state taxes SaaS; turn on Stripe Tax registration
>       monitoring (free); counsel adds "prices exclude applicable taxes".
> - [ ] **SC-4 — launch channel one-pager:** email the waitlist on launch day; 10 personal asks to practitioners outside
>       your network, booked as Sprint 781 sessions; 2–3 "looking for feedback" posts (r/Accounting, r/Audit, a state
>       CPA society forum).
> - [ ] **SC-6 — founder paragraph for `/about`:** name, photo, background stated exactly, why you built it (you write it,
>       engineering places it). The largest trust gap for a CPA uploading a client ledger.
> - [ ] **QE-13 — Stripe Dashboard:** turn on successful-payment receipts and upcoming-renewal reminders.
> - [ ] **Business bank account (before Stripe live, Phase 4.1) — CEO 2026-12-03: an online bank.** Open a Paciolus LLC
>       account at Mercury, Relay or Bluevine (no monthly fee, ACH for Stripe payouts, a business debit/credit card, CSV
>       export). Bring the EIN (IRS.gov, free, ~10 min, if not yet issued), the Florida Articles of Organization, a
>       one-page single-member operating agreement and ID. Then point Stripe payouts at it, move the recurring vendor
>       charges (Render, Neon, Vercel, Anthropic, OpenAI) to the business card, and tell Claude so the private books
>       (Drive) record the new account.
> - [x] **QP-1 — decided (CEO 2026-12-01): keep paid access while Stripe retries;** drop to Free only at cancellation
>       (dunning: 7 days after the third failure). Sprint 908 implements it (`PAID_ACCESS_STATUSES`, FAQ + dunning emails).
> - [ ] **Public JE sample memo:** a session together — commit the Meridian JE input file and a one-command regenerate
>       script, regenerate the memo and `je-memo-proof-summary.png` (Sprint 887 engineering item).
> - [ ] **A-F1 (Sprint 898):** in a Sprint 781 session, a practitioner confirms taking credits out of the MUS
>       population value; engineering then implements it.
> - [ ] **Counsel package:** Terms + Privacy + Sprint 863 note (`reports/counsel-note-2026-11-14.md`). Decided (CEO
>       2026-11-30): backups shortened to 30 daily + 3 monthly (Sprint 902); counsel words the DPA as "removed from
>       backups within 90 days". Refund policy (CEO 2026-12-01): launch under the live 30-day money-back guarantee;
>       counsel words the 2026-11-30 policy (monthly — cancel anytime, access to period end, no partial refunds; annual —
>       full refund within 14 days) for a later Terms version. Also from the launch review: Terms acceptance is not
>       recorded (CO-3 — Stripe consent capture ships in Sprint 903; ask about California auto-renewal consent), "prices
>       exclude applicable taxes" (CO-4), Delaware clause (CO-7), the SCC sentence and an eligibility clause (CO-6).
> - [x] Confirm the four `R2_EXPORTS_*` env vars on Render — checked 2026-12-01: set, but the image lacked boto3, so R2
>       was never used (Sprint 907 fixes it; engineering, no CEO step left).
> - [ ] Registered address / agent (CO-7). EU representative + DPO: **deferred (CEO 2026-12-01)** — US-only launch (CO-6).
> - [ ] At Stripe live cutover (Phase 4.1), Stripe Dashboard → Settings → Billing → Customer portal: turn off plan
>       switching (CEO 2026-11-30; only Solo is sold). The portal uses the account's default configuration
>       (`billing/subscription_manager.py:create_portal_session` passes none), so this is a dashboard setting.
> - Sprint 876 (decided 2026-11-30): the `_ensure_mutable` guard + explicit reopen — first sprint after launch.
> - [ ] Sprint 887 (after launch — CEO 2026-12-01): review the PR-T12/PR-T13 drafts and `reports/sprint-887-wording.md`; decide where `57c79d91` lives
>       and whether the anomaly summary gets a download button. Engineering follow-ups are listed under the sprint.
> Completed sprints: `tasks/archive/sprints-903-908-details.md`, `tasks/archive/sprints-870-896-details.md` and `tasks/archive/todo-cleanup-2026-11-25.md`.

### Sprint 910: Launch defects a first user meets — error responses, headline numbers, lost results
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

### Sprint 909: Neon point-in-time restore drill (Sprint 778 remainder)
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

### Launch review 2026-11-30: quick wins (not launch blockers; most wait for the freeze to lift)
**Status:** BACKLOG — the CEO triages these (report §9). Detail and evidence: `reports/launch-readiness-2026-11-30.md` §5.
Items already placed above (QA-5, QA-6, QP-1, QP-2, QP-3, QE-13) are not repeated. S = under half a day, M = up to 2 days.

*Appeal*
- [ ] QA-1 (M) Publish TB diagnostic, AP, payroll and anomaly-summary sample PDFs after the claims/banned-phrase pass (after Sprint 904).
- [ ] QA-2 (S) Pricing line: "Published prices — no sales call for Solo" (never "cheaper than X").
- [ ] QA-3 (S) Homepage: "Upload TB → see flags → export memo" with the readiness-check screenshot.
- [ ] QA-4 (S) Social preview image = `tb-flagged-accounts.png`, not the logo (`app/layout.tsx:60-73`).
- [x] QA-7 (S) — done in Sprint 910. TB headline card uses `formatCurrency` ("$1,412,330.8", "$-12.5" today — `AuditResultsPanel.tsx:128-136`).
- [ ] QA-8 (S) "Welcome", not "Welcome back", for a new user; activity rows say "Summary only — re-upload to see detail" (`dashboard/page.tsx:111, 352-384`).
- [ ] QA-9 (S) Optional "WP ref" and reviewer-date fields in the memo sign-off block (`shared/memo_base.py:693`).
- [ ] QA-10 (S) Accessibility statement page; "Last updated" on `/trust`.
- [ ] QA-11 (M) Public indexable page per tool from `tool-catalog.generated.ts`; drop `/login` and `/register` from the sitemap.

*Ease of use*
- [ ] QE-1 (S) `/verification-pending`: from-address, spam hint, sample memo + demo links, re-check on window focus (`:32-45`).
- [ ] QE-2 (S) TB "Download PDF" at the top of results (`AuditResultsPanel.tsx:297-304`).
- [ ] QE-3 (S) Wrong file type → a message on 8 tools (`SingleFileTestingPage.tsx:104` etc.); call `isTooLarge` before upload (`useUploadCapabilities.ts:70`).
- [ ] QE-4 (S) TB error copy for 413/415/429/5xx via `getActionableError` (`utils/trialBalanceUpload.ts:110-121`).
- [x] QE-5 (S) — done in Sprint 910. `CORSMiddleware` outermost so 403/413/429 reach the browser (`backend/main.py:239` vs `:274/280/297`; noted under Sprint 874).
- [ ] QE-6 (S) Read UTF-16 text files: sniff the BOM before the Latin-1 fallback (`shared/upload_pipeline.py:434, 461, 535`).
- [ ] QE-7 (S) Plan badges: Free Quick Launch defaults to TB + Flux, other tools badged "Solo"; explain the "Solo" badges on `/demo`.
- [ ] QE-8 (S) Free as a pricing card ("TB + Flux, 10 uploads/month, no card").
- [ ] QE-9 (S) Professional/Enterprise "Contact us" pre-selects "Organization"; rename the "Schedule a call" mailto to "Email sales".
- [ ] QE-10 (M) Mapping modal: 2–3 sample values per column, neutral "Confirm your columns", "Map columns" from pre-flight when *inferred* (`ColumnMappingModal.tsx:123-131, 174-180`).
- [ ] QE-11 (S) Visible keyboard focus on the TB drop zone (`trial-balance/page.tsx:131-137`; WCAG 2.4.7).
- [ ] QE-12 (S) Engagement phase per tool on the tool picker (planning / risk / substantive) from `tools_registry.py`.
- [ ] QE-14 (M) Materiality (overall, performance 75%, trivial 5% — "Paciolus default, not prescribed") on every memo.

*Product improvement*
- [ ] QP-6 (S) Revenue memo: cut-off window "3 days" vs "5 business days"; preparer-ID denominator "34 of 34" vs 86 flagged.
- [ ] QP-7 (S) Wrap text in memo entry-detail tables instead of truncating.
- [ ] QP-8 (S) Tool-page test counts from the ledger (AP 14 vs 13 cards, Payroll 11/13, Fixed Assets 9/11, Inventory 9/10); `font-mono`.
- [ ] QP-9 (M) Post-checkout confirmation email: plan, renewal date, how to cancel.
- [ ] QP-10 (S) Year-end checklist page (cut-off, accruals, 1099/W-2, bank rec, intercompany → each tool).
- [ ] QP-11 (S) Sampling population label: "ending balance listing" / "transaction activity".
- [ ] QP-12 (S) `Idempotency-Key` in CORS `allow_headers` (`backend/main.py:244`; latent).
- [ ] QP-13 (S) Plan GitHub Actions minutes before the repo goes private (uptime, backups and CI share 2,000 minutes).
- [ ] SC-5 (M) Weekly server-side funnel: registered → verified → first upload → gate shown → checkout started → paid.
- [x] CO-5 (S, before 2027-02-01) Weekly manual deletion runbook — `docs/runbooks/account-deletion.md` (2026-12-04; erase
      flow verified on a local backend; `scripts/set_superadmin.py` fixed — it crashed mapping `Engagement`). The CEO
      runs it every Monday (see CEO asks); a job replaces it once accounts carry a termination date (Sprint 888).

### Sprint 913: The daily backup no longer depends on GitHub's scheduler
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

### Sprint 914: Sprint 875 security leftovers — re-auth lockout, shared revocation, refresh-chain maximum
**Status:** IN REVIEW — PR #385, branch `sprint-914-auth-leftovers`. **CEO merges** (auth change + one additive migration).
**Priority:** P2 security (freeze-exempt: security defects). **Source:** the three Low findings of the 2026-11-16
auth review left under Sprint 875. **Agents:** guardian (lead), executor, critic. **Complexity:** 4/10.
- [x] **Re-auth lockout.** Email change, password change and account delete re-check the current password through
      `auth.verify_reauth_password`, which takes a slot from the sign-in counter (`claim_login_attempt`) first: five
      wrong passwords lock the account for 15 minutes (sign-in too), a locked account answers like a wrong password
      with the same bcrypt cost, the right password resets the counter. All three routes already had `RATE_LIMIT_AUTH`.
- [x] **Impersonation revocation.** Sprint 877 already made the *check* fail closed. Left: in production a *revoke*
      that Redis could not record went to one worker's memory and answered 200 while the other workers still accepted
      the token. `revoke()` now raises `RevocationUnavailable` there; `/internal/admin/impersonate/stop` answers 503
      and writes no audit entry (the banner already shows "Could not end the session… Try again").
- [x] **Refresh-chain maximum + remember-me.** `refresh_tokens` gains `session_started_at` and `remember_me`
      (migration `f914b2c6d1a3`, additive; existing rows start their chain at the token presented). Rotation copies
      both, refuses a chain older than `REFRESH_SESSION_MAX_DAYS_REMEMBER_ME` (30) or `REFRESH_SESSION_MAX_DAYS` (7,
      = the refresh-token lifetime) with 401, and never issues a token past that end. `/auth/refresh` keeps a
      persistent cookie for a "Remember me" sign-in (it always re-issued a session cookie before).
- [x] Tests: `test_sprint_914_auth_leftovers.py` (18; 14 fail on `main`). Auth / CSRF / session / lockout /
      impersonation / rate-limit / erasure / alembic-parity suites: 916 passed locally.
- [ ] After merge: confirm the live deploy SHA and the migration line in the Render log; sign in with "Remember me",
      reload after 20 minutes — still signed in, and the refresh cookie still has an expiry.

**Commit SHA:** TBD.

### Sprint 911: The daily backup started 10–21 hours late, then not at all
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

### Sprint 897: Launch operations (council 2026-11-25, Scout)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **CEO on Render:** Settings → Health Checks → path `/health/live` (the Render MCP cannot set it). No second
      instance until the load test below (CEO 2026-11-30).
      **Done 2026-11-30:** `WEB_CONCURRENCY=2` set on the service (was overriding the image default); the redeploy
      boots two workers (`Booting worker` ×2, log 23:47 UTC).
- [ ] Load test: two parallel 100 MB uploads against the 2-worker, 2-parse-slot setting (O-2 follow-up).
- [ ] O-3 (CEO 2026-11-30: yes, a free keyword monitor): external monitor on `/health/ready` with a body match on
      `"status":"healthy"` (CEO: account); Sentry 5xx alert.
- [ ] O-5 (CEO 2026-11-30: no paid Key Value): move impersonation revocations into Postgres — after the freeze.

### Sprint 898: Sampling and ratio methodology (council 2026-11-25, Accounting Expert)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] A-F1 follow-up (CEO 2026-11-30: take credits out of the population value; MUS tests overstatement, credits get a
      separate review): confirm with a practitioner in a Sprint 781 session, then implement.
- [ ] A-F5 (CEO 2026-11-30: not always 12 months): "not annualized" note shipped in Sprint 902; the period-length
      input comes after launch.

### Sprint 899: Checkout, claims and accessibility (council 2026-11-25, Designer + Compliance)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Counsel package: L-3 (rate-table rows kept 2 h), L-4 (security events kept unlinked), L-8 (GDPR Art. 12(3)).
- [ ] P3 later: G-04 (IP counter reset on own login), C-05, C-06, D-7…D-10.
- [ ] C-04 (P2, performance — needs the freeze lifted): TB and six routes do blocking DB work in `async def`.

### Sprint 902: CEO decisions 2026-11-30 (freeze-exempt: defects a CPA would see + legal accuracy)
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

### Sprint 900: Three production 500s and an unreachable mapping step, found by the E2E job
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

### Sprint 871: Stripe dispute webhooks never find the customer (#273)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **CEO / needs Stripe test-mode access:** verify end to end in Stripe **test mode** (`stripe trigger charge.dispute.created`): account suspended + `DISPUTE_CREATED` recorded. Close #273.

### Sprint 895: Re-running a trial balance with new settings answered "duplicate"
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **After merge:** on production, upload a TB, move the materiality slider → results update (no error); upload
      the identical file again → the new message and button.

### Sprint 873: Coverage observations listed as "Material Risks"
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **After merge:** on production, a TB with a dominant revenue account shows the concentration row under
      Informational Notes, and the TB PDF shows "Materiality Coverage Analysis".

### Sprint 874: Every reload signs production users out — the CSRF rule on /auth/refresh cannot be satisfied
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] After deploy (CEO approved and merged 2026-11-24): sign in, reload twice, wait 20 minutes, act — still signed in.
      Then re-scope Sprint 868 to what remains (browsers that block the third-party refresh cookie, e.g. Safari).
- [x] Related: `CORSMiddleware` sat inside `CSRFMiddleware`, so CSRF 403s carried no CORS headers — fixed in Sprint 910
      (QE-5, CORS outermost).

### Sprint 875: Concurrent wrong passwords bypassed the 5-attempt lockout
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] ~~Not in this PR (same review, Low): re-auth attempt limit; impersonation revocation on a failed Redis probe;
      refresh-chain maximum and remember-me across rotation.~~ **Moved to Sprint 914** (2026-12-04).

### Sprint 876: Industry-ratio evaluation could write to another client's engagement
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **CEO decision (same review, Low):** completed and archived engagements stay writable — materiality edits,
      new misstatements / follow-up items / expectations, tool runs — after the completion gate passed once. Recommend an
      `_ensure_mutable(engagement)` guard on every child write and on non-status fields of `update_engagement`, with an
      explicit reopen transition. Changes workflow, so not done overnight.
- [ ] Notes from the same review: `shared/intercompany_resolver.py:80` looks up an engagement unscoped — no caller
      today; scope it before wiring it in. Workpaper index uses owner-only access while the ZIP export checks org-wide
      access first (fails closed) — fold into Sprint 853. Admins can mint admins via invites (`routes/organization.py:70`)
      — fold into Sprint 853 / L12.

### Sprint 863: Privacy Policy, Terms and Security Policy — counsel draft
**Status:** DRAFTED 2026-11-14 — awaiting CEO + counsel. **Priority:** P0 (legal pages before launch). **Owner:** C drafts; **CEO + counsel approve. Nothing merges without counsel sign-off.**

- [ ] Counsel signs off the redline (branch `counsel-redline-863`, PR marked do-not-merge; note for counsel:
      `reports/counsel-note-2026-11-14.md`); then merge. Full history in `archive/todo-cleanup-2026-11-25.md`.

**Review (2026-11-14):** redline on branch `counsel-redline-863` (Privacy + Terms only; **do not merge without
counsel sign-off**); note for counsel `reports/counsel-note-2026-11-14.md`. Two more items found while editing and
put to counsel rather than reworded: the Privacy Policy says Paciolus relies on SCCs for EEA transfers while the
Subprocessor List says transfer mechanisms are "being confirmed"; and the draft DPA §6 promises deletion "within 30
days" of termination, which the 12-month backup retention contradicted. **CEO 2026-11-30:** retention shortened to
30 daily + 3 monthly (Sprint 902); counsel words the DPA "removed from backups within 90 days".

**Commit SHA:** TBD (redline merges only after sign-off).

### Sprint 884: Rounding, precision loss and totals that disagree with their detail
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **Currency conversion never reaches the user.** `apply_currency_conversion` computes `currency_conversion`, but
      `TrialBalanceResponse` has no such field (`extra="ignore"` drops it) and no frontend code calls the currency
      memo route. **CEO 2026-11-30:** not during the freeze; revisit if a CPA asks for multi-currency.
- **Browser display above ~70 trillion** (decided 2026-11-30: no change): a JavaScript number shows amounts above
  ~2^46 one cent off; that range does not matter for this product.

### Sprint 887: Generated wording states no audit conclusions, matches the results, cites correctly
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Review the drafted PR-T12 / PR-T13 suggestions (12D) and the 163-row old/new procedure table
      (`reports/sprint-887-wording.md`).
- [ ] Decide whether the anomaly summary gets a download button (today no page offers it; `fill_from_saved` is API-only).
**Open — engineering**
- [ ] Regenerate `sample-reports/` and the public JE sample memo (wording changed again).
      **2026-11-30:** the public memo still prints "Total Journal Entries Tested" (checked). Its input — the Sprint 865
      "Meridian_Capital_Group_JE_FY2025" file (Nov 2024–Jun 2025) — is not in the repo, and it was made in a
      CEO-signed-in session (Owner C), so it is not regenerated here. **CEO 2026-11-30: agreed** — in a session together,
      commit that JE file under
      `backend/tests/qa/` and a script that runs it through the two endpoints and stamps it, so the next wording change
      regenerates in one command; refresh `je-memo-proof-summary.png` in the same session.

### Sprint 888: What we publish about plans, billing and data handling matches the code
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Terms and DPA promise deletion within 30 days of termination; no job does it (erasure is manual or self-serve).
- [ ] Confirm on Render: `S3_BUCKET_NAME` set (logos), `FORMAT_ODS_ENABLED` unset/false (copy now omits ODS), no
      `RATE_LIMIT_{STARTER,TEAM,ORGANIZATION}_*` variables (now ignored).
- [ ] Until `counsel-redline-863` merges, Privacy/Terms on this branch still say "up to 48 hours" and list bulk upload.

### Sprint 890: The edges between frontend, API and background work
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] 15D: multi-sheet files are not converted (only the single-sheet engine captures currencies). Wanted?
- [ ] 15C: engine strings are not uniformly formatted (M-3 `"0"`, intercompany copies input decimals).

### Sprint 892: Behaviour-neutral refactors (Excel reads, organization services, testing page shell, large units)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] 17C one testing page shell (Fixed Assets and Inventory first).
      Done: `components/shared/testing/SingleFileTestingPage.tsx`; Fixed Assets moved (old vs new page HTML compared in
      six states — guest, unverified, idle, loading, error, success — identical).
      Done: Inventory moved (same six-state comparison, identical).
      Done in Sprint 893 (F): AP and Payroll moved (same comparison, identical).
      Remaining: JE and Revenue. Each differs from the shell visually (see Sprint 893 F), so moving either needs
      more shell options than it saves, or an approved restyle onto the theme tokens. AR aging stays outside the
      shell (two files).
- [ ] 17D split the largest units (one at a time).
      Order by recent changes (commits since 2026-10-01): sampling_memo_generator (13), population_profile_memo (9),
      payroll analysis (9), JE analysis (8), revenue analysis (7), audit/pipeline (6), ratio_engine (6).
      Done: `sampling_memo_generator` — Section I (Scope) and the method label out of `_generate_sampling_memo`
      (memo equivalence and output snapshots unchanged). Remaining: its sections II–Next Steps, then the next units.

### Sprint 893: Fixes for what Sprints 888–892 found
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] G. 14G: moved to Sprint 901 (CEO 2026-11-30: the recommended baseline, production's labels).

### Sprint 868: Sessions die every 15 minutes when the refresh cookie is not sent
**Status:** PENDING. **Priority:** P0 (before launch). **Owner:** C + CEO (DNS).
Seen 2026-11-15: in a browser that does not send the `paciolus-api.onrender.com` refresh cookie from
`paciolus.com` (third-party cookie), every reload signs the user out, and the session ends when the 15-minute access
token expires — mid-analysis ("Please sign in to run diagnostics"). The API on a separate site is the cause; Phase 4.3
(`api.paciolus.com`, first-party) is the fix. Re-test reload and 20-minute idle after the move. The spinner half of
this was fixed in PR #313.
**Re-scoped 2026-12-01 (launch review CR-1):** both auth cookies are set by `paciolus-api.onrender.com` with
`SameSite=None` (`routes/auth_routes.py:130-138`), the login body omits the token (`:247`) and the frontend sends no
bearer (`utils/authMiddleware.ts:64-69`). A browser that *blocks* third-party cookies (Safari, every iPhone browser)
may therefore lose the session on the first data call, not after 15 minutes. The A1 iPhone check settles it.
- [x] **Prepared 2026-12-03 (merged #378, `e9645ff4`):** runbook [`docs/runbooks/api-domain-cutover.md`](../docs/runbooks/api-domain-cutover.md)
      (CEO steps 1–2, gate, switch, browser checks, monitors, rollback) and the read-only gate
      `scripts/check_api_domain.py` (TLS, `/health/live` + `/health/ready`, Render origin, CORS preflight and simple
      request with credentials for both frontend origins, HSTS; `tests/test_check_api_domain.py`, 12). Baseline
      2026-12-03: `paciolus-api.onrender.com` PASS on all 9 checks; `api.paciolus.com` resolves to Vercel and FAILs
      `render_origin` (404 `DEPLOYMENT_NOT_FOUND`). Review: no backend change is needed — the browser origin stays
      `https://paciolus.com`, so `CORS_ORIGINS` and the CSRF Origin check are unchanged; cookies are host-only and
      become first-party; CSP `connect-src` follows `NEXT_PUBLIC_API_URL`. Every signed-in user is signed out once.
- [ ] CEO (runbook steps 1–2, ~15 min): Render → paciolus-api → Custom Domains → add `api.paciolus.com`; Vercel → remove
      `api.paciolus.com` from any Vercel project, then DNS `api` CNAME → `paciolus-api.onrender.com`; Render → Verify
      until the certificate is issued. **By 2026-12-08.**
- [ ] Engineering (runbook steps 3–7): gate PASS → Vercel `NEXT_PUBLIC_API_URL` → `https://api.paciolus.com` + redeploy →
      browser checks → repoint uptime-check.yml, the Sentry uptime monitor and the Stripe webhook (at 4.1). Rejected: a Vercel `/api` rewrite (100 MB uploads through the proxy; per-IP limits see Vercel).
      Stopgap only if the domain slips: a bearer token held in memory.
- [ ] Acceptance on iPhone (and a Mac if one is available): sign in, reload twice, idle 20 minutes, run a tool, complete
      a test-mode checkout. Note: Safari caps this cookie at 7 days.

### Sprint 856: First run, public-page accessibility, and one look in a browser
**Status:** PENDING. **Priority:** P1 (Phase 1 — before the first Sprint 781 CPA session). **Source:** 2026-10-28 council (Designer, Accounting Expert, Executor).

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 856).

### Sprint 860: Annual tax tables — fetched, tested, signed off once a year
**Status:** PENDING — scheduled 2026-11-14, target merge by 2026-11-21. **Priority:** P1 (launch gate — the W-2 and
1099 tools must not go dark on launch day). **Source:** CEO directive 2026-11-14; supersedes council Q6 and the
remainder of Sprint 793b. **Complexity:** 6/10 (2–3 days; the fetcher is the fiddly part). **Agents:** Executor
(build), Accounting Expert (figure map + invariants), Guardian (fail-closed gate), Critic (fetcher brittleness).

**Problem.** The W-2 tool holds one tax-year table (2025) and refuses every other year, so the first post-launch
season (2026 W-2s, due 2027-01-31) cannot run. The 1099 2026 table rests on secondary sources. Sprint 856 then
disables both tools after 2026-12-15 unless a practitioner confirms — a one-off date that recurs every year with
no process behind it.

**Design (CEO-approved 2026-11-14).**
- [ ] **One table file per tax year** (`backend/tax_tables/<year>.py`): every figure with its citation and source URL,
      plus a sign-off record (`signed_off_by`, `signed_off_on`, `sources_final: bool`). The W-2 and 1099 engines read
      from these files; the hard-coded `STATUTORY_LIMITS_BY_YEAR` / `THRESHOLDS_BY_TABLE_YEAR` blocks go away. 2025
      moves over unchanged.
- [ ] **Fetcher** (`scripts/tax_tables/fetch.py` + weekly scheduled workflow, Oct–Jan): reads SSA's wage-base
      announcement, the IRS retirement-limits notice, the HSA Rev. Proc. and the 1099-NEC/MISC/INT instructions;
      extracts each figure with the sentence it came from; opens a PR proposing the next year's table (value, prior
      year, source excerpt, URL). Fails loudly and names the document when a figure can't be read cleanly — never
      guesses. Draft IRS instructions are marked `draft`, so `sources_final` stays false until the final version.
- [ ] **Invariant tests** — the reviewer skims, the tests do the math: SS max tax = wage base × rate; age 60–63
      catch-ups = max(statutory floor, 150% of the regular catch-up); indexed limits never fall year over year;
      any move over ~10% is flagged; every figure has a citation; every table in use has a sign-off.
- [ ] **Per-year gate replaces the 2026-12-15 disable**: a tool refuses a tax year whose table is missing or unsigned,
      with an explicit code the frontend maps to "unavailable until this year's figures are signed off" (also closes
      the #308 Codex finding: `TAX_FIGURES_UNCONFIRMED` fell through to "Something went wrong" in
      `frontend/src/utils/transport.ts`). Cover the analysis and export error flows. Banners name the signed-off years.
- [ ] **Early warning**: CI warns from Nov 1 when next year's table is missing or unsigned; fails from Jan 1.
- [ ] **First run**: build the **2026** W-2 table and confirm the 2026 1099 table (incl. MISC box 10 attorney
      proceeds, now `needs_confirmation`) from primary sources. **CEO signs off before 2026-12-15.**
- [ ] Runbook `docs/runbooks/annual-tax-tables.md`: the yearly calendar (SSA mid-Oct, IRS limits ~Nov, HSA ~May,
      1099 instructions late in year), and the ~15-minute CEO sign-off steps.

**Out of scope:** Book-to-Tax, Depreciation and Loan apply no year-indexed figures (verified in Sprint 856).

**Commit SHA:** TBD.

### Sprint 834: Storage wording says what is stored; bulk upload no longer sold
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **Counsel:** Terms of Service §5.3 ("Paciolus never stores … individual account numbers,
      descriptions, or balances"), the Terms tier table ("bulk upload" under Enterprise), the Privacy
      Policy commitment "We never store your financial data" and its "No database to breach" line.
      Not edited because they are versioned legal documents. Proposed replacement for §5.3: *"Paciolus
      never stores the files you upload or the line-level records in them (trial balance rows, journal
      entries, invoices, payments, payroll records). It stores aggregate results of each analysis, the
      names of accounts a tool flagged (without amounts), content you enter into an engagement
      (including materiality, analytical expectations and uncorrected misstatements), and report files
      you share by link for up to 48 hours."* Same facts for the Privacy commitment.

### Sprint 823: Seven of the eighteen tools have never been exercised against realistic input
**Status:** PARTIAL — discovery done 2026-10-23 (58 findings, 21 P1; register in `reports/sprint-823-discovery-2026-10-23.md`, merged in PR #205 `40044bc7`); remediation in Sprints 824–827. Generator registration (item 3) done 2026-10-27; item 5 is 10/11 (multi-period remains); the CEO usefulness judgement remains.
**Priority:** **P1 for discovery** — not a known defect, but the highest-yield unexamined
surface in the product. The full-spectrum review found three P1s in its first hour of doing
exactly this, on fewer than 70 synthetic accounts.
**Source:** `tasks/ceo-actions.md:65` + the coverage gap measured 2026-10-23.

Still open:
- [ ] Then the remaining eleven, which have generators but whose *application* was never
      exercised end-to-end either
      **10 of 11 done:** Sprint 829 (discovery round 2, PR #218 `106c5782`) drove JE, AP, payroll,
      revenue, AR, inventory, TB, bank rec and three-way match; statistical sampling was driven by
      823 itself (S1–S9). **Multi-period comparison was driven by neither** — it is the one left.
- [ ] **CEO, after the engineering half:** judge whether the output is professionally useful
      to a practitioner. That part is not mechanisable and is the half the action item was
      really asking for.

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 823).

### Sprint 826: Tax tools — 1099 rules, W-2 coverage, book-to-tax loss years
**Status:** PARTIAL — F0–F8, W3–W7, W10, B3–B5 merged 2026-10-23; W1/W2 done 2026-10-24; B1 and the remaining items below are open.
**Priority:** **P1** — F1–F3 change whether a 1099 is due; W2 flags a correct HSA contribution
HIGH with an excise-tax message.

Still open:
- [ ] F5, F9, B2, B5, B6. (B1 — NOL and valuation allowance — closed by Sprint 889 14F: CEO scope call 2026-11-20,
      a loss year states that no NOL asset or valuation allowance is computed.) (W4 W-3 vs 941, W8, W9 done in Sprint 855.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 826).

### Sprint 827: Fixed assets, intercompany, SoD, cash flow projector
**Status:** PARTIAL — A1–A3, A6, I1–I5, D1, D2 (part), C1, C4 merged 2026-10-23; open items listed below.
**Priority:** **P1** — A1 and I1 produce wrong output on correct input for every DDB register and
every IC revenue/expense pair.

Still open:
- [ ] Open (A4, A5, A8, C2, C3, C5, C6 and I5 done in Sprint 855): D2 (tiering; degenerate custom rules),
      I4's investment/payable pairing,
      P-3 (non-USD / EU number formats — needs a locale decision).

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 827).

### Sprint 814: Upload routes — one scaffold, gating in one place
**Status:** PARTIAL — items 1–4 fixed (each reproduced or measured first; item 1 had a third
case the review missed, item 2 a root cause in the shared parser). Item 5 (one scaffold) remains,
and belongs with Sprint 790.
**Priority:** **P1** — item 1 is a paywall gap; items 2–3 are live inconsistencies.
**Source:** Code health review 2026-10-23, routes + frontend passes.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 814).

### Sprint 815: Engine performance — parse once, prune pairs
**Status:** PARTIAL — items 1, 3, 4, 5 done with identical outputs; item 2 still blocked on CEO decision 2.
**Priority:** **P1** — a 100k-row GL takes up to 113s today.
**Source:** Code health review 2026-10-23, engines pass. Measured on synthetic data.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 815).

### Sprint 817: Dead-code sweep
**Status:** PARTIAL — items 1, 2, 5, 6 done (5 with two findings left for a product call, see
"Delivered 2026-10-27"); items 3–4 await CEO decisions.
**Priority:** P2 — ~7,000 lines with no runtime effect except bundle size and reader cost.
**Source:** Code health review 2026-10-23. Every item grep-verified repo-wide; re-grep before deleting.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 817).

### Sprint 818: Pricing has one source of truth
**Status:** PARTIAL — items 1–2 done; item 3 held for a CEO/counsel decision (see below).
**Priority:** P2 — the copies have already drifted.
**Source:** Code health review 2026-10-23, frontend pass.

Still open:
- [ ] Consolidate the "what we store / never store" lists (`trust/page.tsx:239-254` vs
      `approach/page.tsx:94-109`, worded differently) into one `content/` source — it is
      Zero-Storage compliance copy.

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 818).

### Sprint 819: Backend deduplication
**Status:** PARTIAL — items 3–10 done 2026-10-27 (branch `sprint-819-backend-dedup`, pending CI + merge); items 1 and 2 (result base classes, `.empty()`/`.from_flags()`) not started — see below.
**Priority:** P2.
**Source:** Code health review 2026-10-23, engines + routes + exports passes.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 819).

### Sprint 820: Frontend consolidation and bundle weight
**Status:** PARTIAL — items 2–7 done (3 and 5 earlier, 2/4/6/7 and the rest of 3 on 2026-10-27, branch `sprint-820-frontend-consolidation`, pending CI + merge); item 1 (`TestingToolPage` shell) not started — see below.
**Priority:** P2.
**Source:** Code health review 2026-10-23, frontend pass.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 820).

### Sprint 821: Database and event-loop efficiency
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] One Alembic migration dropping the 26 `primary_key=True, index=True` duplicate indexes and
      the single-column indexes covered by composites (`ToolActivity.user_id`, `TeamActivityLog.organization_id`).
      Mind Sprint 741c/797 chain-vs-ORM guards.
- [ ] Convert `RequestId`, `SecurityHeaders`, `Impersonation` middleware from `BaseHTTPMiddleware`
      to pure ASGI — **benchmark first**; impact unmeasured.

### Sprint 793: Both tax tools apply one fixed set of statutory limits to every year
**Status:** SPLIT — **793a COMPLETE** (the W-2 overrides the API never exposed), **793b PENDING**
(the year-keyed tables, which need practitioner-confirmed figures).
**Priority:** **P1** — the two tools that touch IRS filings produce materially wrong output for any
year whose figures differ from the hardcoded set, and both were documented and inventoried as
complete until the PR #184 review.
**Source:** PR #184 review, 2026-10-21. Two P1 findings, both verified against the code.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 793).

### Sprint 741c: Enum labels disagree between the Alembic chain and the ORM
**Status:** PENDING.
**Priority:** P1 — one instance is a live production defect; the rest is a schema-truth problem.
**Source:** PR #177 review + PR #174 review, 2026-10-21.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 741c).

### Sprint 786: Dependency currency (replaces Sprints 760 and 761)
**Status:** SPLIT — **786a COMPLETE** (venv reconciled, resolution now recorded in CI),
**786b step 2 COMPLETE** (the patch batch), **786b steps 3-4 PARTIAL** — merged: `stripe` 16,
`fastapi` 0.162, SQLAlchemy 2.1 + Alembic 1.20, `jest-dom` 7; `framer-motion` 14 in PR #269;
**`@types/node` 26 is not on `main`** (lockfile still resolves 22.20.5, though the note below calls it
done); **`typescript` 7 BLOCKED** until typescript-eslint supports it (see "typescript 6 → 7").
**Priority:** P2 — the only RED agent in the 2026-10-20 nightly, and 5 of the outdated packages are security-relevant.
**Source:** `reports/next-actions-2026-10-20.md` B-c / B-d. Supersedes Sprints 760 and 761, both written in April and now wrong in their specifics.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 786).

### Sprint 781: Demand validation (CEO-led, engineering-supported)
**Status:** PENDING — the gating item for all remaining product work.
**Priority:** P0 by expected value, even though it ships no code.
**Source:** `reports/launch-readiness-assessment-2026-10-19.md` §G.

No artifact in 770+ sprints records an unaffiliated practising CPA being asked whether they would pay $100–$1,000/mo. The nightly lead scout returns zero across five themes; Phase 3 is the CEO self-testing. This is the largest unvalidated assumption in the system, and with a soft launch date there is no reason to keep deferring it behind engineering work.

**Sequence:**
1. Read the `waitlist_signups` count. It decides whether outreach is warm or cold and is the single most informative number not currently in any report.
2. Get 5–10 practising CPAs through the marketing demo and then the free tier on **their own** trial balance. Watch where they stall; do not guide them.
3. Ask the price question directly and early.

**Engineering support:** none required up front — the demo path (`DemoZone.tsx`, `demoData.ts`) and the free tier (TB + flux, view-only, 10 uploads, 3 clients) already support exactly this motion.

**What it decides:** B-6 through B-9 (service-invoice two-way match, impairment screen, judgmental sampling, assertion-coverage worksheet) are currently ranked by internal priority scores, which are guesses about user behaviour. Five CPAs replace four guesses with observations. **Do not build any of the four until this sprint reports.**

---

### Sprint 782: Lock in what has already been won
**Status:** SPLIT — **782a COMPLETE** (design-token gate), **782b PENDING** (external monitor, needs CEO signup).
**Priority:** P2 — cheap regression insurance on two hard-won zero states.
**Source:** `reports/launch-readiness-assessment-2026-10-19.md` §D, plus the lesson of the AS 1215 drift.

(No unchecked items — see the status above and the full history.)

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 782).
