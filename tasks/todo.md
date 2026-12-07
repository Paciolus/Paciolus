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
> [`archive/hotfix-log-2026-10-to-2026-11.md`](archive/hotfix-log-2026-10-to-2026-11.md); older entries: [`archive/hotfix-log-2026-04-to-2026-10.md`](archive/hotfix-log-2026-04-to-2026-10.md);
> 2026-11-30 → 2026-12-04 in [`archive/todo-cleanup-2026-12-05.md`](archive/todo-cleanup-2026-12-05.md).
>
> - [2026-12-05] #391: todo cleanup — finished sprints and done items to `archive/todo-cleanup-2026-12-05.md`.
> - [2026-12-05] (this PR): handoff — open PRs in merge order, Resend key-before-merge order (`tasks/todo.md`, `tasks/ceo-actions.md`).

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
> **▶ Handoff 2026-12-06 (CEO + overnight session 2026-12-05/06) — START HERE.**
> **Production:** backend live at `e21dd983` (#406 Sprint 919, verified 2026-12-07 19:00 UTC) — verify the Render live SHA equals `main` at the start of the
> next session. Frontend talks to **`https://api.paciolus.com`** (Phase 4.3 step 4 done; `onrender` stays as rollback).
> **Merged and verified tonight:** #393 handoff · #389 Sprint 915 Resend (email back up; signup + contact form tested on
> production) · #385 Sprint 914 auth (migration `f914b2c6d1a3` ran) · #394 Sprint 917 multi-period fixes · #336 Sprint 860
> tax tables (2025 + 2026 signed off by Collin McGee; sources shown to users; #379 fallback closed — the 12-16 hazard
> is gone) · #392 Sprint 916 account-number key (+ Codex P1 fix: name-keyword engines read the name) · #390 Sprint 823
> report + these records. **No open PRs except the held Dependabot majors (#343, #350, #351).**
>
> **CEO — in this order** (detail in `ceo-actions.md`):
> 1. **Connect Stripe (restricted key, test mode) and Neon (read-only role) to Claude Code** — commands in ceo-actions.
> 2. **Step 5 + A1 (~25 min) — decides the launch shape.** Computer: sign in at paciolus.com, reload twice, still signed
>    in, run a TB. iPhone: sign in, run a TB, reload, idle 20 minutes, run again. (Everyone was signed out once by the
>    api switch.) Record the result under A1 below.
> 3. Delete the SendGrid API key in the SendGrid dashboard (already dead — 401; no urgency).
> 4. Business bank account (Mercury recommended) before Stripe live; then Phase 4.1.
> 5. Optional: a `$.status == healthy` assertion on Sentry uptime monitor 11126252 (UI only).
> 6. Every Monday: `docs/runbooks/account-deletion.md` (CO-5). One-time: `python scripts/set_superadmin.py --email <you>`
>    in the Render Shell.
>
> **Engineering next (a session):** 2026-12-07 — Sprint 918 checks passed; Sprint 919 (#406) merged + live. Open for
> the CEO to merge, in order: **#407 Sprint 920** (client delete archives; 500 CORS), **#408 Sprint 921** (the Sprint 916
> follow-ups), then this records PR. After #407: verify migration `a920c7e1d5b3` and delete the QA client. P3s for after
> the freeze are listed under Sprint 918.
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
> **P0 before launch — in order**
> - [x] **A1 (CEO, 10 min):** on the iPhone — sign in, run a TB, reload, idle 20 minutes, run again. **PASS 2026-12-07 (CEO, iPhone Safari, after 919):** sign-in 23:15, TB run, reload → `/auth/refresh` 200,
>       ~18 min idle, then preflight + TB 200 after a refresh 200 at 23:33 — no sign-in prompt; ☰ menu opens in portrait.
>       Launch shape: **public launch path.**
>       CEO 2026-12-01:
>       sign-in works on iPhone; the code predicts the *first data call or reload* is where a third-party-cookie
>       block shows, so that is what decides. Record the result here; it picks the launch shape above.
> - [ ] **A2 (CEO):** MX record — **DNS done 2026-12-04** (ImprovMX catch-all `*@paciolus.com` → CEO Gmail; MX + SPF
>       live in Vercel DNS, ImprovMX checks green). Open: ~~confirm the ImprovMX account email~~ (done, CEO 2026-12-05); one test mail that arrives
>       (blocked by Sprint 915 — the contact form is the only non-Gmail sender available); DMARC `rua=`; support@ auto-reply.
> - [x] **Sprint 915 (P0) — replace SendGrid with Resend. LIVE + VERIFIED 2026-12-06 00:55 UTC.** #389 merged
>       (`722fc4c0`, Render live SHA = `main`, healthy). Contact form → Resend → ImprovMX → CEO Gmail inbox (00:49:40);
>       real signup `+signup1205` → verification email in inbox (00:51:57) → verified → TB run 200 (00:55:03). SendGrid
>       removed: `s1`/`s2._domainkey` + `em8369` CNAMEs deleted (Vercel CLI), `SENDGRID_*` env vars deleted on Render
>       (saved without deploy; the next deploy applies it). **Left (CEO): delete the API key in the SendGrid dashboard**
>       (it already answers 401). History: Code done 2026-12-05 in PR #389. **CEO part done
>       2026-12-05:** Resend account (Google sign-in), domain `paciolus.com` (us-east-1) — Resend now publishes a DKIM TXT
>       `resend._domainkey` + CNAMEs `send`/`rsend` → `*.forge.rmta.net` (not the MX + SPF TXT described below), live in
>       Vercel DNS; `RESEND_API_KEY` on Render. Left: merge #389, verify deploy SHA, signup + contact-form test, then
>       remove SendGrid (key + `s1`/`s2._domainkey` and `em8369` CNAMEs + `SENDGRID_*` env vars on Render). Found 2026-12-04: the SendGrid 60-day trial ended and the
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
> - [ ] **Sprint 860** — PR #336: 2025 and 2026 figures signed off by the CEO 2026-12-05 (with user-visible
>       sources); awaits merge before 2026-12-15. The "Tax year 2025 only" fallback (#379) is no longer needed.
> - [ ] **Sprint 868 / Phase 4.3** — `api.paciolus.com` on Render, by 2026-12-08 (re-scoped 2026-12-01, see the sprint).
>       Runbook ready 2026-12-03: `docs/runbooks/api-domain-cutover.md`. **Steps 1–3 done 2026-12-05:** custom domain
>       added on Render (CEO), `CNAME api → paciolus-api.onrender.com` in Vercel DNS (session, CLI), certificate issued,
>       `check_api_domain.py https://api.paciolus.com` → PASS on every line. **Step 4 done 2026-12-06 ~01:40 UTC:** Vercel
>       `NEXT_PUBLIC_API_URL` = `https://api.paciolus.com` (Production only; Preview/Development keep `onrender`),
>       production redeployed without build cache; live bundle and CSP `connect-src` both show `api.paciolus.com`; the
>       browser's `/auth/refresh` goes to `api.paciolus.com` with no CORS/CSP errors. Sentry uptime monitor 11126252
>       repointed to `https://api.paciolus.com/health/ready`. **Left (CEO): step 5 signed-in checks** (sign in, reload
>       twice, still signed in, run a TB) **and A1 on the iPhone.** Everyone was signed out once by the switch.
>       Vercel CLI note: `vercel env rm NAME production` removes the variable from *every* environment; re-add each
>       (`vercel env add NAME preview "" --value … --yes` for all Preview branches).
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
>
> **Post-merge checks on production (from merged sprints)**
> - Run 2026-12-06/07 on production (session, CEO's Chrome, CEO signed in): **all passed** — 860, 916, 917, 900, 910,
>   867, 901, and 914/874 on the computer. Findings → Sprint 918. Test records left in the CEO's account: client
>   "QA — Sprint 901" (one workspace, one expectation, one misstatement) — delete when convenient.
> - [x] Sprint 914 (#385) / 874: **PASS 2026-12-07** — computer: after 145 minutes idle, an in-app action (401 → refresh
>       200 → retry 200) and a full reload both stayed signed in. Cookie (CEO, DevTools → Network → `/auth/refresh` →
>       Cookies): session cookie without "Remember me"; 7 days with it (rolling per renewal, 30-day sign-in cap
>       server-side). iPhone half: A1 passed 23:15–23:33 UTC.
> - [x] **PASS 2026-12-06** Sprint 916 (#392): upload a TB with `Account Number,Account Name,Debit,Credit` and two same-name accounts → two
>       rows ("1450 — Deposits" / "2450 — Deposits"); the Expense Category tool on the same file classifies by name.
> - [x] **PASS 2026-12-06** (the dropped row was API-only — shown on screen by Sprint 918) Sprint 917 (#394): a three-way with a budget-only line, and a TB with a TOTAL row (dropped, reported), on production.
> - [x] **PASS 2026-12-06** Sprint 860 (#336): signed in, the W-2 and 1099 pages show "Sources of the statutory figures" with the sign-off line.
> - [x] Sprint 874: sign in, reload twice, idle 20 minutes, act — still signed in. (See 914 above.)
> - [x] **PASS 2026-12-06** (synthetic pre-closing TB; current-period earnings $15,000 shown in equity) Sprint 867: the 2026-11-15 pre-closing TB shows a balanced balance sheet (current-period earnings in equity).
> - [ ] Sprint 907: one share round-trip on a Professional test account, when one exists (R2 reachability checked 2026-12-02).
> - [ ] Sprint 908: no production step until billing is live; at Phase 4.1, a test-mode failed renewal keeps the plan.
> - [x] **PASS 2026-12-06** Sprint 910 (#376): reload with TB results on screen → the browser asks first. (The cross-origin 429 check
>       passed 2026-12-05: request 61 to `/benchmarks/industries` → 429 with `Access-Control-Allow-Origin`.)
> - [x] **PASS 2026-12-06** Sprint 900 (merged 2026-11-30, `0d42b194`): upload a TB with generic headers → pre-flight shows, the mapping
>       modal opens, the mapped run shows results; upload an out-of-balance TB → results with the out-of-balance
>       exception first.
> - [x] **PASS 2026-12-07** Sprint 901 (merged 2026-11-30, `b973ccf5`; migration verified in the Render log): signed in, add one analytical
>       expectation and one uncorrected misstatement to an engagement — both save.
> - [ ] Sprints 897–899 (PR for branch `council-2026-11-25-remaining`): the Render steps under Sprint 897; a test-mode
>       checkout lands on `/checkout/success` and shows "Your new plan is active" only once the webhook has run.
>
> **Then (C)**
> - [ ] **Dependabot majors — decided (CEO 2026-11-30):**
>       - #350 **stripe 16 → 17:** HOLD until Stripe live (Phase 4.1) is verified; then pin `stripe.api_version`
>         explicitly and upgrade as its own change with a test-mode checkout (17.1 moves billing to `2026-11-18.endive`).
>       - #351 **gunicorn 23 → 27:** after launch (stricter HTTP parsing; eventlet worker gone — unused).
>       - #343 **eslint 10:** wait for `eslint-plugin-import` to accept eslint 10 (`ERESOLVE` today).
> - Partial sprints parked by the freeze are listed below with their open items.
>
> **CEO asks**
> - [ ] **FIRST (CEO 2026-12-05) — connect Stripe (restricted key, test mode first) and Neon (read-only role) to Claude
>       Code** via `claude mcp add` (commands in `ceo-actions.md`), then restart. Optional: Vercel MCP; later Cloudflare.
> - [ ] **Sprint 781 demand validation:** the `waitlist_signups` count; unguided CPA sessions on their own TB; the
>       price question. Success: ≥1 Solo checkout paid by someone outside the CEO's network within 30 days of Stripe going live.
> - [x] **Render:** health-check path `/health/live` — done by the CEO 2026-12-05 (confirmed via the Render API).
> - [x] **Uptime monitor (O-3) — exists (found 2026-12-05):** Sentry uptime monitor 11126252 on `/health/ready`, every
>       5 min, 2 failures → email via alert rule "Outage or missed backup" (fired 2026-12-02). Optional: a `$.status ==
>       healthy` assertion in the Sentry UI (the MCP cannot set it); repoint to `api.paciolus.com` after cutover step 4.
>       Original ask, superseded: sign up for a free keyword monitor on `https://paciolus-api.onrender.com/health/ready`
>       that alerts unless the body contains `"status":"healthy"` (a degraded service still answers 200). Better Stack's
>       free tier also gives a public status page (QA-5). Launch review A7 promotes this and the Render health check to P0.
> - [ ] **A2 — email (P0), finish:** DNS done 2026-12-04 (ImprovMX catch-all → your Gmail). Done 2026-12-05/06: ImprovMX
>       account email confirmed (CEO); the contact-form test mail arrived in the inbox. Left: reply through ImprovMX's SMTP
>       (Gmail "send as" fails DMARC `p=quarantine`); confirm `CONTACT_EMAIL` on Render (default `contact@paciolus.com`);
>       add `rua=` reporting to `_dmarc` (QP-3) and an auto-reply on support@ restating "1–2 business days" (QE-13).
> - [x] **A7 — email sending (P0) → Resend (Sprint 915) — done 2026-12-06** (CEO set up Resend; tests passed). Original: SendGrid trial ended; its key returns 401 (2026-12-04). CEO,
>       ~15 minutes: (1) sign up at resend.com (free); (2) **Domains → Add Domain** → `paciolus.com` → add the DNS
>       records it shows (DKIM TXT, plus MX + SPF TXT on the `send` subdomain) in Vercel DNS — leave the root MX/SPF
>       (ImprovMX) and `_dmarc` untouched — and wait for **Verified**; (3) **API Keys → Create** → *Sending access*,
>       domain `paciolus.com` → paste into Render → `paciolus-api` → Environment → `RESEND_API_KEY`. Order: **the key goes on
>       Render before #389 merges** — the new code refuses to start in production without it. Then one real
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
> - [ ] Registered address / agent (CO-7). EU representative + DPO: **deferred (CEO 2026-12-01)** — US-only launch (CO-6).
> - [ ] At Stripe live cutover (Phase 4.1), Stripe Dashboard → Settings → Billing → Customer portal: turn off plan
>       switching (CEO 2026-11-30; only Solo is sold). The portal uses the account's default configuration
>       (`billing/subscription_manager.py:create_portal_session` passes none), so this is a dashboard setting.
> - Sprint 876 (decided 2026-11-30): the `_ensure_mutable` guard + explicit reopen — first sprint after launch.
> - [ ] Sprint 887 (after launch — CEO 2026-12-01): review the PR-T12/PR-T13 drafts and `reports/sprint-887-wording.md`; decide where `57c79d91` lives
>       and whether the anomaly summary gets a download button. Engineering follow-ups are listed under the sprint.
> Completed sprints: `tasks/archive/sprints-860-914-916-917-details.md` (2026-12-06), `tasks/archive/todo-cleanup-2026-12-05.md` (902, 909–911, 913 and the parked stubs), `tasks/archive/sprints-903-908-details.md`, `tasks/archive/sprints-870-896-details.md` and `tasks/archive/todo-cleanup-2026-11-25.md`.

### Sprint 918: Fixes from the 2026-12-06 post-merge checks on production
**Status:** COMPLETE (2026-12-07) — merged as `c7a48372` (PR #395), live on Render; post-merge checks passed on production. **Priority:** P1 (CPA-visible
defects found on production). **Freeze:** CEO approved the repairs 2026-12-07 ("I trust in your ability to repair
them"). **Agents:** Executor, Critic (Accounting Expert for item 2).
- [x] **1. Dropped TOTAL row shown on screen.** The pipeline reported `data_quality.totals_rows_excluded` /
      `totals_row_labels` (Sprint 917 MP-11) but no frontend code read them; the results summary now says
      "1 summary row ("TOTAL") left out of the totals". (`AuditResultsPanel.tsx`)
- [x] **2. "2450 Deposits" was an asset.** "deposit" (0.70) outvoted the 2000–2999 liability range (0.30), so a
      customer-deposit liability was flagged as an abnormal credit and the balance sheet netted it against 1450.
      `AMBIGUOUS_KEYWORDS` ("deposit(s)"): when it is the only name match, the number range decides at 0.5 (review),
      and the lead sheet follows the category (H). New unambiguous phrases: security / utility deposit, deposit in
      transit (asset). **Methodology change — CEO confirmed 2026-12-07.** PR review fix: liability qualifiers win — "Security/Utility Deposits Payable", "Tenant (Security) Deposits", "Deposits Held" → liability, sheet H; the asset phrases now weigh 0.10, enough to mark the name qualified without outvoting "payable". (`classification_rules.py`,
      `account_classifier.py`, `lead_sheet_mapping.py`)
- [x] **3. Column mapping can name the account-name column.** A generic-header file mapped to the code alone flagged
      every account as suspense (no names). Optional `account_name_column` in the modal and `ColumnMapping`.
      (`ColumnMappingModal.tsx`, `column_detector.py`, `streaming_auditor.py`)
- [x] **4. "-$0.00"** on empty credit-side statement lines: `formatCurrency` prints anything that rounds to zero as
      `$0.00`. (`utils/formatting.ts`; backend Decimal exports were not affected)
- [x] **5. Portfolio card stale after "New Workspace".** POST `/engagements` now also clears the cached
      `/clients/with-engagement-summary`; an open card reloads its workspace list when the count changes.
- [x] **6. "Sign in to get started" flashed on reload** while the silent refresh was in flight: `GuestCTA` holds a
      placeholder while the session is loading (all 17+ tool pages).
- [x] Verification 2026-12-07: frontend tsc, eslint, jest 2,297/2,297, `npm run build` pass. Backend 12,268 passed;
      37 failed locally and the same 37 fail on `main` (36 = stale local `paciolus.db` schema, 1 = leftover
      `_pytest_tmp/` copies read by the Sprint 879 source scan) — CI runs a fresh DB. 14 new Sprint 918 tests.
      Commit `b074ec19`.
- [x] **PASS 2026-12-07** (Render live `c7a48372`; CEO's Chrome, signed in) CEO merges; post-merge on production: rerun the 916 file (2450 → Liability, sheet H, no abnormal flag), a
      TOTAL-row TB (the note shows), the generic-header file with Col B mapped as the name, and New Workspace on the
      portfolio card. Results: 2450 alone on sheet H ($6.0K credit), liabilities $21,000, no anomaly flags; TOTAL-row TB
      totals $145,000 with "1 summary row ("TOTAL") left out of the totals"; Col A–D file → "1000 — Cash", "6000 —
      Salaries Expense", COA quality 100%, no suspense; New Workspace → card shows "2 active workspaces" and the new
      FY2026 row at once (second workspace left on the "QA — Sprint 901" test client).
- Seen during the checks (P3; **moved to Sprint 922** items 2–3): (a) after a manual column mapping the
      pre-mapping pre-flight panel (3 HIGH issues, "Debit: Not found", a second "Proceed to Full Analysis") stays above
      the correct results; (b) "New Workspace" on a client card opens the dialog with the client unselected.

### Launch review 2026-11-30: quick wins (not launch blockers; most wait for the freeze to lift)
**Status:** BACKLOG — the CEO triages these (report §9). Detail and evidence: `reports/launch-readiness-2026-11-30.md` §5.
Items already placed above (QA-5, QA-6, QP-1, QP-2, QP-3, QE-13) are not repeated. S = under half a day, M = up to 2 days.

*Appeal*
- [ ] QA-1 (M) Publish TB diagnostic, AP, payroll and anomaly-summary sample PDFs after the claims/banned-phrase pass (after Sprint 904).
- [ ] QA-2 (S) Pricing line: "Published prices — no sales call for Solo" (never "cheaper than X").
- [ ] QA-3 (S) Homepage: "Upload TB → see flags → export memo" with the readiness-check screenshot.
- [ ] QA-4 (S) Social preview image = `tb-flagged-accounts.png`, not the logo (`app/layout.tsx:60-73`).
- [ ] QA-8 (S) "Welcome", not "Welcome back", for a new user; activity rows say "Summary only — re-upload to see detail" (`dashboard/page.tsx:111, 352-384`).
- [ ] QA-9 (S) Optional "WP ref" and reviewer-date fields in the memo sign-off block (`shared/memo_base.py:693`).
- [ ] QA-10 (S) Accessibility statement page; "Last updated" on `/trust`.
- [ ] QA-11 (M) Public indexable page per tool from `tool-catalog.generated.ts`; drop `/login` and `/register` from the sitemap.

*Ease of use*
- [ ] QE-1 (S) `/verification-pending`: from-address, spam hint, sample memo + demo links, re-check on window focus (`:32-45`).
      Also (CEO 2026-12-05): the "Resend available in 4:59" countdown read as "5 minutes to verify" — label it as the resend wait.
- [ ] QE-2 (S) TB "Download PDF" at the top of results (`AuditResultsPanel.tsx:297-304`).
- [ ] QE-3 (S) Wrong file type → a message on 8 tools (`SingleFileTestingPage.tsx:104` etc.); call `isTooLarge` before upload (`useUploadCapabilities.ts:70`).
- [ ] QE-4 (S) TB error copy for 413/415/429/5xx via `getActionableError` (`utils/trialBalanceUpload.ts:110-121`).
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
- [ ] (from Sprint 902) `docker-image-boot` could boot against PostgreSQL; production holds a few server defaults and
      nullabilities the models do not declare (documented in `test_alembic_models_parity.py`).
- [ ] SC-5 (M) Weekly server-side funnel: registered → verified → first upload → gate shown → checkout started → paid.

### Sprint 919: Phone menu at 0px; uploads/exports after 15 idle minutes; a stale cookie ended other sessions
**Status:** IN PROGRESS (2026-12-07) — branch `sprint-919-mobile-menu-token-reuse`, commit `a0d81582`; awaiting CEO merge. **Priority:** P1 (both found on
production during the A1 iPhone check; launch-visible). **Freeze:** before 2026-12-11. **Agents:** Executor, Guardian (auth).
- [x] **1. Mobile menu invisible.** The CEO's iPhone (portrait): the menu button did nothing. The toolbar `<nav>` has
      `backdrop-blur-lg`; a backdrop-filter makes it the containing block for `position: fixed` descendants, so the
      drawer's `top: 56px; bottom: 0` resolved inside the 56px bar — measured on production: 0px tall with the blur,
      1,215px without. Every phone browser in portrait; the drawer is the only way to Dashboard/Portfolio/History/
      Settings there. The drawer now renders outside the `<nav>` as its own `Mobile navigation` landmark with
      `aria-controls`. (`UnifiedToolbar.tsx`; `UnifiedToolbarMobileDrawer.test.tsx` — 2 of 3 fail on the old component)
- [x] **2. A stale refresh cookie signed the user out everywhere.** Render log 2026-12-07: password reset on the
      iPhone 17:00:46 (revoke-all, correct) → new iPhone sign-in → 17:05:30 an old Chrome cookie presented a token the
      reset had revoked → `refresh_token_reuse_detected` → the iPhone's new session revoked. Reuse detection now
      escalates only for a token that was **rotated** (`replaced_by_hash` set) — the theft signal. A token ended by
      sign-out, password reset or "sign out everywhere" gets a plain 401 ("Sign in again") and a new
      `refresh_token_revoked_presented` security event; the compare-and-swap loser path makes the same distinction.
      Theft response unchanged. (`auth.py`, `security_utils.py`; `test_sprint_919_stale_refresh_token.py` — 6 tests,
      4 fail on the old code, the 2 theft-path tests pass on both)
- [x] **3. Uploads and exports said "Please sign in" after 15 idle minutes (every browser).** A1 rerun, Render log:
      sign-in 17:10, TB run, reload → refresh 200; after 20 idle minutes `POST /audit/preflight` 401 at 17:35:14 and no
      `/auth/refresh` followed — the page showed "Please sign in to run pre-flight checks". `apiFetch` renews on 401;
      `uploadFetch` (preflight, TB run, every testing tool, sampling, batch) and `apiDownload` (every PDF/Excel/CSV
      export) did not. New `renewSessionAfter401()` (`authMiddleware.ts`) reuses the single-flight refresh; uploads
      and downloads renew once and retry once. The 2026-12-07 145-minute Chrome pass used an `apiFetch` action, so it
      did not cover this. (`uploadTransport.ts`, `downloadAdapter.ts`; `Sprint919RenewOn401.test.ts` — 4 of 6 fail
      on the old code)
- [x] Verification 2026-12-07: frontend tsc, eslint, jest 2,306/2,306, `npm run build` pass. Backend 12,280 passed,
      37 failed locally — the same 37 that fail on `main` (stale local `paciolus.db` schema: `no such column:
      users.trial_used_at`; leftover `_pytest_tmp/`); the lockout/registration ones checked against `main`'s `auth.py`.
      9 new Sprint 919 tests (6 backend, 3 + 6 frontend).
- [x] CEO merged (#406, `e21dd983`, live). Post-merge PASS 2026-12-07: iPhone menu opens in portrait; A1 rerun passed
      (23:15–23:33 UTC, Render log). On wake the tab re-renewed on load (refresh 200, then upload 200), so the in-page
      401 → renew → retry path was not hit on the phone; it is covered by the 919 frontend tests. Original plan:
      the iPhone menu opens in portrait; **A1 rerun** — sign in, run a TB,
      reload, idle 20 minutes, upload again → "Balanced" (Render log shows 401 → refresh 200 → retry 200); (optional)
      reset the password on one device, then open the site on another with an old session — only that device is
      signed out.

### Sprint 897: Launch operations (council 2026-11-25, Scout)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] **CEO on Render:** health-check path `/health/live` — done 2026-12-05. No second
      instance until the load test below (CEO 2026-11-30).
      **Done 2026-11-30:** `WEB_CONCURRENCY=2` set on the service (was overriding the image default); the redeploy
      boots two workers (`Booting worker` ×2, log 23:47 UTC).
- [ ] Load test: two parallel 100 MB uploads against the 2-worker, 2-parse-slot setting (O-2 follow-up).
- [ ] O-3 (CEO 2026-11-30: yes, a free keyword monitor): external monitor on `/health/ready` with a body match on
      `"status":"healthy"` (CEO: account); Sentry 5xx alert.
- [ ] O-5 (CEO 2026-11-30: no paid Key Value): move impersonation revocations into Postgres — after the freeze.

### Sprint 921: Sprint 916 follow-ups — the validator and the multi-sheet result read account names
**Status:** IN PROGRESS (2026-12-07) — branch `sprint-921-916-followups`, commit `2d380c59` (PR #408); awaiting CEO merge. **Priority:** P2 (CPA-visible on
`Account Number` + `Account Name` files; queued since Sprint 916). **Freeze:** before 2026-12-11. **Agents:** Executor.
- [x] **1. Classification validator got bare codes** (single sheet). It ran before the pipeline built its
      '{code} — {name}' labels, so CV-5 "inconsistent naming" had no names to compare on a code + name file. It now
      runs on the display labels like every other name-reading engine since Sprint 916; issue rows read
      "6300 — Travel costs". One-column files unchanged.
- [x] **2. Multi-sheet consolidated result keyed on bare codes** — wider than the note said: the account list and
      lead-sheet grouping classified "1000" (not "1000 — Cash") and showed no names, and the population profile had
      neither names nor classifications. Consolidation still sums by account code; names are collected per sheet
      and the list, lead sheets and profile use '{code} — {name}' with one classification pass. (`audit/pipeline.py`)
- [x] Verification 2026-12-07: `test_sprint_921_code_name_followups.py` (5; 3 fail on the old pipeline, the 2
      one-column/consolidation invariants pass on both). ruff clean; mypy: no errors in `pipeline.py`. Full backend 12,284 passed; the same 37
      local failures as `main` (stale local `paciolus.db`, leftover `_pytest_tmp/`).
- [x] **Codex review (#408, P2):** the consolidated classification ignored a supplied Account Type column, so the
      profile could call a typed-Asset "Director loan" a liability while the category totals said asset. It now uses
      `resolve_category` with the per-sheet supplied types, as each sheet does. +2 tests (both fail on the previous
      commit); 746 related backend tests pass.
- [ ] CEO merges; post-merge: none required on production (covered by tests); optional — a two-sheet workbook with
      Account Number + Account Name shows "1000 — Cash" in the lead sheets.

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

### Sprint 920: "Delete client" crashed for any client with a workspace; 500s showed as "Load failed"
**Status:** MERGED (2026-12-07) — #407, `6c34908f`, live 23:14 UTC; migration `f914b2c6d1a3 → a920c7e1d5b3` ran (Render deploy log). **Priority:** P1 (found on
production by the CEO deleting the "QA — Sprint 901" client). **Freeze:** before 2026-12-11. **Agents:** Executor,
Guardian (data handling). **CEO decisions 2026-12-07:** delete archives the client; fix the 500 CORS gap in this sprint.
- [x] **1. Delete client → IntegrityError.** Render log 18:19–18:20: ~12 × `DELETE /clients/1` → `IntegrityError`.
      `db.delete(client)` made SQLAlchemy null `engagements.client_id` / `diagnostic_summaries.client_id` (NOT NULL;
      engagements RESTRICT by design). Engagements are archived, never deleted, so any client that ever had a
      workspace or a saved analysis could not be deleted. "Delete client" now sets `clients.archived_at`
      (migration `a920c7e1d5b3`); `client_scope` and `can_access_client` exclude archived clients, so the client, its
      engagements and their records leave every list, read and count; the client-limit, usage and dashboard counts
      skip archived clients. Account erasure and the data export query by user, so archived clients are still
      exported and still physically removed. Only the empty-client case was tested before; the role-gate matrix
      now also deletes a client with an engagement and workpaper records. (`models.py`, `client_manager.py`,
      `shared/client_access.py`, `billing/usage_service.py`, `shared/entitlement_checks.py`, `routes/activity.py`)
- [x] **2. Every unhandled 500 reached the browser without CORS headers** — the catch-all handler runs in
      Starlette's ServerErrorMiddleware, outside CORSMiddleware — so Safari said "Load failed" and Chrome "Failed to
      fetch" instead of an error. The handler now echoes an allowed `Origin` (same allow-list) with credentials and
      `Vary: Origin`; other origins get nothing. (`main.py`)
- [x] **PR #407 review (Codex P2):** the dashboard "active workspaces" count filtered engagements by creator and
      status only, so a deleted client's ACTIVE workspaces were still counted. It now joins the client and skips
      archived ones (`routes/activity.py`; the archive test asserts `active_workspaces == 0`).
- [x] **3. Copy + published policy.** Delete dialog: "Its workspaces and saved history are archived with it, not
      erased. Deleting your account removes them." Data Handling Architecture v3.3: "delete client" archives, like
      "delete engagement" (`policies.generated.ts` regenerated; compliance README version row was stale at 3.1).
- [x] Verification 2026-12-07: `test_sprint_920_client_archive.py` (5) + role-gate matrix (+2 rows); 5 fail on the
      old code. Migration/schema/storage-claims/policy/erasure/entitlement tests 528 passed (5 PostgreSQL-only
      skipped locally). Frontend tsc, eslint, jest 2,297/2,297, `npm run build` pass. Full backend 12,283 passed; the
      same 37 local failures as `main` (stale local `paciolus.db`, leftover `_pytest_tmp/`), identical list.
- [x] Merged + live 2026-12-07; migration ran (Render log, 23:13:57). CEO deleted "QA — Sprint 901" 2026-12-07: it vanished, no error. Post-merge on production: verify the migration ran (`alembic_version` = `a920c7e1d5b3`, via the
      Neon MCP); delete "QA — Sprint 901" in Portfolio → it disappears, no error.

### Sprint 922: Dashboard stat boxes open the page behind the number; two portfolio/TB small fixes
**Status:** QUEUED (CEO 2026-12-07; not started). **Priority:** P3 (usability, not a launch blocker). **When:** before
2026-12-11 only if a session has spare time after launch blockers; otherwise after the freeze (2026-12-22).
**Agents:** Executor, Designer. Frontend only, no backend or API change.
- [ ] **1. Dashboard stat boxes are not links** (CEO, iPhone; same on desktop). `frontend/src/app/dashboard/page.tsx`
      ~lines 120–210: four `motion.div.theme-card` boxes show counts but nothing is tappable, so reaching the clients
      or workspaces takes extra navigation. Make each box a `next/link` (wrap the card; keep `motion` variants):
      | Box | Opens | Why |
      |---|---|---|
      | Clients | `/portfolio` | client cards |
      | Workspaces | `/portfolio` | workspaces live on the client cards (Sprint 580 merged them; `/engagements` only redirects to `/portfolio`) |
      | Tool runs today | `/history` | the runs themselves |
      | Last activity | `/history` | same |
      CEO 2026-12-07: Clients/Workspaces → Portfolio. Do **not** deep-link Workspaces into one workspace
      (`/portfolio/[clientId]/workspace`) even when there is only one; predictable beats clever. Affordance: hover/focus
      ring + a small chevron (Oat & Obsidian tokens only, `sage-*` accents); whole card is the tap target (≥44px on
      phones); `aria-label` e.g. "Clients: 3 — open Portfolio". Keep the loading skeleton and the stats-error state;
      a box with 0 still links. Tests: extend `frontend/src/__tests__/DashboardPage.test.tsx` — each box is a link
      with the right `href` and an accessible name. Verify: `npm run lint`, `npm test`, `npm run build`; on production
      after merge, tap each box on the iPhone (portrait) and on desktop.
- [ ] **2. "New Workspace" on a client card opens the dialog with no client selected** (seen 2026-12-07, Sprint 918
      checks). Preselect that card's client. Test: open from a card → the client field holds that client.
- [ ] **3. After a manual column mapping, the pre-mapping pre-flight panel stays above the results** (seen 2026-12-07:
      3 HIGH issues, "Debit: Not found", a second "Proceed to Full Analysis"). Clear or rerun pre-flight once the
      mapping is applied. Test: map columns by hand → only the post-mapping results show.
- [ ] CEO merges; post-merge on production: the checks named in each item.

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

### Sprint 875: Concurrent wrong passwords bypassed the 5-attempt lockout
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Not in this PR (same review, Low): re-entering the current password on email change / password change / account
      delete has no attempt limit (`auth.py:667,727`, `auth_routes.py:570`); a revoked impersonation token can stay
      valid if a worker's first Redis probe fails (`shared/impersonation_revocation.py`); refresh-token chains have no
      absolute maximum and remember-me is lost after the first rotation (`auth.py:886`).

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
- [x] Confirmed on Render 2026-12-05 (env var names via the Render API): `FORMAT_ODS_ENABLED` unset, no
      `RATE_LIMIT_{STARTER,TEAM,ORGANIZATION}_*` variables. `S3_BUCKET_NAME` is **not set**, so logo upload refuses
      cleanly (Sprint 677) — deliberately left unset while Enterprise is "Contact us"; set it at the Enterprise launch.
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
- [x] Then the remaining eleven, which have generators but whose *application* was never
      exercised end-to-end either
      **10 of 11 done:** Sprint 829 (discovery round 2, PR #218 `106c5782`) drove JE, AP, payroll,
      revenue, AR, inventory, TB, bank rec and three-way match; statistical sampling was driven by
      823 itself (S1–S9). Multi-period comparison was driven last.
      **Done 2026-12-05 — 11 of 11:** multi-period two-way and three-way driven end to end (PR #390,
      `reports/sprint-823-multi-period-discovery-2026-12-05.md`): 20 findings — 3 P1, 11 P2, 6 P3. MP-2 (the
      `Account Number` column dropped, same-name accounts merged — every TB tool) is fixed in Sprint 916. Open for a
      remediation sprint (CEO prioritises): MP-1 memo ratio trends computed from significant movements only and by
      name keyword (gross margin 50.8% vs 33.6% by hand); MP-3 budget-only accounts dropped from the three-way
      (budget variance overstated ~2×); P2s incl. credit-normal "increase" next to a negative %, out-of-balance
      periods compared silently, revenue under budget shown as "over budget" in green. CEO calls: MP-13 (diagnostic
      score weighting) and MP-15 (a minimum size before a % change is flagged).
      **CEO decisions 2026-12-05:** fix before the 12-11 freeze — MP-1 (*rebuilt*, not removed — CEO: "do it
      correctly now"), MP-3, MP-4, MP-8, MP-9, MP-11, MP-14 (minimum: refuse an all-zero upload); MP-15 = de minimis
      floor (engagement clearly-trivial, else 5% of materiality; under it "minor"); MP-13 = same floor for score inputs,
      cash signal from lead sheet A, no sign-change points for variance/contra accounts. **All done in Sprint 917
      (#394, merged 2026-12-06 `e88a2bec`).** After launch: MP-5, MP-6, MP-7, MP-10, MP-12, MP-16–20.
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

### Sprint 818: Pricing has one source of truth
**Status:** PARTIAL — items 1–2 done; item 3 held for a CEO/counsel decision (see below).
**Priority:** P2 — the copies have already drifted.
**Source:** Code health review 2026-10-23, frontend pass.

Still open:
- [ ] Consolidate the "what we store / never store" lists (`trust/page.tsx:239-254` vs
      `approach/page.tsx:94-109`, worded differently) into one `content/` source — it is
      Zero-Storage compliance copy.

Full history: [`archive/open-sprint-history-2026-11.md`](archive/open-sprint-history-2026-11.md) (Sprint 818).

### Sprint 821: Database and event-loop efficiency
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] One Alembic migration dropping the 26 `primary_key=True, index=True` duplicate indexes and
      the single-column indexes covered by composites (`ToolActivity.user_id`, `TeamActivityLog.organization_id`).
      Mind Sprint 741c/797 chain-vs-ORM guards.
- [ ] Convert `RequestId`, `SecurityHeaders`, `Impersonation` middleware from `BaseHTTPMiddleware`
      to pure ASGI — **benchmark first**; impact unmeasured.

### Parked partial sprints (no unchecked items; history in `archive/open-sprint-history-2026-11.md`)

| Sprint | Title | What remains |
|---|---|---|
| 856 | First run, public-page accessibility, and one look in a browser | no open items recorded; history in `archive/open-sprint-history-2026-11.md`. |
| 814 | Upload routes — one scaffold, gating in one place | item 5 (one upload-route scaffold) — belongs with Sprint 790; freeze. |
| 815 | Engine performance — parse once, prune pairs | item 2 waits on CEO decision 2. |
| 817 | Dead-code sweep | items 3–4 wait on product decisions (engagement dashboard memo, bulk-upload components); two `check_*_access` helpers flagged for a product call. |
| 819 | Backend deduplication | items 1–2 (result base classes, `.empty()`/`.from_flags()`) not started; freeze. |
| 820 | Frontend consolidation and bundle weight | item 1 (`TestingToolPage` shell) not started — overlaps Sprint 892 17C; freeze. |
| 793 | Both tax tools apply one fixed set of statutory limits to every year | 793b (year-keyed tax tables) is superseded by Sprint 860 (#336). |
| 786 | Dependency currency (replaces Sprints 760 and 761) | `typescript` 7 blocked on typescript-eslint; `@types/node` 26 not on `main`. |
| 782 | Lock in what has already been won | 782b (external monitor) is the O-3 uptime monitor in the CEO asks. |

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
