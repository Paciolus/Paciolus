# Paciolus Council Audit — 2027-01-01

**Question from the CEO:** are we ready for launch?

**Scope:** `main` at `7505d9f4` plus pull request #535 (`bb05538e`) and #484 (`353aefed`), and the live site. Seven members
worked in parallel and read-only: Guardian (security), Accounting Expert, Critic (backend and billing), Designer, Scout
(operations), Compliance (claims against code), and a Future-State Consultant (market). Each first re-checked its December
findings, then looked for new ones.

**Verification.** ✔ means the lead re-read the finding in the code. Everything marked **fixed** below is in Sprint 1189,
with tests. The rest is *reported*: a member gave evidence, and nobody has repeated the check.

One availability finding was given to the CEO privately, because this repository is public.

## 1) Executive summary

- **Verdict: 7 of 7 say "Ready with conditions."** No P0.
- **Nobody should pay yet.** The Critic reproduced three billing faults that could cancel a paying customer or bill one who
  had lost access. Checkout is off, so no customer was affected. All three are fixed in Sprint 1189.
- **Two accounting outputs could not be defended:** offsetting misstatements read as "Clearly Trivial", and deferred tax
  labels claimed gross balances that were net. Both fixed.
- **The open question is the market, not the code.** No CPA outside the company has used Paciolus on a real file. Four
  members name this as the strongest argument against their own verdict, or as a condition.
- **Recommendation:** keep the Free plan open, hold five or more unguided CPA sessions in January, and decide on
  31 January whether to take payments.

| Severity | New findings | Fixed in Sprint 1189 | Still open |
|---|---|---|---|
| P0 | 0 | 0 | 0 |
| P1 | 14 | 11 | 3 |
| P2 | 21 | 14 | 7 |
| P3 | 7 | 3 | 4 |
| **Total** | **42** | **28** | **14** |

Two faults were found by two members each (the lost dispute, the "interactive demo") and are counted twice.

## 2) December findings re-checked

- **Fixed:** A-01, A-03, A-04, A-06, A-07; C-07 (dunning), C-08; D-11, D-12, D-13, D-15, D-16, D-18, D-19; G-01, G-02,
  G-04, G-05; L-3, L-11, L-12, L-13, L-15 to L-22; M-5; O-2, O-10, O-13 to O-15, O-17.
- **Partly:** C-09 (waiting parses), L-14 (provider table), M-3 (a funnel endpoint exists, with limits).
- **Open:** A-05, A-08, C-05, C-06, G-06, L-2, M-1, M-2, M-4, O-11 (worse: 45 minutes), O-12. L-4 and L-8 are with counsel.
- **Not re-tested:** G-03, and five of the six other routes in C-04.

## 3) New findings

### Billing (Critic, Guardian)
| ID | Sev | Finding | Status |
|---|---|---|---|
| B-1 | P1 | A customer who pays after the third failed charge could be canceled a week later, depending on the order of Stripe's events ✔ | Fixed |
| B-2 | P1 | An old failed-payment record could cancel a new subscription ✔ | Fixed |
| B-3, G-08 | P1, P2 | A lost dispute ended access but not billing, and nobody was told ✔ | Fixed |
| B-4 | P2 | A late "created" event could take back paid access ✔ | Fixed |
| B-5 | P3 | A late failed payment reopened a canceled plan ✔ | Fixed |
| G-09 | P3 | A suspension during a dispute could be undone ✔ | Fixed |
| G-10 | P3 | Deleting an account left an open checkout payable ✔ | Fixed |

Found while fixing: winning a dispute brought back a plan that had already ended. Fixed.

### Accounting
| ID | Sev | Finding | Status |
|---|---|---|---|
| N-1 | P1 | Ending deferred tax asset and liability were labelled gross but netted ✔ | Fixed: one net figure, and a note |
| N-2 | P1 | Two large misstatements in opposite directions read "Clearly Trivial" ✔ | Fixed: one item above overall materiality is enough |
| N-3 | P2 | No word that the Roth catch-up rule was not checked ✔ | Fixed: a notice from 2026 |
| N-4 | P3 | ASC 275 is a poor fit for account concentration | Open: needs an accountant's decision |

Current tax, sampling limits and the 2025 and 2026 tax tables matched hand calculations.

