# Sprints 903–908 — details (archived 2026-12-01)

All six merged to `main` on 2026-12-01: 907 (#369 `33ad622a`), 905 (#366 `5723da34`), 904 (#367 `db0a7e92`),
903 (#365 `33f361fb`), 906 (#368 `913304cc`), 908 (#370 `7fb08070`). Their open items moved to the START HERE block
in `tasks/todo.md`. Text below is verbatim as it stood at merge.

### Sprint 907: Export sharing never reached R2 — boto3 missing from the production image (found 2026-12-01)
**Status:** IN PROGRESS — PR for branch `fix-r2-boto3`. **Priority:** production defect (freeze-exempt). **Agents:** guardian, executor.
Found while confirming the `R2_EXPORTS_*` CEO ask: the vars are set on Render, but `boto3` was only in
`scripts/requirements-backup.txt`, so every boot logged "boto3 not installed — R2 export-share storage unavailable" at
WARNING and `/health/r2` answered `healthy` / `not_configured`. Export sharing (Professional+, not sold at launch)
has not reached R2 since Sprint 611; since Sprint 880 it refuses rather than falling back.
- [x] `boto3>=1.35.0` in `backend/requirements.txt` (leaf floor per the pinning rule).
- [x] `export_share_storage.unavailable_reason()` distinguishes `not_configured` from `boto3_missing` /
      `client_init_failed`; those two log at ERROR (Sentry) and make `/health/r2` unhealthy.
- [x] Tests: `test_r2_runtime_dependency.py` (requirement pinned; missing boto3 with vars set is a logged fault),
      `test_health_redis_r2.py` (probe unhealthy on `boto3_missing`).
- [ ] After merge: `curl https://paciolus-api.onrender.com/health/r2` → `"r2":"reachable"`; one share round-trip on a
      Professional test account when one exists.

### Sprint 908: QP-1 — paid access continues while Stripe retries a failed renewal (CEO decision 2026-12-01)
**Status:** IN PROGRESS — PR for branch `qp1-failed-renewal-grace`. **Agents:** executor, guardian.
Reverses AUDIT-08-F2 (first failed payment dropped the user to Free while Stripe retried for 2–3 weeks).
- [x] `subscription_model.PAID_ACCESS_STATUSES` = ACTIVE, TRIALING, PAST_DUE — used by entitlement resolution, org
      fallback, seat allocation, upload metering, `sync_subscription_from_stripe`, organization policy and the
      member-downgrade guard. `invoice.payment_failed` sets PAST_DUE only; `subscription.updated` no longer downgrades
      on `past_due`. Cancellation (and Free) still comes from `process_grace_period_expirations`.
- [x] Copy: pricing FAQ "What happens if a payment fails?", dunning first/second/final emails ("paid features stay on"),
      recovery email ("subscription is up to date").
- [x] Tests: Sprint 888 suite rewritten to the new policy; 849/878/790/881 use UNPAID as the lapsed case and pin
      PAST_DUE as keeping the plan.

### Sprint 903: Money path and paywall copy (launch review 2026-11-30 — A3, A5, A6, A8, SC-2, CO-3)
**Status:** IN PROGRESS — code complete on branch `sprint-903-money-path` (2026-12-01), PR open; CEO steps below.
**Priority:** P0 (freeze-exempt: launch blockers). **Agents:** executor, critic, guardian.
Evidence and remedy options for each item: `reports/launch-readiness-2026-11-30.md` §3–§4. Each change gets a
failing-first test.
**Done 2026-12-01:** A5 (`required_price_tiers()` = self-serve tiers; `check_billing_mode()` → `billing` soft dependency
on `/health/ready`, cached per process; runbook row fixed; `tests/test_stripe_billing_launch_config.py`). A3 (checkout-panel
sentence + `/terms#section-8` link, "Can I get a refund?" FAQ — both say only what §8.3 says; runbook "cancel first,
then refund"). A6 (bare `/register` CTAs read "Start free"; About and Demo trial CTAs go to `?plan=solo`; register
subtitle depends on `plan`; guard `test_bare_register_links_do_not_promise_a_trial` fails on the old copy — 8 hits).
A8 (`utils/tierLimit.ts` keyed by resource, read by `codedErrorMessage`, `uploadFetch`, `apiDownload`,
`classifyTrialBalanceFailure` → `tier_limit` + **View plans** on the TB page; Solo cap states `resets_on` and
sales@ — `upload_window_reset()`). Downloads and testing-tool errors show the text without a link (their error
surfaces take a string). SC-2 (MONTHLY20 / ANNUAL10 named, "Solo monthly/annual"). CO-3 (`custom_text.submit` with
Terms, auto-renewal and the guarantee always sent; `consent_collection` behind `STRIPE_TERMS_CONSENT_REQUIRED`,
default off, because Stripe 400s every checkout until the Terms URL is in public details).
**Phase 4.1 cutover additions from this sprint:** create the live `ANNUAL10` coupon too (the pricing page now names
it); set the Terms URL in Stripe public details (test mode first), then `STRIPE_TERMS_CONSENT_REQUIRED=true` on
Render and one test-mode checkout; after the key swap `/health/ready` must show `billing: healthy`.

- [x] **A5 — cutover trap:** production `validate_billing_config()` exits unless price IDs exist for all three paid
      tiers (`billing/price_config.py:298-306`), though only Solo is sold; on a failed boot Render keeps the old
      test-key image. Validate only self-serve tiers (`is_self_serve_purchasable`); correct
      `docs/runbooks/billing-launch.md:182` ("all 4") to the exact variable list. Add a mode check: retrieve the Solo
      price once and compare `livemode` with the key prefix, reported as a `billing` dependency on `/health/ready`
      (not an exit). Test: production mode with only Solo prices boots.
- [x] **A3 — refund terms visible before payment** (CEO 2026-12-01: the 30-day guarantee stands for launch): one
      refund-and-cancellation sentence with a Terms link on the checkout panel (`(auth)/checkout/page.tsx:341-372`) and
      a "Can I get a refund?" FAQ on `/pricing`, both worded from Terms §8.3. Billing runbook: a Dashboard refund does
      not cancel the subscription (no `charge.refunded` handler) — cancel first, then refund.
- [x] **A6 — register copy matches the path:** `(auth)/register/page.tsx:214` (and `about/page.tsx:310`) says
      "Seven-day trial. All eighteen tools." but bare `/register` lands on Free. Free copy by default ("TB Diagnostics
      and Flux — no card"); the trial line only with `plan=solo`. Bare CTAs (`HeroProductFilm.tsx:73`, nav, footer,
      BottomProof) read "Start free"; Solo CTAs keep "Start 7-day trial". Extend `test_marketing_claims.py`.
- [x] **A8 — paywall reads as "Access denied":** add `TIER_LIMIT_EXCEEDED` to `SAFE_CODE_MESSAGES` (`utils/transport.ts`)
      keyed by resource, with frontend-owned copy and a **View plans** link — exports: "PDF, Excel and CSV exports are on
      Solo ($100/mo). Your results stay on screen until you leave this page."; uploads: "You've used this month's 10
      free uploads." Read it in `apiDownload` (`utils/downloadAdapter.ts:73`) and `classifyTrialBalanceFailure`
      (`utils/trialBalanceUpload.ts:107-108`). Solo's upload-cap message (`shared/entitlement_checks.py:333`): show the
      reset date and a contact link instead of "Upgrade your plan".
- [x] **SC-2 — discount code shown:** "Introductory offer: 20% off your first 3 months — use code MONTHLY20 at checkout"
      and "Solo monthly" instead of "any monthly plan" (`domain/pricing.ts:353, 409`). The live coupon itself is on the
      Phase 4.1 checklist.
- [x] **CO-3 — record Terms acceptance:** Stripe Checkout `consent_collection={"terms_of_service": "required"}` plus a
      `custom_text` line (`billing/checkout.py:151-165`); needs the Terms URL in Stripe public details (CEO, at
      cutover — test mode first). Post-launch: `terms_version` + `terms_accepted_at` on the user (migration).

### Sprint 904: Memo wording a CPA would challenge (launch review 2026-11-30 — A4, AE-2/3/4/6)
**Status:** IN PROGRESS — A4, AE-3, AE-6 and the AE-4 wording done on branch `sprint-904-memo-wording` (2026-12-01), PR
open; AE-4 regeneration waits for the CEO sample-memo session; AE-2 is a 2026-12-12 fallback.
**Done 2026-12-01:** A4 — `shared/memo_base.benford_indicator_note()`: "Benford first-digit test: MAD = X (<band> under
Nigrini 2012 bands). Indicator only.", band derived from the MAD with the engine's thresholds (the old text and the
sample fixtures said "close conformity" whatever the label), nothing printed for a skipped test or one without a MAD;
SSP note drops "No further procedures"; "no further procedures" and "non-fabrication" banned (fail on the old code; the
flux memo's auditor checkbox is allowed by name). AE-6 — the credit disclosure, A-F3, A-F4 and A-F6 had already landed in
Sprint 898; the remaining signed-difference bug ("increased from 291 to 207 (+-84)") fixed with a test. AE-4 — the
generator's narrative now says MUS over recorded invoices addresses overstatement, not completeness; the population
change to the ending AR listing and the regeneration stay with the CEO session. AE-3 — `beta: true` +
`BETA_TOOL_LABEL` in `tool-ledger.ts`, shown on the marketing ledger, `/tools`, `/demo` and each of the six pages
(confirmed CSV-only: their routes have no memo endpoint). Snapshots re-recorded for revenue, payroll and sampling only.
The `:59` "tautology" in the review was not identifiable in today's file (the 95% factor note is correct) — left as is. **Priority:** P0 for A4; the rest before public launch (freeze-exempt: defects a CPA would see,
claims rule). **Agents:** executor, accounting-expert-auditor.

