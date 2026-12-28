STATUS: done

1. **Order 45 · Prompt 44 · Accounting and audit citations made right** (`prompts/45-p44-accounting-and-audit-citations-made-right.txt`). Run 2026-12-27, unattended.
   - **Branch:** `prelaunch-queue`, nothing pushed. **HEAD before:** `7df07467`. **HEAD after:** `a84cebb9`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch is 155 commits ahead of `origin/main`, most of them from earlier pre-launch orders.
   - **Commits:**
     - `edf13c11` Sprint 1120: One registry for every citation in the memos, records and exports
     - `b07a7bfa` Sprint 1121: The website's citations come from the registry
     - `cbfdc354` Sprint 1122: The documents cite what the registry cites
     - `19224c48` Sprint 1123: Guards keep citations registered, current and relevant
     - `4e2ee64e` Sprint 1124: Samples rebuilt with the corrected citations
     - `a84cebb9` fix: two guards know the sample data script and ISA 265's official title (tests only)

No test, threshold, severity or score changed. The methodology versions are recorded as "no logic change". I checked that by comparing the engine code before and after with all text ignored: the only differences are the imports and text lookups that fetch a title from the registry.

2. **FINISH WITH**

## 1. Every citation changed

Source letters are listed under the tables.

### Registry: titles, editions and notes

| Citation | Before | After | Rule | Source |
|---|---|---|---|---|
| ISA 265 | Communicating Deficiencies in Internal Control | … to Those Charged with Governance and Management | R2 | A |
| ASC 220-10 | Income Statement — Comprehensive Income | Income Statement — Reporting Comprehensive Income — Overall | R2 | B |
| ASC 326 | Credit Losses (CECL) | Financial Instruments — Credit Losses | R2 | B |
| ASC 326-20 | Financial Instruments — Credit Losses (CECL) | Financial Instruments — Credit Losses — Measured at Amortized Cost | R2 | B |
| ASC 205, ASC 450 | Subtopic names inside the title | Presentation of Financial Statements; Contingencies | R2 | B |
| ASC 710-10 | Compensation — General | Compensation — General — Overall | R2 | B |
| IFRS 9 | Financial Instruments (expected credit losses) | Financial Instruments | R2 | C |
| GASB 62 | Codification of Accounting and Financial Reporting Guidance | … Contained in Pre-November 30, 1989 FASB and AICPA Pronouncements | R2 | D |
| GASB 101 | No period stated | "Applies to fiscal years beginning after 15 December 2023." | R3 | D |
| AS 2310 | "2024 standard (replaced 'The Confirmation Process')" | "PCAOB AS 2310 (adopted 2023)", with its effective date | R2, R3 | E |
| AS 1105 | "As amended 2024 (technology-assisted analysis)" | "PCAOB AS 1105 (as amended 2024)", with its effective date | R2, R3 | E |
| IAS 1 note | Mixed with a going concern remark | "Replaced by IFRS 18 for periods beginning on or after 1 January 2027." | R3 | C |
| AICPA Audit Sampling Guide | Our own summary inside the title; no edition | Audit Guide: Audit Sampling (2019 edition, values unchanged in 2023) | R2 | F |
| IRC §6041 | Information returns at source | Information at source | R2 | G |
| IRC §6041A | Information returns regarding services | Returns regarding payments of remuneration for services and direct sales | R2 | G |
| IRC §6045(f) | Returns relating to payments to attorneys | Return required in the case of payments to attorneys | R2 | G |
| IRC §6051, §223, §414(v), §3101, §3121 | Our own notes inside the title | The Code's own headings | R2 | G |
| IRC §4973, §223(b)(3) | Shortened or paraphrased | The Code's own headings | R2 | G |
| Schedule M-1 | Reconciliation of Income (Loss) per Books | … With Income per Return | R2 | G |
| Schedule M-3 | Net Income (Loss) Reconciliation | … for Corporations With Total Assets of $10 Million or More | R2 | G |
| 5 U.S.C. §6103 | Federal holidays | Holidays | R2 | G |
| Nigrini 2012 | Benford's Law: Applications for Forensic Accounting | … Accounting, Auditing, and Fraud Detection | R2 | H |
| Iglewicz & Hoaglin 1993 | "(modified z-score)" inside the title | How to Detect and Handle Outliers | R2 | H |
| IFRS 18 | Named but not registered | Registered: Presentation and Disclosure in Financial Statements | R1 | C |
| IRS Publication 969 | Named but not registered | Registered: Health Savings Accounts and Other Tax-Favored Health Plans | R1 | G |

### Authoritative References tables in the memos

