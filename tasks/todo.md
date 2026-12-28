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
> - [2026-12-22] (this PR): pre-launch prompt queue added: `tasks/prelaunch/` (26 prompts, manifest, runner, batch script), `/prelaunch-setup` and `/prelaunch-next` skills, queue registered in Active Phase; order 1 recorded done via PR #501 (tasks/prelaunch/, .claude/skills/prelaunch-*, tasks/todo.md).
> - [2026-12-22] (this PR): es-toolkit 1.45.1 -> 1.54.0 (lockfile only, via recharts) for GHSA-mc5p-3gj7-h877 (template injection, high); blocked every PR's npm audit from 2026-12-22 (frontend/package-lock.json).
> - [2026-12-22] (this PR): pip-audit exception for pillow CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 (moderate; no fixed release): ImageMath only, which nothing here calls, and the logo route rejects TIFF. Revisit 2027-01-05 (ci.yml, dependency-compliance.yml).
> - [2026-12-21] (this PR): next 16.5.1 -> 16.5.3 for the 2026-12-15 Next.js security release (eight advisories covering 16.5.1; next/font/google under Turbopack is reachable via app/layout.tsx). Lockfile: only next, @next/env and @next/swc-* moved; react/react-dom unchanged at 19.3.1 (frontend/package.json, frontend/package-lock.json).
> - [2026-12-21] (this PR): python-multipart 0.0.34 -> 0.0.37 for GHSA-qj86-fwff-p8c8 (multipart CPU exhaustion, reachable from every upload route), GHSA-2mhv-3mch-9wvq (header parameter smuggling), GHSA-v2qr-c7qm-5hwr (Windows path traversal); pip-audit was still green on 0.0.34 (backend/requirements.txt).
> - [2026-12-21] (this PR): records — Sprints 982, 983, 986, 987, 989, 990 merged via #498 (`45d68d2f`, live; migration `b987c4d2e1f0` applied); 979–990 archived to `archive/sprints-979-990-details.md`; #444/#449 closed (superseded). Open for CEO wording: #481 (984), #484 (988), #485 (985).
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
> Plan, E2 rules and Sprints 967–968 archived to [`archive/sprints-962-966-details.md`](archive/sprints-962-966-details.md)
> (962–966 were already there). CEO OK after the Vercel preview; Vercel production on the merge commit.
> Sprints 956–960 (tool reference guides and step cards) archived to `tasks/archive/sprints-956-960-details.md` —
> merged 2026-12-15 (`fd417e89`, #456) and live. Sprint 961 below holds what the guide review found.
> Details archived to [`archive/sprints-969-975-details.md`](archive/sprints-969-975-details.md). Report:
> [`reports/council-audit-2026-12-15.md`](../reports/council-audit-2026-12-15.md). Decisions doc (all 23 items approved):
> https://claude.ai/artifact/XkKnMhaSWeNVCCEssohZ6p
> Sprints 950–955 (marketing site in the Product Stage look) archived to `tasks/archive/sprints-950-955-details.md` —
> merged 2026-12-15 (`f2a22a65`, #453) and live on the CEO's OK. Borrow slots (Sources bar, Trust tiles, Approach track,
> sign-off block, light legal page) remain available as follow-up PRs.
> Sprints 979–990 archived to `tasks/archive/sprints-979-990-details.md`.

### Pre-launch prompt queue (`tasks/prelaunch/`, added 2026-12-22)
**Status:** IN PROGRESS: queue registered, orders 1–12, 14–29 and 32–44 done (order 1 PR #501; the others on `prelaunch-queue`, not pushed). **Run order and rules:** [`prelaunch/MANIFEST.md`](prelaunch/MANIFEST.md) and
[`prelaunch/RUNNER.md`](prelaunch/RUNNER.md); the prompt text lives only in `prelaunch/prompts/`. Run one with `/prelaunch-next [order]` in a fresh
session, or unattended with `python tasks/prelaunch/run_batch.py`. A row is finished when `prelaunch/reports/` holds its report with
first line `STATUS: done`. Each prompt is its own sprint or hotfix under the usual conventions. Nothing is pushed by a run; the CEO
pushes after reading the report. Branch: `prelaunch-queue`.
- [x] **1** · Two security patches: `prompts/01-p01-two-security-patches.txt`. Done as PR #501 (`b76cd6ba`, `e5d743b1`); counts once deployed and the running versions are confirmed.
- [x] **2** · Agent instructions and sprint verification: `prompts/02-p19-agent-instructions-and-sprint-verification.txt`. Done as Sprint 992 (`8e226440`, branch `prelaunch-queue`); report `prelaunch/reports/02-p19-agent-instructions-and-sprint-verification.md`.
- [x] **3** · Exact CSV row count: `prompts/03-p02-exact-csv-row-count.txt`. Done as Sprint 993 (`3ba1dbaf`, branch `prelaunch-queue`): CSV/TSV/TXT read at most limit + 1 records and refuse on the actual count (no sampled estimate); XLSX pre-parse check counts data rows, not the header. Report `prelaunch/reports/03-p02-exact-csv-row-count.md`.
- [x] **4** · Practice settings that save: `prompts/04-p03-practice-settings-that-save.txt`. Done as Sprint 994 (`ee766168`, branch `prelaunch-queue`): PUT/GET `/settings/practice` save and return weighted materiality and the four testing threshold sections; refused at save (422 with the reason) when an analysis would ignore a value; unknown keys refused; the tool settings drawer shows a refused save. Open CEO decision: weighted materiality has no analysis consumer (hide editor or wire it). Report `prelaunch/reports/04-p03-practice-settings-that-save.md`.
- [x] **5** · Half-up rounding in matching and sampling: `prompts/05-p04-half-up-rounding-in-matching-and-sampling.txt`. Done as Sprint 995 (`7c7afbfb`, branch `prelaunch-queue`): JE reciprocal and bank-rec matching buckets and the AP-T6 reported amount round half-up (`quantize_monetary`), so 1250.005 now pairs with 1250.01; statistical sampling's engine outputs, API amounts and every amount the sampling memo prints round half-up at the boundary, with sample size and bounds still computed unrounded. Report `prelaunch/reports/05-p04-half-up-rounding-in-matching-and-sampling.md`.
- [x] **6** · AP duplicate pairs and journal account pairs: `prompts/06-p05-ap-duplicate-pairs-and-journal-account-pairs.txt`. Done as Sprint 996 (`111da858`, branch `prelaunch-queue`): AP-T6 fuzzy duplicates builds one flag per payment (its first qualifying partner) and indexes each vendor's payments by amount bucket and payment date; the recurring-series anchor lookup is indexed too. JE T18 unusual account combinations stores one journal ID per account pair instead of every line of the journal. Results identical field for field on the comparison fixtures; 1,500 equal payments 5.4 s / 570 MiB → 0.02 s / 1.6 MiB; 500-line compound journal 250 MiB → 14 MiB. Report `prelaunch/reports/06-p05-ap-duplicate-pairs-and-journal-account-pairs.md`.
- [x] **7** · Billing promises: `prompts/07-p06-billing-promises.txt`. Done as Sprint 997 (`b9f23ab7`, branch `prelaunch-queue`): `GET /billing/subscription` returns the server's `trial_eligible`/`trial_days` (one trial per account) and `can_manage_payment` (portal would open); checkout, the upgrade modal and the billing page use them, so a used-and-cancelled trial is not promised again and a past-due owner sees Manage Payment Details; failed-payment and recovery emails state the invoice's own amount (or none); the settings card states the plan's share-link lifetime (24 h Professional, 48 h Enterprise). Report `prelaunch/reports/07-p06-billing-promises.md`.
- [x] **8** · Skipped tests and revenue labels: `prompts/08-p07-skipped-tests-and-revenue-labels.txt`. Done as Sprint 998 (`49b6825c` + `ffd4b5bb`, branch `prelaunch-queue`): JE, AP, payroll and revenue results carry `skipped` + `skip_reason` on every not-run path (disabled, needed column absent, population below minimum, nothing comparable); `tests_run`, the memo's Tests Applied / Tests Executed / Tests With No Exceptions and the proof panel count only tests that ran (score unchanged); memo Section II says "Not run: <reason>"; the sources page states T18's real 300-ID minimum (was 20) with a test against `JETestingConfig`; RT-02/RT-08 results carry `analysis_basis` (applied period end + window; grouping = account) and the revenue memo says "Period-End Revenue Concentration (last N days to <date>)" and "Account Concentration" instead of "December" and "Single-Customer"; follow-ups reworded. Revenue's score still leaves out only the contract-column skips (`ffd4b5bb`). Open CEO decision: whether skipped tests belong in the score's denominator (JE/AP keep them, AR drops them). Report `prelaunch/reports/08-p07-skipped-tests-and-revenue-labels.md`.
- [x] **9** · Wording that matches the engines: `prompts/09-p08-wording-that-matches-the-engines.txt`. Done as Sprint 999 (`4999d55a`, branch `prelaunch-queue`): the round-amount minimum is described as "at or above" and the listed 50 as most severe first, largest within each severity; risk-tier bands defined once (`RISK_TIER_BANDS` in `shared/testing_enums.py`) and read by the tier lookup (incl. TB diagnostic, bank rec, engagement dashboard), the memo legend ("Low: 0 through 10 | Moderate: above 10 through 25 | …"), the methodology text and the eight guides via the generated `frontend/src/content/engine-wording.generated.ts` (`scripts/generate_engine_wording_ts.py`); bank transfer pairs: threshold, inclusive comparison and $1.00 tolerance in `BankRecConfig` and `active_thresholds`, read by the memo (methodology, Thresholds applied, follow-up) and the CSV — "at or above $10,000". Engines unchanged. Re-capture `f3-memo-p4.png/.webp`; sample PDFs regenerate in order 27. Open CEO question: how to show that tiers use the unrounded score (recommendation: a legend sentence). Report `prelaunch/reports/09-p08-wording-that-matches-the-engines.md`.
- [x] **10** · Safeguards that say more than they do: `prompts/10-p21-safeguards-that-say-more-than-they-do.txt`. Done as Sprint 1000 (`67d16d5d`, branch `prelaunch-queue`): `RETENTION_DAYS` validated in `config.py` (`parse_retention_days`); zero, negative or non-integer refuses to start (zero used to archive every record); `.env.example` wording corrected; the convergence CSV export requires a verified email like its siblings, and a route walk fails if any export/download route omits `require_verified_user` (6 exemptions with reasons); the no-op `enforce_zero_storage` decorator and `ZeroStorageViolation` deleted; the telemetry endpoint header and `telemetry.ts` note say it validates and acknowledges, with no downstream delivery. Open CEO decisions: the command palette's beacons carry the typed search text (`query`); `GET /admin/export-activity-csv` and `GET /auth/account/export` accept an unverified account. Report `prelaunch/reports/10-p21-safeguards-that-say-more-than-they-do.md`.
- [x] **11** · Admin billing actions: `prompts/11-p22-admin-billing-actions.txt`. Done as Sprint 1001 (`3ec32a99`, branch `prelaunch-queue`): admin refunds and credits are Stripe operations or they fail — 503 when Stripe is not configured, 502 when Stripe errors or returns a failed/canceled refund, and no audit entry either way (the audit entry, with the Stripe refund id/status or the resulting customer balance, is written only after Stripe answers); admin cancellation stays local and says so ("Cancel in Paciolus"; "Revoke access in Paciolus" / "Record end-of-period cancellation in Paciolus"; "Billing continues until the subscription is cancelled in Stripe." on the page, in the response and in the audit entry); the plan override's no-op `effective_immediately` removed (schema, service, page, hook, tests, OpenAPI snapshot) and the page says "This does not change what Stripe bills."; the admin page's success toast shows the server's message. Open before Stripe live (recommendations in the report): the admin credit sets the Stripe balance instead of adding to it; a refund isn't checked against the customer's payment intent; Extend Trial is also local-only. Report `prelaunch/reports/11-p22-admin-billing-actions.md`.
- [x] **12** · Operations documents and environment examples: `prompts/12-p20-operations-documents-and-environment-examples.txt`. Done as Sprint 1002 (`bae5ec8b`, branch `prelaunch-queue`; documentation and comments only; no behavior change): `backend/.env.example` gets a production checklist that matches startup validation (AUDIT_CHAIN_SECRET_KEY required, CSRF, Resend, REDIS_URL, TLS PostgreSQL, Solo-only price IDs), correct ENV_MODE values, scheduler lock note, and drops the unread ANALYTICS_WRITE_KEY/LOG_LEVEL/LOG_FORMAT; frontend env example, Compose volume and Dockerfile wording corrected; ENVIRONMENT_VARIABLES.md (15-minute access token, transport/Redis/retention rows, beacon described as experimental); DEPLOYMENT_ARCHITECTURE.md restore steps replaced by the Neon + backup-restore runbook pointer, DigitalOcean removed; ARCHITECTURE.md cookie auth, application-code tenant isolation, schema pointer to models + Alembic; format runbooks describe the six switches and the always-on formats; README, CONTRIBUTING, SECURE_SDL, status.json, OVERNIGHT_AGENTS, requirements comments; metrics, refresh-token and featureFlags comments. Open (in the report): deployment guide §6.1/§14/executive-summary claims still unverified; `API_PORT` required but unused in production; Scout reports green without an API key. Report `prelaunch/reports/12-p20-operations-documents-and-environment-examples.md`.
- [ ] **13** · Security fixes: **waiting** (not written; waits on Codex's security report)
- [x] **14** · Grouped evidence for pair tests: `prompts/14-p09-grouped-evidence-for-pair-tests.txt`. Decision 2 approved 2026-12-22. Done as Sprint 1003 (`1833cc5a` + `b95f4a4e`) and Sprint 1004 (`4b77ac0c`), branch `prelaunch-queue`: Sprint 1003 (9A, JE reciprocal entries): one flagged entry per row with `partner_count`, `pair_group`, `pairs_by_category` and `pair_flags_by_severity`; the result's `pair_groups` lists each amount's rows once with the rule that rebuilds every pair; the score aggregator, the memo's flag-count title and preparer table count the pair flags so every figure stays the same; memo partners column + group table, CSV Row/Partners/Pair Group columns + group sections, frontend Partners column + `PairGroupsTable`, response schema + OpenAPI snapshot. 340 same-day entries: 230,520 flags / 24 s / 562 MiB → 680 / 0.9 s / 11 MiB. Sprint 1004 (9B, bank same-day transfer pairs): one flagged item per transaction (source, row, side, `partner_count`, `pair_group`), `pair_groups` per date split where amounts can't pair, `flagged_count` stays the pair count and `pair_flags_by_severity` keeps the score's severity counts; memo group table, CSV pair-group sections, frontend group table in the tests panel. 300 + 300 rows: 90,000 flags / 4.7 s / 23 MB → 600 / 0.15 s / 0.37 MB. Every count, severity, top finding and score identical to the old engine on 81 + 81 saved results. Open CEO questions (in the report): T14 partners feed the multi-flag multiplier; bank flag rate can exceed 100% (pairs ÷ transactions); T3 duplicate entries is quadratic too (10,000 identical lines → 316 MB response). Report `prelaunch/reports/14-p09-grouped-evidence-for-pair-tests.md`.
- [x] **15** · Lossless matching indexes: `prompts/15-p15-lossless-matching-indexes.txt`. After 5. Done as Sprints 1005 (`dd0df0b4`), 1006 (`52262e70`), 1007 (`20c57ec8`) and 1008 (`a5041986`), branch `prelaunch-queue`: Sprint 1005 (15A, three-way match fuzzy fallback): open invoices and receipts grouped by vendor, a lossless candidate index (`shared/fuzzy_match.SimilarityCandidateIndex`: difflib's own length and character-count guards, prefix filter + numpy scan) proposes the vendor groups that can pass, groups visited by an upper bound and searched outward by amount/quantity until the bound falls below the best or the threshold; ties still go to the earliest document. Verbatim old phase in `tests/reference_impls/`; identical output on 12 saved fixtures and 172 seeded random runs. 1,000 docs per file: 7–36 s → 0.05–3 s (one non-default loose config 31 → 28 s); 10,000 identical-vendor docs 1.2 s. Sprint 1006 (15B, bank one-to-one matching): unmatched ledger entries indexed once by (cent key, date, sign) in the old candidate order (-abs amount, cent key, ledger order); each run gives its first open entry within tolerance by binary search, consumed entries skipped by union-find; the bank row takes the earliest, which is the entry the old scan took. Identical on 16 saved fixture/config results and 214 seeded runs. Identical $34.12 on one date: 2,000 rows 1.15 → 0.09 s, 10,000 rows 40 → 0.5 s, 50,000 rows 3.1 s. Sprint 1007 (15C, bank split matching): LEDGER_ONLY entries indexed by sign and date, each run in (-abs amount, position) order; a bank item reads only its sign's runs, the amount tail at or under abs(bank) + tolerance, and the dates in its window; over the cap, the first 20 by the old rank come off the front of the runs, nearest dates first (no sort); the 2–4 piece search walks the same combination order and skips prefixes that cannot land in range (same-sign, exact sums only; otherwise the old loop). Identical on 16 saved results and 458 seeded checks; split phase 3,000 per side: all rejected 11.8 → 0.2 s, valid splits 78.6 → 2.1 s, overlapping dates 16 → 1.2 s; 50,000 per side 2.2 / 25 / 44 s. Sprint 1008 (15D, AP vendor-name variations + payroll addresses): `shared/fuzzy_match.pairs_that_flag` yields, in (i, j) order, every similar pair that can flag a row (a hit with a member not in an earlier hit); candidates from the same index, equal addresses grouped, each distinct directional pair compared once. Identical on 10 saved results and 390 seeded checks. 1,000 names: AP 0.75–8.9 → 0.2–3.2 s, payroll 7.3–9.4 → 0.2–1.4 s; 10,000 distinct: AP 548 → 9.5 s, payroll 760 → 6.9 s; 50,000 distinct: AP 198 s, payroll 131 s (all-distinct stays near quadratic; CEO question in the report). Old code on 10,000 identical-vendor docs 3,016 s, varied 2,383 s; bank one-to-one 50,000 rows 845 s; split phase all rejected 50,000 per side 3,801 s. Open CEO question (in the report): a population limit for AP-T11 / PR-T10 address matching on all-distinct lists (recommendation: decide with order 20 after the order 19 load test). Report `prelaunch/reports/15-p15-lossless-matching-indexes.md`.
- [x] **16** · Large responses built off the event loop: `prompts/16-p23-large-responses-built-off-the-event-loop.txt`. Done as Sprint 1009 (`87d82057`, branch `prelaunch-queue`): the shared testing route (AP, payroll, JE, revenue, fixed assets, inventory), three-way match and bank reconciliation validate and encode their response in the worker thread (`shared/json_response_builder.prebuilt_json_response`: FastAPI's own validation, Pydantic `dump_json` straight to bytes, the old `json.dumps` encoding whenever a float would be written differently (`<digit>e-` / `0.0000` in the body), exact-number markers restored there, encoding failures raised as a non-ValueError so they stay 500s) and return the finished response; parsed rows and engine objects released first; `DecimalJSONResponse` shares the encoder. Byte-identical (body, gzip bytes, status, headers) on 54 captured responses and in 10 endpoint tests against the old path; OpenAPI snapshot unchanged. 50,000 rows, longest event-loop stall: three-way match 3.71 → 0.84 s, bank rec 2.10 → 0.42 s, JE 2.96 → 0.88 s, AP 2.36 → 0.69 s; serialization 3.89 → 3.22 / 2.58 → 1.78 / 3.96 → 2.89 / 3.38 → 2.39 s; traced peak 514 → 342 / 291 → 155 / 526 → 319 / 545 → 254 MiB. The rest of the stall is the GIL (one validation call, freeing the model). Open CEO decision (in the report): a float NaN/infinity in a response is now `null` where it was a 500 (recommendation: accept). Report `prelaunch/reports/16-p23-large-responses-built-off-the-event-loop.md`.
- [x] **17** · Exports that always fit: `prompts/17-p14-exports-that-always-fit.txt`. Needs first: CEO yes to decision 17; stops at item 14D for go-ahead. After 14. In progress on `prelaunch-queue`: Sprint 1010 (14A): memo export requests carry only the fields each memo reads (`shared/export_compact.py` specs, generated into `frontend/src/utils/exportSpecs.generated.ts`), flags sent column by column with each transaction once; the export models expand them back (`CompactExportInput`), so every memo is unchanged (text identical on 11 small/dense fixtures and in `test_sprint1010_compact_exports.py`). Sprint 1011 (14B): CSV requests the same way (the columns each CSV writes; JE partner/pair-group details; three-way match matches only; bank rec match list once, `summary` without it); every CSV byte-identical. Sprint 1012 (14C): `GET /upload/capabilities` serves `max_request_body_bytes`; the browser serializes each export once, measures it and does not send one over the limit (toast names the export, both sizes and the reason); timeout = 60 s + upload time at 1 Mbit/s (was a flat 60 s). 14D (server rebuild from the re-uploaded file) deferred by CEO 2026-12-23 to the order-20 row-limit decision; design in the order 17 report. COMPLETE.
- [x] **18** · Memory admission through the whole request: `prompts/18-p12-memory-admission-through-the-whole-request.txt`. Done as Sprint 1013 (`07a396e1`, branch `prelaunch-queue`): `shared/heavy_admission.HeavyAdmissionMiddleware` (inside CSRF, impersonation, rate limiting and the body-size limit) admits one heavy request per worker (`HEAVY_ADMISSION_LIMIT`, default 1) before its body is read and holds the slot until the response is sent; heavy = every file-upload analysis (22 paths incl. AR aging, bank rec, three-way match, flux), the three multi-period comparisons and every PDF/CSV/workbook export (`/export/*`, `/audit/*/export.*`, `/audit/sod/analyze.csv`, `/engagements/{id}/export/*`). A refused request has its body read and discarded, then gets 503 `SERVER_BUSY` + `Retry-After: 10` (`HEAVY_ADMISSION_RETRY_AFTER_SECONDS`) and `retry_after` in the body; it never reaches the route (no allowance, no run). Released on success, error, disconnect and cancellation; the last slot out runs `release_memory` after the response (the parse slot skips its own release while admitted). `validate_file_size` reads the part once, bounded (no bytearray → bytes copies). Browser: `uploadFetch` and `apiDownload` wait the stated delay and resend the same FormData/body (up to 30 times), and a "Server busy" toast says why; `Retry-After` exposed through CORS. Report `prelaunch/reports/18-p12-memory-admission-through-the-whole-request.md`.
- [x] **19** · Load test inside a 2 GB container: `prompts/19-p18-load-test-inside-a-2-gb-container.txt`. Done as Sprint 1014 (`105c173a`, branch `prelaunch-queue`; harness only, no application code): `scripts/loadtest/` (`run_loadtest.py` setup/run/summary/teardown, `gen_data.py`, sidecar `sampler.py`, `monitor.py`) builds the production image from `git archive HEAD:backend` with `backend/Dockerfile` unchanged and runs it with 2 GiB, no swap, 1 CPU, PostgreSQL 17 and Redis; scenarios A–F per tool and size, a 100 MiB padded file per tool, 7 adverse shapes; cgroup memory.peak and per-worker VmHWM from a sidecar outside the limit; `run --diag` adds py-spy stacks for the code location of a failure. 153 scenario runs. Largest size passing B: JE 100k, AP 250k, payroll 100k, three-way match 25k, bank rec 100k, TB 25k; all ledger tools 25k (three-way match fails B at 50k on a 2.4 s probe gap from GIL-holding response validation). Findings for the CEO (cancelled and killed runs still consume an upload, TB response encoded on the event loop, worker recycle kills runs over ~120 s, bank rec CSV of a 100 MiB file not sendable) in the report. CEO picks the row limit for order 20. Report `prelaunch/reports/19-p18-load-test-inside-a-2-gb-container.md`.
- [x] **39** · Response-phase fixes and re-measure: `prompts/39-p38-response-phase-fixes-and-re-measure.txt`. After 19. Done as Sprints 1044–1049 (`2f7877f1` / `434cf42d` + `c35ef87f` / `6b5f7c89` / `532c218e` / `c9b3fcc9` / `8da70b19`, branch `prelaunch-queue`); report `prelaunch/reports/39-p38-response-phase-fixes-and-re-measure.md`. Re-measure (39G, on `c35ef87f`, same harness and pass rule as order 19): largest size passing two at once — JE 75k (was 100k; 100k now fails on the same Pydantic GIL probe gap, item 6.1), AP 250k, payroll 150k (was 100k), three-way match 25k, bank rec 100k (C now passes), TB 75k (was 25k); upload count equals delivered results in all 171 runs; recommended published limit 25,000 rows, per-tool JE 50k / AP 150k / payroll 150k / three-way match 25k / bank rec 75k / TB 50k (order 20 decides). Sprint 1044 (39A): a successful run is no longer recorded in the worker thread; routes queue it (`shared/metered_delivery.record_run_on_delivery` / `consume_upload_on_delivery`) and `MeteredDeliveryMiddleware` (outermost user middleware, outside CORS and the exact-number rewrite) records it as the 2xx response starts, only if the client is still connected; an encoding error, any non-2xx answer, a client disconnect or a dead worker records nothing (testing route, JSON tools, TB, AR aging, bank rec, three-way match, sampling design, JE sampling; flux writes its tool run first because capture tokens name it, and counts its upload on delivery); `tests/test_sprint1044_metered_delivery.py` (encoding error, disconnect and delivered cases for AP, three-way match and bank rec; only the shared path may pass `consumes_upload` or call `consume_upload`). Sprint 1045 (39B): `POST /audit/trial-balance` validates and encodes its response in the worker thread (`prebuilt_json_response(TrialBalanceResponse, _analyze)`), as Sprint 1009 did for the other large analyses; `tests/test_sprint1045_tb_prebuilt_response.py`: bytes equal the old path (route hands its dict to FastAPI) on the small TB, both `tests/qa` TBs, with materiality, and a 25,000-row file, gzip and identity, clock frozen; while a 25,000-row response is built the loop's longest stall is under half the old path's, measured side by side (desktop: 0.14 s against 0.64 s; a fixed 0.25 s bound failed once under the parallel suite, so the ticker compares instead), and a health probe is answered while the build is held. Sprint 1046 (39C): `prebuilt_json_response` encodes once: `_with_json_dumps_floats` rewrites in place only the float tokens Pydantic writes differently (negative exponents; found outside strings by unescaped-quote parity) to `json.dumps` text, instead of re-encoding the whole body through `dump_python` + `json.dumps`; `tests/test_sprint1046_single_encode.py` (fuzz near 1e-4, every exponent, any bit pattern, -0.0, huge values, look-alike strings with escapes: bytes equal the old fallback; the fallback encoder is never called); `scripts/loadtest/measure_encode.py` (old vs new, fresh subprocess each): JE 250k body 172.9 MiB identical, 10.9 s → 6.2 s, RSS rise 1,087 → 1,073 MiB; AP 100k/250k and JE 100k never reached the fallback (unchanged). Sprint 1047 (39D): the image runs `shared.gunicorn_worker.PaciolusUvicornWorker` (keeps Gunicorn's heartbeat going during shutdown via `shared.uvicorn_shutdown.HeartbeatDuringShutdownServer`, and passes `--graceful-timeout` to uvicorn); `GUNICORN_GRACEFUL_TIMEOUT` 30 → 180, `GUNICORN_MAX_REQUESTS` 1000 → 10000 with jitter 50 → 1000, `GUNICORN_TIMEOUT` 120 unchanged; reasoning in `docs/ops/ENVIRONMENT_VARIABLES.md`; `.env.example` and `docker-compose.yml` follow; `scripts/loadtest/run_loadtest.py recycle` reproduces a long TB analysis whose worker hits max-requests (old image `6b5f7c89`: WORKER TIMEOUT 9 s after the recycle began, request lost); `tests/test_sprint1047_gunicorn_recycle.py`. Sprint 1048 (39E, measurement only, no application change): `scripts/loadtest/measure_cells.py` times the TB classifier path and payroll address similarity at cell lengths 100/250/500/1,000 and 25k/50k rows (results and proposed column limits in the order 39 report). Sprint 1049 (39F): `backend/.dockerignore` excludes `venv/`, `.venv/`, `env/`, caches, `_pytest_tmp/`, coverage files, SQLite side files, `waitlist.csv`, `out_before/`, `node_modules/`; a local `docker build backend/` now has no virtualenv (`/app` 19 MB) and starts (health 200, `PaciolusUvicornWorker`); `tests/test_sprint1049_dockerignore.py`.
- [x] **20** · Row limits and every statement of them: `prompts/20-p13-row-limits-and-every-statement-of-them.txt`. After 19, 39. Done as Sprint 1073 (`bda16e20`, branch `prelaunch-queue`); report `prelaunch/reports/20-p13-row-limits-and-every-statement-of-them.md`. `backend/shared/row_limits.py` is the one source (owner limits 2026-12-24: TB 50,000 across the selected sheets; JE 50,000; AP and payroll 150,000; bank rec 75,000 per file; three-way match and every other ledger tool 25,000 per file; all under 250,000, so order 17's 14D rebuild is not needed); `MAX_ROW_COUNT`/`TB_MAX_ROW_COUNT` removed; `GET /upload/capabilities` serves `default_max_rows`, `trial_balance_max_rows` and `row_limits[]` (frontend defaults rewritten from it). 13B: the preflight and the population/expense/accrual analyses parse with the TB limit and message, so the preflight and the audit refuse the same file alike. 13C: every route passes `tool=`; one refusal message per tool; TB CSV/XLSX (and flux, uncapped before) read bounded to limit + 1 rows and refused before any row reaches the auditor; multi-sheet reads bounded to the rows left; ledger .xlsx bounded even without a recorded dimension; OFX/IIF refused before building more dictionaries. 13D: pricing FAQ and user guide written from the limits (FAQ via `uploadLimitsSummary`, guide block checked against `published_limits_summary()`), upload boxes show the tool's rows, runbook updated; a test fails on a hard-coded row limit in customer-facing source (7 allowed entries with reasons). Owner: approve the two policy passages (Security Policy "Uploads.", Data Handling step 1; proposed wording in the report).
- [x] **40** · Response validation stall and re-measure: `prompts/40-p39-response-validation-stall-and-re-measure.txt`. After 39. Done as Sprints 1074 (`e7953caa`) and 1075 (`e0627eea`, harness only), branch `prelaunch-queue`; report `prelaunch/reports/40-p39-response-validation-stall-and-re-measure.md`. Sprint 1074 (40A): a response of more than 5,000 values is validated and encoded in pieces (`backend/shared/json_pieces.py`), same bytes and same errors; longest GIL wait with two 100,000-row three-way match results at once 1.76 s → 0.14 s. Sprint 1075 (40B): the 2 GB load test re-run with five more tools; largest size passing two at once: JE 150,000, AP and payroll 250,000, three-way match and bank rec 100,000, TB 75,000, and revenue, AR, fixed assets, inventory and sampling 100,000 (nothing failed). **Owner decision:** raise JE to 100,000, three-way match and the default to 75,000; the rest stay. Next stall, not fixed: export requests are parsed on the event loop
- [x] **21** · Flag counts and severity in workpapers: `prompts/21-p10-flag-counts-and-severity-in-workpapers.txt` (decisions 5, 6 and 10D approved 2026-12-23). Done as Sprints 1015 (`cc3eaa85`), 1016 (`f9a19358`), 1017 (`da73a5f3` + `4ef570c7`), 1018 (`d9315a08`), 1019 (`0a5e6e0d`) and 1020 (`7c67326d`), branch `prelaunch-queue`: Sprint 1015 (10A): a round-amount list cut at its cap (JE T4, AP-T4, payroll PR-T3, revenue RT-03) carries `listing` {shown, flagged, cap, selection} (`shared/flag_listing.py`; absent when nothing was cut); the test row and the flagged-entries table, the memo (one line per cut test under Results by test) and the CSV (one line per cut test after the rows) say "50 of N shown"; entries_flagged, flag rates, cap, order and scores unchanged. Sprint 1016 (10B): a cut result keeps one record per flag (`uncapped_flags`, not serialized); the composite's distinct total, flag rate and severity counts (memo Results Summary, Summary of Results, proof "items for review", screen, CSV summary) count every flag; the HIGH floors, multi-flag multiplier and payroll per-flag weights still read the kept list (score unchanged; CEO decides from the report figures); the memo severity note and the CSV flags-raised label say a cut list lists only the flags shown. Sprint 1017 (10C, decision 6): the revenue engine computes `high_severity_amount` (entries whose own severity is HIGH, every test, each row once, aggregate findings left out, HIGH round amounts beyond the cap included); the memo's "High-Risk Entries (HIGH severity)" prints it (an export without it sums the listed flags by their own severity); Sprint 819 revenue fixture $9,860,237.81 (95.4%) → $9,404,048.56 (91.0%); sample fixture $3,928,000.00 → $3,759,500.00. Sprint 1018 (10D, approved): the High Severity detail sections (JE, AP detail tests, payroll, revenue, fixed assets) list each test's HIGH entries by their own severity (`shared/high_severity_detail.py`), headed "N HIGH of M flagged" (a cut list counts its HIGH from `listing.by_severity`); aggregate findings left out; JE reciprocal shows its HIGH rows and their groups; drill-down truncation says "of N HIGH entries" and points at the CSV only when it lists them all; layouts, procedures, the 20-row limit, AP detail_test_keys and vendor table unchanged; revenue RT-08 table now prints; page counts on the Sprint 819 memos: JE 9→11, FA 9→11, revenue 13→14, AP/payroll/inventory unchanged. Sprint 1019 (10E, wording only): JE T9 and AR bucket/past-due/customer/credit-limit tests carry `representative` (each cut group's population; AR top-N named `BUCKET_TOP_N` 5, `PAST_DUE_TOP_N` 10, `CUSTOMER_TOP_N` 3, `CREDIT_LIMIT_TOP_N` 3); memo, CSV and screen say "the 20 largest of 3,100 entries posted by user 'akim'"; counts and scores unchanged (CEO decides from the report figures). Sprint 1020 (10F): detail-table truncation notes count the test's HIGH entries ("Showing 20 of 52 HIGH entries") in JE/AP drill-downs and the revenue/payroll/fixed-asset tables (FA had none), and point at the CSV as complete only when it lists every flag; three-way match no longer points at a CSV variance list that does not exist; JE/revenue preparer analysis says its figure is of the flags listed when a list was cut; inventory note states the severity counts; AP duplicate-rate/monthly tables lose a false "Showing 20 of N flagged entries"; AP memo `UnboundLocalError: Spacer` (function-local import) fixed. Scores, tiers, flag rates and entries_flagged identical on every saved fixture. CEO decisions with figures and recommendations in the report: 10B (score reads the full population: recommend yes) and 10E (count whole groups: recommend no). Report `prelaunch/reports/21-p10-flag-counts-and-severity-in-workpapers.md`.
- [x] **22** · A methodology record in every workpaper: `prompts/22-p24-a-methodology-record-in-every-workpaper.txt`. Needs first: stops after journal entry testing for CEO approval of the layout. **Done 2026-12-27, all 18 tools** (layout approved by the owner 2026-12-26; owner items in the report `prelaunch/reports/22-p24-a-methodology-record-in-every-workpaper.md`): Sprint 1088 (2026-12-25, branch `prelaunch-queue`) did journal entry testing end to end: `shared/methodology_record.py` builds one immutable record per run (settings, fixed rules, tests with status, standards from the registry, version `JE-r1-28925f92`), returned as `methodology` and printed in the memo (Section II + appendix) and the CSV; no flag, severity or score changed; nothing stored. A change to a tool's test code needs `scripts/methodology_version.py --record`. Sprint 1089: the suspicious-keyword list is not printed (its size and the version identifier are), and the PDF separates thousands. Sprint 1090: 36 registry entries for the framework citations the Authoritative References tables already print, held to the tables by a test (the owner's check of the entries is open). Sprint 1091: AP payment testing (`AP-r1-f9e54df2`); the keyword list is withheld. Sprint 1092: Payroll testing (`PR-r1-0c397008`); AP's record gains its round-amount bands (`AP-r1-ea159407`). Sprint 1093: Revenue testing (`RV-r1-9393cb2e`). Sprint 1094: AR aging (`AR-r1-6bbdab68`). Sprint 1095: Fixed asset testing (`FA-r1-625e9a1c`). Sprint 1096: Inventory testing (`IN-r1-bc6cee6a`). Sprint 1097: Three-way match (`TWM-r1-0befea30`). Sprint 1098: Bank reconciliation (`BR-r1-ab44768a`). Sprint 1099: Multi-period comparison (`MP-r1-2ec3429d`), and an export that runs the engine again prints the record that describes that run. Sprint 1100: Statistical sampling (`SS-r1-d570a58a`), one record for the design and one for the evaluation. Sprint 1101: Segregation of duties (`SOD-r1-2d1db618`). Sprint 1102: Intercompany elimination (`ICE-r1-72c6167c`). Sprint 1103: W-2 / W-3 reconciliation (`W2-r1-73408129`); a run's defaults are its own tax year's figures, and every year's figures are in the version. Sprint 1104: 1099 vendor threshold review (`F1099-r1-50c747f4`); every tabulated year's thresholds are in the version. Sprint 1105: Book-to-tax reconciliation (`BTT-r1-e914f412`). Sprint 1106: Cash flow projector (`CFP-r1-6c6bceed`); the catalog cites no standard for it, so its record cites none. Sprint 1107: Trial balance diagnostics (`TB-r1-8083f866`); PDF, CSVs, a Methodology sheet in the workbook, financial statements and the three section memos.
- [x] **23** · Test counts taken from the registry: `prompts/23-p25-test-counts-taken-from-the-registry.txt`. Done as Sprint 1021 (`d6a3e21a`, branch `prelaunch-queue`): `tools_registry.BatteryTest` declares each testing tool's battery (key, name, tier, optional input, skipped vs omitted) in engine order; `test_count` must equal its length (import-time check); `scripts/generate_tool_catalog_ts.py` emits `testCount` + `battery`; `tool-ledger.ts` reads every test count from it (no typed counts); the seven tool pages' information cards render from it (`BatteryInfoCards`, one card per engine tier) with "Up to N checks. Checks requiring unavailable source fields or supporting files are identified separately." where a test needs an optional input; payroll results name the checks it left out for a missing column (`OmittedChecksNotice`); AR page names its four trial-balance-only checks (2 structural + allowance adequacy + DSO trend) from the registry; counts removed from backend module headers; tool guides, tool-io, welcome modal and the JE registry summary read the registry; `tests/test_battery_registry_contract.py` compares every engine's keys/names/tiers with the declaration, incl. optional-input cases. Result keys, execution, scoring and result-grid grouping unchanged. Markdown docs and sample PDFs with old counts listed for the CEO in the report. Report `prelaunch/reports/23-p25-test-counts-taken-from-the-registry.md`.
- [x] **24** · Legacy .xls reader: `prompts/24-p11-legacy-xls-reader.txt` (decision 3 approved 2026-12-23: keep .xls). Done as Sprints 1022 (`ed9f8f84`), 1023 (`c3b3e479`), 1024 (`df8adf3b`), 1025 (`ff3735d5`) and 1026 (`eeb7a2d0`), branch `prelaunch-queue`: Sprint 1022 (11C): `scripts/generate_xls_fixtures.py` writes genuine BIFF8 workbooks with xlwt (dev-only, `requirements-dev.txt`; never imported by application code); nine committed fixtures in `backend/tests/fixtures/xls/` (normal TB, JE ledger, multi-sheet, empty, header-only, formula injection, three corrupt) reproducible byte for byte; over-limit files written at test time (`.gitignore` excepts only that folder from the zero-storage `*.xls` rule); Sprint 1023 (11A): `xlrd==2.0.2` pinned in `requirements.txt` (before it no .xls reader was installed and every route answered 500 to a real .xls); python-calamine rejected on peak memory (~172 MB vs ~103 MB on a full 65,536-row sheet), recorded in `docs/compliance/DEPENDENCY_DECISIONS.md`; `shared/xls_reader.py` (`XLS_ENGINE`) and `security_utils.excel_engine_for` name the engine at every .xls read (upload pipeline, workbook inspector, TB chunked / multi-sheet / in-memory reads, currency rate upload); `tests/test_xls_reader.py` (pin, every pandas Excel read passes `engine=`, a real .xls through each path); Sprint 1024 (11B): an oversized .xls is refused from the reader's sheet dimensions before any row becomes a DataFrame — ledger uploads with the .xlsx pre-parse message, the trial balance with `enforce_tb_row_cap`'s message summed over the selected sheets; reads then ask for at most limit + 1 rows of only the selected sheets; the inspector loads one sheet at a time; refusing a full 65,536-row sheet now peaks ~65 MB above baseline instead of ~103 MB (ledger) / ~149 MB (TB); Sprint 1025 (11D): .xls gives the same responses and refusals as .xlsx on inspect-workbook, trial-balance and journal entry testing (`tests/test_xls_route_parity.py`, table-driven, every fixture): ledger reads keep leading-zero text codes (`dtype=object` + `infer_objects`, so rows equal the .xlsx rows), an empty workbook gets the .xlsx "no header row" message, inspect `has_data` uses the .xlsx rule, a broken OLE container is refused at upload (`XLS_CONTAINER_INVALID_MESSAGE`, the counterpart of the .xlsx ZIP check); a missing reader is a logged 500, never an invalid-file message (error pattern now matches `XlsReadError|XLRDError|CompDocError`, not the bare word `xlrd`); Sprint 1026 (11E): `_parse_excel` docstring names the reader and the bounded read; the unreachable `FileFormat.UNKNOWN` branch for names ending .xlsx/.xls deleted (detect_format resolves those extensions first; test added); a missing reader is logged by `xls_reader.open_book`; `docs/runbooks/parser-xlsx.md` names xlrd 2.0.2 and lists the .xls refusals as they now are; `process_tb_in_memory` / `read_excel_secure` (test-only callers) pass the explicit engine and are listed for order 30. Report `prelaunch/reports/24-p11-legacy-xls-reader.md`.
- [x] **25** · Two input checks: `prompts/25-p27-two-input-checks.txt`. Done as Sprints 1027 (`e581772e`) and 1070 (`6e7dabc7`), branch `prelaunch-queue`: Sprint 1027 (27A): the exchange-rate upload (`routes/currency.py` `_read_rate_rows`) reads at most `MAX_RATE_TABLE_ROWS + 1` rows (`nrows` on the CSV and workbook reads) and refuses a table over 10,000 rates before any row becomes a dictionary (message "Rate table exceeds maximum of 10,000 rows", no longer "(got N)" since the full count is never read); the read and validation hold a parse slot (`parse_concurrency.parse_slot`) like every other upload; size, signature and archive checks (`validate_file_size`) and the heavy admission slot were already applied; formats, sheet choice and the 10,000 ceiling unchanged; `tests/test_rate_table_bounded_read.py`. Sprint 1070 (27B, owner decision 2026-12-24, option A): the two-way, three-way and CSV movement request models take `list[AccountEntry]` instead of `list[dict]`; `AccountEntry` now matches what the trial-balance tool produces: signed `debit`/`credit` (no `ge=0`), required, strict JSON numbers, finite (`allow_inf_nan=False`); `account` required, not null, empty string accepted (no `min_length`), at most 500 characters; `subtype` optional, at most 200; validated entries become dictionaries at the engine boundary (`_engine_accounts`); refusals use the app's generic 422 message; `tests/test_multi_period_account_model.py`; OpenAPI snapshot regenerated (new `AccountEntry` schema; the eight account lists reference it); `responseRequiredKeys.ts` unchanged. Report `prelaunch/reports/25-p27-two-input-checks.md`.
- [x] **26** · Published facts (Terms, guide, retention, plan changes): `prompts/26-p16-published-facts-terms-guide-retention-plan-changes.txt`. After 37. Wording table approved by the owner 2026-12-24 and applied by order 42. Done on `prelaunch-queue`: Sprint 1066 (16A): the pricing FAQ "Can I downgrade my plan?", user guide §21.4, §26.3 and the plan-change FAQ describe what the product does (decision 8): Solo is bought online; cancelling in Settings → Billing keeps Solo to the end of the paid period, then Free, undoable before then; interval switches, Professional/Enterprise and added seats go through Contact us; a firm's members move to Free unless they pay for their own plan; the FAQ's Free limits come from `uploadsPerMonth('free')` / `clientsLimit('free')`; the guide's button is "Manage Payment Details"; the settings Billing card says "Upgrade or cancel". Tests: `ProductStagePages953.test.tsx` (no end-of-period promise, cancellation named, plan-file numbers), `test_pricing_copy_consistency.py` (retired plan-change claims in the guide, settings card). Sprint 1067 (16B): retention and deletion wording checked against the code; only what it contradicts changed: user guide §28 says no button clears history (`DELETE /activity/clear` has no caller), entries are archived after 365 days, and deletion is self-service at Settings → Profile → Your Data or by email; §22 says a dead share link's file is deleted by the purge that runs every 10 minutes (it said hourly) and names the currency rate table as the one upload whose rows are kept; the currency table is "usable for 2 hours, then deleted within 30 minutes" (expired on read; the 30-minute sweep deletes the rows otherwise) in `storage-statement.ts` (`CURRENCY_RATE_RETENTION`), the currency page and panel, DATA_HANDLING_ARCHITECTURE v3.4 (it said "1–2 hours") and SECURITY_POLICY v3.2 (which also stops listing flagged account names as part of every analysis summary: they are saved with engagement tool runs); policies re-synced, compliance README versions bumped. 10 minutes, 365 days, 30 daily + 3 monthly and "within about 90 days" (63 days measured by order 37) hold and were left. Tests: `test_sprint_888_plan_facts.py` (the 10-minute purge interval), `test_pricing_copy_consistency.py` (history passage), `CurrencyRatePanel.test.tsx`. Sprint 1068 (16C): the user guide's "Settings > Billing > Manage Seats" (no such control) now names what the billing page has: "Contact us to add seats" (add-seats refused for the sales-only tiers) and "Remove Seat", with members invited from Settings > Team (§21.3 and the team-members FAQ); the history page footer said history was "stored locally on your device" (it is read from the account via `/activity/history`; nothing is in the browser) and now says it is saved to the account and deleted with it. Tests: `tests/test_sprint1068_published_facts.py`. Sprint 1069 (16E): `guards/doc_consistency_guard.py` gains `_check_published_facts` (rule `published_fact_consistency`): analysis-summary retention ↔ `config.DEFAULT_RETENTION_DAYS`, security events ↔ `SECURITY_EVENT_RETENTION_DAYS`, preview ↔ `preflight_cache.TTL_SECONDS`, currency table ↔ `TOOL_SESSION_TTLS["currency_rates"]` + `CLEANUP_TOOL_SESSION_INTERVAL_MINUTES`, backups ↔ `scripts/pg_backup.py` and the workflow defaults (which must agree), lockout ↔ `security_middleware` defaults, Free uploads/clients ↔ `plans.json`; each read from its source file; 15 pages scanned (incl. Terms and Privacy, read only), each fact required on the pages that state it today, so a removed statement fails too. No Terms/Privacy assertion needed an xfail. Tests `tests/test_sprint1069_published_fact_guard.py` (repository passes; planted wrong number and removed statement fail on every required page; changed sources fail; disagreeing backup defaults fail); `test_doc_consistency_guard.py`'s synthetic-tree tests adjusted for the new check.
- [x] **43** · Trigger words out of public copy and memo text: `prompts/43-p42-trigger-words-out-of-public-copy-and-memo-text.txt`. After 22, before 27. Done as Sprints 1108–1111 (`6ea9366b` / `d156ee7c` / `90b4b2a1` / `380869f8` + `37e87462`), branch `prelaunch-queue`; report `prelaunch/reports/43-p42-trigger-words-out-of-public-copy-and-memo-text.md`. Order 27 rebuilds the seven sample PDFs that print the words. No detection change. Sprint 1108 (43A): the public methodology page describes the journal entry, AP, suspense and related-party word lists instead of naming example words; thresholds, bands and notes unchanged. Sprint 1109 (43B): the same four lists' example words are out of the journal entry, AP and trial balance reference guides. Sprint 1110 (43C): memo text follows order 22's withheld set: the bank reconciliation NSF, fixed asset lease and revenue RT-12 test descriptions, the revenue detail and follow-up procedures, the multi-period net sales basis, the trial balance PDF's contra footnote and debit-revenue procedure, and the pre-flight cost of sales note describe what is looked for; no logic change recorded (`MP-r1-2ec3429d` and `TB-r1-8083f866` stay); memo snapshots re-recorded after review. Sprint 1111 (43D): `tests/test_sprint1111_trigger_words_not_printed.py` reads the engines' own lists and fails if a public page prints one of the four lists' words as an example, or a memo's literal text or follow-up procedure prints a withheld list's.
- [x] **44** · Memo and score fixes before the samples: `prompts/44-p43-memo-and-score-fixes-before-the-samples.txt`. After 22, before 27. Done 2026-12-27 as Sprints 1112–1116 (`7441f2b3` / `131607e1` / `312400fd` / `58a8fe07` / `91f62b30` + `39690bff`), branch `prelaunch-queue`; report `prelaunch/reports/44-p43-memo-and-score-fixes-before-the-samples.md`. Sprint 1112 (44B): a combined-sheet trial balance whose total is out of balance gets the single-sheet exception row (first, high, material) and its +60 points; one definition (`_out_of_balance_entry`, audit/pipeline.py); trial balance methodology `TB-r2`. Sprint 1113 (44C): memo text names each setting as `{field}` and prints the value of the run from its methodology record (`shared/memo_run_values.py`): three-way match, AP, fixed asset, inventory, AR aging, revenue, payroll and journal entry memos, the residual value follow-up; percentages the accrual, multi-period and journal entry texts rounded are exact; the AP just-below table prints the limit each payment was compared with (it always printed $10,000). `JE-r1` stays. Sprint 1114 (44A): the classification check a combined-sheet analysis skips has no score and no issue count in the response (`skipped`, `skip_reason`, the reason the methodology record gives); the page shows "Not run" with it, the PDF intake table says so for unrecognized account types; a failed analysis has no score either; no logic change (`TB-r2`). Sprint 1115 (44D): the holiday-posting follow-up procedure no longer cites ISA 240; the procedure stays, and the methodology page note no longer says the memo disagrees. Text only, no methodology change. Sprint 1116 (44E): "Sprint NNN" removed from the Reciprocal Entries description, the fixed asset memo depreciation text, the published subprocessor list and the internal typography page; a guard test reads every backend string, the published policies and the frontend text. No methodology change (JE recorded, stays r1).
- [x] **27** · Public sample reports: `prompts/27-p17-public-sample-reports.txt`. After 8, 9, 14, 21, 22, 43, 44. Done 2026-12-27 on `prelaunch-queue`; report `prelaunch/reports/27-p17-public-sample-reports.md` (it lists a pre-flight error and memo defects that need a sprint): Sprint 1117 (`ee49ed94`) (17A): the memo regression harness reads fixed inputs in `backend/tests/fixtures/memo_render_inputs.py`; the bank rec memo's AR reference is set there, so its case no longer depends on test order (snapshot unchanged). Sprint 1118 (`d73b2d74`, 17B): `backend/generate_sample_reports.py` builds the 21 samples from synthetic files (`sample_report_data.py`) through the live routes; same text on every run. Sprint 1119 (`8121d96f`, 17C, 17D): new samples, public copies, memo images and `/demo` page counts, and `test_sample_reports_current.py`, which fails when a committed sample is not what the product prints.
- [x] **45** · Accounting and audit citations made right: `prompts/45-p44-accounting-and-audit-citations-made-right.txt`. After 22, 27, 43, 44. Done 2026-12-27 on `prelaunch-queue` as Sprints 1120–1124 (`edf13c11` / `b07a7bfa` / `cbfdc354` / `19224c48` / `4e2ee64e` + `a84cebb9`); report `prelaunch/reports/45-p44-accounting-and-audit-citations-made-right.md` (asks the owner about the 2025 AICPA sampling guide and the ifac.org links). Sprint 1120: `backend/standards_registry.py` holds every cited standard with its official title, edition and applicability note, `SUPERSEDED` and, per tool, the standards named with a reason (`NAMED_BY_TOOL`); the memos, reference tables, methodology records and CSVs read it; GASB 16 and the loosely related citations are out (R1–R4, R6, R7). No test, threshold or score changed. Sprint 1121: the website reads the same registry (`content/standards.generated.ts`; tool footers and the ledger from the tool's tuple); notes print under their own standard; guides, badges and the methodology page corrected. Sprint 1122: CLAUDE.md, the user guide, product vision, report spec, features/status.json and the ISA 450/520 coverage documents agree (R5, R6). Sprint 1123: guards in `test_citation_consistency.py` (registered codes, titles and editions, no superseded code, per-tool relevance, applicability sentences). Sprint 1124: the 21 samples, five public copies and the diagnostic memo image rebuilt; `/demo` page counts 15 (journal entry) and 12 (AP).
- [ ] **46** · Defects the samples show: `prompts/46-p45-defects-the-samples-show.txt`. After 27, 43, 44, 45. In progress on `prelaunch-queue-2`. Sprint 1126 (46A 1, 12): a pre-flight, population profile, expense or accrual run with an engagement linked no longer answers 500 (diagnostics are kept in the activity feed with the engagement, not in the workpaper trail); pre-flight reports amounts it cannot read and blank account names; one readiness assessment everywhere, never Ready with a high-severity issue; the memo gets its balance check and score breakdown.
- [x] **PR #508 review (Codex P1)** · Sprint 1125: a reinstated account is never erased from a stale deletion batch. `purge_terminated_accounts` re-applies the cutoff when it fetches each account, under a row lock; `erase_account` (scheduled path) re-checks under a lock held through the deletion that the row still carries the termination the run selected, else `ERASURE_NOT_DUE` (the provider steps commit first, which releases the earlier lock); `reinstate_account` takes the same lock and returns False when the account is already gone. `tests/test_sprint1125_deletion_reinstatement_race.py` (5 of 7 fail on the old code). Same day, CI fixes on the PR: `d1160496` (Jest runs in US Eastern from the config; the per-file TZ was a sandbox copy) and `84ad6bac` (the `.xls` fixture zip is byte-identical on every OS; the loop-stall bar 50% → 75% of the old path).
- [x] **32** · Settings and features with no effect, hidden: `prompts/32-p31-unused-settings-and-parked-features-hidden.txt`. Done as Sprints 1028 (`8f8cc920`), 1029 (`c1b9e842`), 1030 (`e5e6fcc4`), 1031 (`5a77e834`), 1071 (`6f87e4c8`) and 1072 (`3f1478d3`), branch `prelaunch-queue`; report `prelaunch/reports/32-p31-unused-settings-and-parked-features-hidden.md` (policy/legal wording for order 26; 32G: order 30 leaves the four alone, order 31 may drop the label dates — recommend keeping labels verbatim). Sprint 1028 (32A): the practice settings page no longer shows the weighted-materiality editor (no analysis applies the weights) and its save leaves `weighted_materiality` out, so a stored value is kept (backend test: PUT without the key leaves it unchanged); "Weighted thresholds" bullet removed from the settings hub; field, validation, OpenAPI, `practice_settings.py`, types and the editor component kept and labelled parked. Sprint 1029 (32C): engagement risk dashboard engine and memo labelled parked (no route, OpenAPI entry or screen; the TB "Risk Dashboard" is a different feature). Sprint 1030 (32D): `adjusting_entries.py` labelled parked (no route or `/audit/adjustments` operation); the `INDEPENDENCE_NOTE` comment no longer lists adjusting entries (the note shows on intercompany and financial statements, no adjusting-entries screen exists); SUM "Passed AJE" and "Adjustment Posted" unchanged. Sprint 1031 (32E, page and pricing): nothing writes `TeamActivityLog`, so the Team Dashboard drops the Team Activity section (filters, table, Export CSV) and the "Active (30d)" / "Top Tool" cards; the settings hub card drops "Tool adoption" / "Activity export"; pricing says "Admin dashboard" (feature line and FAQ), no "Activity Logs" row; model, routes and hook functions labelled parked; `activity_logs` entitlement unchanged. Sprint 1071 (32E, routes; CEO yes 2026-12-24): `GET /admin/team-activity` and `GET /admin/export-activity-csv` answer 501 `TEAM_ACTIVITY_NOT_AVAILABLE` ("Team activity history is not available yet.") after `require_verified_user` and `_get_admin_org`, so 401/403/422 come first; the query code is kept in `_team_activity_rows` / `_team_activity_csv` (labelled parked, tested directly); `TeamActivityEntryResponse` kept and labelled (no longer in the OpenAPI snapshot); four success tests and order 34's verified-owner test expect 501; route snapshot regenerated. Sprint 1072 (32F): the sources-page rule "Intercompany imbalance (single TB)" says counterparties are parsed from the account name (no customer can supply a mapping); `intercompany_resolver.py` and the `Engagement.intercompany_counterparties` column labelled parked; column, resolver, parameter and tests unchanged; stored-data passages listed for order 26.
- [x] **33** · Skipped tests out of the composite score: `prompts/33-p32-skipped-tests-out-of-the-composite-score.txt`. Done as Sprint 1032 (`3049d474`, branch `prelaunch-queue`); report `prelaunch/reports/33-p32-skipped-tests-out-of-the-composite-score.md`. Sprint 1032: `shared/test_aggregator.calculate_composite_score` leaves results marked `skipped` out of the base score's denominator, the multi-flag counts and the top findings (no test ran → 0, LOW); revenue's internal `excluded_from_score` marker removed; AR keeps its own pre-filter (scores unchanged); fixed-asset and inventory results gain `skipped`/`skip_reason` (API schemas, OpenAPI) on every not-run path, incl. five zero-eligible-row cases (FA-T11 without a method, FA-10 without descriptions, IN-03 without extended values, IN-06 unreadable dates, IN-T10 without a usable price); memo Section III prints "Not in the score: N tests did not run: …" and the summary adds "and are not in the score"; AR scope line reads "Tests Not Executed"; methodology and guide text say "Tests that did not run are left out of the score." No standard-fixture score moved (floors hold them).
- [x] **34** · Three safeguard decisions: `prompts/34-p33-three-safeguard-decisions.txt`. Done as Sprints 1033–1035 (`163a693b` / `67065a89` / `bf65bee2`, branch `prelaunch-queue`); report `prelaunch/reports/34-p33-three-safeguard-decisions.md`. Sprint 1033 (34A): `GET /admin/overview`, `/admin/team-activity`, `/admin/usage-by-member` and `/admin/export-activity-csv` declare `require_verified_user` (unverified owner → 403 EMAIL_NOT_VERIFIED, real tokens); `/admin/export-activity-csv` removed from the export walk's exemption table. Sprint 1034 (34B): `GET /auth/account/export` stays open to unverified accounts (data-subject access), pinned by a comment on its dependency and `test_unverified_account_can_download_its_own_data` (real token, own data only); the walk's exemption reason points at the test. Sprint 1035 (34C): command palette `palette_select` and `palette_empty_search` beacons send `query_length`, not the typed search (new `GlobalCommandPalette.test.tsx`); every other `trackEvent` property is a constant or an identifier.
- [x] **35** · AR credit memos and payroll shared-account evidence: `prompts/35-p34-ar-credit-memos-and-payroll-shared-evidence.txt`. Done as Sprints 1036–1037 (`909ac150` + snapshot fix `9356e020` / `f1226d17`, branch `prelaunch-queue`); report `prelaunch/reports/35-p34-ar-credit-memos-and-payroll-shared-evidence.md`. Sprint 1036 (35A): AR-01b (`ar_sl_negative_invoice`) builds its flag's entry through `_sl_to_entry` like every other sub-ledger test (the raw `ARSubledgerEntry` had no `entry_source`, so any sub-ledger with a credit memo made `POST /audit/ar-aging` answer 500 on response validation); flags, severity, issue, details, score and memo unchanged; the CSV Date column now shows the invoice date on AR-01b rows; frontend `AREntryData.entry_source` matches the schema's four values; `tests/test_sprint1036_ar_credit_memo_entries.py` (route test, every AR key flags and validates, all 9 flagged-entry tools answer 200 on hostile input). Sprint 1037 (35B): PR-T10 lists each shared bank account once in the test result's `shared_account_groups` (group ID B1…, match type, masked account as before, sorted names, employee count, flagged rows, rule); each bank-account flag carries `account_group` and `employee_count` instead of `shared_employees`; flags, order, issue, severity, confidence, counts, score, memo text and CSV bytes unchanged; address flags (fixed size) unchanged; the payroll compact export specs drop the groups; response schema, OpenAPI snapshot, export specs, frontend types and the sample PR-T10 fixture updated; 100,000 rows 423 MB → 161 MB, 4,000 rows on one account now twice 2,000 (was four times); `tests/test_sprint1037_payroll_shared_account_groups.py`, `test_sprint1008` rebuilds the old lists from the groups.
- [x] **36** · Export sharing: create, list and revoke: `prompts/36-p35-export-sharing-create-list-revoke.txt`. Done as Sprints 1038–1043 (`a3bd2f13` / `43521006` / `64b78094` / `a5f122e5` / `1a983b9e` / `b4ad6384`, branch `prelaunch-queue`); report `prelaunch/reports/36-p35-export-sharing-create-list-revoke.md`. Sprint 1039 (36B): frontend `ExportShareInfo` is `ExportShareResponse` field for field (`id`, `tool_name`, `export_format`, `shared_by_name`, times, `access_count`, `single_use`, `has_passcode`); the shares page renders `tool_name` / `export_format` and keys rows by `id` (Tool and Format cells were blank, every row had the same key); `ExportShareInfo` ↔ `ExportShareResponse` added to `test_sprint_890_frontend_wire_types.py`; new `ExportSharingPage.test.tsx`. Sprint 1040 (36C): revoke is `DELETE /export-sharing/shares/{share_id}`, creator only (the token-based DELETE is gone: it needed the raw token, which is stored only as a hash and never listed, so the page sent `DELETE /export-sharing/undefined` and got 404); it commits `revoked_at` then `_retire_share` (file, then row once the delete is confirmed; a failed delete leaves the revoked row for the purge); another user's ID, a missing ID and an already-purged share answer the same 404; hook and page revoke by ID and drop the row only on success; OpenAPI snapshot regenerated; `tests/test_sprint1040_share_revoke_by_id.py`, page tests for revoke success and failure. Sprint 1038 (36A): share links can be created: `apiDownload` returns the `X-Paciolus-Export-Token` header as `exportToken`; `createShare` sends `tool_name` / `export_format` / `export_data_b64` / `export_token` (it sent `tool` / `format` / `data`: every call 422) and returns the share with `share_token`; new `ShareLinkControl` (Professional+ only, `FeatureGate` hidden) runs the export itself, offers passcode and single use, shows the server's refusal, and shows `<origin>/shared/<token>` once with Copy and the `shareLinkHours` lifetime; wired into `SingleFileTestingPage` (AP, payroll, fixed assets, inventory), AR aging, JE, revenue, three-way match (via `useTestingExport.fetchExport`), `DownloadReportButton` and the four TB export sections (via `useTrialBalanceExports.shareExport`, which now builds each download and share request once); share refusal messages added to the safe-message list; nothing written to browser storage; tests: contract test against the OpenAPI `CreateShareRequest`, `downloadAdapterExportToken`, `ShareLinkControl` (plan gate, weak passcode, lifetime 24/48 h, link shown once), both hook test files rewritten, backend `tests/test_sprint1038_share_create_flow.py` (memo + CSV exported, shared and downloaded byte for byte through GET and POST). Sprint 1041 (36D): a downgrade doesn't end a link, so seeing and revoking links needs only a signed-in account: the shares page no longer sits inside `FeatureGate export_sharing`; the settings hub shows the Export Sharing card to plans with sharing and to anyone with at least one live link (it lists shares only for plans without sharing); creating stays plan-gated (backend and the Share link control); tests: Solo user with a live link sees it, revokes it, sees no share control; Solo user with no links sees no card. Sprint 1042 (36E): confirmed — share times read back from the database were naive (`2026-12-24T06:13:37.152580`, no offset), so a browser read them as local time (US Eastern countdown ~5 h long); `ExportShare.to_dict` writes `created_at` / `expires_at` / `revoked_at` as UTC with `+00:00` (list and create); `tests/test_sprint1042_share_times_utc.py`, `ExportSharingTimeZone.test.tsx` (America/New_York, fixed clock: 24h 0m, not 29h). Other naive datetime responses listed in the report, not changed. Sprint 1043 (data handling): `tests/test_sprint1043_share_data_handling.py` checks through the real routes and the purge (R2 faked) that a revoked share's file goes at revoke (or the next purge when the delete fails), a consumed single-use share's at the next purge, an expired share's when opened or at the next purge, an abandoned pending upload's after the 10-minute grace, and an untracked file at reconciliation; all pass, no code change.
- [x] **37** · Closed-account data deleted on schedule: `prompts/37-p36-closed-account-data-deleted-on-schedule.txt`. Done as Sprints 1060–1065 (`8bd38b1d` / `8a8bbca5` + `24b29e9f` / `0810d8b5` / `7893ce99` / `5a7ea406` / `2f352125`, branch `prelaunch-queue`); report `prelaunch/reports/37-p36-closed-account-data-deleted-on-schedule.md`. The job ships in dry run; owner question (does the 2026-10-24 approval cover terminations the user did not ask for?) and CEO action 6b before switching it on. R2 keeps a deleted record at most 63 days, about 92.5 days from termination (over 90; options for order 26 in the report). Sprint 1060 (37A): `users.terminated_at` (UTC, nullable) and `users.termination_reason` (`TerminationReason` code: customer_request, terms_violation, nonpayment, other) added, migration `c1060a7e5d21` (after `b987c4d2e1f0`); tests prove the columns after migration and that cancellation, an unpaid downgrade, dunning expiry, a dispute, admin force cancel and removal from an organization all leave `terminated_at` NULL (`tests/test_sprint1060_termination_columns.py`). Sprint 1061 (37B): superadmin routes `POST /internal/admin/users/{id}/terminate` (reason code; sets `terminated_at`, `is_active=False`, revokes every session as "revoke all sessions" does; 409 with the erasure codes or `TERMINATION_LIVE_SUBSCRIPTION` before recording anything; a second call changes nothing), `GET /internal/admin/terminations` (pending, with due date = +30 days) and `POST /internal/admin/users/{id}/reinstate`; audit actions `ACCOUNT_TERMINATED`/`ACCOUNT_REINSTATED` (migration `c1061b4f8e30`); `services/account_termination.py`; tests `tests/test_sprint1061_terminate_route.py` (login of a terminated account issues tokens that then answer 403, unchanged). Follow-up: the migration declares `ADDED_ENUM_LABELS`, which `tests/test_migration_baseline_sprint_901.py` now applies after the label fix (the static label test modelled only the baseline and failed on the new labels); its PostgreSQL downgrade rebuilds `adminactiontype` without them and refuses while an audit entry uses one. Sprint 1062 (37C): `cleanup_scheduler.purge_terminated_accounts` + hourly job `account_deletion` (in `_EXPECTED_INTERVALS`, under the job lock): accounts terminated 29.5+ days ago, oldest first, batches of 20 within a 300 s budget, each through `erase_account` (its `account_erased` event now records source "scheduled termination", the erased user ID and the termination date for these); refusals and provider failures counted by code; counts-only log, ERROR when an account is past 30 days or an erasure failed; gauge `paciolus_terminated_account_oldest_seconds`; Sentry cron check-in `account-deletion-hourly` (3 h margin) when a DSN is set. Setting `ACCOUNT_DELETION_JOB_MODE` (off / dry_run / on; default dry_run; unknown values stop startup), documented in `docs/ops/ENVIRONMENT_VARIABLES.md` and `.env.example`; CEO action 6b to switch it on after the order-37 question. CLI `backend/scripts/purge_terminated_accounts.py` (dry run by default). Tests `tests/test_sprint1062_account_deletion_job.py`. Sprint 1063 (37D): `tests/test_sprint1063_erasure_reaches_every_table.py` walks `Base.metadata` after `import_all_models()`; every column with a foreign key to `users.id`/`organizations.id` or named `user_id`, `*_user_id`, `*email*` (53 today) must be classified deleted / nulled / reassigned / kept with a reason, so a new table fails until its treatment is decided; a populated erasure of a personal account, a firm owner alone and a firm member asserts nothing deleted or nulled still points at the account and the nulled rows survive. Every treatment in the map confirmed; `checkout_attempts`/`promo_redemptions` are emptied by ON DELETE CASCADE in the test database (foreign keys enforced), so no explicit delete was added. No production code changed. Sprint 1064 (37E): `tests/test_backup_scripts.py` simulates two years of daily backups through `select_retention` with the defaults and asserts the longest a deleted record survives in R2 is 63 days (deletion just after the last backup of a 30-day month); a second test pins the defaults (30 daily, 3 monthly). Retention unchanged. `docs/runbooks/backup-restore.md`: stale "30/12 retention" corrected, the 63-day figure and its conditions stated. Neon history window read live through the read-only Neon MCP: 604800 s (7 days) on 2026-12-24 (`NEON_API_KEY` is not in this environment, so `verify_backup_integrity.py` was not run). Sprint 1065 (37F): `docs/runbooks/account-deletion.md` describes the new flow: record a termination with the terminate route on the day; the job erases by day 30 (ships in dry run, so due accounts are erased by hand until it is switched on); weekly check of the terminations list and the overdue alarm; 409 blocks resolved by hand; CLI dry run; emailed deletion requests still erased at once; clock start and backup figures (63 days after deletion, about 92.5 from termination, Neon 7 days). Register guidance and the 503 partial-cleanup notes kept.
- [x] **38** · Team Dashboard that matches its API: `prompts/38-p37-team-dashboard-matches-its-api.txt`. DEFINITION approved 2026-12-24. After 32, 34. Done as Sprints 1079–1082 (`b22eca12` / `4852c9d7` / `4dd7f915` / `5a8aa721`, branch `prelaunch-queue`); report `prelaunch/reports/38-p37-team-dashboard-matches-its-api.md`. Sprint 1079 (38B): the member table shows `user_name` under "Member" (it read `email`, which the API never sends); the page test runs the real hook against the API's bodies. Sprint 1080 (38A + 38C): `GET /admin/overview` sends `uploads_this_period` (the firm's `uploads_used_this_period`, on the owner's subscription) and `uploads_limit` (0 = unlimited) instead of `uploads_this_month`; `GET /admin/usage-by-member` sends `analyses_run`, `top_tool` (label) and `last_active` from ToolActivity in the same allowance window (`entitlement_checks.upload_window_start_for`) instead of `uploads`; the page labels say so, with a note that failed runs are included. `test_sprint_890_frontend_wire_types.py` now pins both dashboard types and the hook's /admin paths and query parameters to the OpenAPI snapshot; the parked team activity mismatch is an exact allowlist. Tests `tests/test_sprint1080_team_dashboard_figures.py`. Sprint 1081 (38D): the member table has a row for every member (0 runs included), most runs first, then by name. Sprint 1082 (38E): `tests/test_sprint1082_team_dashboard_end_to_end.py` signs a seeded firm's owner in through `/auth/login` and asserts both bodies, which are the fixture the page test renders (`team-dashboard-responses.json`); `scripts/seed_e2e_user.py` seeds a firm when `E2E_FIRM_USER` is set and `frontend/e2e/team-dashboard.spec.ts` (in the e2e-smoke job) checks the page in a browser.
- [x] **42** · Approved legal and policy wording: `prompts/42-p41-approved-legal-and-policy-wording.txt`. After 20, 26, 41. Every row approved by the owner 2026-12-24. Done as Sprints 1083–1087 (`6001b55d` / `70d722e5` / `e0aa8a10` / `8791c49b` / `0777d682`, branch `prelaunch-queue`); report `prelaunch/reports/42-p41-approved-legal-and-policy-wording.md` (CEO action 6b goes with the deploy: the published 30-day deletions depend on it). Sprint 1083 (42A): the Terms carry rows T1–T7 as approved (formats by reference to the pricing page, no bulk upload on Enterprise, what cancelling does, deletion within 30 days of termination and out of backups within 90 days after that, cancelling is not termination, the currency-rate exception, the daily backup); effective date December 24, 2026. Sprint 1084 (42B): DPA 2.1-draft carries rows D1–D2. Sprint 1085 (42C): the Privacy Policy carries rows P1–P7 and order 41's unverified-account sentence; effective date December 24, 2026. Sprint 1086 (42D): Security Policy 3.3 and Data Handling Architecture 3.5 state the per-tool row limits, checked against `shared/row_limits.py` (`test_prelaunch20_no_hardcoded_row_limits.py`). Sprint 1087 (42E): the published-facts guard requires the Terms, Privacy Policy and DPA to state the currency, backup, 365-day security-event and 30-day deletion figures and reads their new phrasings; `tests/test_sprint1087_approved_legal_figures.py` checks the 90-day backup figure, the 7-day reminder and the pricing page's format list.
- [x] **41** · Terminations and unverified accounts: `prompts/41-p40-terminations-and-unverified-accounts.txt`. After 37. Done as Sprints 1076–1078 (`704b7fe4` / `9b1432ed` + `4bc5032d` / `57f480cd`, branch `prelaunch-queue`); report `prelaunch/reports/41-p40-terminations-and-unverified-accounts.md` (CEO action 6b: switch the job on after deploy; proposed Privacy Policy sentence for order 26). Sprint 1076 (41A): the owner's 2026-12-23/24 approval that erasure covers a recorded termination (asked for or not) is stated, with its reason, in the `no_hard_delete` justification (`guards/accounting_policy.toml`), `services/account_erasure.py`, `docs/runbooks/account-deletion.md` and CEO action 6b, which now says the job may be switched on after deploy and one checked dry run. Default unchanged (`dry_run`); no behaviour change. Sprint 1077 (41B): `cleanup_scheduler.purge_unverified_accounts`, run by the same hourly job, lock, time budget and mode: one reminder 23 days after sign-up (`email_service.send_unverified_account_reminder_email`, fresh link through `resend_verification_email`, recorded in `users.unverified_reminder_sent_at`, migration `c1077d2a9b64`; sent only in `on`) and erasure through `erase_account` at 30 days; each account is re-read and locked first, so one that verifies is never touched; terminated accounts are excluded; counts-only log, `paciolus_unverified_accounts_total`; tests `tests/test_sprint1077_unverified_accounts.py`. Sprint 1078 (41C): no behaviour change; a test pins that terminating a firm owner answers 409 `ERASURE_ORG_HAS_MEMBERS` while the firm has another member and never touches the member, and a comment in `services/account_termination.py` names the owner's decision (2026-12-24).
- [x] **28** · Monitoring and build safety: `prompts/28-p26-monitoring-and-build-safety.txt`. Done as Sprints 1050–1053 (`e66a4cc5` / `00d7d05c` / `06298075` / `f6fb8edc`, branch `prelaunch-queue`); report `prelaunch/reports/28-p26-monitoring-and-build-safety.md`. Owner action: set `NEXT_PUBLIC_SENTRY_DSN` on Vercel and redeploy (test-event steps in the report). Sprint 1050 (26B): the backend Dockerfile's builder `pip install` no longer ends in a self-copy of alembic plus `|| true`, so a failed install fails the build (reproduced: the old builder stage exited 0 with an unresolvable requirement; now exit 1); guard `tests/test_sprint1050_dockerfile_install_fails_loudly.py`. Sprint 1051 (26C): `scripts/init.sh` runs with `set -eo pipefail`, so a failed `pip`/`npm install` piped into `tail` stops the script, and it now enforces the README minimums (Python 3.12+, Node.js 22+) instead of only printing the versions; `tests/test_sprint1051_init_script_failures.py` runs the script against stub commands (old script fails 3 of 4). Sprint 1052 (26D): the expired CVE-2026-3219 exception (pip, GHSA-58qw-9mgm-455v, review date 2026-05-22; fixed in pip 26.1) is removed from `dependency-compliance.yml`, whose audit environment now upgrades to `pip>=26.1`; new `scripts/check_audit_exceptions.py` (a step in the same job, so the weekly run catches expiry) fails any `--ignore-vuln` without an advisory ID, reason, `Owner:` or an unexpired `Revisit:` date; `tests/test_sprint1052_audit_exceptions.py` (15). Sprint 1053 (26A): browser Sentry init moved from `sentry.client.config.ts` (never loaded by Turbopack) to `src/instrumentation-client.ts` (+ `onRouterTransitionStart`); new `src/instrumentation.ts` loads `sentry.server.config.ts` from `register()` and exports `onRequestError = Sentry.captureRequestError`; `next.config.js` imports `withSentryConfig` from `@sentry/nextjs/config` (the root import made every build with a DSN fail: `withSentryConfig is not a function`) and replaces the removed `disable*WebpackPlugin` options with `sourcemaps.upload`. Privacy settings, hooks and sampling unchanged. The live site ships no Sentry SDK today, so `NEXT_PUBLIC_SENTRY_DSN` is evidently unset on Vercel (owner action). Tests `sentryClientInstrumentation.test.ts` (4) and `sentryServerInstrumentation.test.ts` (3, Node env; `jest.setup.js` browser mocks now guarded).
- [x] **29** · Tests and guards that check what they claim: `prompts/29-p29-tests-and-guards-that-check-what-they-claim.txt`. Done as Sprints 1054–1059 (`58ccf0fa` / `8fe9151a` / `9283a635` / `04930977` / `a4ad3112` / `c2c7e439`, branch `prelaunch-queue`); report `prelaunch/reports/29-p29-tests-and-guards-that-check-what-they-claim.md`. No mismatch in published prices or share lifetimes; no corrected test failed. Sprint 1054 (29A): `guards/doc_consistency_guard.py` reads `backend/shared/plans.json` with the JSON parser (it searched `billing/price_config.py` for dict literals and the Terms markdown pointer, found nothing and passed; the share-lifetime parser was never called) and compares prices, seat prices and share lifetimes with the Terms page, the user guide, `plans.generated.ts` and the `pricing.ts` FAQ; a missing or empty required source is a violation; tests run the guard on the real repository and on copies of the real files with a wrong price or lifetime planted. No mismatch in published text. Sprint 1055 (29B): two tests that skipped now assert: the European-format amount test checks 1,234.50 on both sides when the parse succeeds (else the `all_amounts_zero` refusal), and the unclassified-account statement test uses a TB with one explicitly unclassified account (asserts the 1,000 imbalance, counts and the exact note) plus a control without it that balances. Sprint 1056 (29C): `tests/anomaly_framework/test_contract_compliance.py` header now says declared generator and engine contract violations fail CI and unannotated pairs are skipped (it said report-only until a later sprint); the stale "Sprint E" comments and CONTRIBUTING step 3 corrected; missing annotations stay permitted. Unannotated pairs listed in the report. Sprint 1057 (29D): `test_no_temp_files_created` renamed `test_no_data_files_remain_in_temp_directory_after_csv_analysis`; its description now says it inspects the temp directory once after the analysis for four suffixes and cannot see a file created and deleted, or one with another suffix (shown: a leftover `.parquet` passed). Sprint 1058 (29E): bulk-upload test descriptions in `test_bulk_upload_api.py` and `test_post_audit_2026_04_20_batch2.py` now say "Bulk upload is unavailable. The registered placeholder requires verification and refuses processing." (they promised a 403 below Enterprise, which no route enforces); the 501 test is renamed and runs for Solo and Enterprise; new test: an unverified account gets 403 `EMAIL_NOT_VERIFIED`. Sprint 1059 (29F): `test_pdf_parser.py`'s messy-table helper is used in a real extraction test (header read, missing cells as "", text kept, accepted by `parse_pdf`); the image-only helper (it drew a text object: 30 characters, no image) is replaced by a raster-only scanned fixture (no characters, one image, no rulings), asserted to yield no table with the scanned-content hint and a 422 from `parse_pdf`.
- [ ] **30** · Unused code, removed in stages: `prompts/30-p28-unused-code-removed-in-stages.txt`. After 1–29
- [ ] **31** · History out of the comments: `prompts/31-p30-history-out-of-the-comments.txt`. After 1–30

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
      → Sprint 982 (PR #487, merged 2026-12-21 via #498).
- [x] Financial statements on the light theme: Balance Sheet and Cash Flow text is near-invisible; Income Statement
      subtotals are faint. Contrast to AA. Done in Sprint 981.
- [x] Engagement details (client, prepared by, reviewer) reach the PDF cover (today "—"). (The PDF filename half —
      `sample_tb_demo.xlsx_Diagnostic_….pdf` — is fixed in Sprint 980.) → Sprint 983 (PR #483, merged 2026-12-21 via #498).
- Smaller: results render inside the dashed drop-zone border; drop zone copy lists "CSV, TSV, TXT, or Excel" (ten
  formats are accepted); PDF page 6 nearly empty; an identical re-upload within 5 minutes is refused (Sprint 895
  message — fine for users, a nuisance while recording).
- Measured: analysis of the sample file takes about 2 s on a local build, so "moments later" in the scripts can stay.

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
- [x] C-04 (P2, performance — needs the freeze lifted): TB and six routes do blocking DB work in `async def`.
      → Sprint 986 (PR #482, merged 2026-12-21 via #498).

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

- [ ] **Currency conversion:** single-sheet convenience conversion is implemented when account currency data and a
      saved rate table are available (`routes/audit_pipeline.py` → `shared/tb_post_processor.py`;
      `TrialBalanceResponse.currency_conversion`; `AuditResultsPanel.tsx` renders it). Multi-sheet support and further
      currency work remain parked (CEO 2026-11-30: revisit if a CPA asks for multi-currency).
- **Browser display above ~70 trillion** (decided 2026-11-30: no change): a JavaScript number shows amounts above
  ~2^46 one cent off; that range does not matter for this product.

### Sprint 887: Generated wording states no audit conclusions, matches the results, cites correctly
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Review the drafted PR-T12 / PR-T13 suggestions (12D) and the 163-row old/new procedure table
      (`reports/sprint-887-wording.md`).
- [ ] Decide whether the anomaly summary gets a download button (today no page offers it; `fill_from_saved` is API-only).
**Open — engineering**
- [x] Regenerate `sample-reports/` and the public JE sample memo (wording changed again). **Done 2026-12-27 as Sprint 1119:**
      one script builds them from synthetic files, so the file described below is no longer needed.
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

- [x] → Sprint 987 (PR #480, merged 2026-12-21 via #498; 38 indexes, not 26). One Alembic migration dropping the 26 `primary_key=True, index=True` duplicate indexes and
      the single-column indexes covered by composites (`ToolActivity.user_id`, `TeamActivityLog.organization_id`).
      Mind Sprint 741c/797 chain-vs-ORM guards.
- [ ] Convert `RequestId`, `SecurityHeaders`, `Impersonation` middleware from `BaseHTTPMiddleware`
      to pure ASGI — **benchmark first**; impact unmeasured.

### Sprint 781: Demand validation (CEO-led, engineering-supported)
**Status:** PENDING — the gating item for all remaining product work.
**Priority:** P0 by expected value, even though it ships no code.
**Source:** `reports/launch-readiness-assessment-2026-10-19.md` §G.

No artifact in 770+ sprints records an unaffiliated practising CPA being asked whether they would pay $100–$1,000/mo. The nightly lead scout returns zero across five themes; Phase 3 is the CEO self-testing. This is the largest unvalidated assumption in the system, and with a soft launch date there is no reason to keep deferring it behind engineering work.

**Sequence:**
1. Read the `waitlist_signups` count. It decides whether outreach is warm or cold and is the single most informative number not currently in any report.
2. Get 5–10 practising CPAs through the marketing demo and then the free tier on **their own** trial balance. Watch where they stall; do not guide them.
3. Ask the price question directly and early.

**Engineering support:** none required up front — the public demonstration and the free tier (TB + flux, view-only, 10 uploads, 3 clients) already support exactly this motion. The public demonstration is implemented in `frontend/src/app/(marketing)/demo/page.tsx` and uses the product image registry and tool ledger.

**What it decides:** B-6 through B-9 (service-invoice two-way match, impairment screen, judgmental sampling, assertion-coverage worksheet) are currently ranked by internal priority scores, which are guesses about user behaviour. Five CPAs replace four guesses with observations. **Do not build any of the four until this sprint reports.**

---

