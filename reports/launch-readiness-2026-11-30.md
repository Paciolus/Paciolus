# Launch Readiness Assessment — 2026-11-30

**Launch date under review:** 2026-12-15 (15 days out) · **Assessed:** production `main` at `99b5679c` (live on Render, matches `main`)
**Council:** QualityGuardian (operations), BackendCritic (money path and sessions), MarketScout (market), Designer + Executor
(first 30 minutes of a new user), Accounting Expert (CPA credibility), Compliance & Commercial Operations, then a separate
Devil's Advocate who was given the six reports' combined findings and asked to argue both "delay" and "launch as-is".
**Chair:** IntegratorLead.

> Not an audit opinion, legal advice or a regulatory determination. Items for counsel or an accountant are marked as such.

**Verification legend.** ✔ = the IntegratorLead re-read the code, DNS or live response before this report.
◐ = reported by a seat with file:line evidence, not re-checked. ? = cannot be confirmed without a real browser, a
dashboard, or production access.

**Scope rule.** Every seat was told to skip what `tasks/todo.md` already tracks, unless it disagreed with that item's
priority. So known P0s (Sprint 860 tax tables, Phase 4.1 Stripe live, Phase 4.3 / Sprint 868, Sprint 863 counsel) appear
below only where a seat argued that their priority or scope is wrong.

---

## 1. Verdict

**All six seats returned GO-WITH-CONDITIONS. The Devil's Advocate argued that this unanimity hides two things:**
- **15 days and one person cannot carry all 25+ conditions.** Only about 8 of them decide whether a customer can pay,
  stay signed in, and reach us.
- **One untested fact decides the date.** Do Safari and iPhone users stay signed in? (A1 below.)

The Chair accepts that framing. The recommendation:

| If the Safari / iPhone test (A1) … | Then |
|---|---|
| **passes** (sessions hold, or only expire at 15 min) | **GO on 12-15.** Fix the remaining items in Tier A (§3), each S effort, about 4–5 working days in total. Tier B goes into the first post-launch weeks unless the CEO pulls items forward. |
| **fails** (users cannot hold a session at all, as the code suggests) | **No public launch on 12-15.** Hold a **private beta** on 12-15: 10–25 hand-invited CPAs from the waitlist, comped Solo, no announcement. Take money once `api.paciolus.com` has been live for about two weeks. The Devil's Advocate further proposes a **public launch around May 1**, after busy season (§2, tension T-4). |

**What the council agrees is NOT the problem.**
- The engineering core is sound. CI on `main` is fully green, including Playwright E2E, Docker boot and PostgreSQL.
- Deploys verify against `main`. Backups are real and drilled.
- The Stripe webhook is idempotent and retry-safe, and checkout success waits for the webhook.
- Tenant scoping holds.
- The memos carry correct disclaimers and mostly correct citations.
- The marketing site is honest, and a visitor can see real output before signing up.

**What the council found that nobody had on the list:**
- **No `@paciolus.com` address can receive mail** (no MX record) ✔.
- **Every Free-plan limit tells the user "Access denied"** ✔.
- **Two memos print assurance-style conclusions** ("No further procedures required") ✔.
- **A Stripe live cutover with only Solo prices set would silently fail to deploy** ✔. This is the same failure mode
  that hid the 5.5-month outage.

### Scorecard

| Seat | Verdict | Objections | Quick wins | One-line read |
|---|---|---|---|---|
| Guardian (ops) | GO-WITH-CONDITIONS | 5 | 6 | Healthy service; we would not *know* when it breaks. |
| Critic (money / sessions) | GO-WITH-CONDITIONS | 2 | 7 | Billing core is solid; Safari sessions and the cutover day are traps. |
| Scout (market) | GO-WITH-CONDITIONS | 6 | 10 | Honest and clear; the signup promise, the discount and the refund terms undercut it at the moment of payment; no launch channel. |
| Designer + Executor (UX) | GO-WITH-CONDITIONS | 6 | 10 | Core path works; the paywall reads like a bug, results vanish on sign-out without explanation. |
| Accounting Expert | GO-WITH-CONDITIONS | 6 | 8 | TB-native tools are credible; three memos overreach; six tools need a Beta label. |
| Compliance | GO-WITH-CONDITIONS | 7 | 7 | Money path mostly sound; nobody can email us, and the refund promise is the wrong one. |
| Devil's Advocate | Conditional NO-GO | — | — | About 8 items decide launch. Safari is the coin-flip. Why 12-15? |

---

## 2. Tensions (Conflict Loop)

**T-1: Stripe live before or after the API domain move?**
- **Guardian** wants them decoupled (GU-5): register the live webhook on `paciolus-api.onrender.com` now. A slip in
  Phase 4.3 must not mean launch day has no way to buy.
- **Devil's Advocate** calls that backwards: if Safari users cannot hold a session, live Stripe before the domain fix
  sells subscriptions to people who cannot use them, which generates refunds.
- **Chair:** the A1 Safari test decides this.
  - If Safari works: decouple, and Guardian is right.
  - If it fails: keep Stripe behind 4.3, and the Devil's Advocate is right.
  - Either way, **set a hard date of 2026-12-08**. If 4.3 is not live by then, the launch shape changes (§1). Nobody
    tries to land two production cutovers in the final week.

**T-2: How to fix Safari.**
- **Critic** recommends the `api.paciolus.com` custom domain on Render (Complexity 3). It vetoes the Vercel `/api`
  rewrite: 100 MB uploads would go through Vercel's proxy, and every per-IP limit would see Vercel's IP, which
  reintroduces the G-02 class of bug.
- **Executor's** pull is towards whatever is fastest.
- **Chair** sides with the Critic. The bearer-token fallback is only a stopgap if the custom domain slips, because it
  gives up the HttpOnly posture.

**T-3: Refund policy: keep the generous one or the decided one?**
- **CEO decision (2026-11-30):** no partial refunds on monthly plans; a 14-day full refund on annual plans.
- **Compliance** recommends *launching under the live 30-day money-back guarantee* and moving the new policy into a
  later Terms version. It is already published, counsel does not need to rush, and the cost at launch volume is
  negligible.
- **Scout** agrees: the 30-day guarantee is a conversion lever for a $1,000/year buyer.
- **CEO decision needed:** either is defensible. What is not defensible is the current state, where the Terms say one
  thing, the CEO has decided another, and checkout says nothing.

**T-4: Launch in December at all?**
- **Devil's Advocate:** December–April is busy season, and CPAs evaluate tools May–September. December's triers are
  the most time-starved and least forgiving, and a broken first session travels fast in a small profession.
