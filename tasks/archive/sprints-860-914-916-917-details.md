# Sprints 860, 914, 916, 917 — completed 2026-12-06

Archived verbatim from `tasks/todo.md` Active Phase (CEO session 2026-12-05 + overnight merge chain).
Post-merge production checks were moved to the START HERE block.

### Sprint 914: Sprint 875 security leftovers — re-auth lockout, shared revocation, refresh-chain maximum
**Status:** COMPLETE — merged 2026-12-06 `42fa5487` (#385); live SHA + migration `f914b2c6d1a3` verified in the Render log. Was: IN REVIEW — PR #385, branch `sprint-914-auth-leftovers`. **CEO merges** (auth change + one additive migration). **CEO 2026-12-05: 7/30-day limit approved; a session may
merge it once green, after the Resend test.**
**Priority:** P2 security (freeze-exempt: security defects). **Source:** the three Low findings of the 2026-11-16
auth review left under Sprint 875. **Agents:** guardian (lead), executor, critic. **Complexity:** 4/10.
- [x] **Re-auth lockout.** Email change, password change and account delete re-check the current password through
      `auth.verify_reauth_password`, which takes a slot from the sign-in counter (`claim_login_attempt`) first: five
      wrong passwords lock the account for 15 minutes (sign-in too), a locked account answers like a wrong password
      with the same bcrypt cost, the right password resets the counter. All three routes already had `RATE_LIMIT_AUTH`.
- [x] **Impersonation revocation.** Sprint 877 already made the *check* fail closed. Left: in production a *revoke*
      that Redis could not record went to one worker's memory and answered 200 while the other workers still accepted
      the token. `revoke()` now raises `RevocationUnavailable` there; `/internal/admin/impersonate/stop` answers 503
      and writes no audit entry (the banner already shows "Could not end the session… Try again").
- [x] **Refresh-chain maximum + remember-me.** `refresh_tokens` gains `session_started_at` and `remember_me`
      (migration `f914b2c6d1a3`, additive; existing rows start their chain at the token presented). Rotation copies
      both, refuses a chain older than `REFRESH_SESSION_MAX_DAYS_REMEMBER_ME` (30) or `REFRESH_SESSION_MAX_DAYS` (7,
      = the refresh-token lifetime) with 401, and never issues a token past that end. `/auth/refresh` keeps a
      persistent cookie for a "Remember me" sign-in (it always re-issued a session cookie before).
- [x] Tests: `test_sprint_914_auth_leftovers.py` (18; 14 fail on `main`). Auth / CSRF / session / lockout /
      impersonation / rate-limit / erasure / alembic-parity suites: 916 passed locally.
- [ ] After merge: confirm the live deploy SHA and the migration line in the Render log; sign in with "Remember me",
      reload after 20 minutes — still signed in, and the refresh cookie still has an expiry.

**Commit SHA:** TBD.

### Sprint 916: "Account Number" + "Account Name" — the number column was dropped and same-name accounts merged
**Status:** COMPLETE — merged 2026-12-06 `11e24c97` (#392), incl. the Codex P1 fix (name-keyword engines read the name). Was: IN REVIEW — PR #392, branch `sprint-916-account-number-column`. **CEO approved 2026-12-05; a session
merges it once green** (changes how every TB upload reads its columns). **Priority:** P1 (freeze-exempt: a defect a CPA hits on the commonest export layout). **Source:**
Sprint 823 multi-period discovery MP-2 (PR #390). **Agents:** executor, critic. **Complexity:** 2/10.
- [x] `column_detector.py`: the account (key) column is assigned before the account-name column, and "Account Name"
      scored 1.0 against "Account Number" 0.95, so the name took the key, the number column was unused, and two
      accounts sharing a name (asset `1450 Deposits`, liability `2450 Deposits`) were summed into one row with no
      warning — in every TB tool. Name-like headers (`Account Name/Description/Title`, `Acct Name`) now score 0.88 as
      the key; code-like headers stay 0.95. A file with both keys on the code and carries the name (the existing
      `GL Code` + `Account Description` path); a name-only file still keys on the name (0.88, above the 0.80 line).
- [x] Two name rules read the "{code} — {name}" display instead of the name, so they already misfired on every
      code-keyed file (`GL Code` + `Account Description`) and would now misfire on the commonest layout too:
      intercompany counterparty extraction (`audit/rules/relationships.py`: the em-dash made the whole name the
      counterparty, so a receivable and its payable never paired and both were reported unmatched) and the structural
      suspense checks (`audit/rules/suspense.py`: the code's digits defeated the symbolic-name ratio and the anchored FX
      prefix). Both now read the account's own name. Found by the anomaly-framework tests, whose fixtures use
      `Account` + `Account Name` and had been running name-keyed.
- [x] `tests/test_sprint_916_account_number_column.py` (15; the header and merge tests fail without the detector fix,
      the name-rule parity test without the rule fixes). `test_legacy_column_detector.py`: name-as-key confidence is
      0.88; `Code` + `Account Name` keys on `Code`.
- [x] Codex P1 (2026-12-06): consumers that read only `account_column` keyed and classified on bare numbers
      (`6000` not `Salaries Expense`) — standalone expense-category, accrual-completeness, population-profile and
      preflight (GAAP completeness / COGS gap, encoding), and the TB path's expense / accrual / lease / cut-off
      engines. New `column_detector` helpers label each account "{code} — {name}" (the TB display, which the TB path
      already classifies on) and keep one entry per code; population profile re-keys a caller's `classified_accounts`
      (label, code or name). One-column files unchanged. 7 new tests in the Sprint 916 file (fail before, pass after).
- [ ] After merge: on production, upload a TB with `Account Number,Account Name,Debit,Credit` → accounts show as
      "1450 — Deposits" / "2450 — Deposits", not one "Deposits".
- Not in this sprint (MP-6, shared classification): `2450 Deposits` is classified by its name as an asset; the
  account number is not used for classification.

**Commit SHA:** TBD.

### Sprint 917: Multi-period fixes from the #390 register (CEO-approved 2026-12-05)
**Status:** COMPLETE — merged 2026-12-06 `e88a2bec` (#394); live SHA verified. Was: IN REVIEW — PR #394. **CEO 2026-12-05 approved the judgment calls:** gross margin on net sales (shared engine
fix also corrects the TB tool), "Cash as % of Total Assets" dropped until MP-2/MP-6 land, dormant accounts score nothing
under the floor, budget over/under counts income-statement accounts only. A session merges it once green.
Scope: MP-1, MP-3, MP-4, MP-8, MP-9, MP-11, MP-14 (minimum), MP-15, MP-13.
Out of scope (post-launch): MP-5/6/7/10/12/16–20; MP-2 is Sprint 916 (#392).
- [x] MP-1 memo Ratio Trends rebuilt: each period through the TB tool's `extract_category_totals` → `RatioEngine`
      over every account (engine returns `ratio_trends`; memo renders it; name keywords removed). Shared fix: Freight In,
      Manufacturing Overhead, Purchase Price / Standard Cost Variance, Inventory Shrinkage now COGS, and gross margin is
      on net sales (interest income and gains excluded) — **the TB tool's gross margin was wrong too**. Harness: GPM
      33.6% → 33.1%, revenue growth 10.9%, marketing +23.3% (was 50.8% → 50.6%, 11.4%, 25.6%). Cash % of assets dropped.
- [x] MP-3 budget-only rows (`budget_only`), in lead-sheet budget totals and listed (N budget 2,337,900; +46,137.50; net +12,500)
- [x] MP-4 display basis declared on the response; screen, CSV and memo show it (Product Revenue +$900,000 / +11.0%)
- [x] MP-8 `period_balances` per period; banner on the page; memo scope line
- [x] MP-9 over/under and colours by `variance_direction`; balance-sheet rows neutral
- [x] MP-11 labelled TOTAL row equal to the column sums dropped (streaming auditor + preflight), reported in `data_quality`
- [x] MP-14 upload refused when every amount reads zero (`all_amounts_zero`)
- [x] MP-15 de minimis = engagement clearly-trivial, else 5% of materiality; disclosed in `active_thresholds`
- [x] MP-13 score: floor, lead sheet A cash, variance/contra sign changes excluded (harness 84 → 59)
- [ ] CEO merges; post-merge: run a three-way with a budget-only line and a TB with a TOTAL row on production

### Sprint 860: Annual tax tables — fetched, tested, signed off once a year
**Status:** COMPLETE — merged 2026-12-06 `808ada99` (#336); live SHA verified; `/sources` endpoints answer 401 unsigned; #379 closed. Was: SIGNED OFF 2026-12-05 by Collin McGee (2025 and 2026, both tools) — PR #336 (branch
`sprint-860-tax-tables`) ready to merge, with the user-visible sources the sign-off was conditioned on.
Scheduled 2026-11-14, target merge by 2026-11-21. **Priority:** P1 (launch gate — the W-2 and
1099 tools must not go dark on launch day). **Source:** CEO directive 2026-11-14; supersedes council Q6 and the
remainder of Sprint 793b. **Complexity:** 6/10 (2–3 days; the fetcher is the fiddly part). **Agents:** Executor
(build), Accounting Expert (figure map + invariants), Guardian (fail-closed gate), Critic (fetcher brittleness).

**Problem.** The W-2 tool holds one tax-year table (2025) and refuses every other year, so the first post-launch
season (2026 W-2s, due 2027-01-31) cannot run. The 1099 2026 table rests on secondary sources. Sprint 856 then
disables both tools after 2026-12-15 unless a practitioner confirms — a one-off date that recurs every year with
no process behind it.

**Design (CEO-approved 2026-11-14).**
- [x] **One table file per tax year** (`backend/tax_tables/ty<year>.py` — a module name cannot start with a digit): every figure with its citation and source URL,
      plus a sign-off record (`signed_off_by`, `signed_off_on`, `sources_final: bool`). The W-2 and 1099 engines read
      from these files; the hard-coded `STATUTORY_LIMITS_BY_YEAR` / `THRESHOLDS_BY_TABLE_YEAR` blocks go away. 2025
      moves over unchanged.
- [x] **Fetcher** (`scripts/fetch_tax_tables.py` + `.github/workflows/tax-tables-fetch.yml`, weekly Oct–Jan): reads SSA's wage-base
      announcement, the IRS retirement-limits notice, the HSA Rev. Proc. and the 1099-NEC/MISC/INT instructions;
      extracts each figure with the sentence it came from; opens a PR proposing the next year's table (value, prior
      year, source excerpt, URL). Fails loudly and names the document when a figure can't be read cleanly — never
      guesses. Draft IRS instructions are marked `draft`, so `sources_final` stays false until the final version.
- [x] **Invariant tests** — the reviewer skims, the tests do the math: SS max tax = wage base × rate; age 60–63
      catch-ups = max(statutory floor, 150% of the regular catch-up); indexed limits never fall year over year;
      any move over ~10% is flagged; every figure has a citation; every table in use has a sign-off.
- [x] **Per-year gate replaces the 2026-12-15 disable**: a tool refuses a tax year whose table is missing or unsigned,
      with an explicit code the frontend maps to "unavailable until this year's figures are signed off" (also closes
      the #308 Codex finding: `TAX_FIGURES_UNCONFIRMED` fell through to "Something went wrong" in
      `frontend/src/utils/transport.ts`). Cover the analysis and export error flows. Banners name the signed-off years.
- [x] **Early warning**: CI warns from Nov 1 when next year's table is missing or unsigned; fails from Jan 1.
- [x] **First run**: build the **2026** W-2 table and confirm the 2026 1099 table (incl. MISC box 10 attorney
      proceeds, now `needs_confirmation`) from primary sources. **CEO signs off before 2026-12-15.**
- [x] Runbook `docs/runbooks/annual-tax-tables.md`: the yearly calendar (SSA mid-Oct, IRS limits ~Nov, HSA ~May,
      1099 instructions late in year), and the ~15-minute CEO sign-off steps.

**Out of scope:** Book-to-Tax, Depreciation and Loan apply no year-indexed figures (verified in Sprint 856).

**What was built (2026-11-24):**
- `backend/tax_tables/` — `ty2025.py` (moved unchanged; no excerpts, it was carried over, not re-read) and `ty2026.py`
  (every figure read from an IRS page, with URL and the quoted sentence). The engines build
  `STATUTORY_LIMITS_BY_YEAR` / `THRESHOLDS_BY_TABLE_YEAR` from `tax_tables.TABLES`.
- 2026 W-2: wage base $184,500 (IRS Tax Topic 751; ssa.gov refused automated reads), 401(k) $24,500, catch-up
  $8,000, ages 60–63 $11,250, SIMPLE $17,000 / $4,000 / $5,250 (Notice 2025-67), HSA $4,400 / $8,750
  (Rev. Proc. 2025-19), HSA 55+ $1,000 (Pub. 969). 2026 1099: $2,000 NEC and MISC 1/3/6, royalties $10, **box 10
  attorney gross proceeds stays $600** (the IRS instructions list it under "At least $600" — `needs_confirmation`
  cleared), INT $10.
- Gate: unsigned tables run behind the banner through 2026-12-15 (the council date), then `403
  TAX_YEAR_NOT_SIGNED_OFF`; 1099 after the latest table `400 TAX_YEAR_NOT_AVAILABLE` (it used to reuse 2026 with a
  notice). A W-2 request that supplies all eleven figures is not gated. `/supported-years` lists only runnable years.
  Frontend maps both codes, including on CSV export (the download path used to show "Access denied").
- Banners name the tabulated and signed-off years; a sign-off changes them (test pins frontend = backend).
- Design correction: "age 60–63 catch-ups = max(floor, 150% of the regular catch-up)" is wrong for 2026 — the IRS
  figure stays $11,250 while the regular catch-up rose to $8,000. The statute uses the **2025** regular catch-up,
  then indexes. The test checks `>= max(floor, 150% × 2025 figure)`.
- Moves over 10% must be acknowledged with a reason: SIMPLE age-50 catch-up (+14%) and the four $600 → $2,000.
- `tests/conftest.py` pins the gate clock to the grace date, so route tests do not start failing on 2026-12-16;
  the real-date check is `test_this_seasons_tables_are_ready` (warned until the 2026-12-05 sign-off).
- [x] **CEO (2026-12-05):** approved the 2025 and 2026 figures and signed off on condition that every figure is
      cited in a user-visible way. Recorded in `ty2025.py` / `ty2026.py`: `signed_off_by="Collin McGee"`,
      `signed_off_on=2026-12-05` (no credential). Merge before 2026-12-15.
- [x] Fetcher + weekly workflow. **Deviation:** it posts to an issue "Tax tables <year>" instead of opening a PR —
      a generated table file would put figures nobody has read into code; the issue carries each figure, its
      sentence, the prior year and what it could not read, and a person writes `ty<year>.py`. Notice and HSA
      Rev. Proc. URLs change yearly: `workflow_dispatch` inputs or `KNOWN_SOURCES`; until supplied the report says
      "source not configured" and the job fails. Run live on 2026-11-24: all 21 figures read, every one equal to
      `ty2026.py` (exit 0) — an independent check of the agent-read figures. `test_sprint860_fetcher.py` (9, offline).

**Sign-off and sources (2026-12-05, CEO decisions):**
- [x] **2025 citation parity:** every 2025 figure re-read from its 2025 IRS document, with URL and quoted sentence —
      Pub. 15 (2025) for the wage base, rates and Additional Medicare threshold; Notice 2024-80; Rev. Proc. 2024-25;
      Pub. 969 (2025); 1099-MISC/NEC instructions (Rev. April 2025); 1099-INT instructions (Rev. January 2024).
      Archived `irs-prior` URLs, so the links keep showing the 2025 text. All 21 matched; no value changed.
      `sources_read_on`: 2025 = 2026-12-05, 2026 = 2026-11-24. The invariant test now requires an IRS URL and an
      excerpt stating the value for every year.
- [x] **Sign-off** recorded for both years and tools; banners name it ("2025 and 2026 signed off by Collin McGee on
      2026-12-05. Each figure links to the IRS document it was read from.").
- [x] **User-visible sources:** `GET /audit/w2-reconciliation/sources` and `GET /audit/form-1099/sources`
      (`?tax_year=`, default latest; gated like the tools; `TaxFigureSourcesResponse`; OpenAPI snapshot regenerated).
      "Sources of the statutory figures" panel (`TaxFigureSources`, collapsible `<details>`, year selector, link
      opens in a new tab) on both pages. CSV exports end with a "Sources of statutory figures" block (banner still
      first; a W-2 figure supplied with the request is marked, not credited to the IRS).
- [ ] **Memo PDF section: not built** — neither tool has a memo PDF (CSV only, Sprint 904 note). A memo for these
      tools is its own sprint; the sources section goes in when it is built.
- [x] **Fetcher stays a checker:** `--check-built-in` reads every built-in year (2025 and 2026) from the URL each
      figure cites; the weekly workflow fails and posts to the issue "Tax tables check" on any mismatch or unread
      figure. `--year 2025` reads the 2025 editions. Draft detection no longer flags the IRS proof stamp
      "Draft Ok to Print". Live run 2026-12-05: 42/42 matched (exit 0).
- Noted, not modelled: the Rev. December 2026 1099-INT instructions add a $2,000 threshold for interest paid in a
  trade or business (IRC §6041); the tool applies $10 to all interest, so that threshold never hides a payee.

**Commit SHA:** TBD.
