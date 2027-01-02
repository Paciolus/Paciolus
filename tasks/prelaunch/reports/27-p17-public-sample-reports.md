STATUS: done

1. **Order 27 · Prompt 17 · Public sample reports** (`prompts/27-p17-public-sample-reports.txt`). Run 2026-12-27, unattended.
   - **Branch:** `prelaunch-queue`, nothing pushed. **HEAD before:** `8d331e0e`. **HEAD after:** `8121d96f`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was 143 commits ahead of `origin/main` at the start and is 146 ahead at `8121d96f`.
   - **Commits:**
     - `ee49ed94` Sprint 1117: The memo regression harness reads fixed inputs (17A)
     - `d73b2d74` Sprint 1118: The samples are built through the product's own routes (17B)
     - `8121d96f` Sprint 1119: The published samples match what the product prints, and a test keeps them so (17C, 17D)

2. **FINISH WITH**

### The 21 samples

"Route" means: a synthetic file is posted to the tool's own route (parser, column detection, engine, response model), and the result goes back in the export request the tool's page sends, through the export input model and the memo generator. Every figure changed, because every input file is new. [`27-p17-old-and-new-text.md`](27-p17-old-and-new-text.md) puts the labelled lines and sections of each old and new file side by side; it does not reproduce full text.

| Sample | How built | Pages old → new | What changed besides the figures |
|---|---|---|---|
| 01 Trial balance diagnostic (public) | Route | 8 → 17 | Methodology appendix added. Score 52.0 → 36.0 |
| 02 Financial statements | Route | 8 → 19 | Account mapping trace and appendix added. No prior year, because the page sends none |
| 03 Journal entry testing (public) | Route | 6 → 14 | Preparer table, appendix and more detail tables. Score 18.4 → 26.0 |
| 04 AP payment testing (public) | Route | 6 → 11 | Duplicate payment recovery summary and appendix added. Score 24.7 → 51.0 |
| 05 Payroll testing | Route | 6 → 10 | Three detail tables and appendix added; duplicate-ID and ghost-employee tables gone (nothing HIGH to list). Score 28.3 → 26.0 |
| 06 Revenue testing (public) | Route | 7 → 11 | Outlier and duplicate tables and appendix added; sign and recognition-timing tables gone. Score 22.1 → 11.0 |
| 07 AR aging | Route | 5 → 10 | Aging schedule, allowance gap, credit limit table and appendix added. Score 19.8 → 11.0 |
| 08 Fixed assets | Route | 6 → 9 | Outlier and recalculation tables and appendix added; negative-cost and duplicate tables gone. Score 21.5 → 26.0 |
| 09 Inventory | Route | 5 → 8 | Slow-moving breakdown and appendix added. Score 15.2 → 26.0 |
| 10 Bank reconciliation (public) | Route | 6 → 8 | Appendix added. The page does not send the AR reference or the ending-balance section, so they are gone. Score 33.0 → 48.0 |
| 11 Three-way match | Route | 5 → 6 | Appendix added; methodology section gone (it prints only when the page sends test results) |
| 12 Multi-period comparison | Route | 5 → 8 | Appendix added. Score 68.0 → 54.0 |
| 13 Sampling design | Route | 5 → 6 | Appendix added; selection preview gone (the page does not send it) |
| 14 Sampling evaluation | Route; **audited amounts invented**, as an auditor would enter them | 6 → 11 | Two appendices added |
| 15 Currency conversion | **Not from a page.** The conversion engine runs on the synthetic file; its result goes through the memo route | 4 → 4 | None |
| 16 Pre-flight | Route, **not linked to the engagement** (a linked request fails, see below) | 4 → 3 | Balance check section gone |
| 17 Population profile | Route (trial balance) | 6 → 13 | Appendix added |
| 18 Expense category | Route (trial balance) | 5 → 11 | Appendix added; the three prior-period sections gone |
| 19 Accrual completeness | Route (trial balance) | 6 → 12 | Appendix added; run-rate section gone |
| 20 Flux expectations | Route; **expectation texts invented**, as an auditor would type them | 8 → 11 | More items flagged |
| 21 Anomaly summary | Route, from the runs the other samples made; **follow-up items created by the script** from flagged tests | 9 → 10 | None |

