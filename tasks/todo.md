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
> **▶ Handoff 2026-12-05 — open PRs, in merge order** (every one is green; each rebase conflicts on `tasks/todo.md`:
> keep `main`'s text and re-add only the PR's own lines):
> 1. **#392 Sprint 916 (CEO merges)** — `Account Number` + `Account Name` files: the number is now the account key
>    (same-name accounts were merged into one row in every TB tool — MP-2); intercompany pairing and the FX/symbolic-name
>    flags now read the account's own name. BEHIND `main`: rebase, wait for green, then the CEO merges. The full backend
>    suite ran in CI only (local run stopped for low memory). Post-merge: upload a TB with `Account Number,Account Name`
>    and two same-name accounts → two rows.
> 2. **#390 Sprint 823 multi-period report (any session)** — docs + scripts. BEHIND: rebase, merge once green.
> 3. ~~**#389 Sprint 915 Resend**~~ — merged and verified 2026-12-06 (see Sprint 915 below). Was: **(merge only after `RESEND_API_KEY` is on Render)** — `config.py` refuses to start in
>    production without the key, so merging first takes the API down. Rebase onto `main` first. After it is live: one
>    real signup end to end and one contact-form message into the CEO's Gmail; then delete the SendGrid API key and
>    DNS records; remove any SendGrid mention still left.
> 4. **#385 Sprint 914 (CEO merges)** — see item 2 of the morning list below.
>
> **#390 findings:** CEO decided 2026-12-05; the pre-launch set shipped in Sprint 917 (#394) — see Sprint 823. **Hazard 2026-12-16:** if neither #336
> nor the #379 fallback has merged, W-2/1099 return 403 and CI goes red. **Production 2026-12-05:** live at `630769e2`
> (#388 pin) — healthy; later docs merges do not redeploy the backend.
>
> **▶ CEO morning list 2026-12-04** (overnight session; everything engineering could do without you is done — see
> SESSION_STATE.md). In order:
> 1. **Backup token — done 2026-12-04.** Expires **2027-12-04** (CEO, 2026-12-05) — in `docs/runbooks/backup-restore.md`
>    §6; CEO calendar reminder 2027-11-27.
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
> **P0 before launch — in order**
> - [ ] **A1 (CEO, 10 min):** on the iPhone — sign in, run a TB, reload, idle 20 minutes, run again. CEO 2026-12-01:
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
> - [ ] Sprint 874: sign in, reload twice, idle 20 minutes, act — still signed in.
> - [ ] Sprint 867: the 2026-11-15 pre-closing TB shows a balanced balance sheet (current-period earnings in equity).
> - [ ] Sprint 907: one share round-trip on a Professional test account, when one exists (R2 reachability checked 2026-12-02).
> - [ ] Sprint 908: no production step until billing is live; at Phase 4.1, a test-mode failed renewal keeps the plan.
> - [ ] Sprint 910 (#376): reload with TB results on screen → the browser asks first. (The cross-origin 429 check
>       passed 2026-12-05: request 61 to `/benchmarks/industries` → 429 with `Access-Control-Allow-Origin`.)
> - [ ] Sprint 900 (merged 2026-11-30, `0d42b194`): upload a TB with generic headers → pre-flight shows, the mapping
>       modal opens, the mapped run shows results; upload an out-of-balance TB → results with the out-of-balance
>       exception first.
> - [ ] Sprint 901 (merged 2026-11-30, `b973ccf5`; migration verified in the Render log): signed in, add one analytical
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
> Completed sprints: `tasks/archive/todo-cleanup-2026-12-05.md` (902, 909–911, 913 and the parked stubs), `tasks/archive/sprints-903-908-details.md`, `tasks/archive/sprints-870-896-details.md` and `tasks/archive/todo-cleanup-2026-11-25.md`.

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

### Sprint 914: Sprint 875 security leftovers — re-auth lockout, shared revocation, refresh-chain maximum
**Status:** IN REVIEW — PR #385, branch `sprint-914-auth-leftovers`. **CEO merges** (auth change + one additive migration). **CEO 2026-12-05: 7/30-day limit approved; a session may
merge it once green, after the Resend test.**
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

### Sprint 916: "Account Number" + "Account Name" — the number column was dropped and same-name accounts merged
**Status:** IN REVIEW — PR #392, branch `sprint-916-account-number-column`. **CEO approved 2026-12-05; a session
merges it once green** (changes how every TB upload reads its columns). **Priority:** P1 (freeze-exempt: a defect a CPA hits on the commonest export layout). **Source:**
Sprint 823 multi-period discovery MP-2 (PR #390). **Agents:** executor, critic. **Complexity:** 2/10.
- [x] `column_detector.py`: the account (key) column is assigned before the account-name column, and "Account Name"
      scored 1.0 against "Account Number" 0.95, so the name took the key, the number column was unused, and two
      accounts sharing a name (asset `1450 Deposits`, liability `2450 Deposits`) were summed into one row with no
      warning — in every TB tool. Name-like headers (`Account Name/Description/Title`, `Acct Name`) now score 0.88 as
      the key; code-like headers stay 0.95. A file with both keys on the code and carries the name (the existing
      `GL Code` + `Account Description` path); a name-only file still keys on the name (0.88, above the 0.80 line).
- [x] Two name rules read the "{code} — {name}" display instead of the name, so they already misfired on every
      code-keyed file (`GL Code` + `Account Description`) and would now misfire on the commonest layout too:
      intercompany counterparty extraction (`audit/rules/relationships.py`: the em-dash made the whole name the
      counterparty, so a receivable and its payable never paired and both were reported unmatched) and the structural
      suspense checks (`audit/rules/suspense.py`: the code's digits defeated the symbolic-name ratio and the anchored FX
      prefix). Both now read the account's own name. Found by the anomaly-framework tests, whose fixtures use
      `Account` + `Account Name` and had been running name-keyed.
- [x] `tests/test_sprint_916_account_number_column.py` (15; the header and merge tests fail without the detector fix,
      the name-rule parity test without the rule fixes). `test_legacy_column_detector.py`: name-as-key confidence is
      0.88; `Code` + `Account Name` keys on `Code`.
- [x] Codex P1 (2026-12-06): consumers that read only `account_column` keyed and classified on bare numbers
      (`6000` not `Salaries Expense`) — standalone expense-category, accrual-completeness, population-profile and
      preflight (GAAP completeness / COGS gap, encoding), and the TB path's expense / accrual / lease / cut-off
      engines. New `column_detector` helpers label each account "{code} — {name}" (the TB display, which the TB path
      already classifies on) and keep one entry per code; population profile re-keys a caller's `classified_accounts`
      (label, code or name). One-column files unchanged. 7 new tests in the Sprint 916 file (fail before, pass after).
- [ ] After merge: on production, upload a TB with `Account Number,Account Name,Debit,Credit` → accounts show as
      "1450 — Deposits" / "2450 — Deposits", not one "Deposits".
- Not in this sprint (MP-6, shared classification): `2450 Deposits` is classified by its name as an asset; the
  account number is not used for classification.

**Commit SHA:** TBD.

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

### Sprint 860: Annual tax tables — fetched, tested, signed off once a year
**Status:** SIGNED OFF 2026-12-05 by Collin McGee (2025 and 2026, both tools) — PR #336 (branch
`sprint-860-tax-tables`) ready to merge, with the user-visible sources the sign-off was conditioned on.
Scheduled 2026-11-14, target merge by 2026-11-21. **Priority:** P1 (launch gate — the W-2 and
1099 tools must not go dark on launch day). **Source:** CEO directive 2026-11-14; supersedes council Q6 and the
remainder of Sprint 793b. **Complexity:** 6/10 (2–3 days; the fetcher is the fiddly part). **Agents:** Executor
(build), Accounting Expert (figure map + invariants), Guardian (fail-closed gate), Critic (fetcher brittleness).

**Problem.** The W-2 tool holds one tax-year table (2025) and refuses every other year, so the first post-launch
season (2026 W-2s, due 2027-01-31) cannot run. The 1099 2026 table rests on secondary sources. Sprint 856 then
disables both tools after 2026-12-15 unless a practitioner confirms — a one-off date that recurs every year with
no process behind it.

**Design (CEO-approved 2026-11-14).**
- [x] **One table file per tax year** (`backend/tax_tables/ty<year>.py` — a module name cannot start with a digit): every figure with its citation and source URL,
      plus a sign-off record (`signed_off_by`, `signed_off_on`, `sources_final: bool`). The W-2 and 1099 engines read
      from these files; the hard-coded `STATUTORY_LIMITS_BY_YEAR` / `THRESHOLDS_BY_TABLE_YEAR` blocks go away. 2025
      moves over unchanged.
- [x] **Fetcher** (`scripts/fetch_tax_tables.py` + `.github/workflows/tax-tables-fetch.yml`, weekly Oct–Jan): reads SSA's wage-base
      announcement, the IRS retirement-limits notice, the HSA Rev. Proc. and the 1099-NEC/MISC/INT instructions;
      extracts each figure with the sentence it came from; opens a PR proposing the next year's table (value, prior
      year, source excerpt, URL). Fails loudly and names the document when a figure can't be read cleanly — never
      guesses. Draft IRS instructions are marked `draft`, so `sources_final` stays false until the final version.