The FASB and GASB files now hold codes only. "FASB" and "GASB" show which client framework the table is for. Titles of the standards that stayed: B for ASC, D for GASB, A and E for ISA, AU-C and PCAOB.

| Memo | Before | After | Rule |
|---|---|---|---|
| Journal entry | FASB: ASC 250-10, 850-10. GASB: 62, 34 | ISA 240, AS 2401 | R4 |
| AP | FASB: ASC 405-20, 450-20. GASB: 62, 70 | ISA 240, AS 2401, ISA 500; FASB also ASC 405-20 | R4 |
| Payroll | FASB: ASC 710-10, 712-10. GASB: 101, 16, 73 | FASB: ASC 710-10. GASB: 101 | R3, R4 |
| Revenue | FASB: ASC 606-10-25 and 606-10-32. GASB: 33, 65 | The same, with paragraph 25-12 added to the list | R6 |
| AR aging | FASB: ASC 310-10, 326-20. GASB: 62 | ISA 540, AS 2501, ISA 500; FASB also ASC 310-10, 326-20 | R4 |
| Fixed assets | FASB: ASC 360-10, 842-20. GASB: 34, 42 | FASB: the same. GASB: 34 | R4 |
| Inventory | FASB: ASC 330-10. GASB: 62 | The same; GASB 62 now says "inventory" | R4 |
| Bank reconciliation | FASB: ASC 305-10, 230-10. GASB: 9, 34 | ISA 500; FASB also ASC 305-10 | R4, R5 |
| Three-way match | FASB: ASC 405-20. GASB: 62 | ISA 500, AS 1105 | R4 |
| Multi-period | FASB: ASC 250-10, 270-10. GASB: 62 | ISA 520, AS 2305 | R4 |
| Sampling (design and evaluation) | ISA 530, AS 2315, AU-C 530, plus ASC 450-20 or GASB 62 | ISA 530, AS 2315, AU-C 530 | R4 |
| Pre-flight | ISA 500, 330, 315 | ISA 500 | R4 |
| Population profile | AU-C 520, AU-C 530, AS 2305 | AU-C 520, AS 2305 | R4 |
| Expense category | AU-C 520, AS 2305, plus ASC 220-10 and 720-10, or GASB 62 | AU-C 520, AS 2305; FASB also ASC 220-10 | R4 |
| Accrual completeness | AU-C 520, plus ASC 420-10, 450-20, 606-10 and 835-30, or GASB 62 | ISA 520, AU-C 520, plus ASC 450-20 or GASB 62 (contingencies) | R4 |
| Flux expectations | AU-C 520, AU-C 330, AS 2305; GASB also 34 | ISA 520, AU-C 520, AS 2305 | R4 |
| Currency conversion | FASB: ASC 830-10, 830-30. GASB: 62 | The same; GASB 62 now says "foreign currency transactions" | R4 |
| Analytical expectations | AU-C 520, ISA 520, AS 2305, AU-C 330, ISA 320 | ISA 520, AU-C 520, AS 2305 | R4 |
| Anomaly summary | AU-C 265, 330, 520, AS 1305, AS 2305 | AU-C 520, AS 2305; ISA 265, AU-C 265 and AS 1305 marked "named only for what this report does not do" | R4 |

### Wording in memos, engines and CSVs

| Place | Before | After | Rule | Source |
|---|---|---|---|---|
| Score note in the testing, bank reconciliation, multi-period, diagnostic and dashboard documents | "auditor judgment required per ISA 315" | "auditor judgment is required"; "not a risk assessment under ISA 315 (Revised 2019)" | R2, R7 | A |
| AP and payroll memos, engine text and CSVs | Four different ACFE names | "ACFE, Occupational Fraud 2026: A Report to the Nations" | R5 | H |
| Uncorrected misstatements schedule | ISA 450 paragraph 11 cited for telling the client | Paragraph 11 (are they material), 12 (communicate), 15 (document) | R6 | A |
| Flux memo | "per ISA 520.5(a)"; expectation "before comparing" | Paragraph 5(c), and only for substantive analytical procedures | R6, R7 | A |
| Currency memo | ASC 830-30-45 for remeasurement | ASC 830-10-45 | R6 | B |
| Revenue engine and follow-up text | ASC 606-10-25-13 for modifications | 25-12 and 25-13 | R6 | B |
| Revenue engine | "requires an obligation_satisfaction_date — ASC 606-10-25-30" | 25-30 "lists the indicators of when control transfers" | R7 | B |
| Population profile | "Per AU-C Section 520, this level of concentration requires…" | "the auditor may consider…" | R7 | A |
| Bank reconciliation memo | Fraud and support checks "per ISA 240" and "per ISA 500" | A risk the auditor considers; support reviewed. AS 2310 named as a separate procedure, with its date | R4, R7 | A, E |
| Three-way match memo | "PO per ISA 240" | No standard named | R7 | A |
| Follow-up text: backdating over 60 days | "a backdating indicator per ISA 240" | A Paciolus convention | R7 | A |
| Follow-up text: other AP, revenue, bank and sampling items | "per ISA 240" or "per ISA 500" on steps the standard does not set | No standard named | R7 | A |
| Sampling memos | "defensible randomness per ISA 530"; ASC 450-20 footnote | ISA 530 "requires each sampling unit to have a chance of selection"; footnote removed | R4, R7 | A |
| Inventory memo | Indicators "per ISA 500" and "per ISA 540" | Data completeness; "bears on" the estimate evaluated under ISA 540 | R7 | A |
| "Earlier versions apply" sentence | Written by hand, sometimes after a list | From the registry, after ISA 240 or ISA 570 only | R3 | A |
| Equity basis note | IAS 1 without a note | With the IFRS 18 note | R3 | C |

