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
> - [2026-12-16] (this PR): `/health/live` and `/health/ready` answer HEAD as well as GET: UptimeRobot's free plan (the homepage + API monitors replacing Sentry uptime O-12, CEO 2026-12-16) sends HEAD and got 405 (routes/health.py, tests/test_health_api.py).
> - [2026-12-16] (this PR): CI, the backup and restore-drill workflows and the backend Dockerfile pull `postgres`/`python` from AWS's mirror of the official images (`public.ecr.aws/docker/library`, same digests): Docker Hub's 429s on shared runner IPs failed main CI on `8d1b8c1e`, #460's first run and the 2026-12-16 20:18 backup (#463). Branch protection: "Backend Tests (Python 3.11)" replaced by "Backend Docker Image Boots" (CEO OK; O-14). (ci.yml, backup-restore-drill.yml, scripts/pg_backup.py, backend/Dockerfile, actions-pin-registry.md)
> - [2026-12-15] (this PR): records — Sprints 962–968 (E2 app look) merged as #458 (`241cf017`) and live on the CEO's OK; plan + 967–968 archived to `archive/sprints-962-966-details.md`; Digital Excellence Council report `reports/council-audit-2026-12-15.md`.
> - [2026-12-15] `fe801265` (#458): E2 review fixes — PDF export button and formula tooltip contrast (Codex), flagged-accounts alt text says four (FinancialStatementsPreview.tsx, MetricCard.tsx, marketing-images.ts).
> - [2026-12-15] (branch app-annual-report-look): Sprints 962–967 built, 968 checks done; PR open for the CEO preview.
> - [2026-12-15] (branch app-annual-report-look): plan for the app in the Annual Report look (Sprints 962–968, CEO picked E2); Sprints 956–960 archived to `archive/sprints-956-960-details.md`; #457 (Sprint 961 AR as-of date) merged as `0d29903e`.
> - [2026-12-15] (this PR): records — Sprints 950–955 (Product Stage marketing site) merged as #453 and live on the CEO's OK.
> - [2026-12-14] (branch site-redesign-product-stage): plan for the Product Stage marketing redesign, Sprints 950–955.
> - [2026-12-14] #452: demo video parked (CEO) — Sprint 949 and ceo-actions point at the plan and review document.
> - [2026-12-14] #451: records — Sprints 939–946 and 948 merged, archived to `archive/sprints-939-948-details.md`; Sprint 949 planned (demo-video readiness); demo plan report added; #351 closed (superseded by #442).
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
> - **Pre-Stripe polish queue (CEO 2026-12-12) — 940, 941, 942 merged 2026-12-13/14:** Sprint 940 (each tool's main button stands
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
> **Post-merge checks still open (CEO, signed in on production):** ~~Sprint 924~~ (all passed 2026-12-19; archived to
> `tasks/archive/sprints-924-976-978-details.md` with Sprints 976 and 978); Sprint 922 (the
> checks under the sprint); Sprint 895 (materiality slider re-run; identical re-upload → the new message and button).
> Sprints 934–938 archived to `tasks/archive/sprints-934-938-details.md`.
> Sprints 939–946 and 948 archived to `tasks/archive/sprints-939-948-details.md` (all merged 2026-12-13/14; `main` at
> `47d39461`). Their post-merge checks, all optional spot checks on production: 940 (Multi-Period button before and
> after both files), 943 (sectioned TB with subtotals → totals equal the detail, PDF names the rows), 944 (two-sheet
> workbook with 1000 Cash / 1000 Rent Expense → two accounts), 945 (two TBs where one account changes type → one row,
> tagged; an unmapped account under Z). 946: verified 2026-12-14 — Render live on `47d39461`, "Starting gunicorn 27.0.1" + 2 workers in the boot log, `/health/ready` healthy; PR 351 closed.

### The app in the "Annual Report" look (Sprints 962–968) — MERGED 2026-12-15 (#458, `241cf017`, live)
> Plan, E2 rules and Sprints 967–968 archived to [`archive/sprints-962-966-details.md`](archive/sprints-962-966-details.md)
> (962–966 were already there). CEO OK after the Vercel preview; Vercel production on the merge commit.

> Sprints 956–960 (tool reference guides and step cards) archived to `tasks/archive/sprints-956-960-details.md` —
> merged 2026-12-15 (`fd417e89`, #456) and live. Sprint 961 below holds what the guide review found.

### Council 2026-12-15 follow-up (Sprints 969–975) — COMPLETE 2026-12-17, all merged and live
> Details archived to [`archive/sprints-969-975-details.md`](archive/sprints-969-975-details.md). Report:
> [`reports/council-audit-2026-12-15.md`](../reports/council-audit-2026-12-15.md). Decisions doc (all 23 items approved):
> https://claude.ai/artifact/XkKnMhaSWeNVCCEssohZ6p

Later (P3): A-02, A-03 (or disclose in 972), A-05, A-08, C-05, C-06, C-09, G-04, G-06, D-8, D-10, O-15, O-16, L-2 remainder; C-04 held by the freeze.
CEO go-to-market (not sprints): M-1 pipeline + M-2 practitioner sessions (Sprint 781 / SC-4), M-3 pick cookieless analytics, M-4 Stripe live keys, founder bio check.

### Sprint 961: Issues the guide review found (pre-existing; not in the guides PR)
**Status:** IN PROGRESS — first item MERGED 2026-12-15 (`0d29903e`, #457); the rest done in **Sprint 977** (branch
`sprint-977-guide-alignment`, CEO go-ahead 2026-12-17; wording awaits CEO approval before merge). **Agents:** Executor, Critic. **Priority:** P1 for the first item (a live failure), P3 for the rest.
- [x] **AR aging with a sub-ledger fails from the page** — `routes/ar_aging.py` returns 400 without `as_of_date` when a
      sub-ledger is sent; `hooks/useARAging.ts` never sent one. Fixed on branch `ar-aging-as-of-date`: a "Run details"
      box on the AR page — as-of date (required with a sub-ledger; Run disabled until set) plus optional prior DSO,
      beginning AR and collections, which the route already accepted (AR-09 / AR-10 can now run). AR guide updated.
      Tests: `ARAgingRunInputs.test.tsx` (3). Merged on the CEO's OK (#457, `0d29903e`).
- [x] Inputs no page asked for. **Revenue (Sprint 977):** the route already took `prior_period_total`,
      `period_start`, `period_end`; the page now has an optional "Run details" box (prior-period revenue, period start,
      period end) and `useRevenueTesting` sends them — RT-07 can run from the page. Guide notes updated.
      **Payroll:** the route takes no HR master file, so the PR-T9 methodology now says those three checks do not run.
- [x] SoD page card: the score bands were right; the card left out the floor (any high-severity conflict → High,
      Sprint 833). Added: "Any high-severity conflict makes the user high, whatever the score."
- [x] FA-T11 methodology note now says elapsed time is measured from acquisition and under the half-year convention,
      closer kept; mid-quarter / mid-month not modelled. "Impairment" dropped from the registry summary and dashboard
      line (no impairment test; the FA guide already said so). Catalog regenerated.
- [x] `lib/citations.ts`: entries for PCAOB AS 1105 / 2305 / 2310 / 2501 and ASC 330 / 360 / 740 / 810 (PCAOB links
      checked 200; FASB links follow the ASC 230/606 pattern). `getCitation('AS nnnn')` resolves the `PCAOB AS nnnn`
      key, so AS 2401 and AS 2315 in the guides link too. Still no entry (guides show the name): ISA 320/330/450/265/
      570/600, IFRS 10, IRC / IRS forms, COSO, SOC 1, AICPA guide.
- [x] Bank rec: the code flags items **at or above overall materiality**; the memo said "exceeding performance
      materiality" → now "at or above overall materiality" (methodology and guide already right).
- Tests: `revenueFormFields.test.ts` (citations + form fields), 2 new cases in `RevenueTestingPage.test.tsx`.

> Sprints 950–955 (marketing site in the Product Stage look) archived to `tasks/archive/sprints-950-955-details.md` —
> merged 2026-12-15 (`f2a22a65`, #453) and live on the CEO's OK. Borrow slots (Sources bar, Trust tiles, Approach track,
> sign-off block, light legal page) remain available as follow-up PRs.

### Sprint 979: A materiality default no longer starts the TB audit when a file is picked (P3)
**Status:** COMPLETE — merged 2026-12-19 (#476, `c2e54c5d`), live on Vercel. **Agents:** Executor, Critic. Frontend only. Found 2026-12-08 (note kept under
Sprint 924 by #475).
- [x] `useTrialBalanceUpload.ts`: the debounced recalculation re-runs a file only after a run of that file exists
      (`lastRunRef.current?.file === selectedFile`). Before, the effect returned early while no file was picked, so its
      previous threshold stayed at 500; a firm default (`default_materiality`) or engagement performance materiality
      applied before the pick then read as a change, and `runAudit` started 300 ms after the pick, racing pre-flight.
      Chosen over "record the threshold in the early return" because that leaves two cases open: a default that
      arrives after the pick, and a slider move before the first run.
- [x] Test `useTrialBalanceUploadDefaultRace.test.ts` (5): firm default + pick → no upload; engagement PM + pick → no
      upload; slider before the first run → no upload; slider after a run → one re-run at 300 ms with the new
      threshold; a new file does not re-run on the old file's run. 4 of 5 fail with the fix reverted.
- [x] tsc, eslint, jest 2,588/2,588, `npm run build`; full backend suite.
- [ ] After merge (production, optional): with a firm default set, pick a TB → only pre-flight runs (Network: one
      `/audit/preflight`, no `/audit/trial-balance` until "Proceed").

### Sprint 980: Export filenames drop the uploaded file's extension (Sprint 949 item, P3)
**Status:** COMPLETE — merged 2026-12-19 (#477, `dfd7373e`). **Agents:** Executor, Critic. Backend only, no migration.
- [x] `shared/filenames.safe_download_filename` removes one trailing upload extension (every extension in
      `file_formats.FORMAT_PROFILES`, any case) before building the name: `sample_tb_demo.xlsx` →
      `sample_tb_demo_Diagnostic_<timestamp>.pdf` (was `sample_tb_demo.xlsx_Diagnostic_…`). Every export that names
      itself after the upload goes through this function (`export/transport.py`, memo PDFs, CSV exports, bank rec).
      Other dots are kept (`tb.v2.final.xlsx` → `tb.v2.final_…`); a name without an upload extension is unchanged.
- [x] Test `test_sprint980_download_filename_extension.py` (9; 7 fail on the old code); the 61 injection tests pass.
- [x] Full backend suite 13,291 passed; tsc, eslint, jest 2,583, build.
- [ ] After merge (production, optional): download a TB diagnostic PDF → the name has no `.xlsx_`/`.csv_`.

### Sprint 897: Launch operations (council 2026-11-25, Scout)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] **CEO on Render:** health-check path `/health/live` — done 2026-12-05. No second
      instance until the load test below (CEO 2026-11-30).
      **Done 2026-11-30:** `WEB_CONCURRENCY=2` set on the service (was overriding the image default); the redeploy
      boots two workers (`Booting worker` ×2, log 23:47 UTC).
- [x] Load test: two parallel 100 MB uploads against the 2-worker, 2-parse-slot setting (O-2 follow-up). **Run
      2026-12-18 01:59–02:12 UTC (Sprint 977)** from the CEO's signed-in browser: two different synthetic TBs, 96.9 MiB /
      99,000 rows each, pre-flight then full analysis in both tabs at once. **All four requests 200, no restart, one
      instance.** Pre-flight 38–42 s each; full TB 100 s each in parallel (48 s alone). Peak memory 1.73 GB of 2.0 GB
      (87%); CPU at the 1.0 limit; `/health/live` 3 ms → 60–95 ms during the runs, never failed.
      **Findings:** (1) memory is not returned after a big run — baseline 465 MB → 1.02 GB → 1.71 GB and held, so a
      worker that has parsed a 100 MB file starts the next one ~600 MB higher; a third parallel pair could hit 2 GB.
      Workers recycle only every ~1,000 requests. (2) 100 s in parallel is close to the 120 s `GUNICORN_TIMEOUT`.
      **Sprint 978 (CEO OK 2026-12-18; done, re-run passed — see Sprint 978):** `MALLOC_ARENA_MAX=2` on the service and a
      `malloc_trim(0)` after each parse slot is released; re-run this test. Keep one instance until then.
      Note: the duplicate-run guard refused the first attempt's second tab (identical bytes) — use different files.
- [ ] O-3 (CEO 2026-11-30: yes, a free keyword monitor): external monitor on `/health/ready` with a body match on
      `"status":"healthy"` (CEO: account); Sentry 5xx alert.
- [ ] O-5 (CEO 2026-11-30: no paid Key Value): move impersonation revocations into Postgres — after the freeze.

### Sprint 947: stripe 16 → 17 before Stripe live (planned)
- [ ] stripe 16 → 17 before Stripe live, tested in Stripe test mode (CEO 2026-12-13 — moved ahead of Stripe live,
      replaces the 'after Stripe live' hold on #350).
- Later: sentry-sdk 3 review (PII defaults) → Sprint 989 (PR #486), framer-motion 15, jest-dom 8; TypeScript 7 and eslint 10 wait on upstream.

### Sprint 949: Demo-video readiness — what the recording will show (PARKED — CEO 2026-12-14)
**Status:** PARKED until the app is closer to launch-ready (the video waits; review document https://claude.ai/artifact/EY2DWggPxfTuTgQNHQ2WxZ). The four fixes below are worth doing for users anyway. **Priority:** P2 (blocks the demo video; the CEO reviews the plan first). **Agents:** Designer,
Accounting Expert, Executor, Critic. Plan: [`reports/demo-video-storyboard-2026-12-13.md`](../reports/demo-video-storyboard-2026-12-13.md)
(the CEO's review document has the frames, scripts and page spec). Found while capturing frames from a local build with
the Northwind Supply sample file, 2026-12-13.
- [ ] Each finding shows the rule it applies, the threshold and its source (or "Paciolus convention"), and opens to
      show the detail. Today no finding does, which the About page's "every test names the rule it applies" promises.
- [x] Lead-sheet cards: colour by section (not grey), amounts not truncated, expanded lists not clipped.
      → Sprint 982 (PR #487).
- [x] Financial statements on the light theme: Balance Sheet and Cash Flow text is near-invisible; Income Statement
      subtotals are faint. Contrast to AA. Done in Sprint 981.
- [x] Engagement details (client, prepared by, reviewer) reach the PDF cover (today "—"). (The PDF filename half —
      `sample_tb_demo.xlsx_Diagnostic_….pdf` — is fixed in Sprint 980.) → Sprint 983 (PR #483)
- Smaller: results render inside the dashed drop-zone border; drop zone copy lists "CSV, TSV, TXT, or Excel" (ten
  formats are accepted); PDF page 6 nearly empty; an identical re-upload within 5 minutes is refused (Sprint 895
  message — fine for users, a nuisance while recording).
- Measured: analysis of the sample file takes about 2 s on a local build, so "moments later" in the scripts can stay.

### Sprint 982: Lead-sheet cards readable (Sprint 949 item, P2)
**Status:** PR OPEN #487 — awaiting CEO review (2026-12-19). **Agents:** Designer, Executor. **Priority:** P2. Frontend
only. Closes the Sprint 949 lead-sheet item (found with the Northwind Supply sample file).
- [x] Colour by section: new `leadSheetSections.ts` maps the backend's category text ("Current Assets", "Cost of
      Sales", …) to a section. Balance-sheet sections get a solid letter badge and matching top rule (assets sage-700,
      liabilities clay-700, equity obsidian-800, oatmeal-50 text); income-statement sections an outlined badge in the
      same hues (revenue sage, expenses clay, text via `theme-success-text` / `theme-error-text`); Other/Unclassified
      neutral (`border-theme-hover`, `content-secondary`). Oat & Obsidian tokens only; design-token lint passes.
- [x] Amounts in full: the card totals were abbreviated (`$1.2M`); now `$12,345,678.90`, `font-mono tabular-nums`, one
      row each (label left, amount right; a long amount wraps under its label, never cut). Card no longer
      `overflow-hidden`; framer `layout` dropped (it scaled the card while the list opened).
- [x] Expanded list not clipped: removed the `max-h-64` scroll box; the list grows with its accounts. Account names
      wrap instead of `truncate max-w-[200px]`; amount cells don't wrap. Header has `aria-expanded`.
- [x] Section filter fixed in passing: it compared the category to `'asset'` / `'liability'` / `'expense'` exactly, so
      those three filters showed nothing for any upload. Now filters by the same section mapping.
- [x] Test `LeadSheetCard.test.tsx` (21; 7 fail on the old components). Checked visually on a local dev build with a
      temporary preview page (not committed): colours, full amounts, 24-account list fully shown.
- After merge: open the TB tool with the sample file on paciolus.com, check the cards and expand one long sheet.

### Sprint 981: Financial statements readable on the light theme (Sprint 949 item, P2)
**Status:** COMPLETE — merged 2026-12-19 (#478, `736c363e`), live on Vercel; production check passed. **Agents:**
Designer, Executor. Frontend only. Closes the Sprint 949 light-theme contrast item.
- [x] `StatementTable.tsx` and `CashFlowTable.tsx` sit on a theme-aware card (`bg-surface-card`) but used fixed
      dark-theme text (`oatmeal-100/200/300`, headers `oatmeal-500/600`) and `obsidian-500/600` rules. Now the theme's
      tokens: totals and subtotals `content-primary`, line items `content-secondary`, headers and lead-sheet refs
      `content-tertiary`, rules `border-theme` / `border-theme-hover`. Same classes the rest of the app uses on both
      themes; no generic Tailwind colours.
- [x] Each amount cell has one text colour: a negative line item carried both `text-oatmeal-300` and `text-clay-700`
      (CSS order decided). Negatives and the UNRECONCILED badge use `text-theme-error-text`, as the preview's other
      error text does.
- [x] Test `FinancialStatementsThemeColors.test.tsx` (3; all fail on the old components).
- [x] tsc, eslint, jest 2,586/2,586, `npm run build`; full backend suite 13,282 passed.
- [x] After merge (production): a TB run → Financial Statements preview → Balance Sheet, Income Statement and Cash
      Flow readable on the light theme (subtotals not faint). **PASS 2026-12-19** (session, `tests/qa/paciolus_test_tb_fy2025.csv`).

### Sprint 983: Engagement details reach the PDF cover (Sprint 949 item, P2)
**Status:** PR OPEN #483 — awaiting CEO review (2026-12-19). **Agents:** Executor, Critic. **Priority:** P2. Backend +
frontend, no migration.
- [x] Cause: the TB page kept the Engagement Details panel in page state and never sent it. `AuditResultInput`
      declared only `prepared_by`/`reviewed_by`, so even a sent client name would have been dropped; the cover read "—".
- [x] TB Diagnostic Summary (`/export/pdf`): `AuditResultInput` gains `client_name`, `fiscal_year_end`,
      `engagement_period` (max 200 each) and `report_status` (`Draft`|`Final`); `prepared_by`/`reviewed_by` capped at
      200. `generate_audit_report` puts them on the cover. The signoff block still needs `include_signoff` (unchanged).
- [x] Same gap on the other TB-page PDFs, fixed: financial statements PDF (`entity_name`, `period_end`, `prepared_by`,
      `reviewed_by`, new `report_status`; cover printed "—" for preparer/reviewer and "Financial Statements" as the
      client when blank — now "—"); pre-flight, population profile, expense category and accrual completeness memos
      (requests now carry client/FYE/period/preparer/reviewer; their covers now print preparer and reviewer, as the
      testing memos already do).
- [x] Frontend: `utils/engagementCoverFields.ts` maps the panel to each request (trimmed, blanks left out → "—");
      `DownloadReportButton`, `FinancialStatementsPreview`, `useTrialBalanceExports` (via `useTrialBalanceAudit`)
      send them. Panel inputs get `maxLength=200`.
- [x] Not changed: `/export/excel` has no caller on the TB page. Memo covers still always read "Status: Draft" — the
      memo request model has no status field (adding one touches all 18 memo generators; left for a follow-up).
- [x] Tests: `test_sprint983_pdf_cover_details.py` (24; cover text read back with pypdf: TB PDF incl. a route round
      trip, FS PDF, the four memos, 200-char caps, status values) and `EngagementCoverFields.test.tsx` (8; request
      bodies, blanks left out, `maxLength`). Re-recorded, cover-only changes: `memo_render_snapshot.json` (5 cases ×
      2 brandings, page 1 now prints preparer/reviewer) and sprint819 `route_export_pipeline` (FS cover "Client —").
- [x] Backend: the new file + 25 PDF/memo/export test files (915 passed) + 28 files touching these models or the
      sprint819 snapshots (689 passed); ruff. Frontend: tsc, eslint, jest 2,599/2,599 (269 suites), `npm run build`.
- [ ] After merge (production, optional): fill Engagement Details on the TB page, run a TB, download the Diagnostic
      Summary PDF → the cover shows the client, FYE, period, preparer, reviewer and status entered.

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
      → Sprint 986 (PR #482)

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

### Sprint 986: No blocking database work on the event loop (council 2026-11-25 C-04)
**Status:** PR OPEN #482 — awaiting CEO review (2026-12-19). **Agents:** Executor, Guardian (a session is never
shared across threads), Critic (no behaviour change). **Priority:** P2 (performance; CEO lifted the hold).
Finishes Sprint 890 (15E): same pattern — `session_scope: SessionScope = Depends(get_session_scope)` and each
database unit a synchronous function with its own session, run through `asyncio.to_thread`.
- [x] `POST /audit/trial-balance` (`routes/audit_pipeline.py`): format gate + dedup reservation one unit; materiality
      lookup; currency conversion + run recording in the analysis thread (session opened after the engine); failure
      recording and the C-08 dedup release in the thread pool.
- [x] `ar_aging`, `bank_reconciliation`, `three_way_match`, `sampling` (design + evaluate): tier/quota gate and run
      recording (success and failure) off the loop. `audit_flux`: gates + materiality one unit; recording + ISA 520
      expectation proposals one unit. `currency` upload: tier gate and rate-table save.
- [x] Found by the sweep (same pattern, fixed): `POST /audit/inspect-workbook` and `POST /audit/preview-pdf` ran the
      format gate (an entitlement read) on the loop. No other `async def` in the backend does session work; the only
      exception is `main.lifespan` startup cleanup (runs before serving; allow-listed in the guard).
- [x] `shared/tool_run_recorder.record_failed_run(session_scope, …)` for the error paths.
- [x] Tests `test_sprint_986_no_sync_db_in_async.py` (17): AST guard over every backend `async def` (no `Session`
      parameter, no `session_scope()`/`SessionLocal()`/`get_db()` call, no `db.*` call or `db` argument in its own
      body; allow-list checked for staleness; self-test of the guard), plus event-loop probes for each route's gate,
      the TB/flux recording, the TB materiality lookup and the rate-table save. All 15 probes + guard fail on `main`.
- [ ] Not changed, for the CEO: `POST /audit/sampling/design` answers **500** when the population has fewer than 5
      non-zero items (the `insufficient_population` result fails `SamplingDesignResponse`). Pre-existing on `main`;
      a separate fix.
- [ ] After merge (production): one TB run (with a re-run of the same file → 409, then `force_resubmit`) and one
      testing-tool run complete as before; Sentry shows no new errors on these routes.

### Sprint 871: Stripe dispute webhooks never find the customer (#273)
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [x] Verified 2026-12-08 in the Stripe sandbox (local API + `stripe listen`): a disputed test payment on a Solo
      customer → `charge.dispute.created` 200 → subscription PAUSED, tier FREE, `DISPUTE_CREATED` recorded; dispute won →
      `charge.dispute.closed` 200 → ACTIVE, SOLO, `DISPUTE_RESOLVED_WON`. #273 closed.

### Sprint 989: sentry-sdk 2 → 3 with the PII defaults reviewed (supersedes Dependabot #444)
**Status:** PR OPEN #486 — awaiting CEO review (2026-12-19). **Agents:** Guardian (no new PII), Executor.
**Priority:** P2 (#444 alone would crash the backend at startup: 3.x rejects four of our `init` options).
- [x] `sentry-sdk==3.1.0` (cherry-picked #444; `[fastapi]` extra dropped — 3.x has no per-integration extras).
- [x] `shared/sentry_scrubber.py`: `send_default_pii` / `include_local_variables` / `include_source_context` →
      `data_collection` with **every** category set explicitly (no user/IP, cookies off, headers allow-listed to the
      five safe ones, no bodies, no query strings, no SQL params, no frame locals or source lines, GraphQL/GenAI/MCP
      off); `attach_stacktrace=False` (3.x default flipped to True); `max_request_body_size="never"`; Sentry Logs
      dropped (`before_send_log`). `before_send` also drops `request.env` and `user`.
- [x] `before_send_transaction` → `before_send_span` (3.x sends spans): strips query strings, client address,
      `user.*`, cookie attributes and non-allow-listed header attributes.
- [x] Logging integration is no longer on by default in 3.x: `sentry_integrations()` adds it back for ERROR
      events only (`level=None` = no Sentry Logs, no breadcrumbs), so logged errors still reach Sentry as before.
- [x] `shared/memory_budget.py`: `push_scope` (removed in 3.x) → `new_scope`.
- [x] Tests: `test_sprint_989_sentry_pii_defaults.py` (5) — resolved options keep PII off; every `data_collection`
      category named; 2.x-equivalent options; logging integration events-only; a real FastAPI request with cookie,
      auth, IP, X-Forwarded-For, referer, query string and JSON body → none of it in the captured envelopes, and the
      error + ERROR log still arrive. Updated: `test_sentry_integration.py`, `test_memo_memory_budget.py`,
      `test_sprint_879_log_redaction.py`. Docs: SDK version/PII lines in two internal docs.
- [ ] After merge (production): Render deploy live with the merge SHA (a bad option would fail startup); check the
      next real error event in Sentry — exception type kept, message
      `[redacted]`, no user/IP/cookies; performance view shows spans (3.x streams spans instead of transactions,
      so dashboards built on transaction names may need a look).

### Sprint 895: Re-running a trial balance with new settings answered "duplicate"
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] **After merge:** on production, upload a TB, move the materiality slider → results update (no error); upload
      the identical file again → the new message and button.

### Sprint 990: framer-motion 14 → 15
**Status:** PR OPEN #488 — awaiting CEO review (2026-12-19). Supersedes Dependabot #449 (not closed). **Agents:**
Executor, Guardian. **Priority:** P3 (dependency currency; the Sprint 947 "later" list).
- [x] Cherry-picked #449 (`661e6274`, `git cherry-pick -x`): framer-motion 14.14.0 → 15.0.2, motion-dom 15.0.2,
      motion-utils 15.0.0. Lockfile from Dependabot, not regenerated; `npm ci` clean.
- [x] v15 breaking changes checked against our code: SVG values written as styles / `pathSpacing` default (no
      `motion.<svg>` elements, no `pathOffset`/`pathSpacing`); `layout`/`drag` now load on demand (22 files use
      `layout`, none use `drag`; the lazy chunks are bundled and load from `'self'`, allowed by the
      `'strict-dynamic'` CSP); exiting elements get `inert`; `opacity: 0` mounts as `0.001`. No code change needed.
- [x] Jest framer mocks unchanged; full jest, build, lint and `tsc` pass. Production build served locally: home
      page animates, no console errors.
- After merge: on paciolus.com check an animated page (home, TB tool results) for console/CSP errors and that
      layout animations (e.g. expanding cards) still run.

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

- [ ] → Sprint 987 (PR #480). One Alembic migration dropping the 26 `primary_key=True, index=True` duplicate indexes and
      the single-column indexes covered by composites (`ToolActivity.user_id`, `TeamActivityLog.organization_id`).
      Mind Sprint 741c/797 chain-vs-ORM guards.
- [ ] Convert `RequestId`, `SecurityHeaders`, `Impersonation` middleware from `BaseHTTPMiddleware`
      to pure ASGI — **benchmark first**; impact unmeasured.

### Sprint 987: Drop duplicate indexes (Sprint 821 item 1)
**Status:** PR OPEN #480 — awaiting CEO review (2026-12-19). **Agents:** Executor, Guardian, Critic. **Priority:** P3
(write cost and disk; no behaviour change). Backend + one Alembic migration (`b987c4d2e1f0`, runs on production at deploy).
- [x] Re-count against the chain at head (`a920c7e1d5b3`): **28** (not 26) `primary_key=True, index=True` columns, each
      a non-unique `ix_<table>_id` beside the primary key's own unique index; all 28 exist in the baseline.
- [x] **10** (not 2) single-column indexes whose column leads a composite index or unique constraint on the same table:
      `ix_tool_activities_user_id`, `ix_team_activity_logs_organization_id`, plus `analytical_expectations`,
      `follow_up_items`, `tool_runs`, `uncorrected_misstatements` (`engagement_id`), `follow_up_item_comments`
      (`follow_up_item_id`), `dunning_episodes` (`subscription_id`), `promo_redemptions` and `tool_sessions` (`user_id`,
      covered by their unique constraints). Every one is a foreign key; each keeps its covering composite, so no foreign
      key loses its index (asserted by a test).
- [x] `index=True` removed in 13 model files; migration drops the 38 (`DROP INDEX IF EXISTS`, one transaction,
      `SET LOCAL lock_timeout = '5s'` on PostgreSQL). No `CONCURRENTLY` (no precedent; cannot run in env.py's
      transaction; tables are small). Downgrade recreates all 38 with the baseline's names.
- [x] Found while adding an index-parity guard: the models declare `ix_analytical_expectations_archived_at` and
      `ix_uncorrected_misstatements_archived_at` (`SoftDeleteMixin`) and the chain never built them, so production lacks
      both. The migration creates them (additive); downgrade drops them.
- [x] Test `test_sprint_987_duplicate_indexes.py` (7): no PK double index and no composite-prefix duplicate in the models;
      each covering composite still exists; **chain-vs-ORM index parity** on SQLite (Sprint 737/797 guards compare
      tables, columns and FKs only); up → down → up on SQLite; the same on PostgreSQL (`backend-tests-postgres` job only;
      no local PostgreSQL). The prefix and parity tests fail with one `index=True` put back.
- [x] Guards: `test_alembic_models_parity.py`, `test_migration_baseline_sprint_901.py`, `test_destructive_migration_guard.py`,
      `test_model_registry.py` pass; 32 model/route test files touching the changed tables: 635 passed.
- [ ] Before merge: if Sprint 988 (impersonation revocations, also a migration off `a920c7e1d5b3`) merges first,
      re-point this revision's `down_revision` to 988's revision (or add a merge revision).
- [ ] After merge (production): Render deploy log shows `Running upgrade a920c7e1d5b3 -> b987c4d2e1f0` (or from 988's
      revision); `/health/ready` 200; Render live SHA = the merge commit.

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

