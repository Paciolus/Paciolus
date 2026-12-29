STATUS: done

1. **Order 47 · Prompt 46 · Tax year 2027 and choosing the tax year** (`prompts/47-p46-tax-year-2027-and-tax-year-choice.txt`). Run 2026-12-28, unattended.
   - **Branch:** `prelaunch-queue-2`, nothing pushed. **HEAD before:** `a812d772`. **HEAD after:** `0c382dc3`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was 10 commits ahead of `origin/main` before this order (`d3ee8520` to `a812d772`, order 46); it is now 14 ahead.
   - **Commits:**
     - `1c111d14` Sprint 1133: the 2027 table, the weekly check, and the tax years a page may offer (47A and the API side of 47B)
     - `d4922df8` Sprint 1134: one tax-year list on the three pages (47B)
     - `0c382dc3` fix: no sprint number in the text the 2027 table shows

2. **FINISH WITH**

### The 2027 figures

All 21 figures are read from published documents, so none is left out. **The year is not signed off, so 2027 is refused.** I checked the quoted sentences against the live documents on 2026-12-28: 20 of 21 match exactly. In the 401(k) quote for ages 60 to 63, the PDF text has a page number between "attain" and "age", which the quote leaves out.

| Figure | 2026 | 2027 | Source | Quoted sentence | Final? |
|---|---|---|---|---|---|
| Social Security wage base | $184,500 | $192,300 | [SSA 2027 contribution and benefit base, as stated in IRS Publication 15 (2027)](https://www.irs.gov/pub/irs-prior/p15--2027.pdf) | "The social security wage base limit is $192,300." | Final |
| Social Security tax rate (employee) | 6.2% | 6.2% | [IRC §3101(a); IRS Tax Topic 751](https://www.irs.gov/taxtopics/tc751) | "The current tax rate for Social Security is 6.2% for the employer and 6.2% for the employee, or 12.4% total." | Final |
| Medicare tax rate (employee) | 1.45% | 1.45% | [IRC §3101(b)(1); IRS Tax Topic 751](https://www.irs.gov/taxtopics/tc751) | "The current rate for Medicare is 1.45% for the employer and 1.45% for the employee, or 2.9% total." | Final |
| Additional Medicare Tax rate | 0.9% | 0.9% | [IRC §3101(b)(2); IRS Tax Topic 751](https://www.irs.gov/taxtopics/tc751) | "Employers are responsible for withholding the 0.9% Additional Medicare tax" | Final |
| Additional Medicare Tax wage threshold | $200,000 | $200,000 | [IRC §3102(f) (not indexed); IRS Tax Topic 751](https://www.irs.gov/taxtopics/tc751) | "on an individual's wages paid in excess of $200,000" | Final |
| HSA limit, self-only coverage | $4,400 | $4,500 | [IRC §223(b)(2)(A); Rev. Proc. 2026-24](https://www.irs.gov/pub/irs-drop/rp-26-24.pdf) | "For calendar year 2027, the annual limitation on deductions under section 223(b)(2)(A) for an individual with self-only coverage under a high deductible health plan is $4,500." | Final |
| HSA limit, family coverage | $8,750 | $9,000 | [IRC §223(b)(2)(B); Rev. Proc. 2026-24](https://www.irs.gov/pub/irs-drop/rp-26-24.pdf) | "For calendar year 2027, the annual limitation on deductions under § 223(b)(2)(B) for an individual with family coverage under a high deductible health plan is $9,000." | Final |
| HSA catch-up, age 55 or older | $1,000 | $1,000 | [IRC §223(b)(3)(B) (statutory, not indexed); IRS Publication 969](https://www.irs.gov/publications/p969) | "If you are an eligible individual who is age 55 or older at the end of your tax year, your contribution limit is increased by $1,000." | Final |
| 401(k) elective deferral limit | $24,500 | $25,500 | [IRC §402(g); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "The limitation under section 402(g)(1) on the exclusion for elective deferrals ... is increased from $24,500 to $25,500." | Final |
| 401(k) catch-up, age 50 or older | $8,000 | $8,500 | [IRC §414(v)(2)(B)(i); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "... individuals aged 50 or over is increased from $8,000 to $8,500." | Final |
| 401(k) catch-up, ages 60 to 63 | $11,250 | $11,750 | [IRC §414(v)(2)(E)(i) (SECURE 2.0 §109); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "... who attain age 60, 61, 62, or 63 in 2027 increases from $11,250 to $11,750." | Final |
| SIMPLE deferral limit | $17,000 | $17,500 | [IRC §408(p)(2)(E); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "... salary reduction contributions under a SIMPLE retirement account or elective contributions under a SIMPLE 401(k) plan is increased from $17,000 to $17,500." | Final |
| SIMPLE catch-up, age 50 or older | $4,000 | $4,000 | [IRC §414(v)(2)(B)(ii); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "... section 414(v)(2)(B)(ii) ... aged 50 or over remains $4,000." | Final |
| SIMPLE catch-up, ages 60 to 63 | $5,250 | $5,250 | [IRC §414(v)(2)(E)(ii) (SECURE 2.0 §109); IRS Notice 2026-66](https://www.irs.gov/pub/irs-drop/n-26-66.pdf) | "... section 414(v)(2)(E)(ii) ... age 60, 61, 62, or 63 in 2027 remains $5,250." | Final |
| 1099-NEC box 1: Nonemployee compensation | $2,000 | $2,100 | [IRC §6041A, §6041(h); IRS Publication 15 (2027); Rev. Proc. 2026-35, section 3.52](https://www.irs.gov/pub/irs-prior/p15--2027.pdf) | "... file Form 1099-NEC, Nonemployee Compensation, to report payments of $2,000 or more made in 2026 ($2,100 or more for payments made in 2027) to persons not treated as employees" | Final |
| 1099-MISC box 1: Rents | $2,000 | $2,100 | [IRC §6041(a), §6041(h); Rev. Proc. 2026-35, section 3.52](https://www.irs.gov/pub/irs-drop/rp-26-35.pdf) | "For payments made in calendar year 2027, the reporting threshold for payments described in § 6041(a) is $2,100." | Final |
| 1099-MISC box 2: Royalties | $10 | $10 | [IRC §6050N; IRS Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)](https://www.irs.gov/instructions/i1099mec) | "At least $10 in royalties" | Final |
| 1099-MISC box 3: Other income | $2,000 | $2,100 | [IRC §6041(a), §6041(h); Rev. Proc. 2026-35, section 3.52](https://www.irs.gov/pub/irs-drop/rp-26-35.pdf) | "For payments made in calendar year 2027, the reporting threshold for payments described in § 6041(a) is $2,100." | Final |
| 1099-MISC box 6: Medical and health care payments | $2,000 | $2,100 | [IRC §6041(a), §6041(h); Rev. Proc. 2026-35, section 3.52](https://www.irs.gov/pub/irs-drop/rp-26-35.pdf) | "For payments made in calendar year 2027, the reporting threshold for payments described in § 6041(a) is $2,100." | Final |
| 1099-MISC box 10: Gross proceeds paid to an attorney | $600 | $600 | [IRC §6045(f); IRS Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)](https://www.irs.gov/instructions/i1099mec) | "At least $600 in gross proceeds paid to an attorney" | Final |
| 1099-INT box 1: Interest income | $10 | $10 | [IRC §6049; IRS Instructions for Forms 1099-INT and 1099-OID (Rev. December 2026)](https://www.irs.gov/instructions/i1099int) | "To whom you paid amounts reportable in boxes 1, 3, or 8 of at least $10" | Final |

Notes on the sources:

- **Wage base.** ssa.gov refuses automated reads, so the table cites IRS Publication 15 (2027), as 2026 does. SSA's own notice says the same: "The OASDI contribution and benefit base is $192,300 for remuneration paid in 2027" ([Federal Register, 2026-10-26](https://www.federalregister.gov/documents/2026/10/26/2026-21796/cost-of-living-increase-and-other-determinations-for-2027)).
- **1099 threshold.** It does change: $2,000 becomes $2,100 for payments made in 2027. Publication 15 (2027) also says so: "For 2027, the threshold for the items discussed above is $2,100." The 1099 instructions still print $2,000, which is the 2026 figure.
- **1099 instructions.** There is no separate 2027 edition. The current one (Rev. December 2026) says: "Continue to use these revisions for subsequent years until we issue a superseding revision." I used it only for the three thresholds that are not indexed: royalties, attorney gross proceeds and interest.

### How to sign off

1. Check the table above against the sources.
2. In `backend/tax_tables/ty2027.py`, replace `_SIGN_OFF = SignOff()` with this line, using the real date:

   ```python
   _SIGN_OFF = SignOff(signed_off_by="Collin McGee", signed_off_on=date(2026, 12, 29), sources_final=True)
   ```

3. In `frontend/src/content/tax-figures.ts`, in both banners, replace `; not yet signed off, so not available: 2027.` with `; 2027 signed off by Collin McGee on 2026-12-29.` (same date). A test fails if the two files disagree.
4. In `docs/runbooks/annual-tax-tables.md`, update the 2027 row of the sign-off record.

Or tell a session "I sign off tax year 2027" and it can make the three edits. I rehearsed steps 2 and 3, ran the related tests (315 passed) and undid it. After the sign-off is deployed, 2027 can be chosen on both pages with no other change.

The line covers both tools. To sign off only one, give that tool its own `SignOff` in `sign_offs`.

### Where a tax year applies, and how it is chosen

| Place | What depends on the year | Years offered |
|---|---|---|
| W-2 / W-3 reconciliation | Wage base, rates, HSA, 401(k) and SIMPLE limits | 2026, 2025; 2027 shown disabled, "(awaiting sign-off)" |
| 1099 vendor review | Reporting thresholds, and which payments count | The same, plus 2024, 2023 and 2022, marked "(uses 2025 figures)" |
| Book-to-tax | Nothing built in: the rates are typed in and the year labels the work | This year and the six before it |

- **One control** (`TaxYearSelect`) replaces the three text boxes. It is newest first and starts on last calendar year: 2025 today, 2026 from 1 January. If that year is not signed off, it starts on the newest year that is.
- **An unsigned year cannot be submitted**, and the API still refuses it (`403 TAX_YEAR_NOT_SIGNED_OFF`). If the list cannot be loaded, the page says so, offers "Try again" and does not run.
- **The chosen year appears** beside the results (all three already did this) and near the top of each CSV export, which is new. None of the three tools has a PDF memo. The W-2 file name now includes the year too.
- **The sources panel follows the chosen year.** Its own year selector is gone.

### Places checked where no tax year applies

| Place | Why |
|---|---|
| Depreciation | The MACRS tables do not change by year, and no bonus percentage or section 179 limit is applied. "Placed-in-Service Year" only labels the schedule, so it stays a number box |
| Payroll testing | No wage base, limit or tax rate |
| Cash flow projector, intercompany, loan amortization | No yearly tax figure |
| Fixed assets, other testing tools, trial balance, statements, sampling | Nothing reads the tax tables. Other built-in figures, such as benchmarks and sampling factors, do not follow a tax year |

### The weekly workflow

- **Why it failed:** the 2027 notice and HSA addresses were never configured, and two reading rules did not match the 2027 wording. The wage base was already being read by 28 December.
- **Now:** all 2027 sources are configured. The indexed 1099 threshold is read from Rev. Proc. 2026-35 and Publication 15, never from the 1099 instructions.
- **Run here against the live documents:** the 2027 read, the check of 2025, 2026 and 2027, and the Publication 946 check all exit 0 with no mismatch.
- **Not run:** the GitHub workflow itself. It should go green on its first run after this branch is merged, and issue #410 can be closed then.
- **One change in behaviour:** the run now also fails when a next-year figure differs from its table. Before, that was only posted to the issue.

3. **Tests run**

| Run | Result |
|---|---|
| Full backend suite without slow tests, 2 workers, eight parts one after another | 17,059 passed, 9 skipped, 1 failed. The failure was the sprint number fixed in `0c382dc3`; that test then passed |
| Full frontend tests | 2,820 passed (292 suites) |
| `npm run build`, TypeScript, ESLint, ruff | Passed |
| mypy, run as CI runs it | 208 errors against the allowed baseline of 1,011; none in lines this order added |
| New tests | `backend/tests/test_prelaunch47_tax_year.py`, `frontend/src/__tests__/TaxYearChoice.test.tsx` |

After the one-line fix I reran the affected backend tests (224 passed), not the full suite. I did not run the slow-marked backend tests or the browser tests, and I did not look at the pages in a browser. The commit hook ran the frontend tests with the process held to three processor cores.

## Needs the owner

Nothing stopped the work. **Signing off 2027** is yours. It is not urgent: 2027 forms are filed in January 2028, and the build reminds you from 1 November 2027.

## For the owner to read

1. **Earlier 1099 years: I kept three.** The prompt asked for the years with built-in figures (2025 and 2026). The text box also allowed earlier years, which run on the 2025 thresholds and matter for late or corrected forms. A list of only 2025 and 2026 would have taken that away. I recommend keeping them.
2. **Rev. Proc. 2026-35 has an unfilled placeholder.** The IRS file says "as in effect on [Release Date, 2026]". It looks like a slip on their side. Publication 15 (2027) confirms the $2,100, so I treated it as final.
3. **The banner on both pages changed.** It now ends its sign-off sentence with "not yet signed off, so not available: 2027".
4. **Still not modelled, as before:** the higher SIMPLE limits for some small employers ($19,100 deferral, $3,850 catch-up for 2027), and the $2,100 threshold for interest paid by a business that is not a bank. The tool lists that interest from $10, so it can over-list but not miss a payee.
5. **Methodology versions.** The W-2 and 1099 version codes change because the 2027 figures are part of them. Results for 2025 and 2026 do not change.
6. **A stranger commented on issue #410** with a link to their own 1099 checker. I did not use it.