- [x] **Invariant tests** — the reviewer skims, the tests do the math: SS max tax = wage base × rate; age 60–63
      catch-ups = max(statutory floor, 150% of the regular catch-up); indexed limits never fall year over year;
      any move over ~10% is flagged; every figure has a citation; every table in use has a sign-off.
- [x] **Per-year gate replaces the 2026-12-15 disable**: a tool refuses a tax year whose table is missing or unsigned,
      with an explicit code the frontend maps to "unavailable until this year's figures are signed off" (also closes
      the #308 Codex finding: `TAX_FIGURES_UNCONFIRMED` fell through to "Something went wrong" in
      `frontend/src/utils/transport.ts`). Cover the analysis and export error flows. Banners name the signed-off years.
- [x] **Early warning**: CI warns from Nov 1 when next year's table is missing or unsigned; fails from Jan 1.
- [x] **First run**: build the **2026** W-2 table and confirm the 2026 1099 table (incl. MISC box 10 attorney
      proceeds, now `needs_confirmation`) from primary sources. **CEO signs off before 2026-12-15.**
- [x] Runbook `docs/runbooks/annual-tax-tables.md`: the yearly calendar (SSA mid-Oct, IRS limits ~Nov, HSA ~May,
      1099 instructions late in year), and the ~15-minute CEO sign-off steps.