- **One other hand-made input:** the cover fields on every sample (client, period, "Preparer Name (sample)", "Reviewer Name (sample)", source title). The memo routes accept them, but the testing pages do not send a client, period or preparer, so a customer's memo shows a dash there.
- **Fixed for repeatability:** the clock (runs on 15 Feb 2026) and the sampling tool's random draw. Two separate runs gave identical files on this computer.
- **Application version shown:** 2.1.0, the real one from `version.py`. A version change makes the guard fail until the script is run.

**Files changed:** `backend/generate_sample_reports.py` (new version), `backend/sample_report_data.py`, `backend/tests/test_sample_reports_current.py`, `backend/tests/fixtures/memo_render_inputs.py` (the old script's inputs, for the memo regression tests), four existing tests that read those inputs or describe the script, 21 PDFs and `images.json` in `sample-reports/`, five PDFs in `frontend/public/samples/`, the two memo images (PNG and WebP), the page counts in `/demo`, a code comment in `marketing-images.ts`, the overnight coverage list, the rollout runbook and `SESSION_STATE.md`.

### The guard

- **Run time:** 17 seconds for the comparison test, on this computer. The other checks in the file take a few seconds together. A two-builds-in-a-row test (32 seconds) is marked slow, so it runs nightly.
- **Proof:** with one string changed in memory only, in the bank reconciliation memo, it failed on sample 10 and no other. With one string changed in the shared memo code, it failed on samples 03 to 11, the nine that print it, and no other. The message names the sample, the page, the old and new text, and the command to run.
- **Also checked:** each public PDF is the same file as its `sample-reports/` copy, each image was drawn from the current page, the samples follow the memo wording rules, and they name only invented companies.
- **Limit:** it compares page count and text. A change to colour or layout alone does not make it fail.

### Website statements

I compared old and new images at every crop the website uses.

| Where | Statement | Holds? |
|---|---|---|
| `/demo` | "Each PDF was made by Paciolus from synthetic data for a fictional company, Example Company, Inc. Names, figures and findings are invented." | Yes |
| `/demo` | "Download the memos the tools produce." | Yes, apart from the cover fields described above |
| `/demo` | Lead: "Explore all eighteen audit diagnostic tools using synthetic data…"; "Sample outputs on synthetic data"; "All data shown on this page is synthetic…" | Yes |
| `/demo` | "A Journal Entry Testing memo in its default layout. Sample data." | Yes |
| `/demo` | Page counts | Updated: 17, 14, 11, 11, 8 (were 8, 6, 6, 7, 6) |
| Home | "A Journal Entry Testing memo in its default layout (sign-off lines are optional, completed by the firm). Synthetic data." | Yes |
| Home | Callout "Journal Entry Testing memo · synthetic data"; "Download the sample memo (PDF)" | Yes |
| `/sources` | Callout "Sample memo · “Paciolus conventions, not measures prescribed by any standard”" | Yes; the sentence is visible in the crop |
| Alt texts | "A page of the diagnostic memo PDF (sample data)"; "A Journal Entry Testing memo in its default layout (sample data)" | Yes |

No crop offset needed to change. The old images came from other files (one showed an officer's name, "J. Whitaker", and 408 entries); both now come from the published samples.

### Memo and product defects the new samples show

Nothing here was changed. The first group is wrong for customers today.

**Wrong result or failure**
1. **Pre-flight fails when an engagement is linked.** The route returns error 500, because `preflight` is not in the list of tools an engagement can record.
2. **Sampling evaluation memo prints zeros in its design section:** "Confidence Level 0%", "Tolerable Misstatement $0.00", "Calculated Sample Size 0". The page leaves these fields out of its request (`statistical-sampling/page.tsx:143`).
3. **Three-way match memo:** "Data Completeness 1%". A 0-to-1 score is printed as if it were 0 to 100 (`three_way_match_memo_generator.py:645`). Receipts total $0.00, the variance table has no vendor, PO or invoice number, and the same memo says "HIGH" risk and "Within best practice — no concern".
4. **Revenue testing reads "Contract" as "contra".** Any account or description with the word "contract" counts as returns and allowances (`revenue_testing/analysis.py:98`). The sample does not show it, because its contract revenue stays under the 15% limit.
5. **Revenue memo** says "SSP Allocation testing flagged no exceptions" when that test did not run.
6. **AP memo, just-below-threshold table:** payments flagged as a same-day split are listed as single payments "below" the limit, for example $435.26 against $10,000.00. The duplicate table's "Payment 2" date is always empty.
7. **AR memo:** "Overall Flag Rate 0.0%" with 16 items flagged.
8. **Population profile:** says a chi-square of 15.25 "exceeds the conformance threshold"; the same memo gives the limit as 15.507.
9. **Accrual memo:** lists a tax accrual as not found although the file has Income Taxes Payable of $64,250.00.
10. **Expense memo:** "changed $0 (N/A)" with no prior period, and it compares a manufacturer with ranges for professional services firms.
11. **Payroll memo:** bank accounts print as "****" under "last 4", and total post-termination pay counts one of the three flagged payments.
12. **Pre-flight memo:** a credit of "512866.39 CR" is read as zero without saying so, and three blank account names are not reported. It says "Review Recommended" on one page and "Review Required" on another.

**Wording and layout**
13. Two labels in the methodology appendix break our own wording rule: "missing-field findings" (revenue) and "for each finding" (AR). The new test allows exactly these two phrases until they are corrected.
14. JE detail tables break the date over two lines and cut the issue text in the middle of a sentence.
15. Sampling evaluation memo prints a literal `<br/>`.
16. "1 flagged carry" and "1 entries flagged".
17. The flux memo identifies accounts by number only, and shows growth in revenue or equity as negative; the multi-period memo shows the same growth as positive.
18. With no prior year, the financial statements still print a cash flow total and call earnings quality "strong".

### For order 30

Not touched, as instructed: `frontend/src/data/demoData.ts` and `frontend/public/screenshots/` (`je-memo-proof-summary.png`, `tb-flagged-accounts.png`, `tb-upload-columns.png`).

3. **Tests run**
   - Backend, full suite without slow tests, 2 workers: **16,887 passed, 9 skipped, 0 failed** (32 minutes). I added type annotations to the script and its data file while it ran. Afterwards I rebuilt everything (identical files) and re-ran the sample, `/demo` and wording tests: **222 passed**, including the slow test.
   - 17A harness files: **113 passed**; the memo snapshot was not re-recorded. The bank reconciliation case also passes on its own.
   - Frontend Jest, 2 workers: **2,781 passed** in 290 suites. The commit hook ran them again, with the same result.
   - `npm run build`: passed.
   - `ruff` and `mypy`: no errors in the two new backend files.
   - The hook runs Jest with no worker limit, so I held it to 2 workers with a wrapper outside the repository, as in order 43. The hook is unchanged.

## Needs the owner

1. **Decide whether defects 1 to 12 are fixed before these samples go live.** The five public samples would show 5 and 6 to anyone who downloads them, and 14 in the JE memo. I recommend one sprint for 1 to 8 before launch, then one run of the script. The samples are true to the product as it is, so publishing them now is honest, but it shows these faults.
2. **Decide whether the testing pages should send the client, period and preparer.** Until they do, customers' covers show a dash where the samples show a value. I recommend sending the client and period from the linked engagement.

## For the owner to read

- The public samples now come from the product itself. They are longer, mostly because of the methodology appendix.
- From now on, any change to a memo, a default setting or the version number fails a test until the samples are regenerated: `python generate_sample_reports.py --images` in `backend/`, then check the website statements and the `/demo` page counts.
- Nothing was pushed or deployed.