### Claims and wording (Compliance, Designer, Consultant)
| ID | Sev | Finding | Status |
|---|---|---|---|
| L-N1 | P1 | "Until you delete it": deleting a client or entry archives it ✔ | Data Handling fixed; Privacy and Terms with counsel |
| F-1 | P1 | "Solo can be bought online today" while checkout is off ✔ | Fixed: removed |
| D-N2 | P1 | The free offer was described differently from page to page ✔ | Fixed on sign-up, onboarding and `/demo`; the home page still names exports above "Start free" |
| F-2 | P1 | The CEO's test purchase on the live site cannot work ✔ | Fixed: the instructions |
| L-N2 to L-N6, L-N8, L-N9 | P2 | PASS/FAIL on sampling, "every run logged", "every 15 minutes", "interactive demo", "change plans", "evidence", 1099 dates ✔ | Fixed |
| L-N7 | P2 | The cancellation date moved with a fourth failed charge ✔ | Code fixed; Stripe's own retry setting is on the CEO's list |
| L-N10 | P3 | Trial balance video caption "checked and balanced" | Open: next render |

### Design
| ID | Sev | Finding | Status |
|---|---|---|---|
| D-N1 | P1 | Archive was one click and permanent ✔ | Fixed |
| D-N3 | P2 | "Interactive demo" (same as L-N5) ✔ | Fixed |
| D-N4 | P2 | No sample file for a first run | Open |
| D-N5 | P2 | Free users are not told which tools are locked | Open |
| D-N6 | P2 | Quick reloads could look like being signed out ✔ | Fixed: own limit |
| D-N7 | P2 | Guides are not linked from marketing pages | Open |
| D-N8 | P3 | Sign-in wording, developer wording, 404 contrast | Wording fixed; the rest open |

### Operations
| ID | Sev | Finding | Status |
|---|---|---|---|
| O-N1 | P1 | One failed payment event may alert nobody ✔ | Fixed in code and in the Sentry rule; no test email sent yet |
| O-N2 | P1 | A website outage can go unseen for hours | Corrected 2027-01-02: the council missed an UptimeRobot monitor set up in December; its test alerts arrived |
| O-N3 | P1 | Domain registration ends 2027-02-27; renewal setting unknown | Closed 2027-01-02: Vercel renews it on 2027-01-28 |
| O-N4 | P2 | The 5xx alert is both blind and noisy | Open |
| O-N5 | P2 | Backend CI takes 45 minutes | Open |
| O-N6 | P2 | 20 users at once is untested | Open |

### Market
| ID | Sev | Finding | Status |
|---|---|---|---|
| F-3 | P2 | Search engines were told not to read the guides ✔ | Fixed |
| F-4 | P2 | The funnel cannot say whether new sign-ups succeed | Open |
| F-5 | P3 | The audience line does not name the sole practitioner | Open |

## 4) Tensions and resolutions

- **The Consultant wants the public launch held until mid-May; the "strongest argument" in the same report says turn payments
  on and let purchases decide.** Resolution: a decision date, 31 January, based on CPA sessions. Waiting without a date hides
  the real risk, which is reaching buyers.
- **The Accounting Expert calls the two accounting faults small; its own counter-argument says they show one-directional
  tests.** Resolution: accept the fixes, and make the CPA sessions a condition of taking money. Mixed-sign cases are the
  first thing to try in them.
- **Compliance will not launch under legal text it knows is wrong; the standing decision allows launch under today's Terms.**
  Resolution: the archive wording is a factual correction. The CEO may approve it without waiting for counsel. Recommended.
- **The Guardian treats recent pace as a risk; the Critic wants more fixes.** Resolution: finish #535, Sprint 1189 and #484,
  then only defects that the CPA sessions show.

## 5) Conditions for taking the first payment

1. Sprint 1189 and #484 merged and live.
2. A test-mode rehearsal: purchase, three failures then a payment, cancel and repurchase, lost dispute, account deletion.
3. Five or more outside CPAs: four finish unaided, three would use it on an engagement, two would pay, no wrong result open.
   These thresholds are the Consultant's judgement.
4. One test error alert received by email. (Domain renewal and the homepage monitor were confirmed on 2027-01-02.)
5. A test with 20 users at once on the production image.
6. Counsel's answer, or the CEO's recorded decision to use the current Terms with the archive wording corrected.

## 6) Agent coverage

| Member | Covered | Did not cover |
|---|---|---|
| Guardian | Security-relevant commits since December, #484; 90 targeted tests | File parsers in depth, the frontend |
| Accounting Expert | Tax, sampling, misstatements recomputed by hand | Depreciation, cash flow, intercompany and multi-period were read, not recomputed |
| Critic | Webhooks replayed through the real handlers | Live Stripe; five of six C-04 routes |
| Designer | Live public pages at two widths, axe scan | Signed-in pages were judged from code |
| Scout | Render, Sentry, CI, backups, domain record | Whether alert emails arrive, Vercel errors, a live rollback |
| Compliance | Site, legal pages, emails, guides against code | The published overview video |
| Consultant | Competitors, timing, funnel, launch plan | Any real customer |