**Out of scope:** Book-to-Tax, Depreciation and Loan apply no year-indexed figures (verified in Sprint 856).

**What was built (2026-11-24):**
- `backend/tax_tables/` — `ty2025.py` (moved unchanged; no excerpts, it was carried over, not re-read) and `ty2026.py`
  (every figure read from an IRS page, with URL and the quoted sentence). The engines build
  `STATUTORY_LIMITS_BY_YEAR` / `THRESHOLDS_BY_TABLE_YEAR` from `tax_tables.TABLES`.
- 2026 W-2: wage base $184,500 (IRS Tax Topic 751; ssa.gov refused automated reads), 401(k) $24,500, catch-up
  $8,000, ages 60–63 $11,250, SIMPLE $17,000 / $4,000 / $5,250 (Notice 2025-67), HSA $4,400 / $8,750
  (Rev. Proc. 2025-19), HSA 55+ $1,000 (Pub. 969). 2026 1099: $2,000 NEC and MISC 1/3/6, royalties $10, **box 10
  attorney gross proceeds stays $600** (the IRS instructions list it under "At least $600" — `needs_confirmation`
  cleared), INT $10.
- Gate: unsigned tables run behind the banner through 2026-12-15 (the council date), then `403
  TAX_YEAR_NOT_SIGNED_OFF`; 1099 after the latest table `400 TAX_YEAR_NOT_AVAILABLE` (it used to reuse 2026 with a
  notice). A W-2 request that supplies all eleven figures is not gated. `/supported-years` lists only runnable years.
  Frontend maps both codes, including on CSV export (the download path used to show "Access denied").
- Banners name the tabulated and signed-off years; a sign-off changes them (test pins frontend = backend).
- Design correction: "age 60–63 catch-ups = max(floor, 150% of the regular catch-up)" is wrong for 2026 — the IRS
  figure stays $11,250 while the regular catch-up rose to $8,000. The statute uses the **2025** regular catch-up,
  then indexes. The test checks `>= max(floor, 150% × 2025 figure)`.
- Moves over 10% must be acknowledged with a reason: SIMPLE age-50 catch-up (+14%) and the four $600 → $2,000.
- `tests/conftest.py` pins the gate clock to the grace date, so route tests do not start failing on 2026-12-16;
  the real-date check is `test_this_seasons_tables_are_ready` (warned until the 2026-12-05 sign-off).
- [x] **CEO (2026-12-05):** approved the 2025 and 2026 figures and signed off on condition that every figure is
      cited in a user-visible way. Recorded in `ty2025.py` / `ty2026.py`: `signed_off_by="Collin McGee"`,
      `signed_off_on=2026-12-05` (no credential). Merge before 2026-12-15.
- [x] Fetcher + weekly workflow. **Deviation:** it posts to an issue "Tax tables <year>" instead of opening a PR —
      a generated table file would put figures nobody has read into code; the issue carries each figure, its
      sentence, the prior year and what it could not read, and a person writes `ty<year>.py`. Notice and HSA
      Rev. Proc. URLs change yearly: `workflow_dispatch` inputs or `KNOWN_SOURCES`; until supplied the report says
      "source not configured" and the job fails. Run live on 2026-11-24: all 21 figures read, every one equal to
      `ty2026.py` (exit 0) — an independent check of the agent-read figures. `test_sprint860_fetcher.py` (9, offline).

