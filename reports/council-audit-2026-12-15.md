# Paciolus Council Audit — 2026-12-15

**Scope:** production `main` at `241cf017`, the day the app moved to the E2 "Annual Report" look (#458). That is 122
commits and 795 files since the last council (2026-11-25, `209e5039`).

Seven members read the code in parallel:
- **Guardian** (security);
- **Accounting Expert** (methodology);
- **Critic** (backend correctness);
- **Designer** (frontend, UX and accessibility);
- **Scout** (CI, operations and reliability);
- **Compliance** (claims versus code);
- new this time, a **Future-State Consultant** (market and launch), because the CEO asked how the council feels about
  launching soon.

Each member first re-checked their 2026-11-25 findings, then looked for new ones, skipping anything already in
`tasks/todo.md`. Each ended with a launch verdict.

Read-only rules:
- No member changed code.
- The Scout used read-only Render, Sentry and `gh` calls.
- The Guardian sent only GET requests to production health endpoints.
- Nobody signed in to production.

**Verification.** Findings marked **✔ verified** were re-read in the code by the IntegratorLead before this report. The
rest are *reported*: the member cited code, but nobody has re-checked them. Each sprint below starts by re-checking its
reported items.

**Correction.** Earlier today the IntegratorLead read the failing "Tax tables fetch and check" run (#454) as a 2025
Pub 15 figure. The Scout is right: the failing figure is the **2026 Social Security wage base**. Its cited source (IRS
Tax Topic 751, a live page) now states the 2027 figure (O-10, ✔ verified).

## 1) Executive summary

- **Verdict: 7 of 7 members say "Ready with conditions." None says "Not ready."** No P0 was found. Every condition is
  small and specific. The whole must-fix list is roughly one week of work plus the CEO's own go-to-market steps (§5).
- **November's findings are mostly closed.** Of the 49:
  - 32 are fixed;
  - 8 are partly fixed;
  - 9 are still open, mostly deliberately held (freeze, counsel package).
  - Every methodology finding except one (now disclosed) is fixed, as are all four security P0/P1s and the data-loss
    erasure bug.
- **The five P1s, the conditions most members would block on:**
  - **A-01:** the bank-rec memo prints "Reconciled" / "do not reconcile" from a bridge that uses the wrong method and
    the wrong labels. ✔ verified
  - **G-05:** a removed firm member can still download the firm's engagements through the account data export.
    ✔ verified
  - **D-11:** the TB column-mapping and sheet-picker modals were missed by today's E2 restyle. They have about 2:1
    error text on white, and the mapping modal is the first thing a CPA meets when a file doesn't map cleanly.
    ✔ verified
  - **O-10:** the 2026 wage-base source now shows the 2027 figure, and the weekly check fails until it is re-cited.
    ✔ verified
  - **O-11:** backend CI takes about 50 minutes per run. That makes a production hotfix slow, and once the repo goes
    private it will use up the Actions minutes.
- **One money bug to fix before Stripe goes live (C-07, P2, ✔ verified).** If Stripe's cancel call fails when the
  dunning grace period ends, Paciolus marks the plan canceled anyway. Stripe keeps retrying the card, and a later
  successful charge is ignored, so the customer pays and stays on Free.
- **Two artifacts that could be read the wrong way (Compliance):**
  - The public sample JE memo names "Meridian Capital Group, LLC", which may be a real firm (L-11, ✔ verified).
  - Every memo's scope paragraph says "provided by management for the period under examination". That is attest
    wording the footer disclaims (L-12, ✔ verified).
- **The market view is the real gap.**
  - The product is ahead of the go-to-market: `waitlist_signups` was 0 on 12-12, there are no outside-practitioner
    sessions or quotes yet, there is no conversion analytics (✔ verified: none in `frontend/src`), and `/demo` is
    three static images.
  - The consultant recommends a two-step launch: a quiet commercial open in early January, then the public launch
    in late January once there are 2–3 real quotes and a measured funnel.

| Severity | New | Still open from 11-25 (incl. partly) |
|---|---|---|
| P0 | 0 | 0 |
| P1 | 5 | 1 (O-2 load test never run) |
| P2 | 15 | 6 |
| P3 | 21 | 10 |
| **Total** | **41** | **17** |

## 2) Re-check of the 2026-11-25 findings

| Member | Fixed | Partly | Open |
|---|---|---|---|
| Guardian | G-01, G-02, G-03 | — | G-04 (P3, tracked) |
| Accounting Expert | A-F1–F4, F6–F10 | A-F5 (12-month assumption now disclosed, not corrected; accepted) | — |
| Critic | C-01, C-02, C-03 | — | C-04 (held by the freeze), C-05, C-06 |
| Designer | D-1–D-6, D-9 (codes now published on purpose), D-7 (moot: the UI is not mounted, see D-16) | — | D-8, D-10 |
| Scout | O-1, O-4, O-7, O-8, O-9 | O-2 (workers 2 + parse limit, but the load test has never run), O-3 (no 5xx metric alert = O-13), O-6 (boot job exists, not required = O-14) | O-5 (security state on free Key Value; parked) |
| Compliance | L-5, L-6, L-9, L-10 | L-1 (Terms still lists ODS; counsel), L-2 (export misses dunning, owned org, admin audit rows; P3), L-3 (Privacy silent on rate tables; counsel), L-7 (fixed reply times back, see L-16) | L-4, L-8 (counsel) |

## 3) New findings

### Security (Guardian)

| ID | Sev | Finding | Status |
|---|---|---|---|
| G-05 | P1 (P2 while checkout is Solo-only) | The account data export (`GET /auth/account/export`) chooses clients by who created them: `_export_scope` uses `clients.user_id == user` (`services/account_erasure.py:153-159`). It then dumps every engagement, misstatement, follow-up and tool run under those clients, with no current-access check. A member removed from a firm keeps `clients.user_id` (Sprint 853), so they can still download the firm's work on clients they created, including colleagues' work added after they left. `test_sprint896_erasure_firm_clients.py:144-151` locks this behaviour in. Fix: for firm clients, export only records the user authored, plus whole engagements only while `can_access_client` holds. | ✔ verified |
| G-06 | P3 | The contact form now emails an acknowledgment to any typed address. The content is fixed, but nothing limits sends per recipient, so it can be used to flood a victim and harm the Resend sender reputation (`routes/contact.py:35,53`). Fix: 1 acknowledgment per address per 24 h. | reported |

The member found these sound:
- the refresh chain's maximum length and the stale/reuse split;
- password re-entry counting toward lockout;
- fail-closed impersonation revocation;
- upload size and concurrency limits;
- the new public `/templates` endpoint;
- CORS ordering;
- `TRUSTED_PROXY_IPS` confirmed live (23 proxies), which closes that CEO action;
- QP-1 billing access;
- the Resend migration's logging;
- the live security headers;
- `npm audit` (0).

### Methodology (Accounting Expert)

| ID | Sev | Finding | Status |
|---|---|---|---|
| A-01 | P1 | **Bank-rec memo ending-balance bridge** (`bank_reconciliation_memo_generator.py:236-298`). It computes adjusted bank = bank − bank-only + ledger-only and labels the bank-only items "Less: Outstanding Deposits (in transit)". Bank-only items are fees, interest and direct credits, which belong on the book side. Ledger-only items (deposits in transit plus outstanding checks) are summed as absolute values (`bank_reconciliation.py:1021,1026`) and added with one sign. "Adjusted Book Balance" is the unadjusted GL. The resulting "Reconciled" / "do not reconcile" verdict can be wrong either way. Fix: split by sign and adjust each side properly, or drop the verdict and show the totals. | ✔ verified |
| A-02 | P2 | The book-to-tax M-3 sections are placed by direction (subtract → income, add → expense), not by line. Depreciation lands on the income side (`book_to_tax_engine.py:455-480`). Totals are unaffected. Fix: carry income/expense per adjustment, or label the schedule "direction-grouped". | reported |
| A-03 | P2 | Deferred tax uses the federal rate only, while current tax includes state (`book_to_tax_engine.py:496, 538`). Fix: a blended rate per ASC 740-10-30-8, or disclose it. | reported |
| A-04 | P3 | M-1 line 1 is labelled "net income per books" but is pre-tax income. | reported |
| A-05 | P3 | PR-T13 skips rows with zero deductions, which are exactly the gross-to-net failures (`payroll_testing/analysis.py:1071`). | reported |
| A-06 | P3 | The payroll/revenue guides say round amounts are "multiples of $10,000". The engine flags 100K/50K/25K/10K tiers. | reported |
| A-07 | P3 | Three-way match flags PO-vs-invoice amount differences above $0.01 regardless of size. The guide doesn't say how strict it is. | reported |
| A-08 | P3 | RT-02 flags every entry in the last week and assumes the file covers a full period. A one-month file always fires. | reported |

### Backend correctness (Critic)

| ID | Sev | Finding | Status |
|---|---|---|---|
| C-07 | P2 (must-fix before Stripe live) | When the dunning grace period ends, `_cancel_at_stripe` swallows any Stripe error and the job still sets CANCELED and Free (`billing/dunning_engine.py:144-196`). Stripe keeps retrying the card. A later success is ignored by both `invoice.paid` (acts only on PAST_DUE) and `subscription.updated` (the QP-1 guard). The customer is charged and stays on Free, and the only trace is an ERROR log. Fix: mark the plan canceled only after Stripe confirms, retry hourly, and alert when `invoice.paid` arrives on a dunning-canceled subscription. | ✔ verified |
| C-08 | P3 | The TB dedup row is committed before analysis and never removed on failure (`routes/audit_pipeline.py:107-140`). A retry after a 503/400/500 gets "you ran this file in the last 5 minutes" even though it never ran. | reported |
| C-09 | P3 | Requests waiting for a parse slot hold default-executor threads for up to 60 s, so other `to_thread` work queues behind them in a burst. | reported (reasoned) |

The member found these sound:
- the webhook transaction model;
- QP-1 access applied uniformly;
- the refresh compare-and-swap;
- migrations since 901 (all additive or guarded);
- the client archive (Sprint 920);
- CORS and the 500 handler;
- the parse slot's re-entrancy;
- the tax-year gating.

### Frontend and UX (Designer)

| ID | Sev | Finding | Status |
|---|---|---|---|
| D-11 | P1 | Today's E2 restyle missed the TB **column-mapping** and **sheet-picker** modals. Failing pairs: `text-clay-300` "Each column must be unique" at about 2.0:1 on white (`ColumnMappingModal.tsx:273`); `text-sage-400` percentages, badge and "Select all" at 2.5:1 (`:103,303`, `WorkbookInspector.tsx:183`); the Confirm button's hover state `bg-sage-400` at 2.6:1 (`:291`). Both still have `rounded-2xl`. Sprint 968's axe sweep ran with modals closed. | ✔ verified |
| D-12 | P2 | Four overlays lack `role="dialog"`, a focus trap and Escape: the workbook inspector, the new-analytical-expectation form, the delete-client confirmation and the clear-mappings confirmation. Two of them confirm destructive actions. Suggests a shared `ModalShell`. | reported |
| D-13 | P2 | Backup retention says "within about 90 days" and "within 12 months" in different places: the same Data Handling page (`DATA_HANDLING_ARCHITECTURE.md:50` vs `:134`), `storage-statement.ts:53` and `trust.ts:221`. The code keeps 30 daily plus 3 monthly copies, so about 90 days is true. Same root cause as Compliance's L-20. | ✔ verified |
| D-14 | P2 | E2 stops at the 18 catalog tools. `/flux`, `/recon`, composite risk, the account-risk heatmap, loan amortization, multi-currency, the engagement workspace and `settings/billing`/`profile` still have gradient strips, pulsing green dots, green amounts and rounded sage-600 buttons. Sprint 968's sweep did not cover them. | reported |
| D-15 | P2 | The engagement workspace tabs have no tab roles or `aria-selected`; the active tab is shown by colour only. They probably overflow sideways at 390px. | reported |
| D-16 | P3 | `/approach` and `storage-statement.ts` list "adjusting entries you are drafting", but no page renders that UI. | reported |
| D-17 | P3 | Design-token tooling gaps. Some classes refer to shades that don't exist (`bg-sage-900/30`, `text-sage-800` in the toast), so they silently do nothing. The contrast lint flags a shade only if it fails on *both* themes, which is the root cause of D-11. Fix: make the lint route-aware. | reported |
| D-18 | P3 | The checkout success page says "Payment Received" while it is still confirming, and Solo starts with a trial and no charge. | reported |
| D-19 | P3 | No `aria-current` on the active toolbar link. The profile dropdown still has a pulsing green dot. The delete-client confirmation says both "cannot be undone" and "archived, not erased". | reported |

### Operations (Scout)

| ID | Sev | Finding | Status |
|---|---|---|---|
| O-10 | P1 (before 1 Jan) | The 2026 `ss_wage_base` ($184,500) cites IRS Tax Topic 751 (`tax_tables/ty2026.py:35,49-52`). That page now says "For earnings in 2027 … $192,300", so the weekly check fails ("not found in tt751") and will keep failing every Monday through January (#454). From January, CPAs doing 2026 W-2 work will click a source that contradicts the figure. Fix: re-cite to a document that won't change (the final 2026 Pub 15 or the SSA 2026 fact sheet), get the CEO's sign-off, and have the checker reject web pages that don't name a year as sources. | ✔ verified |
| O-11 | P1 (launch speed) | Backend CI is serial: Py3.12 takes 3,086 s, Py3.11 2,863 s and Postgres 2,644 s, all required, with `--cov` and no xdist. Effects: about 52 minutes before any hotfix can merge, and about 140 runner-minutes per PR, which would use up a private repo's allowance within days. Fix: `pytest-xdist -n auto`, drop the Py3.11 job (production runs 3.12), run coverage once, and write down a hotfix fast path. | reported (run timings) |
| O-12 | P2 | The Sentry uptime monitor for the `paciolus.com` homepage is **disabled**, so a Vercel or DNS outage would go unnoticed. Re-enable it. | reported |
| O-13 | P2 | There is no 5xx-rate alert (`metricRules: []`). Only the per-issue spike rule exists. | reported |
| O-14 | P2 | "Backend Docker Image Boots" runs and passes but is not a required check (`ci.yml:51` "SHOULD BE REQUIRED"). | reported |
| O-15 | P3 | Memory's rule "Render live SHA == `main`" is wrong as written. Render skips commits that don't touch `backend/` (live is `fd417e89`). Restate it as "the latest `main` commit touching `backend/`". | reported |
| O-16 | P3 | Render deploys on commit, not on checks passing. Revisit this once CI is under about 15 minutes. | reported |
| O-17 | P3 | Three of the last four scheduled DR drills failed with `digest-mismatch` and only passed on a manual re-run. A real corruption would look the same. | reported |

The member found these sound:
- backups (4–5 a day, the weekly integrity check, the PITR drill);
- Redis degrade mode;
- the health probes;
- no unresolved production Sentry issues in 7 days;
- dependency currency;
- migrations running before the workers start.

### Claims (Compliance)

| ID | Sev | Finding | Status |
|---|---|---|---|
| L-11 | P2 | The public sample JE memo and the homepage image `je-memo-proof-summary` name "Meridian Capital Group, LLC" (`generate_sample_reports.py:20`) on a fraud-testing memo. A real firm with that name may exist. | ✔ verified (name present; real-firm check not done) |
| L-12 | P2 | Every memo's scope says "performed on the {data} **provided by management** for the **period under examination** … with reference to … applicable professional auditing standards" (`shared/authoritative_language/fasb_scope_methodology.yml:13-20`, the GASB twin, `sampling_memo_generator.py:1390`). That is attest framing, and Paciolus cannot know who supplied the file. | ✔ verified |
| L-13 | P2 | The TB materiality slider shows "Rec: $66,000", computed as 0.5% of total balances (`MaterialityControl.tsx:47,137`). It is not labelled as a Paciolus convention and not on `/sources`. | ✔ verified |
| L-14 | P2 | The Privacy Policy's provider table omits backups (R2 via GitHub Actions) and firm logos (S3), and says nothing about backups when it calls erasure "permanent". Subprocessors and Data Handling already cover these. Counsel package. | reported |
| L-15 | P2 | The Terms (`terms/page.tsx:557`) sell Enterprise "bulk upload", but `POST /upload/bulk` returns 501. Counsel package. | reported |
| L-16 | P3 | Pricing cards and the new contact acknowledgment email promise a reply "within 1–2 / two business days" from "a member of our team". Elsewhere it says "aim", and Paciolus is one person. | reported |
| L-17 | P3 | The home hero caption says "two accounts flagged"; the hero frame shows four ("Material Risks (4)"). The caption predates #458. | reported |
| L-18 | P3 | SoD page: "Eleven standards-backed rules". The SoD guide says they are Paciolus conventions. | reported |
| L-19 | P3 | Terms §12: failed payment → termination → data deleted in 30 days. The code moves the account to Free and keeps the data. Counsel. | reported |
| L-20 | P3 | Backup retention figures disagree; folded into D-13. | ✔ verified |
| L-21 | P3 | The homepage says "Ten formats" next to "Start free". Free allows CSV/Excel/TSV/TXT only, and the Free line on the pricing page doesn't say so. | reported |
| L-22 | P3 | The WE_KEEP security-log line says "sign-ins … tools run". The persisted events are failures, lockouts, changes, impersonation, erasure and export. | reported |

The member also flagged:
- the founder bio, for the CEO to confirm (active license; wording that doesn't imply Deloitte endorsement);
- a broken character and an 8-month "FY2025" on the sample memo cover.

### Market and launch (Future-State Consultant)

Positioning passes the 10-second test ("Trial balance and ledger testing for audit teams … The conclusions are yours").
The audience line should name the buyer the price fits: small CPA firms and sole practitioners.
- **Strongest page:** `/about`; the named CPA founder is the best trust asset.
- **Weakest page:** `/demo`, which has three static images and no downloadable memo.

Competitive frame (sources in the member's notes; competitor prices are partly unverified):

| Alternative | Where it stands against Paciolus |
|---|---|
| Excel plus firm templates | The real incumbent |
| MindBridge | About $10K+/yr and aimed at larger firms |
| DataSnipper | Evidence matching; complementary rather than a competitor |
| CaseWare IDEA / Arbutus | Desktop CAATs |
| inflo | A free core is reported, which undercuts the $100 entry |

On that field, Solo at $100/mo is well placed: it is the only published self-serve price. Professional and Enterprise
are anchors.

Must have before the public launch:
- **M-1:** a first-customer pipeline (waitlist 0).
- **M-2:** at least 3 unguided outside-practitioner sessions with at least 1 publishable quote (Sprint 781 / SC-4).
- **M-3:** cookieless conversion analytics (signup → first upload → trial → paid).
- **M-4:** Stripe live with one real charge and refund.
- **M-5:** `/demo` with downloadable sample memos for the headline tools, and annual prices on `/pricing`.

Can follow: the demo video, a taste of exports on the free tier, case studies, a CPA society listing.

## 4) Tensions and resolutions

- **Unanimity check: is "7 of 7 Ready with conditions" hive-mind?** Each verdict came independently from a different
  surface. The steel-man for "Not ready" is the consultant's: a public launch to zero waitlist names, with no quotes
  and no analytics, spends the one launch moment on an empty room. That steel-man is about *how* to launch, not
  *whether* the product is ready. Resolution: the product verdict stands; the launch is split into two steps (below).
- **Guardian vs. Critic on the data export (G-05).** The Critic found the Sprint 896 export scope sound, because PR #338
  widened it on purpose so a member keeps their own work. The Guardian calls the same code a tenant-isolation bypass.
  - Both are partly right: a person is owed *their* data, but not the firm's data on a client they once created.
  - Resolution: export the records the user authored on firm clients, and whole engagements only while
    `can_access_client` holds. Change the Sprint 896 test to assert this.
- **Accounting Expert on A-01: fix the bridge, or remove the verdict?** Fixing it means splitting ledger-only items by
  sign and adding a book-side adjustment column. Removing the verdict is a one-hour change.
  - Recommendation: fix it properly (a reconciliation verdict is the point of a bank rec).
  - If time is short, ship the removal first; the memo then shows totals only and makes no claim.
- **Scout vs. Guardian on CI speed (O-11).** Dropping the Py3.11 job and coverage-per-job removes a check. Production runs
  only 3.12, and coverage needs to run once, not three times. Resolution: xdist plus 3.12 + Postgres as the required
  jobs; 3.11 becomes a weekly scheduled job.
- **Designer vs. the freeze (D-14).** The seven unconverted pages are visual work, which the freeze would normally hold.
  The Designer argues the inconsistency reads as unfinished to accountants. Resolution: D-11 (contrast on the flagship
  tool) is a launch blocker; D-14 is a follow-up sprint, not a launch gate.
- **Consultant vs. "launch soon".** The resolution is a two-step launch:
  1. A quiet commercial open in early January: Stripe live, 10–25 hand-picked practitioner sessions, analytics and the
     demo fixes. This catches busy season.
  2. The public launch in late January, once there are 2–3 quotes and a measured funnel.

## 5) Proposed sprints (filed in `tasks/todo.md` as planned; copy/claim wording waits for the CEO)

- **Sprint 969 — Launch blockers in the code (P1). Complexity 5/10.**
  - A-01 bank-rec bridge.
  - G-05 export scope, with a removed-member test.
  - D-11 the two TB modals in E2, with axe run with the modals open.
  - D-12 the four overlays (shared `ModalShell`).
  - D-17 route-aware contrast lint, so D-11 cannot recur.
- **Sprint 970 — Before Stripe live (P2). Complexity 4/10.**
  - C-07 cancel only after Stripe confirms, plus the `invoice.paid`-after-cancel alert.
  - C-08 dedup row only after a successful analysis.
  - Folds into Sprint 947 (stripe 17) and Phase 4.1.
- **Sprint 971 — Tax-table source and operations (P1/P2). Complexity 3/10.**
  - O-10 re-cite the 2026 wage base (CEO sign-off) and add the checker rule against web pages that don't name a year.
  - O-11 xdist, drop the Py3.11 required job, coverage once.
  - O-12 re-enable the homepage monitor.
  - O-13 5xx alert.
  - O-14 make the boot check required.
  - O-2 run the two-parallel-100 MB load test.
  - O-17 DR drill root cause.
- **Sprint 972 — Claims and memo wording (P2/P3; CEO approves the wording). Complexity 3/10.**
  - L-11 sample memo with a made-up client name, regenerated.
  - L-12 memo scope wording.
  - L-13 materiality marker.
  - D-13/L-20 one backup-retention figure.
  - L-16, L-17, L-18, L-21, L-22, D-16, D-18.
  - A-04, A-06, A-07 labels and guide wording.
  - L-14, L-15, L-19 and the L-1 Terms part go to the counsel package (Sprint 863).
- **Sprint 973 — E2 for the remaining pages (P2). Complexity 4/10.**
  - D-14 seven pages plus the billing and profile settings.
  - D-15 workspace tabs.
  - D-19.
  - Axe and overflow sweep over these pages.
- **Later (P3):** A-02, A-03 (or disclose them in 972), A-05, A-08, C-05, C-06, C-09, G-04, G-06, D-8, D-10, O-15, O-16,
  L-2 remainder. C-04 stays held by the freeze.
- **CEO, go-to-market (not engineering sprints):**
  - M-1 and M-2: Sprint 781 sessions and SC-4 asks, starting now.
  - M-3: pick a cookieless analytics tool; engineering adds it in a day once chosen.
  - M-4: Stripe live keys.
  - M-5: `/demo` sample memos, which can ride with 972.
  - Confirm the founder bio wording.

## 6) Launch verdicts

| Member | Verdict | Must-fix before launch | In their words |
|---|---|---|---|
| Guardian | Ready with conditions | G-05; Stripe live with terms consent; O-5 if Key Value stays the only shared store | "More comfortable than in November … the core of login, uploads and tenant scoping held up under a fresh read." The worry: both serious bugs this cycle came from GDPR/erasure code that crosses tenant lines on purpose. |
| Accounting Expert | Ready with conditions | A-01; label or fix A-02/A-03 | "I'd trust the testing tools to tell me where to look first … I would not sign off a bank rec off the memo's ending-balance bridge." |
| Critic | Ready with conditions | C-07 before Stripe live | C-07 "is the only defect I found that takes a customer's money and gives nothing for it — and it fails silently." |
| Designer | Ready with conditions | D-11, D-12, D-13 | "The core of the app finally looks like it belongs to the profession … the seams show as soon as you step off the main road." |
| Scout | Ready with conditions | O-10, O-12, O-14, O-2 load test, O-11 decision | "Backups, outage detection, crash recovery all alert and self-heal … what will wear a solo operator down is noise and slowness, not outages." |
| Compliance | Ready with conditions | L-11, L-12, L-13 (code); L-14, L-15, L-19, L-1 into the counsel package; L-16 | "The claims base is the strongest it has been … the Privacy Policy is now the weakest legal document." |
| Future-State Consultant | Ready with conditions | M-1 to M-5 | "More confident in the product than in the go-to-market … launch soon, but launch to people first and to the public second." |

## 7) Agent coverage

| Member | Read | Not reviewed |
|---|---|---|
| Guardian | auth/refresh/reauth, CSRF and identity middleware, export sharing, erasure and export, impersonation, uploads and templates, CORS, billing QP-1, the Resend email service, live headers | provider consoles, admin routes beyond the diff, load and abuse testing |
| Accounting Expert | bank rec, book-to-tax, sampling memo, going concern, ratios, payroll PR-T13, three-way match, revenue RT-02, 7 guides | JE, AP, AR, fixed assets, inventory, SoD, intercompany, W-2, 1099, cash-flow projector in depth; no numbers recomputed this pass |
| Critic | the backend diff since 209e5039: billing and dunning, webhooks, auth, erasure, archive, migrations, upload pipeline, parse concurrency, CORS, tax tables, health | classifier/intake heuristics (structure only), input templates, memo generators, scheduler locking |
| Designer | checkout, success, share, modals, the TB flow, workspace, side tools, settings, register, toolbar, token tooling, the live `/data-handling` | admin pages, memo PDFs, real-device rendering, signed-in production |
| Scout | workflows and run history, Render service/metrics/Key Value/deploys, Sentry rules/monitors/issues, Dockerfile, requirements, Dependabot, backups and drills | Vercel settings, Neon compute, R2 lifecycle, Resend deliverability, frontend Sentry, live load |
| Compliance | marketing pages, `content/`, guides, policies, Terms, emails, the sample memo, marketing screenshots, export vs. erasure | the live site, the other 17 memo bodies, the founder bio facts, Stripe trial behaviour |
| Future-State Consultant | the live site, pricing, todo/CEO actions/blockers, the launch kit, competitor sources | customer interviews (none exist yet) |
