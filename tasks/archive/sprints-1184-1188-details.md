# Sprints 1184–1188

> Archived 2027-01-01.

### Sprint 1184: Memo covers reach the page edge; cash flow scenario cards have room
**Status:** COMPLETE 2026-12-31. **Source:** seen while filming the demo videos. **Agents:** none convened. **Complexity Score:** 2/10.
- 2027-01-01: nine dependency updates in one change (#522–#530): FastAPI 0.170.1, OpenTelemetry API 1.46.2, boto3, redis, pypdf, hypothesis, mypy, pytest-xdist, typescript-eslint. The OpenTelemetry cap moved up one minor version: FastAPI 0.170.1 works with it.
- [x] The dark cover background was placed from assumed margins and left a white strip of 6 to 12 points on every memo. It now takes its position from the page (`CoverBands`), measured on all 21 samples; samples rebuilt. Test: `test_report_cover_background.py`.
- [x] The three Cash Flow Projector scenario cards had no side padding, because `ledger-panel` removes it; their text sat against the border.

### Sprint 1185: Accuracy and safety fixes from the system review
**Status:** COMPLETE 2026-12-31. **Source:** CEO request for a review of the maths, the accounting, security and other bugs, and go-ahead to fix everything found. **Agents:** five reviewers/fixers by area; every area reviewed and combined by the lead. **Complexity Score:** 8/10.
- [x] File reading: one reader for every upload. Date order is worked out per column; Debit/Credit pairs, Dr/Cr marks and credits written as negatives are read correctly; an amount that cannot be read is reported, never dropped. The result, memos and exports say how the file was read.
- [x] Calculations: stratified samples are evaluated by stratum; a sample evaluated later asks for the interval it was selected with; AP recovery counts each group once; the AR schedule adds up to the ledger; part deliveries match; loan, lease and depreciation schedules corrected.
- [x] Accounting: costs named after an asset, a debt or a sale are expenses; one definition of operating income and of the quick ratio; benchmarks compare like units; eliminations, cash-flow sections, state tax, 1099-INT and W-2 caps corrected.
- [x] Pages: results, exports and saved figures always belong to the file and settings on screen; lists load every page; a completed engagement is read-only until reopened; times and dates follow the reader's clock.
- [x] Limits: size and rate limits per kind of request; email-change safeguards. Data Handling Architecture 3.6 and Subprocessor List 2.4.
- [x] Methodology revisions raised by one for 17 tools; sample reports, recorded outputs and the API description rebuilt.
- [x] CEO confirmed the 2025–2027 1099-INT amounts for business payers ($600, $2,000, $2,100) on 2027-01-01; the "Confirm" mark is removed and the W-2 and 1099 sign-off lines name Paciolus.

### Sprint 1186: Findings show their rule, threshold and source; currency conversion summary
**Status:** COMPLETE 2027-01-01. **Source:** #481 and #485, wording approved by the CEO 2027-01-01. **Agents:** none convened. **Complexity Score:** 3/10.
- [x] Each trial balance finding, and each test in the seven testing tools, opens to show its rule, the threshold and the source. Three wording changes the CEO approved: a convention's standard reads "related standard"; AP and Payroll tests a customer can change say their thresholds are the defaults; revenue and expense concentration reads "30% or more" / "40% or more", as the code works.
- [x] The currency conversion section starts with a summary: accounts converted, accounts not converted by reason, rates used.
- [x] W-2 and 1099 sign-off lines name Paciolus; the 1099-INT business-interest amounts are confirmed.
- No finding, severity or score changes (recorded outputs differ only by the added text).

### Sprint 1188: Book-to-tax measures deferred tax at the federal and state rates combined (826 B2)
**Status:** COMPLETE 2027-01-01 (method approved by the CEO). **Source:** Sprint 826 B2. **Agents:** none convened. **Complexity Score:** 2/10.
- [x] Deferred tax used the federal rate alone, while current tax used both. On $1,000,000 of income with a $100,000 timing difference (21% and 5%) the effective rate read 24.56%; it is 24.95%.
- [x] The combined rate is federal + state × (1 − federal). Without a state rate nothing changes. Beginning balances are used as entered; a note says so when a state rate applies. The old treatment was listed as a simplification on the sources page; that page and the tool guide now state the new one.

### Sprint 1187: Complete an engagement from its page; a failed payment is shown in the app
**Status:** COMPLETE 2027-01-01. **Source:** the gap found in Sprint 1185 (no way to complete an engagement in the app) and QP-1. **Agents:** none convened. **Complexity Score:** 3/10.
- [x] "Complete engagement" on the engagement page, with a confirmation. When something is still open, the page lists everything at once in plain words.
- [x] A note can be added to, or changed on, a recorded misstatement. Completion asks for one when misstatements are material in total, and the page had no way to add it afterwards.
- [x] When a renewal payment fails, every signed-in page tells the person who can change the card. Paid access already continued during the retries.
- [x] The two totals in the "Material" band no longer overlap.