- [x] **A4 — assurance-style pass notes:** the zero-flag Benford note (revenue) says "analytical support for the
      completeness and non-fabrication … No further procedures required" (`revenue_testing_memo_generator.py:336-351`);
      same in the SSP note (`:357-361`) and payroll Benford (`payroll_testing_memo_generator.py:343-355`). Replace with
      "Benford first-digit test: MAD = X (conforms under Nigrini 2012 bands). Indicator only." — printed only when the
      test ran and a MAD was parsed (today the `else` branch prints "close conformity" for a skipped test). SSP: drop
      "No further procedures". Add "no further procedures required" and "non-fabrication" to
      `test_memo_banned_phrases.py` first, and confirm it fails on today's code.
- [x] **AE-6 — sampling wording:** print "N credit items ($X) excluded from selection; review separately" on the design
      memo and screen (A-F1 disclosure — needs no practitioner; the population-value change still waits for Sprint 898).
      A-F3: cite ISA 530.5(l) and 530.15, drop 530.17. A-F4: remove the Table A-1 interpolation text
      (`sampling_memo_generator.py:724`). A-F6: "designed with reference to ISA 530", not "in accordance with". Signed
      difference wording at `:670` ("increased from 291 to 207 (+-84)") and the tautology at `:59`.
- [ ] **AE-4 — public sampling sample:** the narrative says MUS over invoice activity tests "completeness and existence"
      (`generate_sample_reports.py:2832, 2980`). Population = ending AR balance listing; MUS tests overstatement.
      Regenerate in the CEO sample-memo session (with the JE sample).
