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
> - [2026-12-07] (this PR): todo cleanup — Sprints 918–921 to `archive/sprints-918-921-details.md`; done P0/CEO items shortened, full text in `archive/todo-cleanup-2026-12-07.md`.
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
| TB subtotal rows add to the totals | Rows such as "Subtotal - Assets" are summed with the detail; they never equal the full sums, so the Sprint 937 totals-row rule does not catch them and they need a different rule. | TB evaluation 2026-12-11 c21 (Sprint 937 follow-up) |
| Round Rent balance above materiality labelled "informational" | The informational tier sets the materiality bucket, so a round above-materiality Rent balance reads "informational / immaterial"; changing it moves risk scores. Needs a CEO decision on how informational items score. | TB evaluation 2026-12-11 (Sprint 935 follow-up, P3) |
| Multi-sheet files do not report duplicate account numbers | Sprint 937 reports duplicate codes only for single-sheet files with an Account Name column. | Sprint 937 follow-up |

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
> **▶ START HERE — LAUNCH: NEW YEAR 2027 (CEO 2026-12-12; was 2026-12-15).** Rewritten 2026-11-15; updated 2026-12-01 (launch-readiness review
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
> **Production:** backend and frontend live at `5268d76a` (#430 merge commit for Sprints 934–938; Render deploy live 2026-12-12 17:39 UTC, verified 2026-12-12; Vercel deployed each merge) — verify the Render live SHA equals `main` at the start of the next session. Frontend talks to **`https://api.paciolus.com`** (Phase 4.3 step 4 done; `onrender` stays as rollback).
> **Merged and verified tonight:** #393 handoff · #389 Sprint 915 Resend (email back up; signup + contact form tested on
> production) · #385 Sprint 914 auth (migration `f914b2c6d1a3` ran) · #394 Sprint 917 multi-period fixes · #336 Sprint 860
> tax tables (2025 + 2026 signed off by Collin McGee; sources shown to users; #379 fallback closed — the 12-16 hazard
> is gone) · #392 Sprint 916 account-number key (+ Codex P1 fix: name-keyword engines read the name) · #390 Sprint 823
> report + these records.
> **2026-12-10:** #413 Sprint 922 (`9481b983`), #415 Sprint 925 (`db32bab5`, live on Render; `Idempotency-Key` allowed
> in the live CORS preflight) and #416 Sprint 926 (`d60cdd64`, + Codex P2 fix: next charge qualified while a promo applies)
> merged. Open: **#417** Dependabot batch (CI green) → then close #396–#403.
>
> **CEO — in this order** (detail in `ceo-actions.md`; updated 2026-12-07 late):
> 1. ~~Merge #417, then close #396–#403~~ — done 2026-12-11 (#417 in `9a63f852`; #396–#403 show merged).
> 2. Done 2026-12-08: `/mcp` sign-ins (Neon read-only verified; Stripe MCP sandbox, writes allowed after re-auth) and `stripe login`
>    (sandbox). Sandbox rehearsal passed (see Phase 4.1).
> 3. **Business bank account:** approved and opened 2026-12-07 (Mercury; details in the private books). Left: point
>    Stripe payouts at it during Phase 4.1 (Stripe live) and move the vendor charges to its card.
> 4. A2 email finish (test mail from a non-Gmail sender, support@ auto-reply, DMARC `rua=`); delete the SendGrid API key.
> 5. Optional: a `$.status == healthy` assertion on Sentry uptime monitor 11126252 (UI only).
> 6. Every Monday: `docs/runbooks/account-deletion.md` (CO-5). One-time superadmin: done 2026-12-12
>    (Render Shell; verified in production).
>
> **Engineering next (a session):** 2026-12-07 — Sprints 918–921 merged and live (919 `e21dd983`, 920 `6c34908f`, 921
> `7e63130d`); A1 and the 914 cookie check passed; QA client deleted. 2026-12-08: #405 + #409 merged; Stripe sandbox
> checkout rehearsal **PASSED** locally (Phase 4.1 note); Sprint 923 (sign-in forms POST) merged `ca326036` and verified live; Sprint 922 (dashboard links + two P3s) is PR #413.
> 2026-12-09: #414 (Sprint 924) merged and live; #413 fixed (one `text-sage-500` failed the contrast lint);
> Sprints 925 (#415) and 926 (#416) committed from last night's worktrees, full backend suite passed locally for each.
>
> **Held by the freeze or until after launch — no action now:** (QP-12 is in Sprint 925, #415);
> the quick-wins backlog (QA-*, QE-*, QP-*, SC-5); C-04 async DB work; Sprint 876 guard; O-5 revocations to Postgres;
> #343 eslint 10 (upstream). (#351 gunicorn 27 is superseded by Sprint 946; #350 stripe 17 moved ahead of Stripe live
> as planned Sprint 947 — CEO 2026-12-13.)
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
> - **Launch moved to the new year (CEO, 2026-12-12)** — no exact date. Before Stripe live (Phase 4.1) the CEO will present
>   a few must-do items: the homepage is not marketable enough, and text is cut off in places across the site. The CEO
>   wants the design team consulted on outside tools to make the site more engaging. Stripe live waits on those items.
> - **Pre-Stripe polish queue (CEO 2026-12-12, planned, not started):** Sprint 940 (each tool's main button stands
>   out — sage green, also when not yet ready; homepage section eyebrows removed), then Sprints 941–942 (downloadable Excel input templates per tool). Order:
>   940 first (small, every tool page), 941 next (independent of the homepage design work, can run alongside it), 942 after.
>   All three before Stripe live.
> - **Launch-window merge freeze: CANCELLED (CEO, 2026-12-11)** — the CEO found things across Paciolus that need
>   adjusting; work keeps merging and launch is likely postponed for a short period (no new date yet). Was: 2026-12-11 → 2026-12-22, only launch blockers and production defects merge
>   (holds for #350 stripe 17 and #351 gunicorn 27 already decided; both revised 2026-12-13 — see Sprints 946/947).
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
> - [x] **Sprint 915 (P0) — replace SendGrid with Resend. LIVE + VERIFIED 2026-12-06** (#389, `722fc4c0`; signup and
>       contact form tested end to end). Left (CEO): delete the SendGrid API key (it already answers 401). History archived.
> - [x] **Sprint 860** — #336 merged 2026-12-06; post-merge check passed (sources shown on W-2 and 1099 pages).
> - [x] **Sprint 868 / Phase 4.3** — `api.paciolus.com` live 2026-12-06 (runbook `docs/runbooks/api-domain-cutover.md`,
>       all five steps done; step 5 computer checks 2026-12-07, A1 iPhone 2026-12-07). `onrender` stays as rollback.
>       Vercel CLI note: `vercel env rm NAME production` removes the variable from *every* environment; re-add each.
>       `api.paciolus.com` is also the Stripe webhook target. History archived.
> - [ ] **Phase 4.1 / Sprint 447** — Stripe live at Pricing v3, Solo only; one real-money checkout verified, then refunded.
>       4.3 done (2026-12-06); now waits on the business bank account. **Step-by-step guide:
>       (local app + `stripe listen`): Solo $100/mo checkout with 7-day trial → 5 webhooks 200 → tier SOLO trialing →
>       trial ended → $100 test charge → in-app cancel (ends at period end) → refund + immediate cancel → tier FREE.
>       Sandbox now has Solo v3 prices (`solo_monthly_v3` $100, `solo_annual_v3` $1,000; old $50/$500 prices archived 12-08)
>       At cutover: write the live Solo product description from today's plan (the sandbox one still says "20 uploads/mo,
>       10 clients, 9 diagnostic tools" and Stripe Checkout shows it); live prices $100/$1,000; register the live webhook on `api.paciolus.com`. Cutover checklist additions:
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
>   867, 901, and 914/874 on the computer. Findings → Sprints 918–920 (all merged). The "QA — Sprint 901" test client
>   was deleted by the CEO 2026-12-07 (archived by Sprint 920).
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
>       - #350 **stripe 16 → 17:** ~~HOLD until Stripe live~~ — **revised (CEO 2026-12-13): moved ahead of Stripe live
>         as Sprint 947** (below). Pin `stripe.api_version` explicitly and upgrade as its own change with a test-mode
>         checkout (17.1 moves billing to `2026-11-18.endive`).
>       - #351 **gunicorn 23 → 27:** ~~after launch~~ — **superseded by Sprint 946** (gunicorn 27.0.1 with the other
>         dependency updates; eventlet worker gone — unused). Close #351 once Sprint 946 merges.
>       - #343 **eslint 10:** wait for `eslint-plugin-import` to accept eslint 10 (`ERESOLVE` today).
> - Partial sprints parked by the freeze are listed below with their open items.
>
> **CEO asks**
> - [x] **Stripe + Neon MCP:** working (checked 2026-12-12): Stripe sees only the sandbox account; Neon is read-only
>       (write tools removed by the server).
> - [ ] **Sprint 781 demand validation:** the `waitlist_signups` count (0 rows on 2026-12-12 — nobody to email on launch day); unguided CPA sessions on their own TB; the
>       price question. Success: ≥1 Solo checkout paid by someone outside the CEO's network within 30 days of Stripe going live.
> - [x] **Render:** health-check path `/health/live` — done by the CEO 2026-12-05 (confirmed via the Render API).
> - [x] **Uptime monitor (O-3):** Sentry uptime monitor 11126252 on `https://api.paciolus.com/health/ready`, every 5 min,
>       2 failures → email (alert rule "Outage or missed backup"). Optional: a `$.status == healthy` assertion (UI only).
> - [ ] **A2 — email (P0), finish:** DNS done 2026-12-04 (ImprovMX catch-all → your Gmail). Done 2026-12-05/06: ImprovMX
>       account email confirmed (CEO); the contact-form test mail arrived in the inbox. Left: reply through ImprovMX's SMTP
>       (Gmail "send as" fails DMARC `p=quarantine`); confirm `CONTACT_EMAIL` on Render (default `contact@paciolus.com`);
>       ~~add `rua=` reporting~~ done 2026-12-12 (`rua=mailto:dmarc@paciolus.com`, Vercel DNS; apex SPF exists) and an auto-reply on support@ restating "1–2 business days" (QE-13): tried 2026-12-12 and switched off: Gmail
>       template replies come from `+canned.response@gmail.com` and go to the forwarder's bounce address. Gmail sends as
>       support@ via Resend SMTP (kept); filter on support@/contact@ = never Spam. Proposed: the app acknowledges contact-form submitters via Resend. `CONTACT_EMAIL` is unset on Render, so it uses the default `contact@` (fine).
> - [x] **A7 — email sending → Resend (Sprint 915), done 2026-12-06.** History archived.
> - **CO-7 — business address: FUTURE STATE (CEO 2026-12-12)** — only once Paciolus generates revenue. Until then the
>       counsel review should say what the Terms/Privacy/Stripe public details can show instead; still ask whether the
>       Terms' Delaware governing law matches the LLC's formation state (Florida).
> - [ ] **CO-6 — US-only at launch:** Stripe Radar rule blocking non-US cards; counsel adds an eligibility clause and
>       strikes the Privacy SCC sentence until provider agreements are confirmed.
> - [ ] **CO-4 — sales tax: DECIDED (CEO 2026-12-12):** Florida does not tax SaaS, so nothing is collected at launch.
>       At Stripe live: turn on Stripe Tax registration monitoring (free). Counsel adds "prices exclude applicable taxes".
> - [ ] **SC-4 — launch channel one-pager:** email the waitlist on launch day; 10 personal asks to practitioners outside
>       your network, booked as Sprint 781 sessions; 2–3 "looking for feedback" posts (r/Accounting, r/Audit, a state
>       CPA society forum).
> - [ ] **SC-6 — founder paragraph for `/about`:** name, photo, background stated exactly, why you built it (you write it,
>       engineering places it). The largest trust gap for a CPA uploading a client ledger.
> - [ ] **QE-13 — Stripe Dashboard:** turn on successful-payment receipts and upcoming-renewal reminders.
> - [ ] **QP-1 — grace period: DECIDED (CEO 2026-12-12), engineering sprint before Stripe live:** a failed renewal keeps
>       the paid plan while Stripe retries (today `invoice.payment_failed` drops to Free at once,
>       `billing/webhook_handler.py`); the plan ends only when Stripe gives up (subscription unpaid/canceled). Show an
>       in-app "update your card" banner meanwhile.
> - [~] **Business bank account (before Stripe live, Phase 4.1):** approved and opened 2026-12-07 (Mercury; details in the
>       private books, not this repo). Left: point Stripe payouts at it, move the recurring vendor charges (Render, Neon, Vercel,
>       Anthropic, OpenAI) to the business card, and tell a session so the private books record the account.
> - [ ] **Public JE sample memo:** a session together — commit the Meridian JE input file and a one-command regenerate
>       script, regenerate the memo and `je-memo-proof-summary.png` (Sprint 887 engineering item).
> - [ ] **A-F1 (Sprint 898):** in a Sprint 781 session, a practitioner confirms taking credits out of the MUS
>       population value; engineering then implements it.
> - [ ] **Counsel package** (plan: `reports/counsel-options-2026-12-12.md`): cheapest route (CEO asked 2026-12-12): one flat-fee, scope-limited review of the Terms + Privacy only, against the question list in `reports/counsel-note-2026-11-14.md` (DPA waits until a customer asks). Get 2–3 bids from Florida-licensed lawyers on a flat-fee marketplace (ContractsCounsel reports ~$760–$860 average for this review; hourly tech counsel runs $250–$400). Cheaper first step: a Florida Bar Lawyer Referral Service 30-minute consult (≤$25) to get a flat-fee quote. Free law-school clinics exist (UF Innovation & Entrepreneurship, FIU $25 intake) but run on semesters and may not take this. Terms + Privacy + Sprint 863 note (`reports/counsel-note-2026-11-14.md`). Decided (CEO
>       2026-11-30): backups shortened to 30 daily + 3 monthly (Sprint 902); counsel words the DPA as "removed from
>       backups within 90 days". Refund policy (CEO 2026-12-01): launch under the live 30-day money-back guarantee;
>       counsel words the 2026-11-30 policy (monthly — cancel anytime, access to period end, no partial refunds; annual —
>       full refund within 14 days) for a later Terms version. Also from the launch review: Terms acceptance is not
>       recorded (CO-3 — Stripe consent capture ships in Sprint 903; ask about California auto-renewal consent), "prices
>       exclude applicable taxes" (CO-4), Delaware clause (CO-7), the SCC sentence and an eligibility clause (CO-6).
> - Registered address / agent (CO-7): future state (CEO 2026-12-12). EU representative + DPO: **deferred (CEO 2026-12-01)** — US-only launch (CO-6).
> - [ ] At Stripe live cutover (Phase 4.1), Stripe Dashboard → Settings → Billing → Customer portal: turn off plan
>       switching (CEO 2026-11-30; only Solo is sold). The portal uses the account's default configuration
>       (`billing/subscription_manager.py:create_portal_session` passes none), so this is a dashboard setting.
> - Sprint 876 (decided 2026-11-30): the `_ensure_mutable` guard + explicit reopen — first sprint after launch.
> - [ ] Sprint 887 (after launch — CEO 2026-12-01): review the PR-T12/PR-T13 drafts and `reports/sprint-887-wording.md`; decide where `57c79d91` lives
>       and whether the anomaly summary gets a download button. Engineering follow-ups are listed under the sprint.
> Completed sprints: `tasks/archive/sprints-918-921-details.md` (2026-12-07), `tasks/archive/todo-cleanup-2026-12-07.md` (done items shortened 2026-12-07), `tasks/archive/sprints-860-914-916-917-details.md` (2026-12-06), `tasks/archive/todo-cleanup-2026-12-05.md` (902, 909–911, 913 and the parked stubs), `tasks/archive/sprints-903-908-details.md`, `tasks/archive/sprints-870-896-details.md` and `tasks/archive/todo-cleanup-2026-11-25.md`.
> Sprints 923–933 archived to `tasks/archive/sprints-923-933-details.md`.
> **Post-merge checks still open (CEO, signed in on production):** Sprint 924 (drop a `.png` on TB and AP testing → message,
> no upload; Tab to the TB drop zone → focus ring; TB results show "Download PDF" under the totals); Sprint 922 (the
> checks under the sprint); Sprint 895 (materiality slider re-run; identical re-upload → the new message and button).
> Sprints 934–938 archived to `tasks/archive/sprints-934-938-details.md`.

### Sprint 939: Contact-form acknowledgment email (CEO 2026-12-12)
**Status:** COMPLETE — merged 2026-12-13 (`5f4d7399`, #433), verified on production 2026-12-13. **Priority:** P2 (visitor reassurance; replaces the Gmail auto-reply that cannot work on a forwarded domain — see lessons 2026-12-12).
**Agents:** Executor, Guardian, Designer. Branch `sprint-939-contact-ack`. Backend only, no migration.
- [x] After the team copy is sent, the visitor gets "We received your message" from noreply@ with Reply-To contact@
      (`send_contact_form_and_acknowledgment` in `email_service.py`; route `routes/contact.py`). No acknowledgment when
      the team copy failed, so nobody is told we received a message we did not; an acknowledgment failure is logged.
- [x] Fixed wording only (CEO-approved draft 2026-12-12, with the logo in the header): nothing the visitor typed is echoed,
      so the public form cannot send chosen text from our domain to an arbitrary address. Only the inquiry type
      (allowlisted) is shown. "Within two business days" matches the form's own "1–2 business days".
- [x] Templates `templates/contact_ack_email.html` / `.txt` (verification-email layout, Oat & Obsidian; logo from
      `{FRONTEND_URL}/PaciolusLogo_DarkBG.png`, live at paciolus.com).
- [x] Tests: `test_contact_acknowledgment.py` (8) — content, reply-to, allowlist, no visitor text, send order, team
      failure, ack failure, route wiring, honeypot. Contact + Resend suites: 28 passed.
- [x] Merged 2026-12-13 (`5f4d7399`, #433); Render live on it. Production test 2026-12-13 00:15 UTC: team copy and
      acknowledgment both in the Gmail inbox (not spam), logo header, inquiry type shown, wording as approved.

### Sprint 924: Trial balance and upload error messages (launch review quick wins)
**Status:** MERGED 2026-12-09 (`62427cbb`, #414; frontend only, live on Vercel) — the post-merge production check below is open. **Priority:** P3 (QE-2, QE-3, QE-4, QE-11, QA-8 from the 2026-11-30 review).
**Agents:** Executor, Designer. Branch `sprint-924-tb-upload-errors`. Frontend only, no backend or API change.
- [x] **QE-2** — TB "Download PDF" sits right under the totals (was below the lead sheets and the FS preview);
      `AuditResultsPanel.tsx`. Test: `AuditResultsPanel` "puts the report download right under the totals…".
- [x] **QE-3** — a file of the wrong type, or over the size limit, is refused before upload with a message under the
      drop zone, on the 8 tools that ignored it silently (AP, payroll, fixed assets, inventory via the shared shell; JE,
      revenue, AR aging, statistical sampling) and on the TB (pre-flight no longer uploads it). New
      `uploadFileProblem` (`utils/fileFormats.ts`), `useUploadFileCheck`, `FileProblemNotice`. Tests:
      `UploadFileCheck.test.tsx`, `useTrialBalanceFileCheck.test.ts`, the AP/JE/revenue page tests.
- [x] **QE-4** — TB upload failures 413/415/429/5xx/network use the testing tools' copy (`getActionableError`, moved to
      `utils/uploadErrors.ts`) instead of "Failed to analyze file (500)". Test: `trialBalanceUpload.test.ts`.
- [x] **QE-11** — TB drop zone shows a sage focus ring when its file input has keyboard focus (WCAG 2.4.7); the input is
      named "Upload a trial balance file". Test: `TrialBalancePage` "shows keyboard focus on the drop zone…".
- [x] **QA-8** — dashboard says "Welcome" (not "Welcome back") until the account has a client or a tool run; the
      activity list says "Summary only — re-upload to see detail." and the rows no longer have a hover lift that looked
      clickable. Test: `DashboardWelcome.test.tsx` (separate from `DashboardPage.test.tsx`, which #413 edits).
- Checks: all 25 new behaviour tests fail with the source changes reverted; tsc, eslint, jest 2,342/2,342 and
  `npm run build` pass.
- [ ] CEO merges (after #413 — both touch `dashboard/page.tsx` in different places; merge checked clean); post-merge on
      production: drop a `.png` on the TB and on AP testing → the message, no upload; Tab to the TB drop zone → ring;
      TB results show "Download PDF" under the totals.

### Sprint 940: The main button on every tool page stands out; homepage eyebrows removed (CEO 2026-12-12)
**Status:** IN REVIEW (branch `sprint-940-primary-buttons`). **Priority:** P2 (pre-Stripe polish). **Agents:** Designer, Executor, Critic. Frontend only.
**Why:** on Multi-Period, "Compare Periods" was sage green only once both files were in; before that it was a grey,
outlined pill that looked like the optional "+ Add Budget/Forecast" and "Reset" controls beside it. On Loan
Amortization the green download buttons outranked the dark "Generate Schedule".
- [x] Shared `components/shared/PrimaryActionButton.tsx`: solid sage-600, bold white text, larger than optional
      controls; not-ready state stays sage (tinted, dashed sage outline — never grey) with a one-line hint of what is
      missing, linked by `aria-describedby`; busy state keeps the solid style with `aria-busy`.
- [x] Applied to every tool with a run button (15): Multi-Period, Three-Way Match, Bank Rec, Account Risk Heatmap,
      Composite Risk, Book-to-Tax, Cash Flow Projector, 1099, Intercompany, SoD, W-2/W-3, Sampling (design +
      evaluation), Loan Amortization (downloads now secondary), Depreciation (was obsidian). Tools that run on file
      drop (TB, JE, AP, Payroll, Revenue, AR, FA, Inventory) have no run button; Multi-Currency's "Add Rate" is a
      small side-panel action and stays as is.
- [x] Homepage eyebrows removed: "Catalog", "Why Paciolus", "How It Works", "Platform Credentials" (+ its two sage
      rules) and "Sources" (+ its two sage rules). Checked on a local production build: five headlines, no eyebrows.
- [x] Contrast: white on sage-600 (#3D6649) ≈ 6.3:1; sage-700 text on sage-50 ≈ 8.8:1 (AA).
- [x] Tests: `PrimaryActionButton.test.tsx` (4 new); 4 eyebrow tests now assert the label is gone; BankRec and
      ThreeWayMatch page mocks use the real button. Frontend: 2,353 passed; `tsc`, eslint and `npm run build` clean.
- [x] Cut-off text sweep (2026-12-13): automated clipping scan of production — 25 tool/workspace pages signed in at
      1272px (clean, empty state) and 15 public pages at 1280/768/390px (Playwright). Fixed: /demo tool descriptions
      were clamped to two lines at every width (cut mid-sentence); /data-handling scrolled sideways on phones (long
      inline file path; policy `<code>` now wraps); /demo tab row gets an edge fade on phones so the hidden "Sample
      Reports" tab reads as scrollable. Policy/pricing tables scroll sideways on phones by design (left as is).
      Not covered: results views after an upload, and signed-in pages at phone width — the CEO's own examples welcome.
- [ ] CEO merges; spot-check Multi-Period before and after uploading both files.

### Sprint 941: Excel input templates — trial balance + five most-used testing tools (CEO 2026-12-12)
**Status:** IN REVIEW (branch `sprint-941-input-templates`) — backend + frontend links done (incl. Multi-Period). CI fix: the public route joins the download-gate exemptions.
**Priority:** P2 (pre-Stripe; minor service to users, fewer unreadable uploads).
**Agents:** Executor, Accounting Expert, Designer, Guardian. Backend + frontend.
**Decided shape (recommendation accepted for planning 2026-12-12):** a formatting guide first, not the main way in — most
inputs are exports from accounting software, so the template shows the columns we expect; it is most useful for data
kept by hand (fixed assets, inventory counts, intercompany, W-2/1099 lists).
- [x] Templates generated from the same column definitions the tools read with (`backend/column_detector.py` and each
      engine's `detect_columns`), not hand-made, so they cannot drift. `backend/shared/input_templates.py`: each
      column names its detector field; built in memory per request (`xlsx_in_memory`), nothing stored.
- [x] Guard test: every template, filled with its example rows, uploads into its own tool and is read without a column
      warning. A tool change that breaks its template fails CI. `backend/tests/test_input_templates.py` (64 tests):
      tool detectors + the real routes (`/audit/trial-balance`, `/audit/inspect-workbook`, JE, AP, Revenue, FA,
      AR Aging with TB + sub-ledger), incl. the file saved with the Example tab open and the data sheet moved last.
- [x] File: plain .xlsx, no macros. Data sheet (styled, frozen header, Oat & Obsidian, dropdowns for fixed-choice
      columns) left empty; separate Instructions and Example tabs so example figures never reach a real analysis.
      Check the parser reads only the data sheet of a template file. **How:** the template is marked (hidden defined
      name + custom property `PaciolusTemplate`, sheet-scoped `PaciolusGuideSheet` on each guide tab —
      `backend/shared/template_marker.py`); the readers skip guide tabs only in a marked workbook: `_parse_excel`
      (testing tools; active guide tab → data sheet), `process_tb_chunked` (TB), `workbook_inspector` (no sheet
      picker), multi-sheet TB (guide tabs dropped; only guide tabs selected → 400). Unmarked workbooks unchanged.
- [x] Endpoint: `GET /templates/{tool}.xlsx` (public, 30/minute, 404 unknown) — `trial_balance` (alias
      `multi_period`), `journal_entry_testing`, `ap_testing`, `revenue_testing`, `ar_aging` (the sub-ledger; AR's
      TB file uses the TB template), `fixed_asset_testing`. `backend/routes/input_templates.py`; OpenAPI snapshot
      regenerated.
- [x] "Download the Excel template" link beside the upload box (`components/shared/TemplateDownloadLink.tsx`,
      `${API_URL}/templates/<tool>.xlsx`, plain GET, no sign-in): Trial Balance, JE, AP, Revenue, Fixed Assets, and
      AR Aging (two links: trial balance + sub-ledger). Sits directly above the file-problem notice, so it shows next
      to any "columns not recognised" message. Multi-Period: one trial balance template link under the drop zones.
      Frontend tests 2,352 passed (+3 `TemplateDownloadLink.test.tsx`); tsc, eslint, build clean.
- [x] Scope: trial balance (TB diagnostics, multi-period) + the five most-used testing tools (default JE, AP,
      Revenue, AR Aging, Fixed Assets — usage data not pulled).
- Checks: 602 passed (template guard + nearby upload/multi-sheet/CSRF/contact tests); guard fails (21) with the
  marker disabled; ruff clean; no new mypy errors in new files.

### Sprint 948: Founder paragraph and photo on /about (CEO 2026-12-13)
**Status:** IN REVIEW (branch `sprint-948-founder-paragraph`). **Priority:** P2 (launch review SC-6 — "nobody is named behind the product"). **Agents:** Designer, Critic. Frontend only.
- [x] CEO chose option 1 of five drafts; facts from the CEO's résumé (Florida CPA, eight years at Deloitte on federal financial work, staff accountant before that). Pension-plan work worded as "audit evaluations" (advisory), never attest audit; no client names.
- [x] Photo supplied by the CEO, metadata stripped, served from `/founder-collin-mcgee.jpg` via `next/image`.
- [x] "CPA" stays beside the name only, never on the company or its services (Florida Board of Accountancy) — counsel review item.
- [x] Test `AboutFounder.test.tsx`; tsc, lint, build; screenshots at 1280 and 390 px.
- Sprint 947 is reserved for stripe 16 → 17 (CEO 2026-12-13, before Stripe live).

### Sprint 942: Excel input templates — remaining tools (CEO 2026-12-12)
**Status:** IN REVIEW (branch `sprint-942-input-templates`, on top of 941) — backend, guards and page links done.
- [x] Page links (2026-12-13): `TemplateDownloadLink` gains `format: 'csv'` (header-row CSV + "instructions" link to the
      .xlsx guide). Payroll, Inventory, Bank Rec (bank + ledger), Three-Way Match (PO/invoice/receipt), Sampling
      (design + evaluation), the currency-rate panel, and the CSV tools SoD (2), Intercompany, W-2 (3), 1099 (2).
      Frontend 2,428 passed; tsc, eslint, build clean.
**Agents:** Executor, Accounting Expert, Guardian. Backend + frontend test only (no page/component edits).
- [x] Investigated every remaining tool. **Form-only (no file, skipped):** Book-to-Tax, Cash Flow Projector.
      **Backend-parsed (.xlsx/.csv upload):** Payroll, Inventory, Bank Rec (2 files), Three-Way Match (3), Statistical
      Sampling (Design population; Evaluate results), Multi-Currency rate table. **Browser-parsed, CSV only**
      (`components/*/parseCsv.ts`, `accept=".csv,.tsv,.txt"`): SoD (2), Intercompany (1), W-2/W-3 (3), 1099 (2).
- [x] 18 new templates in `backend/shared/input_templates.py` (one slug per file; `tool` = catalog slug), backend ones
      from each tool's detector configs. Currency has no detector — headers are `currency_engine.RATE_TABLE_REQUIRED_COLUMNS`
      (now a named constant, same set), date column text-formatted (the reader needs `YYYY-MM-DD` text).
- [x] Currency upload reads a marked template's data sheet (`routes/currency.py`, `template_marker`); unmarked
      workbooks unchanged (first sheet).
- [x] CSV-input tools: `GET /templates/{slug}.csv` (header row only — the file to fill in and upload; 404 for Excel
      tools) plus the same `.xlsx` guide (Instructions say save the data tab as CSV UTF-8). Headers are the parsers'
      canonical names. Chosen because the parsers read CSV text only; an .xlsx would be refused by the upload box.
      `/templates/{tool}.csv` added to `APP_EXEMPT` (public, no user data). OpenAPI snapshot regenerated.
- [x] Single source of truth for CSV headers: `scripts/generate_csv_template_fixture.py` writes headers + example rows
      (fixed year 2025) to `frontend/src/__tests__/fixtures/csv-input-templates.json`; backend test runs `--check`.
      Jest guard `frontend/src/__tests__/csvInputTemplates.test.ts` (71 tests) feeds each through the real parser:
      every row read, every example value in the named field, a required column's absence refused, an optional
      column really read (renaming its header changes the result). Fails when a header is renamed (checked).
- [x] Backend guard `backend/tests/test_input_templates.py` (212 tests): detectors recognise every header; filled
      templates through `/audit/payroll-testing`, `/audit/inventory-testing`, `/audit/bank-reconciliation`,
      `/audit/three-way-match`, `/audit/sampling/design` + `/evaluate`, `/audit/currency-rates` (also with the
      Example tab active); CSV examples validate against the request models and run through `/audit/sod/analyze`,
      `/audit/intercompany-elimination`, `/audit/w2-reconciliation`, `/audit/form-1099`.
      Not in the response schema (detector test covers them): payroll `hire_date_column`, inventory `selling_price_column`.
- [ ] **Page links (someone else, after the page PR):** `${API_URL}/templates/<slug>.<ext>` beside each upload box —
      `TemplateDownloadLink` builds `.xlsx` only, so the CSV links need a `.csv` variant:
      | Page / upload box | Link |
      |---|---|
      | Payroll Testing — payroll register | `payroll_testing.xlsx` |
      | Inventory Testing — inventory register | `inventory_testing.xlsx` |
      | Bank Rec — bank statement / general ledger | `bank_rec_bank.xlsx` / `bank_rec_ledger.xlsx` |
      | Three-Way Match — POs / invoices / receipts | `three_way_match_po.xlsx` / `three_way_match_invoice.xlsx` / `three_way_match_receipt.xlsx` |
      | Statistical Sampling — Design population / Evaluate results | `sampling_population.xlsx` / `sampling_results.xlsx` |
      | Multi-Currency (rate panel, also on TB page) — rate table | `currency_rates.xlsx` |
      | SoD — users / roles | `sod_users.csv` / `sod_roles.csv` (guide: same slug `.xlsx`) |
      | Intercompany — entity balances | `intercompany_elimination.csv` (guide `.xlsx`) |
      | W-2/W-3 — payroll YTD / W-2 drafts / Form 941 | `w2_payroll.csv` / `w2_drafts.csv` / `w2_form_941.csv` (guides `.xlsx`) |
      | 1099 — vendors / payments | `form_1099_vendors.csv` / `form_1099_payments.csv` (guides `.xlsx`) |
- Checks: 858 passed (template guard + batch2 export gate + route wiring/rendering/inventory, rate-limit coverage,
  CSRF, currency, sampling, bank rec, TWM, inventory, payroll, multi-sheet, catalog, state-doc tests); jest 71 passed;
  ruff clean; eslint + tsc clean; no new mypy errors; OpenAPI drift, route wiring and state-doc checks pass.

### Sprint 943: Trial balance subtotal rows no longer add to the totals (deferred item c21)
**Status:** IN REVIEW (branch sprint-943-tb-subtotal-rows). **Priority:** P2 (wrong totals with no warning). **Agents:** Executor, Critic.
Backend only, no migration, no response-schema change (`data_quality` is a free dict; OpenAPI drift check clean).
- [x] Rule (`shared/intake_utils.py`): a row whose identifier cells read "Subtotal" / "Sub-total" / "Sub total" [text] or
      "Total[s] <words>" ("Total Current Assets", "Total - Liabilities", "Total: Revenue"; grand-totals labels excluded),
      with no account number and a non-zero amount, is dropped only when its amounts equal the detail rows from a
      section start (top of file/sheet, a header or spacer row, a subtotal already dropped) to the row above it, within
      0.01 — gross first, then net when the subtotal shows one figure. Nested subtotals work; never on the label alone.
      `SubtotalDetector`: prefix sums + hash sets, O(1) per row.
- [x] Streaming auditor drops them before aggregation (state carries across chunks; same result at chunk sizes 1-7);
      multi-sheet per sheet; preflight applies the same rule (notes name the row) before the totals-row rule.
- [x] Disclosed: `data_quality.subtotal_rows_excluded` + `subtotal_rows` ([{label, debit, credit}], `sheet` on
      multi-sheet; first 200 named); multi-sheet now also reports `totals_rows_excluded`. PDF Data Intake Summary counts
      them in Rows Rejected / Skipped and reads "N subtotal rows were left out of the totals because each restates the
      sum of the detail rows above it: "Total Current Assets" $100,000.00 debit; ...".
- [x] Tests: `test_sprint943_subtotal_rows.py` (48); intake, preflight, pipeline, multi-sheet, export/PDF, totals-row and
      Sprint 884-938 suites (1,293) pass.
- [ ] Not caught (by design): c21 as written puts "Total Current Assets" after every account, so it restates no run
      directly above it and stays; suffix labels ("Current Assets Total") are not recognised.
- [ ] CEO merges; post-merge: upload a sectioned TB with subtotals → totals equal the detail, PDF names the rows.

### Sprint 945: Multi-Period follows the TB classifier (CEO 2026-12-13)
**Status:** IN REVIEW (branch `sprint-945-multi-period-classifier`). **Priority:** P2. **Agents:** Accounting Expert,
Executor, Critic, Guardian. Backend + frontend. Plan: [`reports/multi-period-classifier-plan-2026-12-13.md`](../reports/multi-period-classifier-plan-2026-12-13.md)
(was the Deferred Item "Multi-period comparison groups accounts by name keywords only", a Sprint 938 follow-up).
**CEO decisions 2026-12-13 (all three recommendations approved):**
1. An account typed differently in two periods is placed by the current period's type (the budget's when it is only in
   the budget), its prior balance in the same lead sheet, flagged "reclassified between periods" — comparatives on the
   current basis (IAS 1.41 / ASC 205). Never split across sheets.
2. Accounts the classifier leaves unknown go to lead sheet Z (Unclassified), as the statements do.
3. The TB tool's Account Type mappings apply to every period upload.
- [x] One code path: `assign_lead_sheet_following_classifier(name, category, subtype, override)` in
      `lead_sheet_mapping.py`; `group_by_lead_sheet(follow_classifier=True)` and multi-period's `_get_lead_sheet_info`
      both call it (Sprint 938 and lead-sheet tests unchanged).
- [x] `AccountMovement`: `prior_type`, `current_type`, `classification_changed`; summaries (two- and three-way):
      `reclassified_accounts` (first 200 names) + `reclassified_account_count`. Response schemas, memo input, OpenAPI
      snapshot; CSV: Prior Type / Current Type / Reclassified columns + a summary count; memo: scope line + one short
      paragraph listing the accounts. Budget-only lines placed by the budget's type and subtype.
- [x] Memo: procedure category from the movement's type / lead sheet (A → cash, M → COGS, unknown → general
      procedure); cash note only on lead sheet A. `_ACCOUNT_TYPE_KEYWORDS` / `_CASH_KEYWORDS` deleted.
- [x] Frontend: `extractAccounts` sends each account's `subtype` (from `account_subtypes`; backend `AccountEntry`
      gains `subtype`); `MappingProvider` moved up to the tools layout (a nested provider shares the outer one), and
      `usePeriodUploads` sends `accountTypeOverrides` with every period upload; the table tags "(reclassified between
      periods)" and the summary line counts them.
- [x] Tests: `backend/tests/test_sprint945_multi_period_follows_classifier.py` (unknown → Z, typed Deferred Revenue
      never L, non-current subtype → F, reclassified placed by current type + flagged + listed, closed → prior type,
      budget-only → budget type, parity with `group_by_lead_sheet(follow_classifier=True)`, memo cases); frontend
      subtype + overrides pass-through.
- [ ] CEO merges; post-merge on production: compare two TBs where one account changes type → one row, tagged, prior
      balance in the current sheet; an unmapped account shows under Z.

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

### Sprint 944: Multi-sheet files report duplicate account numbers (Sprint 937 follow-up)
**Status:** IN REVIEW (branch sprint-944-multisheet-duplicate-numbers). **Priority:** P2. **Agents:** Executor, Critic.
Backend only, no migration, no response-schema change (`data_quality` is a free dict; OpenAPI drift check clean).
- [x] One account-key state (`AccountKeyState`, `audit/streaming_auditor.py`) shared by every sheet's auditor in
      `audit_trial_balance_multi_sheet`: the same number + same name (case/spacing ignored) on several sheets is the
      same account, consolidated, not reported; a different name under a number, on one sheet or across sheets,
      is its own account ("1000 (2) — Rent Expense"), as Sprint 937 does for one sheet. Before, "1000 Cash" on one
      sheet and "1000 Rent Expense" on another were summed into one account named after the last sheet.
      `clear()` now lets go of the state instead of emptying it (it may be shared).
- [x] Disclosure: `data_quality.duplicate_accounts` / `duplicate_account_codes` as single-sheet, plus
      `duplicate_account_sheets` ({number: [{account, name, sheets}]}); reported when any sheet has an Account Name
      column (none: keys absent, PDF "Not checked"; a numbers-only sheet joins the number's first named account).
      PDF intake: `Yes: 1000 (2 names: "Cash" [sheet Entity A], "Rent Expense" [sheet Entity B]). Each name is
      analysed as a separate account`. Single-sheet output unchanged.
- [x] Tests: `test_sprint944_multisheet_duplicate_numbers.py` (13, incl. the real multi-sheet route). Sprint 937,
      multi-sheet, streaming auditor, diagnostic PDF/export, parse-concurrency and Sprint 9xx tests (964) pass locally.
- [ ] CEO merges; post-merge: a two-sheet workbook with 1000 Cash / 1000 Rent Expense → two accounts, PDF names the sheets.

### Sprint 946: Dependency updates (CEO 2026-12-13)
**Status:** IN REVIEW (branch sprint-946-dependency-updates). **Priority:** P2. **Agents:** Executor, Guardian, Critic.
Supersedes Dependabot #351 (gunicorn 27) — close it once this merges. Not in scope: stripe (Sprint 947), sentry-sdk 3,
pandas, pydantic, reportlab, eslint 10, typescript 7, framer-motion 15, jest-dom 8.
- [x] Backend pins: fastapi 0.162.0 → 0.168.0 (resolves starlette 1.10.0; fastapi needs `starlette>=1.6.0`),
      uvicorn[standard] 0.55.0 → 0.56.0, sqlalchemy 2.1.9 → 2.1.10, gunicorn 23.0.0 → 27.0.1. Floors: pypdf >=7.3.1,
      redis >=8.2.0. `opentelemetry-api>=1.45.3,<1.46.0` kept (fastapi 0.168 only needs >=1.44.0). requirements-dev.txt
      unchanged (all `>=` floors).
- [x] gunicorn 24–27 changelog read. Unaffected: eventlet removed (26.0) — we run `uvicorn.workers.UvicornWorker`; the
      HTTP-parsing strictness (25.3–27.0) is in gunicorn's own WSGI/ASGI workers — our requests are parsed by uvicorn
      (httptools/h11), gunicorn is only the process manager; every Dockerfile flag (`--bind --workers --worker-class
      --timeout --graceful-timeout --keep-alive --max-requests --max-requests-jitter --error-logfile --capture-output`)
      parses under 27.0.1's config parser; strict `forwarded_allow_ips` CIDR validation (24.1.1) — `FORWARDED_ALLOW_IPS`
      is not set on Render (default `127.0.0.1,::1`). New in 25.1: a control socket (`$HOME/.gunicorn/gunicorn.ctl`,
      mode 0600; failure only logs a warning) — left at default.
- [x] OpenAPI snapshot regenerated: fastapi 0.168 adds `"format": "binary"` to the 28 `UploadFile` request-body fields
      (alongside the existing `contentMediaType`). Request bodies only; `responseRequiredKeys.ts` regenerates unchanged.
- [x] Frontend: next 16.5.0 → 16.5.1, @sentry/nextjs 11.23.0 → 11.27.0, @typescript-eslint/eslint-plugin + parser
      8.74.0 → 8.75.0, @playwright/test 1.65.2 → 1.66.0, postcss 8.5.32 → 8.5.35 (dependency + override), @types/node
      22.20.7 → 22.20.8, @testing-library/user-event 14.6.14 → 14.6.15, lint-staged 17.6.3 → 17.7.0,
      eslint-import-resolver-typescript 4.4.5 → 4.4.6. recharts 3.11.3 and @types/react 19.3.3 were already current;
      eslint-config-next is not a dependency.
- [x] Verification (local, Windows, Python 3.12 / Node 22): backend `pytest tests/ -m "not slow"` 12,888 passed,
      8 skipped, 7 deselected; OpenAPI drift check clean after regeneration; `import main` OK; doc-consistency guard
      passed; `pip-audit -r requirements.txt` and gunicorn 27.0.1 alone: no known vulnerabilities. Frontend:
      `tsc --noEmit` clean, `npm run lint` 0 warnings, jest 258 suites / 2,356 tests passed, `npm run build` OK,
      `npm audit --omit=dev` 0 vulnerabilities. `check_state_docs.py` passed. gunicorn cannot run on Windows
      (fcntl); the Dockerfile CLI was parsed with 27.0.1's own config parser instead, and CI's Docker job runs
      `gunicorn --version` in the image.
- [ ] CEO merges; post-merge: Render deploy SHA == `main`, `/health/ready` healthy, the boot log shows gunicorn 27.0.1
      with 2 UvicornWorker workers; then close #351.

### Sprint 947: stripe 16 → 17 before Stripe live (planned)
- [ ] stripe 16 → 17 before Stripe live, tested in Stripe test mode (CEO 2026-12-13 — moved ahead of Stripe live,
      replaces the 'after Stripe live' hold on #350).
- Later: sentry-sdk 3 review (PII defaults), framer-motion 15, jest-dom 8; TypeScript 7 and eslint 10 wait on upstream.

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

### Sprint 922: Dashboard stat boxes open the page behind the number; two portfolio/TB small fixes
**Status:** MERGED 2026-12-10 (`9481b983`). **Priority:** P3 (usability, not a launch blocker). **When:** before
2026-12-11 only if a session has spare time after launch blockers; otherwise after the freeze (2026-12-22).
**Agents:** Executor, Designer. Frontend only, no backend or API change.
- [x] **1. Dashboard stat boxes are not links** (CEO, iPhone; same on desktop). `frontend/src/app/dashboard/page.tsx`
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
      **Done:** each box is a `StatLinkCard` (whole `theme-card` is a `next/link`, `min-h-[44px]`, sage hover/focus-visible ring + chevron, skeleton kept). Tests: `DashboardPage` "makes each stat box a link to the page behind its number", "still links a stat box whose count is 0".
- [x] **2. "New Workspace" on a client card opens the dialog with no client selected** (seen 2026-12-07, Sprint 918
      checks). Preselect that card's client. Test: open from a card → the client field holds that client.
      **Done:** root cause — the modal stays mounted, so `useState(defaultClientId)` only saw the first value (undefined); it now re-seeds the client each time it opens. Tests: `CreateEngagementModal` "preselects the client of the card it was opened from", "opens with no client selected when no defaultClientId is given".
- [x] **3. After a manual column mapping, the pre-mapping pre-flight panel stays above the results** (seen 2026-12-07:
      3 HIGH issues, "Debit: Not found", a second "Proceed to Full Analysis"). Clear or rerun pre-flight once the
      mapping is applied. Test: map columns by hand → only the post-mapping results show.
      **Done:** `handleColumnMappingConfirm` (`useTrialBalancePreflight`) now hides and resets the pre-flight report before rerunning with the mapping. Test: `useTrialBalancePreflight` "clears the stale pre-flight panel once a manual mapping is applied".
- [ ] CEO merges; post-merge on production: the checks named in each item.

### Sprint 871: Stripe dispute webhooks never find the customer (#273)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] Verified 2026-12-08 in the Stripe sandbox (local API + `stripe listen`): a disputed test payment on a Solo
      customer → `charge.dispute.created` 200 → subscription PAUSED, tier FREE, `DISPUTE_CREATED` recorded; dispute won →
      `charge.dispute.closed` 200 → ACTIVE, SOLO, `DISPUTE_RESOLVED_WON`. #273 closed.

### Sprint 895: Re-running a trial balance with new settings answered "duplicate"
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **After merge:** on production, upload a TB, move the materiality slider → results update (no error); upload
      the identical file again → the new message and button.

### Sprint 873: Coverage observations listed as "Material Risks"
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] **After merge:** the TB PDF shows "Materiality Coverage Analysis" (production, 2026-12-11, the Sprint 925 check
      file). The figures around it were wrong — fixed in Sprint 927. Screen half not separately checked.

### Sprint 874: Every reload signs production users out — the CSRF rule on /auth/refresh cannot be satisfied
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] Done: the computer check passed 2026-12-06 and the iPhone Safari A1 check passed 2026-12-07 (after Sprint 919).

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

### Sprint 925: Small backend fixes — UTF-16 text uploads, Idempotency-Key in CORS
**Status:** MERGED 2026-12-10 (`db32bab5`). **Priority:** P3 (launch review quick wins QE-6, QP-12). **Agents:** Executor, Critic.
Branch `sprint-925-backend-small-fixes`. Backend only, no migration, no frontend change.
- [x] **QE-6 — UTF-16 text files.** Excel "Unicode Text" (UTF-16 with a byte-order mark) was refused by the upload
      sniff (NUL bytes) or, past it, read as Latin-1 with a NUL after every header character. New
      `shared/text_encoding.py`: a UTF-16/32 byte-order mark decides the encoding; files without one keep UTF-8 →
      Latin-1. Used by the CSV/TSV/TXT parsers, delimiter detection, the text sniff (`upload_pipeline.py`) and the raw
      row count (`intake_utils.py`). Test: `test_sprint925_utf16_text_uploads.py` (13 of 20 fail on the old code).
- [x] **QP-12 — `Idempotency-Key` in CORS `allow_headers`** (`main.py`); the frontend sends it on retried mutations.
      Test: `test_sprint925_cors_idempotency_key.py` (the preflight test fails on the old code; an unlisted header is
      still refused).
- [x] **Sprint 875 leftover (re-entering the current password has no attempt limit): already done by Sprint 914**
      (#385, live): `auth.verify_reauth_password` puts email change, password change and account delete under the
      sign-in lockout (5 wrong → locked), tested in `test_sprint_914_auth_leftovers.py`. No code here; the Sprint 875
      note is stale (tidied in the records PR).
- [x] Post-merge on production — **PASS 2026-12-11 (CEO):** a UTF-16 "Unicode Text" TB (19 accounts) read with 100%
      column confidence and Balanced at $340,900.00. The live CORS preflight lists `Idempotency-Key` (checked 2026-12-10).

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

### Sprint 926: Post-checkout confirmation email (launch review QP-9)
**Status:** MERGED 2026-12-10 (`d60cdd64`). **Priority:** P2 (auto-renewal acknowledgment; reassures the buyer).
**Agents:** Executor, Compliance, Critic. Branch `sprint-926-checkout-email`. Backend only, no migration.
- [x] `checkout.session.completed` queues one email per subscription (`billing/webhook_handler.py`): plan, price,
      trial end and first charge (or, without a trial, the next charge), "renews automatically every month/year until
      you cancel", "You can cancel at any time in Settings → Billing" (+ "Cancel before <trial end> and you won't be
      charged"), and the guarantee in the checkout page's words from Terms §8.3. Amounts and dates come from the
      Stripe subscription; "less your promo discount" when a coupon applies (as the checkout page says). Template:
      `send_subscription_confirmation_email` (existing Resend dunning layout, Oat & Obsidian).
- [x] **Idempotent:** a `confirmation-email:<subscription id>` row in `processed_webhook_events` (unique key) is
      written in the webhook's transaction, and the email is sent only after that commit (`webhook_service.py`
      post-commit actions). Retries, duplicate deliveries, replays and failed-then-retried events send nothing more;
      a failed send is logged (Sentry) and not retried — at most one email.
- [x] Dates are US Pacific dates: Stripe Checkout shows the buyer's local date, and UTC read a day late for an
      evening checkout (seen in the sandbox: Stripe said December 15, UTC said December 16).
- [x] Tests: `test_sprint926_checkout_confirmation_email.py` (14; 7 fail on the old handler) — one email,
      redelivery, second event, failed event + retry, failed commit, paid + promo, annual, incomplete, provider failure,
      evening date; wording pinned to the checkout page and Terms §8.2/8.3.
- [x] **Sandbox, 2026-12-08 (local API, `stripe listen`, `RESEND_API_KEY` empty so nothing was sent):** two Solo
      monthly checkouts with the 4242 test card → 5 webhooks 200 each → marker row written, log "confirmation email
      dispatched … (Email sending skipped (not configured).)"; `stripe events resend` of the checkout event → 200, no
      second dispatch; rendered email for the real subscription says "ends December 15, 2026" as Stripe Checkout did.
      Both sandbox subscriptions canceled afterwards.
- [ ] CEO merges; at the Phase 4.1 live checkout: the confirmation email arrives once, with the right date and price.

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

