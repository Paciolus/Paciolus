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
> **Production:** backend live at `7e63130d` (#408 Sprint 921, verified 2026-12-08 00:22 UTC) — verify the Render live SHA equals `main` at the start of the next session. Frontend talks to **`https://api.paciolus.com`** (Phase 4.3 step 4 done; `onrender` stays as rollback).
> **Merged and verified tonight:** #393 handoff · #389 Sprint 915 Resend (email back up; signup + contact form tested on
> production) · #385 Sprint 914 auth (migration `f914b2c6d1a3` ran) · #394 Sprint 917 multi-period fixes · #336 Sprint 860
> tax tables (2025 + 2026 signed off by Collin McGee; sources shown to users; #379 fallback closed — the 12-16 hazard
> is gone) · #392 Sprint 916 account-number key (+ Codex P1 fix: name-keyword engines read the name) · #390 Sprint 823
> report + these records. **No open PRs except the held Dependabot majors (#343, #350, #351).**
>
> **CEO — in this order** (detail in `ceo-actions.md`; updated 2026-12-07 late):
> 1. Done 2026-12-08: Sprint 923 merged (#411, `ca326036`) and verified live.
> 2. Done 2026-12-08: `/mcp` sign-ins (Neon read-only verified; Stripe MCP sandbox, writes allowed after re-auth) and `stripe login`
>    (sandbox). Sandbox rehearsal passed (see Phase 4.1).
> 3. **Business bank account:** applied 2026-12-07 (details in the private books). On approval, tell a session the date
>    and last four digits; then Phase 4.1 (Stripe live).
> 4. A2 email finish (test mail from a non-Gmail sender, support@ auto-reply, DMARC `rua=`); delete the SendGrid API key.
> 5. Optional: a `$.status == healthy` assertion on Sentry uptime monitor 11126252 (UI only).
> 6. Every Monday: `docs/runbooks/account-deletion.md` (CO-5). One-time: `python scripts/set_superadmin.py --email <you>`
>    in the Render Shell.
>
> **Engineering next (a session):** 2026-12-07 — Sprints 918–921 merged and live (919 `e21dd983`, 920 `6c34908f`, 921
> `7e63130d`); A1 and the 914 cookie check passed; QA client deleted. 2026-12-08: #405 + #409 merged; Stripe sandbox
> checkout rehearsal **PASSED** locally (Phase 4.1 note); Sprint 923 (sign-in forms POST) merged `ca326036` and verified live; Sprint 922 (dashboard links + two P3s) is queued, pre-freeze only if time allows.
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
> - **Launch-window merge freeze: CANCELLED (CEO, 2026-12-11)** — the CEO found things across Paciolus that need
>   adjusting; work keeps merging and launch is likely postponed for a short period (no new date yet). Was: 2026-12-11 → 2026-12-22, only launch blockers and production defects merge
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
> - [x] **Sprint 915 (P0) — replace SendGrid with Resend. LIVE + VERIFIED 2026-12-06** (#389, `722fc4c0`; signup and
>       contact form tested end to end). Left (CEO): delete the SendGrid API key (it already answers 401). History archived.
> - [x] **Sprint 860** — #336 merged 2026-12-06; post-merge check passed (sources shown on W-2 and 1099 pages).
> - [x] **Sprint 868 / Phase 4.3** — `api.paciolus.com` live 2026-12-06 (runbook `docs/runbooks/api-domain-cutover.md`,
>       all five steps done; step 5 computer checks 2026-12-07, A1 iPhone 2026-12-07). `onrender` stays as rollback.
>       Vercel CLI note: `vercel env rm NAME production` removes the variable from *every* environment; re-add each.
>       `api.paciolus.com` is also the Stripe webhook target. History archived.
> - [ ] **Phase 4.1 / Sprint 447** — Stripe live at Pricing v3, Solo only; one real-money checkout verified, then refunded.
>       4.3 done (2026-12-06); now waits on the business bank account. **Step-by-step guide:
       `docs/runbooks/stripe-live-cutover.md`** (2026-12-08). **Sandbox rehearsal PASSED 2026-12-08**
>       (local app + `stripe listen`): Solo $100/mo checkout with 7-day trial → 5 webhooks 200 → tier SOLO trialing →
>       trial ended → $100 test charge → in-app cancel (ends at period end) → refund + immediate cancel → tier FREE.
>       Sandbox now has Solo v3 prices (`solo_monthly_v3` $100, `solo_annual_v3` $1,000; old $50/$500 prices archived 12-08)
       and the corrected Solo description.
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
>       - #350 **stripe 16 → 17:** HOLD until Stripe live (Phase 4.1) is verified; then pin `stripe.api_version`
>         explicitly and upgrade as its own change with a test-mode checkout (17.1 moves billing to `2026-11-18.endive`).
>       - #351 **gunicorn 23 → 27:** after launch (stricter HTTP parsing; eventlet worker gone — unused).
>       - #343 **eslint 10:** wait for `eslint-plugin-import` to accept eslint 10 (`ERESOLVE` today).
> - Partial sprints parked by the freeze are listed below with their open items.
>
> **CEO asks**
> - [~] **Stripe + Neon MCP:** registered 2026-12-07 (`claude mcp list`; Stripe OAuth, Neon `?readonly=true`). Left:
>       restart Claude Code → `/mcp` sign-in — Stripe: sandbox only; Neon: "Allow writes" unchecked.
> - [ ] **Sprint 781 demand validation:** the `waitlist_signups` count; unguided CPA sessions on their own TB; the
>       price question. Success: ≥1 Solo checkout paid by someone outside the CEO's network within 30 days of Stripe going live.
> - [x] **Render:** health-check path `/health/live` — done by the CEO 2026-12-05 (confirmed via the Render API).
> - [x] **Uptime monitor (O-3):** Sentry uptime monitor 11126252 on `https://api.paciolus.com/health/ready`, every 5 min,
>       2 failures → email (alert rule "Outage or missed backup"). Optional: a `$.status == healthy` assertion (UI only).
> - [ ] **A2 — email (P0), finish:** DNS done 2026-12-04 (ImprovMX catch-all → your Gmail). Done 2026-12-05/06: ImprovMX
>       account email confirmed (CEO); the contact-form test mail arrived in the inbox. Left: reply through ImprovMX's SMTP
>       (Gmail "send as" fails DMARC `p=quarantine`); confirm `CONTACT_EMAIL` on Render (default `contact@paciolus.com`);
>       add `rua=` reporting to `_dmarc` (QP-3) and an auto-reply on support@ restating "1–2 business days" (QE-13).
> - [x] **A7 — email sending → Resend (Sprint 915), done 2026-12-06.** History archived.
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
> - [~] **Business bank account (before Stripe live, Phase 4.1):** applied 2026-12-07 (details in the private books, not
>       this repo). On approval: point Stripe payouts at it, move the recurring vendor charges (Render, Neon, Vercel,
>       Anthropic, OpenAI) to the business card, and tell a session so the private books record the account.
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
> Completed sprints: `tasks/archive/sprints-918-921-details.md` (2026-12-07), `tasks/archive/todo-cleanup-2026-12-07.md` (done items shortened 2026-12-07), `tasks/archive/sprints-860-914-916-917-details.md` (2026-12-06), `tasks/archive/todo-cleanup-2026-12-05.md` (902, 909–911, 913 and the parked stubs), `tasks/archive/sprints-903-908-details.md`, `tasks/archive/sprints-870-896-details.md` and `tasks/archive/todo-cleanup-2026-11-25.md`.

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

### Sprint 924: Trial balance and upload error messages (launch review quick wins)
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P3 (QE-2, QE-3, QE-4, QE-11, QA-8 from the 2026-11-30 review).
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

### Sprint 923: Sign-in and password forms submit with POST
**Status:** COMPLETE — merged 2026-12-08 as `ca326036` (#411). **Priority:** P1.
Found in the 2026-12-08 sandbox rehearsal: clicking sign-in before the page finished loading sent
`/login?email=…&password=…` — a `<form>` without `method` submits as GET before React hydrates, putting the password
in browser history, server/proxy logs and Referer headers. Fix: `method="post"` on login, register, reset-password,
forgot-password and the shared-export passcode form. Guard: `src/__tests__/SensitiveFormsPostMethod.test.ts` (fails on
the old code: 2 of 3). Checks: tsc clean, eslint clean, jest 2,309/2,309, `npm run build` passes.
- [x] Post-merge (2026-12-08): Vercel deploy of `ca326036` succeeded; live HTML of `/login`, `/register` and
      `/forgot-password` shows `method="post"` on the form (`/reset-password` renders no form without a token).

### Sprint 922: Dashboard stat boxes open the page behind the number; two portfolio/TB small fixes
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P3 (usability, not a launch blocker). **When:** before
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

### Sprint 925: Small backend fixes — UTF-16 text uploads, Idempotency-Key in CORS
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P3 (launch review quick wins QE-6, QP-12). **Agents:** Executor, Critic.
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
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P2 (auto-renewal acknowledgment; reassures the buyer).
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

### Sprint 929: A blank Account Name cell no longer crashes the TB analysis
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P0 (production defect — HTTP 500). **Agents:** Executor, Critic.
Branch `sprint-929-blank-name-crash`. Backend only, no migration. Found 2026-12-11 by the overnight evaluation
(`reports/tb-evaluation-2026-12-11.md`, P1-5) and reproduced by the session.
- [x] With an Account Number + Account Name file, a row with an empty name — or a trailing empty row, which Excel
      exports often carry — raised AttributeError (`'float' object has no attribute 'lower'`): under pandas 3
      `astype(str)` keeps a missing cell as NaN, and the route catches only ValueError / KeyError / TypeError, so the
      user got a 500. `streaming_auditor._text()` reads the account, name, type, currency and subtype columns with a
      missing cell as "". The unnamed account is kept under its number.
- [x] Tests: `test_sprint929_blank_name_cells.py` (4; both input files crashed on the old code).
- [x] CEO merges — #420 merged 2026-12-11 as `8a362543`; Render live at `8a362543` (verified 17:08 UTC).
- [ ] Post-merge: upload a CSV with a trailing empty row (`,,,`) → the analysis runs.

### Sprint 931: Going concern indicators are withheld when unclassified balances exceed materiality
**Status:** IN PROGRESS. **Priority:** P1. **Agents:** Executor, Critic, Accounting Expert.
Branch `sprint-931-gc-unclassified`. Backend only, no migration. From the 2026-12-11 evaluation
(`reports/tb-evaluation-2026-12-11.md`, P1-1): accounts the classifier leaves "unknown" are outside every category
total, so on a balanced nonprofit TB with a $40,000 surplus the going-concern section stated "Net loss of $180,000"
and "Total equity is negative" as fact.
- [x] `compute_going_concern_profile` takes the unclassified count and absolute balance. An unknown account could sit
      on any side, so when their balance exceeds materiality (or any balance with no materiality set) no indicator is
      computed: `evaluated: false` and `unclassified_note` says why and what to do. At or below materiality the
      indicators run and the note names what the totals leave out. `audit/pipeline.py` passes materiality and the
      `summarize_unclassified` result (now computed once, before the profile).
- [x] Export schema `GoingConcernInput` carries `evaluated` / `unclassified_note` (a not-evaluated profile cannot
      carry indicators; pre-931 profiles still validate). The PDF prints the reason instead of "No going concern
      indicators identified", and prints the note on an evaluated profile with nothing triggered.
- [x] Excel Key Ratios tab: says how many unclassified accounts (and what absolute balance) the ratios and category
      totals exclude, as the screen has since Sprint 829; `AnalyticsInput.excluded_accounts` is typed. (The
      diagnostic PDF prints no ratios.)
- [x] Tests: `test_sprint931_gc_unclassified.py` (14; the 11 going-concern tests all fail on the old code).
- [ ] CEO merges; post-merge: a TB with a large unclassified account → the PDF's going-concern section says it was
      not evaluated.

### Sprint 927: TB report — counts, coverage and intake figures agree with what the report shows
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P1 (production defect on every TB PDF). **Agents:** Executor, Critic, Accounting.
Branch `sprint-927-tb-report-coverage-metric`. Backend only, no migration. Found 2026-12-11 on the CEO's Sprint 925
check PDF (19 accounts, one $50,000 round-dollar exception, six coverage rows).
- [x] **Coverage metric:** the PDF summed the coverage rows (which its own section says are excluded from scoring):
      "Flagged Value $508,900" on a $340,900 TB, "Risk-Weighted Coverage 100.0%". Now $50,000 / 14.7%. One helper,
      `audit/risk_summary.material_exception_coverage`, serves the pipeline score and the PDF.
- [x] **Items Flagged:** `build_risk_summary` counted coverage rows — screen and PDF said "8 items, 3 high" for one
      exception. Totals and severity counts now exclude them (type counts still include them). The multi-sheet path
      never had the Sprint 668 split at all (counts, score, coverage); it now uses the same helpers.
- [x] **Balance-sheet check:** a failed check was counted under Items Flagged but shown nowhere. The PDF Executive
      Summary now shows it (assets, L + E + current-period earnings, difference) and names unclassified balances that
      are left out of the totals. `current_period_earnings` (Sprint 829) declared on the response — it was stripped.
- [x] **Data Intake Summary:** `AuditResultInput` dropped `data_quality`, so every PDF printed defaults ("0
      unrecognized", "100%", "No data quality issues"). Declared; a value not reported prints "Not reported", duplicate
      codes (never checked by the TB analysis) "Not checked"; rows skipped = excluded totals rows; blank account cells
      now reported (`null_account_codes`). "No issues" only when every count was reported and clean.
- [x] "✓ OUT OF BALANCE" — the check mark only on a balanced TB.
- [x] **Excel + CSV exports** (evaluation P1-6): the Flagged Accounts sheet listed coverage rows as "MATERIAL RISKS"
      with subtotals larger than the TB, and the CSV said "Total Anomalies 8". Coverage rows now have their own
      section / "Coverage" label outside the totals; the CSV count reads "Flagged Accounts (rows above)" and a failed
      balance-sheet check gets its own line. Coverage rows use the reference prefix TB-C in all three exports (the PDF
      gave them TB-I, the same as items below materiality).
- [x] **Codex P2 on #418:** a structural finding on an account already listed for coverage (a round $40,000 Notes
      Payable that is also the largest liability) was merged into the coverage row and dropped by the new count
      filter. It is now its own row beside the coverage row (both statements stand; `audit/rules/merger.py`). On the
      check file this surfaces the hidden finding: 2 material exceptions ($90,000, 26.4%), 6 coverage rows.
- [x] OpenAPI snapshot regenerated (three additive optional fields).
- [x] Tests: `test_sprint927_tb_report_consistency.py` (17); on the old code the file cannot import, and the old
      behaviour was shown directly (8 items, `data_quality` dropped, $508,900, "Unrecognized 0" + "no issues").
      Snapshots regenerated for the TB diagnostic only (route export pipeline + memo render). Related tests (91
      files, 3,332) pass locally; the full suite runs in CI.
- [ ] CEO merges; post-merge: re-export the Sprint 925 check file's PDF → coverage 14.7%, Items Flagged 2, a
      "Balance Sheet Equation Check" naming the $4,100 unclassified account.
- [ ] Follow-up (screen): the app does not show the failed balance-sheet check either; its anomaly count includes it.

### Sprint 928: Common expense names classified; the account number never overrides the name
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P1 (feeds every category total, ratio and the balance-sheet
check). **Agents:** Executor, Accounting, Critic. Branch `sprint-928-classifier-expense-names`. No migration.
Found 2026-12-11: "6200 Utilities" was **unknown**, so a balanced pre-closing TB failed the balance-sheet check by its
$4,100. **CEO decisions 2026-12-11:** (1) these names are expenses; (2) the number range never overrides the name, and
a disagreement is flagged to the user (the account may be misused or mislabelled).
- [x] Expense phrases (whole words, so "rent" never matches "Current"): Utilities, Utility, Electricity, Insurance,
      Rent, Telephone, Internet, Office Supplies, Supplies (0.60, review), Repairs, Maintenance, Postage, Travel,
      Freight, Commission(s), Sales Commissions, Software, Fuel, Contract Labor, **Bank Charges** (was asset), **Bad
      Debt** (was liability). Bare words weigh 0.70 — under accrued/payable (0.75), receivable (0.80) and prepaid
      (0.85) — so Accrued Utilities, Insurance Payable, Rent Receivable and Prepaid Insurance keep their category.
      Counter-forms added: Rent/Commission/Freight Income, Bad Debt Recovery (revenue); Deferred Rent, **Bank Loan**,
      **Bank Overdraft** (liability — "bank" made them assets); Allowance for Bad Debts / Doubtful / Uncollectible,
      Accumulated Amortization, Travel Advances (asset).
- [x] **Number never overrides the name** (`account_classifier.py`): the range adds weight only to a category the
      name already points to (settles "6100 Sales Commissions"); a name with no usable signal takes the range at 0.45
      (classified, flagged for review). Sprint 918's ambiguous "Deposits" rule unchanged.
- [x] **CV-7 Number/Name Mismatch** (`classification_validator.py`, low severity; app label "Number/Name Mismatch"):
      "Account number 1450 is in the 1000–1999 range a standard chart uses for assets, but the name reads as expense".
      Suppressed when more than a quarter of a chart's numbered accounts disagree (another numbering scheme).
- [x] Tests: `test_sprint928_classifier_expense_names.py` (53; on the old classifier 20 of the 21 expense names were
      wrong). `test_sprint_916_…`: "1599 ????-UNIDENTIFIED" is now an asset by its number (credit balance flagged);
      the suspense flag that test guards still holds. Classification-related tests (2,363) pass locally apart from the
      known local-only failures (stale `paciolus.db`, leftover `_pytest_tmp`).
- [ ] CEO merges (after #418); post-merge: the Sprint 925 check file shows Balanced on the balance-sheet check and no
      unclassified account.
- [ ] Not in this sprint (found by the 2026-12-11 evaluation, `reports/tb-evaluation-2026-12-11.md`): other wrong-type
      names (Owner's Investment → asset, AOCI / Income Taxes → revenue, Vehicle Expense / Equipment Rental → asset,
      Credit Card Fees → liability, construction contract accounts, nonprofit net assets).

### Sprint 932: Account names read as the wrong category or left unknown (evaluation P1-2)
**Status:** IN PROGRESS. **Priority:** P1 (feeds every category total, ratio, abnormal-balance finding and the
balance-sheet check). **Agents:** Executor, Critic, Accounting Expert. Branch `sprint-932-classifier-names-p1-2`
(built on Sprint 928; rebase after #419 merges). Backend only, no migration.
- [x] **Root cause of most wrong readings:** a word naming the object an account is about ("equipment", "vehicle",
      "investment", "asset") outweighed the word saying what it is. New step in `AccountClassifier.classify`: when
      the asset reading rests on `OBJECT_NOUNS` and another category's own words score at least 0.5 and more than
      what is left, that category wins — "Vehicle Expense", "Equipment Rental/Depreciation", and (found by the
      session) "Equipment Loan", "Vehicle Loan", "Investment Income", "Gain/Loss on Sale of Equipment". "Equipment",
      "Accumulated Depreciation - Equipment" and "Equipment at Cost" stay assets.
- [x] **Wrong category, by rule:** Owner's Investment / Contribution → equity; AOCI / OCI → equity; Income Taxes,
      Provision for Income Taxes → expense; Credit Card Fees, Merchant Fees → expense; Loan(s) to → asset, Loan(s)
      from → liability; construction contract asset ("in excess of billings") and liability ("billings in excess").
- [x] **Unknown → classified** (~55 names): lease / deferred tax / payroll / pension / warranty liabilities,
      withholdings, customer credits, asset retirement obligations; ROU assets, intangibles, leasehold improvements,
      CIP, raw materials / WIP / finished goods, money market, deferred tax asset, allowance for credit losses,
      accumulated depletion / impairment, obsolescence reserves; members' / opening balance equity, accumulated
      deficit, owner / partner draws and withdrawals, noncontrolling interest, nonprofit net assets; program service
      fees, gains; payroll, benefits, marketing, meals and entertainment, depreciation / amortization, interest,
      purchases, labor, subcontractors, G&A, R&D, workers' compensation, training, dues, management and general,
      fundraising.
- [x] **Ambiguous names** ("Consulting Fees", "Contributions", "Donations") join `AMBIGUOUS_KEYWORDS`: the chart's
      number range decides, flagged for review. Fees with no number → expense (review); contributions / donations
      with no number stay unclassified (nonprofit revenue, a for-profit expense, or capital — not guessed).
- [x] Contra accounts: draws / withdrawals (equity), purchase discounts / returns (new contra-expense list),
      accumulated depletion; the validator's contra list (CV reversed-sign and CV-7 checks) matches.
- [x] Old-vs-new diff over every account name in the test fixtures (168): 18 changed, all corrections.
- [x] Tests: `test_sprint932_classifier_names.py` (149; 85 fail on the old code — the rest guard names that must
      not change). The accumulated-* contra phrases now weigh 2.0: on the first draft "amortization" + "software"
      outweighed "Accumulated Amortization - Software" (caught by the Sprint 928 tests). Classifier-dependent subset
      (4,287) passes apart from failures that reproduce without this change (stale local `paciolus.db`).
- [x] **CEO decision 2026-12-11:** "Contributions" / "Donations" with no account number stay unclassified (nonprofit
      revenue, a for-profit expense or capital — not guessed; the going-concern section then says it was not
      evaluated). With a number, the range decides. No whole-TB inference from "Net Assets" accounts.
- [ ] CEO merges; post-merge: the evaluation's c03_qb file → Owner's Investment is equity, no abnormal-balance finding.

### Sprint 930: Current-asset / current-liability buckets; multi-sheet AR and AP
**Status:** IN REVIEW (PR pending CEO merge). **Priority:** P1 (wrong current ratio, quick ratio, DSO, DPO).
**Agents:** Executor, Accounting. Branch `sprint-930-current-buckets-multisheet-ar-ap`. Backend only, no migration.
Found 2026-12-11 by the overnight evaluation (`reports/tb-evaluation-2026-12-11.md`, P1-3 and P1-4), verified by the
session against the evaluator's hand-computed answers.
- [x] Current assets: Checking, Savings, Undeposited Funds, Money Market and "A/R" names count as current (QuickBooks
      cash names carry no "cash"/"bank"; on the evaluator's QuickBooks TB current assets were $34,800 against $71,800
      and the current ratio 1.05 against 1.95).
- [x] Current liabilities: a credit card balance and "A/P" are current; bonds payable are non-current (a "current
      portion of bonds payable" is still current — that marker is checked first).
- [x] Multi-sheet: the consolidated totals sum every `CategoryTotals` field (`dataclasses.fields`) — the hand-written
      list omitted accounts receivable and payable, so a two-sheet workbook reported AR and AP as $0 and DSO/DPO as "no
      receivables" (now AR $38,000.50, as hand-computed).
- [x] Tests: `test_sprint930_current_buckets_multisheet.py` (3; all fail on the old code).
- [ ] CEO merges; post-merge: a QuickBooks-style TB with a Checking account shows it in current assets.
- [ ] Not here: "Money Market" is not classified as an asset at all (classifier gap; Sprint 928 follow-up list).

### Sprint 933: Inventory stages and name-only current items land in the current buckets (evaluation P1-3 remainder)
**Status:** IN PROGRESS. **Priority:** P1 (current ratio, quick ratio, working-capital going-concern indicator).
**Agents:** Executor, Accounting. Branch `sprint-933-current-buckets-names`, stacked on Sprint 930 (#421); rebase after
it merges. Backend only, no migration. Pairs with Sprint 932 (#423), which classifies these names in the first place.
- [x] Current assets / inventory: Raw Materials, Work in Process / Progress, Finished Goods, Merchandise and the
      obsolescence reserve (contra) count as current assets **and** inventory (the quick ratio takes them out);
      employee / travel advances and the construction contract asset ("in excess of billings") are current.
- [x] Current liabilities with no "payable" / "accrued": Payroll Liabilities, Withholdings, Customer Credits, Sales
      Tax, Bank Overdraft, Billings in Excess (contract liability), Gift Card liabilities, Customer Advances.
- [x] Non-current by nature: pension liabilities, asset retirement obligations (a "current portion" stays current).
- [x] **Unlabeled debt — CEO decision 2026-12-11: non-current, disclosed.** "Notes Payable" / "Loan Payable" were
      current (they contain "payable") while "Equipment Loan" / "SBA Loan" were non-current. Now any loan, note or
      lease liability whose name says neither current nor long-term is non-current; "Current Portion of ...",
      "- Current", "Short-term", "due within one year", lines of credit and accrued interest stay current, and a
      supplied subtype still decides. `analytics.unlabeled_debt` + `debt_basis_note` ("N loan, note or lease accounts
      ($X) carry no current or long-term label and are treated as non-current ...") — on the screen under the ratios
      and on the Excel Key Ratios tab; `AnalyticsInput.debt_basis_note` typed (OpenAPI snapshot regenerated).
- [x] Tests: `test_sprint933_current_bucket_names.py` (37); `KeyMetricsSection.test.tsx` (+2).
- [ ] CEO merges; post-merge: a manufacturer TB with Raw Materials / WIP / Finished Goods → inventory and quick ratio
      match a hand computation.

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