### Website

| Place | Before | After | Rule |
|---|---|---|---|
| Tooltips, footers and guides | Titles typed by hand in `citations.ts` | Generated from the registry, with edition and note | R1, R2 |
| Tool page footers | Typed lists; four pages had none and multi-period had no footer | Every tool page lists its registry tuple | R1, R4 |
| Homepage tool data (`tool-ledger.ts`) | Typed list, different from the registry | Read from the registry | R1 |
| Badges: three-way match | ISA 240 · ISA 500 | ISA 500 · AS 1105 | R4 |
| Badges: trial balance, multi-period, AR, SoD | ISA 520; "ISA 520 Trend Analysis"; ISA 540; COSO 2013 | ISA 520 · ISA 315; ISA 520 · AS 2305; ISA 540 · AS 2501; COSO 2013 · ISA 315 | R1 |
| Badges: AP, payroll | ISA 240 · ISA 500 | AS 2401 added | R1 |
| 1099 badge, page, guide and methodology rule | IRS Publication 1220 | Removed | R3 |
| Journal entry page and guide | ISA 530, ISA 500 | AS 2401 on the page; Nigrini in the guide; ISA 530 and 500 removed | R4 |
| AP and sampling guides | ACFE 2026 and AU-C 530 missing | Added (both are in the tools' tuples) | R1 |
| Journal entry sample panel | "Per PCAOB AS 2315 / ISA 530 methodology" | "Selects entries for your follow-up; you set the rate or the number" | R7 |
| SoD page and guide | SOC 1 | ISA 315 on the page; SOC 1 removed | R4 |
| Bank reconciliation guide | ISA 320, ISA 240 | ISA 505 and AS 2310, named as separate procedures | R4, R5 |
| Multi-period, trial balance and three-way match guides | ISA 320; ISA 320; ISA 330 | Removed | R4 |
| Multi-currency page | "IAS 21 §39", "ASC 830-30" | IAS 21, ASC 830 | R6 |
| Misstatement schedule panel | "ISA 450 §11 requires documented disposition" | What ISA 450 asks, then what Paciolus asks | R7 |
| Flux page | "ISA 520 requires… before comparing" | Only when used as a substantive procedure | R7 |
| Methodology page | ISA 320 on two materiality rules; eight notes describing old memo or code text | Removed | R4, R7 |
| Fixed Assets card | "impairment indicators" | "unusual useful lives and residual values" (no impairment test exists) | R7 |

### Documents

| Place | Before | After | Rule |
|---|---|---|---|
| `CLAUDE.md` | "ACFE 2024"; a typed list of memo standards | ACFE 2026 title; points to the registry | R1, R5 |
| `USER_GUIDE.md` | ISA 501 for cutoff; SOC 1; Pub 1220; ASC 230 for the projector; 25-12 alone; old memo table | ISA 315; removed; removed; ISA 570 / AU-C 570; 25-12 and 25-13; table matches the registry | R4–R7 |
| `PRODUCT_VISION.md` | 13 tool rows with old lists | Match the registry | R1, R5 |
| `REPORT_STANDARDS_SPEC.md` | 15 report rows with old lists | Match the memos | R1, R5 |
| `features/status.json` | "ASC 230" on the projector | Removed | R5 |
| ISA 450 and ISA 520 coverage documents | About 20 application-paragraph references that did not match | Requirement paragraphs, or removed | R6 |
| `source_currency.py` | Old ACFE label; wrong tool lists; no GASB entry | Labels from the registry; lists corrected; GASB entry added | R1, R5 |

**Sources checked**
- **A:** IAASB and IFAC pages, UK FRC texts of the ISAs, and Deloitte DART and textbook contents lists for AU-C titles.
- **B:** Deloitte DART, FASB updates and the Journal of Accountancy. fasb.org was not readable.
- **C:** ifrs.org ([IFRS 18](https://www.ifrs.org/issued-standards/list-of-standards/ifrs-18-presentation-and-disclosure-in-financial-statements/)) and the 2026-12-16 review.
- **D:** Virginia Department of Accounts, the North Carolina Treasurer, the Journal of Accountancy, Deloitte DART and a university copy of GASB 34.
- **E:** pcaobus.org, and the 2026-12-16 review for the AS 2310 date.
- **F:** aicpa-cima.com and the earlier Paciolus check of the tables.
- **G:** the US Code (Cornell, uscode.house.gov) and irs.gov ([Publication 969](https://www.irs.gov/publications/p969)).
- **H:** acfe.com, Wiley and library catalogs.

## 2. Standards each tool cites

"Removed" covers the tool's memo, page, guide, methodology entry and document rows. The last column lists standards named for a separate purpose; the reason for each is recorded in `NAMED_BY_TOOL`.

| Tool | Cites, and why it is relevant | Removed, and why | Named only for a separate purpose |
|---|---|---|---|
| Trial balance | ISA 520, AU-C 520, AS 2305: ratios and comparisons are analytical procedures. ISA 315: risk assessment uses them. ISA 570, AU-C 570: going concern indicators | AU-C 530 (it takes no sample); AU-C 330, ISA 320 (background); ASC 420, 720, 835 (not what the memos test) | ISA 240, 330, 500, AS 2401; ASC 205, 220, 275, 450, 505, 606, 842, 850; IFRS 16; IAS 1, IAS 8, IFRS 18; GASB 62; Nigrini |
| Multi-period | ISA 520, AS 2305: comparing periods is an analytical procedure | ASC 250, 270, GASB 62 (govern accounting changes and interim reports); ISA 320 | None |
| Bank reconciliation | ISA 500: evidence about cash | ASC 230, GASB 9, 34 (reporting, not matching); ISA 320 | ISA 505, AS 2310 (bank confirmation); ISA 240; ASC 305 |
| Three-way match | ISA 500, AS 1105: agreeing documents is audit evidence | ISA 240, 330 (background); ASC 405, GASB 62 (no settlement is tested) | None |
| Journal entries | ISA 240, AS 2401: both call for journal entry testing. Nigrini: Benford bands | ASC 250, 850, GASB 34, 62 (do not govern the procedure) | ISA 530, AS 2315 (sampling belongs to another tool); Iglewicz & Hoaglin; 5 U.S.C. §6103 |
| AP | ISA 240, AS 2401: fraud risk. ISA 500: support for payments. ACFE 2026: billing schemes | ASC 450, GASB 62, 70 (contingencies, guarantees) | ASC 405 (a payment settles a liability) |
| Revenue | ASC 606, IFRS 15: the balance. ISA 240, AS 2401: presumed fraud risk. ISA 500: evidence. Nigrini | None | ISA 520; ASC 205, 275; GASB 33, 65 |
| AR aging | ISA 540, AS 2501: the allowance is an estimate. ISA 500: evidence. ASC 326, IFRS 9: credit losses. AS 2310: confirmation, as a separate procedure | GASB 62 (no receivables section found) | ISA 520; ASC 310 |
| Payroll | ISA 240, AS 2401, ISA 500, ACFE 2026 (ghost employees), Nigrini | GASB 16 (superseded); GASB 73 (pensions); ASC 712 (benefits after employment) | ASC 710; GASB 101 |
| Fixed assets | ISA 500; ISA 540, AS 2501: useful lives. IAS 16, ASC 360: the balance. ASC 842, IFRS 16: lease indicator | GASB 42 (no impairment test) | GASB 34 |
| Inventory | ISA 500; ISA 540, AS 2501: write-downs. IAS 2, ASC 330: the balance | ISA 501 (the tool does not observe counts) | GASB 62 |
| Sampling | ISA 530, AS 2315, AU-C 530: audit sampling. AICPA guide: the factors | ASC 450, GASB 62 (govern contingencies); "Table A-1" (not confirmed) | ISA 320, 450, 501, 505, 580; ASC 330, 606; IAS 2; IFRS 15 |
| Segregation of duties | COSO 2013: control activities. ISA 315: understanding controls | SOC 1 (background only) | AS 2401 |
| Intercompany | ASC 810, IFRS 10: elimination. ISA 600: group audits | None | None |
| W-2 / W-3 | IRC §6051, Forms W-2, W-3 and 941 | None | IRC §3101, 3121, 402(g), 414(v), 223, 4973; Pub 969 |
| 1099 | IRC §6041, §6041A: the filing duty | Pub 1220 (the FIRE filing system it covers has closed) | IRC §6045(f), 6049, 6050N |
| Book-to-tax | Schedules M-1 and M-3, ASC 740 | None | None |
| Cash flow projector | ISA 570, AU-C 570: a forecast can support the going concern evaluation | None (ASC 230 was still in two documents) | ASC 230 (what the forecast is not) |
| Currency conversion | IAS 21, ASC 830 | None | GASB 62 |

ISA 265, AU-C 265 and AS 1305 may appear for any tool, only to say that Paciolus does not classify control deficiencies.

## 3. Not verified, or not settled by the rules

- **GASB 62 paragraph numbers:** not confirmed, so the memos name the subject only. gasb.org's Statements were not read directly.
- **AICPA Audit Sampling Guide:** a 2025 edition is on sale. We have not compared its tables with ours, so the memos still name the 2019 edition.
- **Publication 1220:** an IRS slide from July 2026 says it will become obsolete when FIRE retires. I took the safer choice and removed it.
- **ISA 540, 570 and 600 dates, and the AS 2310 date:** partly rest on the 2026-12-16 review.
- **Schedule M-1 title:** taken from IRS instructions; I did not see the form's own heading.
- **ifac.org links in the tooltips:** the PDF links returned a web page to an automated check. They may be broken for users.
- **Not added, because nothing cites them today:** GASB 87 (leases), and GASB 62 for exchange revenue.
- **AR memo:** the allowance section compares with "common benchmark rates" of 3% and 4%. It names no source. This is not a standards citation, so I left it.

## 4. Samples, tests and decisions

- **Samples:** all 21 rebuilt with order 27's script, plus the five public copies and the diagnostic memo image. None is out of date.
  - `/demo` page counts are now 15 for journal entries (was 14) and 12 for AP (was 11). The other three are unchanged.
  - The rebuilt image still shows the sentence quoted on `/sources`, so its crop, callout and alt text still hold. The journal entry image did not change.
  - No sample contains GASB 16, Publication 1220, SOC 1, "Table A-1" or an old ACFE name.
- **Guards**, in `test_citation_consistency.py`:
  - every code shown is registered, and no superseded code appears;
  - website titles match the registry, and memo tables print the registry's title and note;
  - each tool names only its own tuple and its recorded exceptions;
  - the applicability sentence comes only from the registry.
  - I broke six citations on purpose, one at a time. My first bank reconciliation try changed only a comment, which the guard ignores by design; repeated on printed text, it failed as it should. So did the other five.

3. **Tests run**
   - Backend, full suite without slow tests, 2 workers: **16,940 passed, 9 skipped, 2 failed** (38 minutes). I fixed both failures in the tests, not the product, and re-ran those two files with the citation guards: **133 passed**. I did not repeat the full run, because only those two test files changed after it.
     - The CSV guard rejected `sample_report_data.py`, added in order 27. The script builds input files, not exports, so it is now on the guard's exempt list. The guard reads tracked files only, which is probably why order 27's own run missed it.
     - The sample wording rule rejected the word "Deficiencies" in ISA 265's official title. The title is now allowed, as AS 1305's already was.
   - Frontend Jest, 2 workers: **2,802 passed**.
   - `npm run build`: passed.
   - TypeScript and `ruff`: clean. ESLint: clean on the files changed. `mypy`: 222 errors, under the baseline of 1,011.
   - Memo and route snapshots were re-recorded after I read the text differences.

## Needs the owner

1. **Do you have the 2025 AICPA Audit Sampling guide, or will you buy it?** If the sampling factors match, one registry line changes the edition everywhere. I recommend checking before launch, because the sampling tool rests on those tables.
2. **Should the ifac.org links point to the IAASB's own pages instead?** Please click two or three in a tooltip. If they fail, I recommend replacing all of them.

## For the owner to read

- To change a citation, edit `backend/standards_registry.py`, then run `python scripts/generate_standards_ts.py`. If you change a tool's list in `tools_registry.py`, also run `python scripts/generate_tool_catalog_ts.py`. Then rebuild the samples. Tests fail if a step is missed.
- To name an extra standard for a tool, add it to `NAMED_BY_TOOL` with a reason.
- Nothing was pushed or deployed.
