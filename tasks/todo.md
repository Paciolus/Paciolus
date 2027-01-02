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

> Changes without a sprint number (`fix:` commits), one line each: `- [date] what changed`. Older entries are in
> `tasks/archive/` (latest: [`todo-cleanup-2027-01-01.md`](archive/todo-cleanup-2027-01-01.md)).

- 2027-01-01: nine dependency updates in one change (#522–#530): FastAPI 0.170.1, OpenTelemetry API 1.46.2, boto3, redis, pypdf, hypothesis, mypy, pytest-xdist, typescript-eslint. The OpenTelemetry cap moved up one minor version: FastAPI 0.170.1 works with it.
- 2027-01-01: this file, `ceo-actions.md` and `SESSION_STATE.md` cut down to what is open; the full earlier text is in the archive.

## Deferred Items

| Item | Reason | Source |
|------|--------|--------|
| Preflight cache is per worker | Production runs two workers. A preview handled by one worker is not found by the other, and the analysis then reads the uploaded file again: slower, same result. Share it when a second instance is added. | Security Review 2026-03-24 |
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
> surface) roll up into a sprint entry under `## Active Phase

> **START HERE. Launch: early 2027, no exact date (CEO 2026-12-12).** This file lists open items only. Everything that was
> here before, with its history and evidence, is in [`archive/todo-cleanup-2027-01-01.md`](archive/todo-cleanup-2027-01-01.md).
> What only the CEO can do is in [`ceo-actions.md`](ceo-actions.md).

### Before launch
- [ ] **Stripe live (Solo only).** Waits on the CEO. Steps: `ceo-actions.md`, "Stripe live". A rehearsal in test mode comes first, on a local copy: production refuses test keys.
- [ ] **Terms and Privacy Policy.** The redline on branch `counsel-redline-863` merges only after counsel signs off. If counsel slips, launch under today's live Terms.
- [ ] **Demand validation (Sprint 781).** Five to ten practising CPAs try the product on their own trial balance, unguided, and are asked the price question. No outside CPA has been asked yet. Do not build the service-invoice match, impairment screen, judgmental sampling or assertion-coverage worksheet until this reports.
- [ ] **Impersonation revocations in PostgreSQL (Sprint 988, #484).** Up to date; holds a database migration. The CEO decides on 2027-01-02.
- [ ] **Council 2027-01-01, still open** (`reports/council-audit-2027-01-01.md`): a test with 20 users at once on the production image; counts of how many new sign-ups succeed, for every tool and without our own accounts; a sample trial balance to try on the upload page; a "Solo" tag on locked tools for Free users; links from the home page and `/demo` to the 18 guides; the home page saying that exports are on the paid plans.
- [ ] **Privacy and Terms say records go when you delete them;** deleting a client or an entry archives it until the account is deleted. Data Handling is corrected; the two legal pages go to counsel with the transfer-clause sentence and the provider table.
- [ ] Pillow security exception in `ci.yml` and `dependency-compliance.yml`: check from 2027-01-05 whether a fixed release exists, then remove the exception.

### After launch, or when a CPA asks
- [ ] Sampling: take credits out of the population value (A-F1). A practitioner confirms it in a Sprint 781 session first.
- [ ] Ratios: a period-length input, for periods that are not 12 months (A-F5).
- [ ] Currency conversion for multi-sheet files (15D).
- [ ] European number formats such as `12.500,00` (P-3): needs a locale decision.
- [ ] Segregation of duties: custom rules that match everyone are not refused (D2).
- [ ] Intercompany: investment and payable lines are not paired (I4).
- [ ] The same amount can print with and without decimals in form-tool output (15C).
- [ ] Multi-period findings MP-5, 6, 7, 10, 12 and 16–20: `reports/sprint-823-multi-period-discovery-2026-12-05.md`.
- [ ] Payroll suggestions for PR-T12 and PR-T13, and the procedure wording table (`reports/sprint-887-wording.md`): CEO review.
- [ ] A download button for the anomaly summary: CEO decides.
- [ ] `shared/intercompany_resolver.py` looks up an engagement without checking its owner. Nothing calls that path; scope it before anything does.
- [ ] Smaller council items: C-05, C-06, D-7 to D-10 (`reports/council-audit-2026-11-25.md`); A-05 (PR-T13 skips zero deductions), A-08 (RT-02 on a one-month file), G-06 (contact acknowledgment has no limit per recipient).
- [ ] Gross deferred tax asset and liability, tracked by item (the tool now shows one net figure).
- [ ] ASC 275 is cited for account concentration in several places; an accountant should decide whether it fits. Ours are conventions.
- [ ] A daily check of local plans against Stripe.

### Code upkeep, no deadline
- [ ] Backend CI takes 45 minutes: split each long job into parallel shards behind the same required check names.
- [ ] Middleware that wraps every request still uses `BaseHTTPMiddleware` (`security_middleware.py`, `http_metrics_middleware.py`). Measure first; the gain is unknown.
- [ ] Testing pages: Journal Entry and Revenue do not use the shared page shell yet (17C).
- [ ] Split the largest units one at a time (17D): the rest of `sampling_memo_generator`, then `population_profile_memo`, payroll, JE and revenue analysis.
- [ ] eslint 10 and TypeScript 7 wait for the plugins we use (#343).

### Standing decisions
- **Claims:** a claim we cannot prove from the code or a published document is removed, not reworded. Guards: `test_marketing_claims.py`, `test_memo_banned_phrases.py`, `test_storage_claims.py`.
- **Sale:** Solo can be bought; Professional and Enterprise are "Contact us". US customers only at launch.
- **Refunds:** the live Terms' 30-day money-back guarantee for first-time paid subscribers stands.
- **Failed renewal:** the paid plan stays active while Stripe retries the card.
- **Tax tables:** one table per year, signed off each year before customers can choose it (`docs/runbooks/annual-tax-tables.md`).
- **Hosting:** one Render instance with two workers; no paid Key Value. Repository public until launch, then revisit.

### Recent sprints
- Sprint 1189 (council fixes: billing, accounting, uploads, wording): [`archive/sprint-1189-council-fixes.md`](archive/sprint-1189-council-fixes.md).
- Sprints 1184–1188 (system review fixes, rules shown with findings, completing an engagement, payment notice, state tax in deferred tax): [`archive/sprints-1184-1188-details.md`](archive/sprints-1184-1188-details.md).
- Pre-launch prompt queue: all orders done. Reports: [`prelaunch/reports/`](prelaunch/reports/), order list [`prelaunch/MANIFEST.md`](prelaunch/MANIFEST.md).