- **Scout:** without a channel (SC-4) traffic will be near zero anyway, so the risk to reputation is small. What
  matters is starting the Sprint 781 demand clock.
- **The Devil's Advocate's question no seat could answer: why 12-15?**
  - If there is an external reason (an investor, a conference, a cohort), tell the council. It turns "slip the date"
    into "cut scope".
  - If there is none, the private-beta-then-May plan wins on most axes.

**T-5: W-2 / 1099 tax year 2026: blocker or reminder?**
- **Accounting Expert:** a blocker *for those two tools*. Mid-December to 31 January is exactly when customers need
  them, and today they refuse 2026 by design.
- **Devil's Advocate:** a dated reminder. W-2s are due 1-31, so signing off by about January 10 is enough.
- **Chair:** keep the existing P0 (PR #336 before 12-15). If it slips, apply AE-2(b): label both tools "Tax year 2025
  only" so a subscriber is not surprised.

**T-6: How much of the list is "embarrassing" rather than "harmful"?** The Devil's Advocate would demote most of Tier B
(§4) to January. The seats would not. The Chair has kept each seat's argument in §4 and marked the Devil's Advocate's
demotions, so the CEO can triage item by item.

---

## 3. Tier A — must fix before taking a stranger's money

Ordered. Effort: **S** = under half a day · **M** = up to 2 days · **L** = more than 2 days. Complexity is the
Critic's 1–10 score for the recommended remedy.

### A1. Safari and every iPhone browser probably cannot hold a session at all — CR-1 (Critic; Guardian GU-5; UX-2) ✔ mechanism / ? behaviour

**The argument.** Both auth cookies are set by `paciolus-api.onrender.com` with `SameSite=None`
(`backend/routes/auth_routes.py:130-138`). The login body leaves the token out unless the client opts in
(`auth_routes.py:247`). The frontend never sends a bearer header (`frontend/src/utils/authMiddleware.ts:64-69`).

Safari blocks third-party cookies outright, and every browser on iPhone and iPad uses Safari's engine. So the expected
path is:
1. Login succeeds and the dashboard renders.
2. The first data call returns 401.
3. `/auth/refresh` also arrives with no cookie.
4. The user is sent back to `/login`.

A Safari buyer who pays through Stripe would come back to `/checkout/success` signed out. The 2026-11-15 note in todo
("session ends when the 15-minute access token expires") does not match this code for a browser that blocks the cookie
outright. That observation was probably made in a browser that partitions cookies instead.

**Steel-man of "it's fine":** Chrome and Edge allow third-party cookies; CPA firms run Windows for tax software; "use
Chrome" is a support answer.

**Why that falls short:**
- The Solo buyer is a sole practitioner, who is more likely to be on a Mac.
- Every iPhone browser is affected, and so are in-app browsers (LinkedIn, Mail).
- The failure is silent: the user sees "broken", not "unsupported".
- The Critic estimates 10–25% of first sessions (inferred, not measured).

**Remedies:**
- **(a) Recommended. Phase 4.3: `api.paciolus.com` as a Render custom domain.** S–M, Complexity 3.
  - Today `api.paciolus.com` answers **404 `DEPLOYMENT_NOT_FOUND` from Vercel** ✔. The existing DNS record must be
    *replaced*, not added to.
  - Steps: CNAME to Render, Render certificate, rebuild Vercel with the new `NEXT_PUBLIC_API_URL`, repoint the Stripe
    webhook.
  - Tradeoff: Safari caps cookie lifetime at 7 days for this setup, so "remember me" lasts at most a week.
- **(b) Vercel rewrite `/api/*` → Render.** S, Complexity 5. Vetoed by the Critic (uploads through the proxy; client
  IP becomes Vercel's).
- **(c) Bearer fallback, token held in memory.** S, Complexity 4. Every reload still signs the user out. Stopgap only.
- **Interim UX, whichever remedy:** if login succeeds and the next call is a 401, say "Your browser is blocking our
  sign-in cookie — please use Chrome, Edge or Firefox" instead of silently bouncing (Critic).

**First action (10 minutes, CEO):** on production, in Safari on macOS and on an iPhone: sign in, reload, run a TB.
Record the result in todo. It decides §1.

### A2. No published email address can receive mail — CO-1 (Compliance) ✔

**The argument.** `paciolus.com` has **no MX record** ✔ (8.8.8.8 returns only the SOA). Senders fall back to the apex
A record, which is Vercel and does not accept mail.

The site publishes six addresses, and none of them can receive mail:
- support@: Terms §8.3 refunds
- privacy@: rights requests, with a promised 30-day response
- security@: the VDP
- legal@
- contact@
- sales@

The contact form sends to `CONTACT_EMAIL`, which defaults to `contact@paciolus.com`
(`backend/email_service.py:324` ✔). Unless Render overrides it, form submissions are lost too.

**Why it matters.** A customer who cannot reach anyone opens a card dispute. The dispute webhook then suspends the
account, and each dispute costs a fee. A privacy request that bounces is a legal failure. Stripe's live-account review
also looks for a reachable support contact (Devil's Advocate).

**Steel-man:** the CEO may read some address another way. DNS rules that out for any `@paciolus.com` address.

**Remedies:**
- **(a) Recommended. MX + SPF for a free forwarder** (ImprovMX, ForwardEmail). Forward all six addresses to the CEO
  and send a test mail to each. S, CEO. Reply through the forwarder's SMTP or SendGrid: a personal Gmail "as support@"
  fails DMARC `p=quarantine`.
- **(b) Google Workspace, one user plus aliases.** About $7 a month. S–M.
- **(c) Reduce to one published address** and point `CONTACT_EMAIL` at it. S, CEO plus engineering. Copy changes in
  many places.

### A3. Refund terms: published one policy, decided another, show neither at checkout — CO-2 / SC-3 (Compliance, Scout) ✔

**The argument.** Live Terms §8.3: *"We offer a 30-day money-back guarantee for first-time paid subscribers"*
(`frontend/src/app/(marketing)/terms/page.tsx:646` ✔). The CEO's 2026-11-30 policy is narrower, and it is not in the
counsel redline either (`counsel-redline-863` still has the 30-day text).

`/pricing` has no refund or cancellation text. The checkout panel covers trial and renewal but has no refund line and
no Terms link (`checkout/page.tsx:341-372`). The Terms in force on the day of purchase bind Paciolus, and card networks
use them in disputes.

**Remedies:**
- **(a) Recommended by Compliance and Scout.** Launch under the live 30-day guarantee. Add one refund-and-cancellation
  sentence to the checkout panel and a "Can I get a refund?" FAQ on `/pricing`. Send the narrower policy to counsel for
  a later Terms version (30 days' notice, §13). S.
- **(b)** Counsel words the new policy and it ships with the 863 merge before 12-15, with the same checkout line. M,
  counsel-gated; at risk of slipping.
- **(c)** Launch with the mismatch and honour the more generous policy. Not recommended.
- **Related (Critic):** a Dashboard refund does not cancel the subscription; there is no `charge.refunded` handler. Add
  one line to the billing runbook: *cancel immediately, then refund*.

**CEO decision:** T-3.

### A4. Two memos print audit conclusions on a zero-flag result — AE-1 (Accounting Expert) ✔

**The argument.** The revenue memo's zero-flag Benford note says the result provides *"analytical support for the
completeness and non-fabrication of revenue amounts … No further procedures required for this test."*
(`backend/revenue_testing_memo_generator.py:341-345` ✔). The SSP allocation note (`:357-361`) and the payroll Benford
note (`payroll_testing_memo_generator.py:352`) say the same.

Each claim fails:
- Benford conformity says nothing about completeness: a missing population cannot be seen by testing the recorded one.
- It is weak evidence against fabrication.
- "No further procedures required" is a scope conclusion, which is the auditor's call under ISA 330.

It contradicts the "not audit evidence" footer on the same page, and `test_memo_banned_phrases.py` did not catch it. A
second defect: when no MAD value can be read from the result (e.g. a test skipped below 50 entries, which also reports
0 flagged), the `else` branch still prints "close conformity" (`:347-351`).

**Steel-man:** these are pass notes in italics under a results table, and the footer disclaims. But a disclaimer does
not cure an affirmative statement made in the body.

**Remedies:**
- **(a) Recommended, plus (c).** Replace each note with "Benford first-digit test: MAD = X (conforms under Nigrini
  2012 bands). Indicator only." Print it only when the test ran and a MAD was parsed. S.
- **(b)** Delete the notes. S. Safest, but loses the visible "test ran" signal.
- **(c)** Add "no further procedures required" and "non-fabrication" to the banned-phrase guard. S.

Freeze-exempt as a defect a CPA would see.

### A5. Stripe live cutover: a silent failed deploy, and no proven real-money path — CR-2 (Critic) ✔

**The argument.** In production, `validate_billing_config()` requires monthly and annual price IDs for **all three**
paid tiers, including Professional and Enterprise, which are not sold. If any is missing it exits 1
(`backend/billing/price_config.py:298-306` ✔). The runbook says "Set all 4 `STRIPE_PRICE_*` vars"
(`docs/runbooks/billing-launch.md:182` ✔).

**Failure scenario:**
1. The CEO creates live prices only for Solo and swaps in the `sk_live_` key.
2. Render redeploys, and the new process exits.
3. **Render keeps serving the old test-key image**, the same mechanism that hid Sprint 768 for 5.5 months.
4. Live buyers reach a test-mode Checkout.

A quieter variant: nothing checks that a price ID belongs to the same mode as the key, so live and test IDs mixed
together fail every checkout with "No such price".

**Remedies:**
- **(a) Recommended. Validate only self-serve tiers** (`is_self_serve_purchasable` exists). Correct the runbook to the
  exact variable list. Confirm the live deploy SHA after cutover. S, Complexity 2.
- **(b)** (a) plus a startup mode check: retrieve the Solo price and compare `livemode` with the key prefix. Report it
  as a `billing` dependency on `/health/ready` instead of exiting. S, Complexity 3.
- **(c)** Runbook only: create all six live prices. S, Complexity 1. Leaves the trap armed for the next rotation.

**Plus (Devil's Advocate):** before any customer pays, run one live $100 charge on the CEO's card: charge → webhook →
tier flip → refund → cancel. Phase 4.1 already says this; the council stresses it is not optional. Also on the cutover
checklist: create the live `MONTHLY20` coupon (A6/SC-2) and turn off plan switching in the portal (already decided).

### A6. The signup page promises a trial the visitor does not get — SC-1 (Scout) ✔

**The argument.**
- Every "Start Free Trial" CTA (hero, nav, footer) links to bare `/register`. That page says *"Seven-day trial. All
  eighteen tools."* (`frontend/src/app/(auth)/register/page.tsx:214` ✔).
- With no `?plan=`, the new account lands on **Free**: TB + Flux only (`register/page.tsx:161-168` ✔).
- The real 7-day trial goes through Stripe Checkout and needs a card (`checkout_orchestrator.py:230-232`, Devil's
  Advocate ◐).
- So the first time the visitor opens JE testing, they hit a gate.

Under the standing claims rule (CEO, 2026-11-14), the sentence is false on this path.

**Remedies:**
- **(a) Recommended.** Make the register copy depend on the plan parameter: "Free — TB Diagnostics and Flux, no card"
  by default, the trial line only for `plan=solo`. Relabel the bare CTAs "Start free" and keep "Start 7-day trial" on
  Solo links. S.
- **(b)** Point every CTA at `/register?plan=solo&interval=monthly`. S. Fewer but more qualified signups, and the
  no-card path is lost.
- **(c)** A 7-day all-tools trial without a card for every account. L, entitlement changes, conflicts with the freeze.

### A7. We would not know that signups or the service had failed — GU-1 + GU-3 (Guardian) ✔

**Signup email failures are invisible (GU-1).**
- Registration sends the verification email as a background task and returns success.
- A SendGrid failure is logged at `WARNING` (`backend/shared/background_email.py:21` ✔), which Sentry does not
  capture.
- Audit routes require a verified user, so the new signup is signed in but cannot run a tool, and nobody knows.
- The SendGrid plan was the free tier (100 emails a day). The CEO should confirm its current plan and cap.
- The Devil's Advocate adds that this is **billing-critical**: the trial-ending email (`webhook_handler.py:641-660`)
  uses the same path, and a card-on-file trial that converts without its warning email invites disputes.

**Outage detection takes hours (GU-3).**
- The GitHub uptime check is scheduled every 15 minutes but actually ran 3–9 hours apart.
- Sentry has **no uptime monitors and no metric alerts**. The only alert is the default new-issue rule, which misses
  5xx responses with no exception and a known issue that floods.
- The Render health-check path is still unset, and there is one instance.
- These sit under "CEO asks" (O-3, Sprint 897). Guardian argues they are P0.

**Steel-man:** the CEO will be watching on launch day. But the 5.5-month outage happened in the weeks nobody was
watching.

**Remedies:**
- **(a) Recommended, about 1 hour in total.**
  - Raise `safe_background_email` failures to `logger.error` (S, engineering).
  - Confirm the SendGrid plan; Essentials (about $20 a month) for launch month.
  - One real signup end to end on production.
  - A free Better Stack or UptimeRobot keyword monitor on `/health/ready` matching `"status":"healthy"` every 1–3
    minutes. It also gives a free public status page.
  - Render health check `/health/live`.
  - A Sentry alert on `level:error` above 10 in 5 minutes.
- **(b)** Allow one TB diagnostic before verification, so a lost email is not a dead end. M, a product decision.
- **(c)** A SendGrid bounce/blocked event webhook. S. Detects but does not fix.

### A8. Every Free-plan limit says "Access denied" — UX-1 (Designer + Executor) ✔

**The argument.** The scenario:
1. A Free user runs a TB and likes it.
2. They click **Download PDF**, the moment they are most likely to pay.
3. They see `Access denied` in clay red, with no price and no link.

The same happens on the 11th upload and on a gated format.

The backend already sends `{"code":"TIER_LIMIT_EXCEEDED","message":"… Upgrade to Solo …","upgrade_url":"/pricing"}`
(`backend/shared/entitlement_checks.py:150-157`). The frontend discards it:
- `utils/trialBalanceUpload.ts:108` hard-codes `'Access denied.'` ✔.
- `TIER_LIMIT_EXCEEDED` is not in `SAFE_CODE_MESSAGES` (`utils/transport.ts`) ✔.

This is the single Free-to-Solo conversion path, and today it reads as a permissions bug.

**Remedies:**
- **(a) Recommended.** Add `TIER_LIMIT_EXCEEDED` to `SAFE_CODE_MESSAGES`, keyed by resource, with frontend-owned copy
  and a **View plans** link. For exports: *"PDF, Excel and CSV exports are on Solo ($100/mo). Your results stay on
  screen until you leave this page."* Read it in `apiDownload` and `classifyTrialBalanceFailure`. S.
- **(b)** Gate before the click: "Download PDF · Solo" plus an "N of 10 uploads used" line. M.
- **(c)** (a) now, (b) in the first week after launch.

**Related (Critic):** Solo's own upload-cap message says "Upgrade your plan" (`entitlement_checks.py:333`), but
Professional is "Contact us". Show the reset date and a contact link instead.

### Already-P0 items the council re-weighted

| Item | Council position |
|---|---|
| **Sprint 860 / PR #336, 2026 tax tables** | Keep P0. If the sign-off slips, label W-2 and 1099 "Tax year 2025 only" in the UI and catalog (AE-2(b)). |
| **Phase 4.3 / Sprint 868** | Scope is **larger** than written: sessions may not hold at all in Safari, not just expire at 15 min (A1). Hard date 2026-12-08. |
| **Phase 4.1 / Sprint 447** | Add the A5 trap, the live coupon, and the live charge-and-refund round trip to its checklist. |
| **Sprint 863 counsel** | Compliance: a *conditional* blocker. If counsel slips, launching under today's live Terms is defensible once A3(a) is done. |
| **O-3 / Render health check** | Promote from "CEO asks" to P0 (A7). |

---

## 4. Tier B — should fix before launch (or accept in writing)

Every item is S effort unless marked. **DA↓** marks an item the Devil's Advocate would explicitly move to January.

### Money and legal

| ID | Item | Argument in brief | Recommended remedy | Owner |
|---|---|---|---|---|
| SC-2 ✔ | **"20% off first 3 months" with a code shown nowhere.** DA↓ (delete the claim). | Advertised on home and pricing (`domain/pricing.ts:353,409` ✔). The code `MONTHLY20` exists only in the checkout validator, so the buyer pays full price or leaves. "Any monthly plan", but only Solo is sold. Inert unless the live coupon env var is set. | Print "use code MONTHLY20 at checkout" and say "Solo monthly". Create the live coupon at cutover. Alternatives: apply it automatically for monthly (S–M), or remove the offer. | Eng + CEO |
| CO-3 ◐ | **Terms acceptance is never recorded.** DA↓ | The checkbox is required, but `register()` sends only email and password. Stripe Checkout sets no `consent_collection`. The arbitration and class-waiver clauses rely on proving agreement. California's automatic-renewal law expects affirmative consent; counsel to confirm. | `consent_collection={"terms_of_service":"required"}` plus `custom_text` on Checkout, so Stripe records consent per paid session. Later: `terms_version` and `terms_accepted_at` on the user (M, migration). | Eng |
| CO-7 ◐ | **No business identity anywhere.** | No postal address on Contact, Terms or Privacy. The Terms choose Delaware law, but the LLC's formation state is not recorded. Stripe's live review and receipts may expect an address (DA: could become Tier A). | A registered-agent or virtual-mailbox address (about $50–150 a year) on Terms, Privacy, Contact and Stripe public details. Counsel checks the Delaware clause. | CEO + counsel |
| CO-6 ◐ | **GDPR claims we cannot prove; EU signups allowed.** DA↓ (geo-restrict) | Privacy says "we rely on SCCs"; `/subprocessors` says the transfer mechanism "is being confirmed". There is no EU representative. This breaks the claims rule. | US-only at launch: an eligibility clause, a Stripe Radar rule for non-US cards, and counsel strikes the SCC line until confirmed. | CEO + counsel |
| CO-5 ◐ | **"Deleted within 30 days of termination": no job does it** (known, Sprint 888). | The first deadline falls about mid-February. | Merge PR #361 before launch so the backup statements are true on day one. Then a weekly manual deletion runbook until a job exists. | CEO + Eng |
| CO-4 ◐ | **No US sales-tax decision.** DA↓ | Several states tax SaaS. Exposure is tens of dollars at launch volume, but the home-state answer matters from the first sale. | An accountant confirms home-state taxability. Turn on Stripe Tax registration monitoring (free). Counsel adds "prices exclude applicable taxes". | CEO + accountant |

### Operations

| ID | Item | Argument in brief | Recommended remedy |
|---|---|---|---|
| GU-2 ✔ | **The new backup alarm will false-fire every day.** DA↓ (a one-line fix anyway) | Sentry cron margin is 120 min (`.github/workflows/backup-pg-dump.yml:100` ✔). GitHub started the 07:15 job at 16:13–20:18 UTC on each of the last five days ✔. An alarm that fires daily trains the CEO to ignore it, which is how the 5.5-month outage hid. | `checkin_margin` about 720 min. Keep the 26-hour freshness check in `verify_backup_integrity.py` as the real gate. |
| GU-4 ◐ | **No launch-window merge freeze, no rollback runbook.** DA↓ | Render auto-deploys every backend merge: 5 production deploys on 11-30 alone. `emergency-playbook.md` has no "bad deploy that booted" section. Render Rollback runs old code against an already-migrated schema (Sprint 901's enum relabel is that case). | Freeze non-blocker merges Dec 11–22. Land #361 by Dec 10. Hold #350 and #351 as already decided. Add one playbook page: check `git diff <prev> <live> -- backend/migrations/` before Rollback; if a migration ran, use PITR to a branch. |

### Product and UX

| ID | Item | Argument in brief | Recommended remedy |
|---|---|---|---|
| UX-3 ✔ | **The "Scanning rows: 14,327…" counter is invented.** DA↓ | `setInterval` adds about 1,000 plus random 0–500 every 150 ms (`hooks/useTrialBalanceUpload.ts:175-184` ✔). A 300-row TB shows "scanning 9,000 rows" and then "Rows Analyzed: 300". Styled like data, on the core path, and it breaks the standing claims rule. | Honest stages plus an elapsed timer: "Uploading… → Analyzing (0:12)". Drop the fake progress bar. |
| UX-2 ◐ | **Results vanish on sign-out, and the page says "Sign in to get started".** DA↓ | A session end remounts the tree (`AuthSessionContext.tsx:134-144, 360-366`). GuestCTA greets a mid-task user like a stranger, and login returns to `/dashboard`, not the tool. Worse in Safari until A1. Zero storage is right; *not explaining it* is the defect. | A one-time banner: "You were signed out. Paciolus doesn't keep your files or results — sign in and re-upload to continue." GuestCTA sets the redirect to the current tool. Optional: a `beforeunload` prompt while unexported results are on screen. Do **not** keep results in `sessionStorage`. |
| UX-5 ? | **Signup may skip the "Check your email" page.** DA↓ (unverified) | `register()` sets `isAuthenticated`. `onSubmit` pushes `/verification-pending`, then the redirect effect pushes `/`, then `/dashboard` (`register/page.tsx:144, 161-168`). The new user sees "Welcome back" and never sees the verify instructions. The unit test mocks auth, so it cannot catch this. | Five-minute check in a browser. If real: a `justRegisteredRef` that the redirect effect respects. S. |
| UX-4 ◐ | **No help or support link inside the app.** DA↓ (A2 is enough) | Signed-in navigation has only Dashboard, Portfolio and History. Error copy says "contact support" with no link (`hooks/useAuditUpload.ts:68`). | "Help & support" in the user menu and command palette → `/contact?type=support`. Turn "contact support" into a link, with "include the error text — don't attach client files". |
| UX-6 ◐ | **Testing tools never say what columns they need.** DA↓ | The drop zone says only "CSV, TSV, TXT, or Excel — up to 100 MB". The 422 fallback tells an AP user to check "Account, Debit, Credit", which are TB columns (`useAuditUpload.ts:62`). | One line per tool under the drop zone ("Your file needs: vendor, invoice number, amount, payment date — header names can vary") from each engine's required roles. Fix the fallback. S–M. A sample CSV per tool later. |
| UX-7 ✔ | **`/tools` says "24 tools across N categories"; marketing and the welcome modal say 18.** DA↓ | `app/tools/page.tsx:103` renders `TOOLS.length`, which has 24 entries ✔. That page is seen right after the WelcomeModal's "Eighteen tools". | Count from the tool catalog (`MARKETING_AUDIT_TOOL_COUNT`), or reword to "18 diagnostic tools plus utilities". One line. |
| AE-3 ◐ | **Six tools have no workpaper memo; Book-to-Tax computes a "provision".** DA↓ | SoD, Intercompany, W-2, 1099, Book-to-Tax and Cash Flow Projector output CSV/JSON only. Book-to-Tax has no valuation allowance, UTP, apportionment or NOL input (`book_to_tax_engine.py:36-40, 517-538`). A CPA who treats it as an ASC 740 provision takes on liability. | Label these six **Beta** in the catalog and on their pages, with "CSV export — no memo". Don't lead marketing with them. Generic memos later (M). |
| AE-4 ◐ | **The public sampling sample memo says MUS over invoice activity tests "completeness and existence".** DA↓ | MUS on recorded invoices tests overstatement only (`generate_sample_reports.py:2832, 2980` ✔). The memo also prints "increased from 291 to 207 (+-84 items)", and `sampling_memo_generator.py:59` prints a tautology. This is on the page that sells sampling. | Fix the narrative and the signed-difference wording, then regenerate (pairs with the CEO's sample-memo session). Or pull the sample until fixed. |
| AE-6 ◐ | **Known sampling items: only A-F1 is a deterrent, and part of it needs no practitioner.** | Credits silently drop from MUS selection (A-F1). A CPA checking citations will catch A-F3 (wrong ISA 530 paragraphs) and A-F6 ("in accordance with ISA 530"). A-F4: the memo describes a removed method. | Now, no confirmation needed: print "N credit items ($X) excluded from selection; review separately" on the design memo and screen. Fix A-F3, A-F4 and A-F6 wording (S each). The population-value change waits for the Sprint 781 practitioner as decided. |

### Market

| ID | Item | Argument in brief | Recommended remedy |
|---|---|---|---|
| SC-4 ◐ | **No plan for how the first 50 CPAs hear about it; the waitlist is never read and no longer collected.** DA: "grows revenue, doesn't protect it" | Without a channel, the Sprint 781 test (≥1 outside Solo checkout in 30 days) fails for reasons unrelated to the product. | A one-page CEO plan: email the waitlist on launch day; 10 personal asks outside the network, booked as Sprint 781 sessions; 2–3 "looking for feedback" posts (r/Accounting, r/Audit, a state CPA society forum). Optional: email capture on `/demo` wired to the existing waitlist endpoint. |
| SC-5 ◐ | **Conversion cannot be measured.** DA↓ | `trackEvent` is a no-op without a key, and `/api/telemetry` only logs. A "0 checkouts" result won't say whether visitors left at pricing, signup, verification or the paywall. | A weekly server-side funnel from data we already hold: registered → verified → first upload → gate shown → checkout started → paid. M. No new subprocessor, no privacy tension. |
| SC-6 ◐ | **Nobody is named behind the product.** | `/about` names no person, credential or location. A CPA uploading a client ledger to an anonymous vendor is the largest trust gap for this audience. A real name is a provable claim. | A founder paragraph on `/about`: name, photo, background stated exactly, why they built it. Offer the existing "walkthrough" call. |

---

## 5. Quick wins — not launch deterrents

These make the product more appealing, easier to use, or better. All are S (under half a day) unless marked M. They
are ordered within each category by the Chair's estimate of value per hour.

### Appeal — makes the product more attractive to customers

| # | Quick win | Evidence / rationale | Seat |
|---|---|---|---|
| QA-1 | **Publish 3–5 more sample PDFs** (TB diagnostic, AP, payroll, anomaly summary) after the same claims and banned-phrase pass the JE memo had. M. | 21 samples exist in `sample-reports/`; only the JE memo is public. Seeing the actual workpaper is what sells a CPA. Do after A4 and AE-4. | Scout |
| QA-2 | **"Published prices — no sales call for Solo."** | DataSnipper and MindBridge are quote-only per third-party listings, and CaseWare routes to sales. The line is provable from our own page. Never claim "cheaper than X". | Scout |
| QA-3 | **Show the two-minute path on the homepage:** "Upload TB → see flags → export memo", using the existing readiness-check screenshot. | The first screen shows the result but not the workflow. | Scout |
| QA-4 | **A product screenshot as the social preview image** (`tb-flagged-accounts.png`) instead of the logo. | `app/layout.tsx:60-73`. Links shared on LinkedIn or Slack would show the product. | Scout |
| QA-5 | **Public status page** (free with the A7 monitor). | CPAs buying a SaaS that touches client data look for one. | Guardian |
| QA-6 | **Fix the `/demo` heading** "Sample Outputs From All 18 Tools" → "Sample outputs on synthetic data". | It shows TB, a 4-tool summary and one memo (`(marketing)/demo/page.tsx:68`). A small claims fix. | Scout |
| QA-7 | **Format the first numbers a new user sees:** the TB headline card prints "$1,412,330.8" and "$-12.5". | Raw `toLocaleString()` at `components/trialBalance/AuditResultsPanel.tsx:128-136`. Sprint 856 fixed AnomalyCard but missed the headline. Use `formatCurrency`. | Designer |
| QA-8 | **"Welcome", not "Welcome back", for a brand-new user.** Activity rows look clickable but aren't: add "Summary only — files aren't kept; re-upload to see detail". | `dashboard/page.tsx:111-112, 352-384`. | Designer |
| QA-9 | **Optional "WP ref" field and reviewer date in the memo sign-off block.** | `shared/memo_base.py:693`. Makes a memo drop into a firm's binder without re-keying. | Accounting |
| QA-10 | **Accessibility statement page**, and a "Last updated" date on `/trust`. | WCAG 2.1 AA work is real but unstated; `/trust` has no date while `/data-handling` does. | Compliance |
| QA-11 | **Public, indexable page per tool** built from `tool-catalog.generated.ts` (inputs, tests, a screenshot). M. | `/tools/*` is blocked in `robots.txt` and needs sign-in, so there is no page for "journal entry testing software". Drop `/login` and `/register` from the sitemap. | Scout |

### Ease of use — makes the product easier to interface with

| # | Quick win | Evidence / rationale | Seat |
|---|---|---|---|
| QE-1 | **Make the verification-wait page work harder.** Show the from-address and a spam hint, link the sample memo and demo, and re-check status on window focus so the original tab moves on after the user clicks the email link. | `verification-pending/page.tsx:32-45` checks only on mount. This is the highest-intent moment in the funnel. Also softens A7. | Scout, Guardian, Designer |
| QE-2 | **Put TB "Download PDF" at the top of the results.** | Today it sits below lead sheets and the FS preview (`AuditResultsPanel.tsx:297-304`). The testing tools already put it at the top. | Designer |
| QE-3 | **Tell the user when a dropped file is the wrong type, and check size before uploading.** | 8 tools silently ignore a wrong type (`SingleFileTestingPage.tsx:104`, etc.). `isTooLarge` is never called (`hooks/useUploadCapabilities.ts:70`), so a 150 MB file uploads in full before the 413. | Designer |
| QE-4 | **Specific TB error copy for 413, 415, 429 and 5xx** instead of "Failed to analyze file (500)". | `utils/trialBalanceUpload.ts:110-121`. Reuse `getActionableError`, which already exists. | Designer |
| QE-5 | **Make CORS the outermost middleware**, so 403, 413 and 429 responses reach the browser instead of showing "Unable to connect to server". | `backend/main.py:239` vs `:274/280/297`. The same symptom as the PR #313 spinner; noted under Sprint 874. | Critic |
| QE-6 | **Read UTF-16 text files** (Excel "Unicode Text"): sniff the byte-order mark before the UTF-8 → Latin-1 fallback. | Today it "succeeds" with garbled headers and the user lands in column mapping with nonsense names (`shared/upload_pipeline.py:434, 461, 535`; reproduced by the Critic). | Critic |
| QE-7 | **Plan badges:** show which tools Free can use. Default a Free user's Quick Launch to TB and Flux, badge the rest "Solo", and explain the unexplained "Solo" badges on `/demo`. | `dashboard/page.tsx:72-75`. The `/tools` header comment promises badges that aren't there. | Designer, Scout |
| QE-8 | **Show Free as a pricing card** ("TB + Flux, 10 uploads/month, no card"), not only as a table row. | Lowers the barrier for visitors not ready to enter a card. Pairs with A6. | Scout |
| QE-9 | **Fix the "Contact us" routes:** Professional and Enterprise buttons open `/contact` with "Organization" pre-selected. Rename the "Schedule a call →" mailto to "Email sales", or link a real booking page. | Pricing page. | Scout |
| QE-10 | **Column-mapping modal polish.** M. Show 2–3 sample values per column, use a neutral "Confirm your columns" instead of a clay warning, and offer "Map columns" straight from pre-flight when it reports *inferred*. | `components/mapping/ColumnMappingModal.tsx:123-131, 174-180`. Headerless files promote their first data row to header names. | Designer |
| QE-11 | **Visible keyboard focus on the TB drop zone** (WCAG 2.4.7). | The focus target is an `opacity-0` input (`app/tools/trial-balance/page.tsx:131-137`). Add `:focus-within` outline in `sage-500` and an `aria-label`. | Designer |
| QE-12 | **Show the engagement phase per tool** on the tool picker: planning, risk, substantive. | The data is already in `tools_registry.py`. Answers "which tool do I use first?". | Accounting |
| QE-13 | **Turn on Stripe receipts and upcoming-renewal reminders** (Dashboard settings), and set an auto-reply on support@ restating "1–2 business days". | The app sends only trial-ending and dunning emails. Renewal reminders matter for annual plans and state auto-renewal laws. | Compliance |
| QE-14 | **Show materiality on every memo:** overall, performance (75%) and clearly trivial (5%), labelled "Paciolus default, not prescribed". M. | The factors exist in `engagement_manager.py:144-145`. | Accounting |

### Product improvement — makes the product better

| # | Quick win | Evidence / rationale | Seat |
|---|---|---|---|
| QP-1 | **Grace period on the first failed renewal** (CEO call). | `invoice.payment_failed` drops the user to Free immediately (`billing/webhook_handler.py:567-571`), while Stripe retries for 2–3 weeks. An expired card locks a CPA out mid-engagement. | Critic |
| QP-2 | **Tag Sentry events with the deploy SHA** (`release=RENDER_GIT_COMMIT`). | `sentry_sdk.init` sets no release (`backend/main.py:102-109`). A regression would show its deploy at a glance, which triggers GU-4 rollback. | Guardian |
| QP-3 | **SPF at the apex and DMARC `rua=` reporting.** | DMARC is `p=quarantine` with no reporting address ✔, and there is no apex SPF. Deliverability problems would surface before customers notice. Do it together with A2. | Compliance |
| QP-4 | **Run the Neon point-in-time restore drill** (about 30 min, runbook `backup-restore.md:138-150`) before the freeze. | It is the "bad migration" recovery path and has never been run. Known item, Sprint 778. | Guardian |
| QP-5 | **Run the two-parallel 100 MB upload load test before Dec 10.** | `validate_file_size` reads up to 100 MB into memory *before* taking a parse slot (`shared/upload_pipeline.py:296`), so waiting uploads also hold memory. Known item, Sprint 897. | Guardian |
| QP-6 | **Make the revenue memo's numbers agree with each other.** The cut-off window says "3 days" in the table and "5 business days" in the procedure. "34 of 34 flagged entries include preparer ID" sits against 86 flagged entries. | Sample `06_revenue_testing.pdf` pp.5-6. The denominator needs checking in the generator. | Accounting |
| QP-7 | **Wrap text in memo entry-detail tables** instead of truncating ("Meridian Enterprise 0", "satisfaction da"). | Sample 06 pp.5-6. A workpaper needs the full text. | Accounting |
| QP-8 | **Derive tool-page test counts from the ledger.** AP's hero says "14-test battery" but its cards add up to 13. Payroll is 11 vs 13, Fixed Assets 9 vs 11, Inventory 9 vs 10. | `app/tools/ap-testing/page.tsx:97-111` vs `content/tool-ledger.ts:96`. Also add `font-mono` to the counts. | Designer |
| QP-9 | **Post-checkout confirmation email** with the plan, renewal date and how to cancel. M. | Covers the acknowledgment step in state auto-renewal laws, and reassures the buyer. | Compliance |
| QP-10 | **Year-end checklist page for December and January:** cut-off, accruals, 1099/W-2, bank rec, intercompany, each linked to its tool. | Draws on existing indicators. Timely for a December launch. | Accounting |
| QP-11 | **Rename the sampling population label** to "ending balance listing" or "transaction activity", so the CPA picks the right population for the assertion. | Prevents the AE-4 error in customer use. | Accounting |
| QP-12 | **Add `Idempotency-Key` to CORS `allow_headers`.** | Latent: the frontend can send it (`authMiddleware.ts:81`), but it isn't allowed (`main.py:244`). The first caller would fail every preflight. | Critic |
| QP-13 | **Plan the GitHub Actions minutes before making the repo private.** | Uptime, backups and CI would share the 2,000-minute free quota. When it runs out, backups stop. | Guardian |

---

## 6. Checked and found sound

- **Operations:**
  - CI green on `main` (E2E, Docker boot, PostgreSQL). The live deploy equals `main` (`99b5679c`).
  - `/health/ready` reports 200 `healthy` with the database at 9 ms. The drift probe secret is set.
  - Migrations run once before the workers start. There is a parse semaphore with a 503 and `Retry-After`.
  - The scheduler takes a DB lease under multiple workers.
  - Backups: daily, weekly integrity, the restore drill and the monthly DR test are all green.
- **Billing:**
  - Signature check, then an atomic de-duplication marker, then one commit.
  - A 500 makes Stripe retry. Erased users are acknowledged.
  - A stale-event guard, with metering left out of it. `invoice.paid` restores the tier.
  - Both Stripe API shapes are handled. The success page polls for the webhook.
  - Renewal terms and the charge date show before the card step.
- **Accounts:** password reset revokes all sessions. Email change goes through a verified pending address, and the old
  address is notified. Delete and export require the password.
- **Uploads:** size and row caps return a 400 with a message. A UTF-8 file with a byte-order mark parses. The TB parse
  runs off the event loop.
- **Methodology:**
  - Memo covers, disclaimers and limitations carry no assurance language.
  - The materiality defaults are labelled as conventions.
  - ASC 606 and 275 citations are correct. The M-3 trigger, the 2025 wage base and the 1099 2026 threshold are correct.
  - Tax engines refuse unsupported years.
- **Market and compliance:**
  - The hero is clear. A sample memo, screenshots and a demo are available before signup.
  - The trust pages are unusually candid.
  - There are no tracking cookies, and Sentry replay is off.
  - DKIM and DMARC are in place.
  - The subprocessor list names every provider.
  - Only transactional email is sent (CAN-SPAM is barely in play).
- **UX:**
  - The mapping modal is accessible (focus trap, labels).
  - The duplicate-run message is plain language.
  - The "Why this score" card is clear.
  - There is a storage notice under every drop zone.
  - A refresh network error resolves to signed-out instead of an endless spinner.

## 7. Unverified, and what would settle it

| Question | How to settle | Who |
|---|---|---|
| Do Safari and iPhone sessions hold at all? (A1) | Sign in, reload and run a TB on production in Safari on macOS and on an iPhone. | CEO, 10 min |
| Is `CONTACT_EMAIL` overridden on Render? Does any address receive mail? (A2) | Render env vars; send a test mail to each published address. | CEO |
| SendGrid's current plan, daily cap and key validity (A7) | SendGrid console; one real signup on production. | CEO |
| Signup skips `/verification-pending`? (UX-5) | One real signup in a browser. | Any session |
| Stripe Dashboard: public business details, Terms URL, receipt settings, live coupons, Stripe Tax | Stripe Dashboard at the Phase 4.1 cutover. | CEO |
| `waitlist_signups` count (SC-4) | Production DB query. | CEO |
| LLC formation state vs the Terms' choice of Delaware (CO-7) | Formation documents. | CEO + counsel |
| Large JE memo PDFs finishing within the 60 s download timeout | A load run. | Engineering |
| 375 px layout of the mapping modal, pre-flight and flagged tables | A browser pass. | Engineering |
| A full sweep of fixed-value schema fields against engine output (the bug class behind Sprint 900's 500s) | Extend the E2E job to every tool. | Engineering (post-launch) |

## 8. Decisions for the CEO

1. **Run the Safari / iPhone test (A1) today.** The result picks the launch shape in §1.
2. **Why 12-15?** If there is an external reason, the council will cut scope to hold it. If not, consider the private
   beta on 12-15 with a public launch around May 1 (T-4).
3. **Refund policy at launch:** keep the live 30-day guarantee, or ship the 2026-11-30 policy through counsel first
   (T-3).
4. **Stripe live before or after `api.paciolus.com`** (T-1). Hard date 2026-12-08.
5. **Email:** forwarder or Workspace (A2). **SendGrid** plan for launch month (A7).
6. **US-only at launch?** (CO-6) **Business address** (CO-7).
7. **Grace period on a first failed renewal** (QP-1).

**CEO answers, 2026-12-01:**
- 12-15 lines up with a tax-calendar event and is a goal, not a hard date.
- The 30-day guarantee stays for launch (T-3 → A3(a)).
- Sign-in works on an iPhone. A1 still needs a tool run and a reload on the iPhone, because the code predicts the
  failure at the first data call, not at sign-in. An iPhone stands in for a Mac: the same cookie policy applies.
- The items above were lined up in `tasks/todo.md` as Sprints 903–906, CEO asks and a post-launch quick-win list.

## 9. Triage worksheet (for the later prioritization session)

The council's recommendation is pre-filled. The **Decision** column is left for the CEO.

| ID | Item | Council tier | Effort | Owner | Decision (now / post-launch / drop) |
|---|---|---|---|---|---|
| A1 | Safari / iPhone sessions (test, then `api.paciolus.com`) | A | S–M | CEO + Eng | |
| A2 | MX record and forwarding for published addresses | A | S | CEO | |
| A3 | One refund policy, shown at checkout and pricing | A | S | CEO (+ counsel) | |
| A4 | Remove assurance language from revenue/payroll memos + guard | A | S | Eng | |
| A5 | Billing startup check for self-serve tiers only; runbook; live round trip | A | S | Eng + CEO | |
| A6 | Register-page trial copy matches the path | A | S | Eng | |
| A7 | Email-failure alerting, SendGrid plan, uptime monitor, Render health check | A | S | Eng + CEO | |
| A8 | "Access denied" → upgrade message on Free limits | A | S | Eng | |
| SC-2 | Show the discount code / "Solo monthly" / live coupon | B | S | Eng + CEO | |
| CO-3 | Stripe `consent_collection` for Terms | B | S | Eng | |
| CO-7 | Business address; Delaware clause | B | S | CEO + counsel | |
| CO-6 | US-only at launch; strike SCC line | B | S | CEO + counsel | |
| CO-5 | Merge #361; manual deletion runbook | B | S | CEO + Eng | |
| CO-4 | Sales-tax answer; Stripe Tax monitoring | B | S | CEO + accountant | |
| GU-2 | Backup cron alarm margin | B | S | Eng | |
| GU-4 | Merge freeze Dec 11–22; rollback page in playbook | B | S | CEO + Eng | |
| UX-3 | Replace the invented row counter | B | S | Eng | |
| UX-2 | Signed-out banner; return to the tool after login | B | S | Eng | |
| UX-5 | Verify signup reaches "Check your email" | B | S | Eng | |
| UX-4 | In-app Help & support link | B | S | Eng | |
| UX-6 | Per-tool "your file needs" line; fix the TB-column fallback | B | S–M | Eng | |
| UX-7 | "24 tools" → 18 on `/tools` | B | S | Eng | |
| AE-3 | Beta label on six memo-less tools | B | S | Eng | |
| AE-4 | Fix and regenerate the sampling sample memo | B | M | Eng + CEO | |
| AE-6 | MUS credit-exclusion disclosure; A-F3/A-F4/A-F6 wording | B | S | Eng | |
| SC-4 | Launch channel plan | B | S–M | CEO | |
| SC-5 | Server-side funnel counts | B | M | Eng | |
| SC-6 | Founder paragraph on `/about` | B | S | CEO | |
| QA-1…11 | Appeal quick wins | QW | S–M | see §5 | |
| QE-1…14 | Ease-of-use quick wins | QW | S–M | see §5 | |
| QP-1…13 | Product-improvement quick wins | QW | S–M | see §5 | |

---

## Agent coverage

| Seat | Areas read | Non-obvious risk flagged |
|---|---|---|
| **Guardian** | `.github/workflows/`, `docs/runbooks/`, `shared/background_email.py`, `shared/upload_pipeline.py`, Render deploys and metrics, Sentry monitors and alerts, live health endpoints | The new backup alarm starts with a margin GitHub's scheduler can never meet, so it will train the CEO to ignore backup alerts. |
| **Critic** | `routes/auth_routes.py`, `billing/*`, `shared/entitlement_checks.py`, `main.py` middleware order, frontend auth context; ran a UTF-16 parse in the venv | A cutover with only the prices being sold silently keeps the test-key image live. |
| **Scout** | Marketing pages, `domain/pricing.ts`, register and checkout, `sample-reports/`, live site, comparable vendors' public pricing pages | The waitlist capture no longer exists in the frontend, so there is no list to launch to beyond the historical one. |
| **Designer + Executor** | Register → verify → dashboard → tools → upload → mapping → results → export, transport and error handling, session boundary | The paywall copy throws away a correct backend upgrade message. |
| **Accounting Expert** | 18 tools, memo generators, `memo_base.py`, sample PDFs, tax engines | The best marketing asset (the sample sampling memo) contains a methodological error. |
| **Compliance** | Terms, Privacy, DPA, trust pages, checkout, billing, email service, public DNS | No MX record: every published address bounces. |
| **Devil's Advocate** | The six reports plus spot-checks of `auth_routes.py`, `config.py`, `checkout_orchestrator.py` | Stripe's own live-account review may stall on A2/A3/CO-7, regardless of code. Nobody had asked why the date is 12-15. |