- [x] **AE-3 — Beta label:** SoD, Intercompany, W-2/W-3, 1099, Book-to-Tax and Cash Flow Projector produce CSV/JSON only;
      label them "Beta — CSV export, no memo" in the catalog and on their pages, and keep them out of lead marketing.
- [ ] **AE-2 — fallback:** if PR #336 is not signed off by 2026-12-12, label W-2 and 1099 "Tax year 2025 only" in the UI
      and catalog, and show the supported years (`get_supported_tax_years`) instead of an error.

### Sprint 905: Launch observability and change control (launch review 2026-11-30 — A7, GU-2, GU-4, QP-2)
**Status:** IN PROGRESS — code complete on branch `sprint-905-observability` (2026-12-01), PR open; the Sentry alert
waits for the CEO to confirm the recipient. **Priority:** P0 (freeze-exempt: silent defects on the signup and backup
paths). **Agents:** guardian, executor.
**Done 2026-12-01:** A7 log level (`safe_background_email` and the trial-ending email log at ERROR; label in the
template, detail as a scrubbed parameter, never the address; Sprint 713's WARNING test rewritten to pin the new
decision; `tests/test_background_email_alerting.py` fails on the old code). GU-2 (`checkin_margin` 720, comment
in the workflow). QP-2 (`release=RENDER_GIT_COMMIT`; pinned in `test_sentry_integration.py`). GU-4
(`emergency-playbook.md` §5: diff `backend/migrations/` before Rollback; fix forward by default, PITR to a branch
if data was damaged). Sentry today (checked 2026-12-01): only the default "python-fastapi" new-issue rule, no
error-volume alert.

- [x] **A7 — signup email failures reach Sentry:** `safe_background_email` logs a failed send at WARNING
      (`shared/background_email.py:21`), which Sentry does not capture; a failed verification or trial-ending email is
      invisible. Log at ERROR (scrubbed, no address); test.
- [ ] **A7 — Sentry alert:** `level:error` more than 10 in 5 minutes → email the CEO (create via the Sentry MCP; CEO
      confirms the recipient).
- [x] **GU-2 — backup alarm false-fires daily:** Sentry cron `checkin_margin` 120 → 720 minutes
      (`.github/workflows/backup-pg-dump.yml:100`); GitHub started the 07:15 job at 16:13–20:18 UTC on each of the last
      five days. The 26-hour freshness check in `verify_backup_integrity.py` stays the real gate.