**Sign-off and sources (2026-12-05, CEO decisions):**
- [x] **2025 citation parity:** every 2025 figure re-read from its 2025 IRS document, with URL and quoted sentence —
      Pub. 15 (2025) for the wage base, rates and Additional Medicare threshold; Notice 2024-80; Rev. Proc. 2024-25;
      Pub. 969 (2025); 1099-MISC/NEC instructions (Rev. April 2025); 1099-INT instructions (Rev. January 2024).
      Archived `irs-prior` URLs, so the links keep showing the 2025 text. All 21 matched; no value changed.
      `sources_read_on`: 2025 = 2026-12-05, 2026 = 2026-11-24. The invariant test now requires an IRS URL and an
      excerpt stating the value for every year.
- [x] **Sign-off** recorded for both years and tools; banners name it ("2025 and 2026 signed off by Collin McGee on
      2026-12-05. Each figure links to the IRS document it was read from.").
- [x] **User-visible sources:** `GET /audit/w2-reconciliation/sources` and `GET /audit/form-1099/sources`
      (`?tax_year=`, default latest; gated like the tools; `TaxFigureSourcesResponse`; OpenAPI snapshot regenerated).
      "Sources of the statutory figures" panel (`TaxFigureSources`, collapsible `<details>`, year selector, link
      opens in a new tab) on both pages. CSV exports end with a "Sources of statutory figures" block (banner still
      first; a W-2 figure supplied with the request is marked, not credited to the IRS).
- [ ] **Memo PDF section: not built** — neither tool has a memo PDF (CSV only, Sprint 904 note). A memo for these
      tools is its own sprint; the sources section goes in when it is built.
- [x] **Fetcher stays a checker:** `--check-built-in` reads every built-in year (2025 and 2026) from the URL each
      figure cites; the weekly workflow fails and posts to the issue "Tax tables check" on any mismatch or unread
      figure. `--year 2025` reads the 2025 editions. Draft detection no longer flags the IRS proof stamp
      "Draft Ok to Print". Live run 2026-12-05: 42/42 matched (exit 0).
- Noted, not modelled: the Rev. December 2026 1099-INT instructions add a $2,000 threshold for interest paid in a
  trade or business (IRC §6041); the tool applies $10 to all interest, so that threshold never hides a payee.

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

### Sprint 917: Multi-period fixes from the #390 register (CEO-approved 2026-12-05)
**Status:** IN REVIEW — PR #394. **CEO 2026-12-05 approved the judgment calls:** gross margin on net sales (shared engine
fix also corrects the TB tool), "Cash as % of Total Assets" dropped until MP-2/MP-6 land, dormant accounts score nothing
under the floor, budget over/under counts income-statement accounts only. A session merges it once green.
Scope: MP-1, MP-3, MP-4, MP-8, MP-9, MP-11, MP-14 (minimum), MP-15, MP-13.
Out of scope (post-launch): MP-5/6/7/10/12/16–20; MP-2 is Sprint 916 (#392).
- [x] MP-1 memo Ratio Trends rebuilt: each period through the TB tool's `extract_category_totals` → `RatioEngine`
      over every account (engine returns `ratio_trends`; memo renders it; name keywords removed). Shared fix: Freight In,
      Manufacturing Overhead, Purchase Price / Standard Cost Variance, Inventory Shrinkage now COGS, and gross margin is
      on net sales (interest income and gains excluded) — **the TB tool's gross margin was wrong too**. Harness: GPM
      33.6% → 33.1%, revenue growth 10.9%, marketing +23.3% (was 50.8% → 50.6%, 11.4%, 25.6%). Cash % of assets dropped.
- [x] MP-3 budget-only rows (`budget_only`), in lead-sheet budget totals and listed (N budget 2,337,900; +46,137.50; net +12,500)
- [x] MP-4 display basis declared on the response; screen, CSV and memo show it (Product Revenue +$900,000 / +11.0%)
- [x] MP-8 `period_balances` per period; banner on the page; memo scope line
- [x] MP-9 over/under and colours by `variance_direction`; balance-sheet rows neutral
- [x] MP-11 labelled TOTAL row equal to the column sums dropped (streaming auditor + preflight), reported in `data_quality`
- [x] MP-14 upload refused when every amount reads zero (`all_amounts_zero`)
- [x] MP-15 de minimis = engagement clearly-trivial, else 5% of materiality; disclosed in `active_thresholds`
- [x] MP-13 score: floor, lead sheet A cash, variance/contra sign changes excluded (harness 84 → 59)
- [ ] CEO merges; post-merge: run a three-way with a budget-only line and a TB with a TOTAL row on production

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