- [x] **QP-2 — Sentry release:** `release=RENDER_GIT_COMMIT` in `sentry_sdk.init` (`backend/main.py:102-109`), so an
      error shows the deploy that introduced it.
- [x] **GU-4 — rollback page** in `docs/runbooks/emergency-playbook.md`: before Render → Rollback, compare
      `git diff <previous> <live> -- backend/migrations/`; if a migration ran, restore forward or PITR to a branch
      (Sprint 901's enum relabel is the case).

### Sprint 906: First-session honesty and help (launch review 2026-11-30 — UX-2…UX-7, A1 interim, QA-6)
**Status:** IN PROGRESS — all items in code on branch `sprint-906-first-session` (2026-12-01), PR #368; the UX-5 browser
check and the optional `beforeunload` prompt remain.
**Done 2026-12-01:** UX-3 (`elapsedSeconds` from real time replaces the random row counter; "Uploading…/Analyzing… (0:12)";
fake bar removed). UX-2 + A1 interim (`lib/sessionEndNotice.ts`: a timestamp-and-flag marker set at sign-in, cleared by
an explicit sign-out; a refused refresh queues "You were signed out…" or, if no refresh ever worked and sign-in was
under 10 minutes ago, "Your browser is blocking our sign-in cookie… use Chrome, Edge or Firefox"; shown once on the
login page and in GuestCTA, whose Sign In now returns to the tool; no results stored). UX-4 ("Help & support" in the
account menu, profile dropdown and command palette → `/contact?inquiry=Support`; server-error copy says where support
is and not to attach client files; 404 links it; the contact page now honours `?inquiry_type=` and any case — the
checkout DPA link never preselected). UX-5 (code reading showed the race; `justRegisteredRef` guard + a test that fails
without it). UX-6 (`upload.needs` under the drop zone for AP, payroll, fixed assets and inventory, worded from each
engine's column detection — the `ENGINE_CONTRACT.required_columns` lists disagree with detection, e.g. payroll; JE,
revenue and both AR drop zones carry the same line, pinned by `uploadNeedsCoverage.test.ts`; the 422 fallback no longer
names Account/Debit/Credit).
UX-7 ("18 diagnostic tools plus 6 utilities"). QA-6 (`/demo` heading). **Priority:** P1 — before public launch (freeze-exempt: defects a CPA hits, claims rule).
**Agents:** executor, designer.

- [x] **UX-3 — invented progress:** "Scanning rows: 14,327…" is a random `setInterval` (`hooks/useTrialBalanceUpload.ts:175-184`,
      `app/tools/trial-balance/page.tsx:189-194`). Replace with honest stages and an elapsed timer ("Uploading… →
      Analyzing (0:12)"); drop the fake progress bar.
- [x] **UX-2 — signed out mid-task:** on a session-end remount (`AuthSessionContext.tsx:134-144, 360-366`) show once:
      "You were signed out. Paciolus doesn't keep your files or results — sign in and re-upload to continue." GuestCTA
      (`components/shared/GuestCTA.tsx:25`) sets `paciolus_redirect` to the current tool; login honours it. Optional:
      `beforeunload` prompt while unexported results are on screen. Do not keep results in `sessionStorage`.
- [x] **A1 interim:** if login succeeds and the next call returns 401 with no cookie, say "Your browser is blocking our
      sign-in cookie — please use Chrome, Edge or Firefox" instead of a silent return to /login (until 4.3 is live).
- [ ] **UX-5 — check in a browser:** does signup reach `/verification-pending`, or does the redirect effect
      (`(auth)/register/page.tsx:161-168`) win and land on "Welcome back"? If so, a `justRegisteredRef` guard.
- [x] **UX-4 — help inside the app:** "Help & support" in the user menu and command palette → `/contact?type=support`;
      "contact support" in error copy becomes a link with "include the error text — don't attach client files".
- [x] **UX-6 — say what each tool needs:** one line under each testing drop zone ("Your file needs: vendor, invoice
      number, amount, payment date — header names can vary") from the engine's required roles; the 422 fallback names
      the tool's own columns, not "Account, Debit, Credit" (`hooks/useAuditUpload.ts:62`).
- [x] **UX-7 — tool count:** `/tools` says "24 tools" (`app/tools/page.tsx:103`, `TOOLS.length`) right after the welcome
      modal's "Eighteen tools"; count from the catalog or say "18 diagnostic tools plus utilities".
- [x] **QA-6 — `/demo` heading** "Sample Outputs From All 18 Tools" → "Sample outputs on synthetic data"
      (`(marketing)/demo/page.tsx:68`).

