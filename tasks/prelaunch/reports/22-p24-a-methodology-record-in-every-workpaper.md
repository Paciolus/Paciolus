STATUS: done

1. **Order 22 · Prompt 24 · A methodology record in every workpaper** (`prompts/22-p24-a-methodology-record-in-every-workpaper.txt`). Started 2026-12-25, stopped after journal entry testing for approval, and finished 2026-12-27 on the owner's answers of 2026-12-26. All 18 tools carry the record.
   - **Branch:** `prelaunch-queue`, nothing pushed. **HEAD before:** `a07e236f`. **HEAD after:** `661489ab`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit.
   - **Commits:**

- `fb5ea756` Sprint 1088: journal entry workpapers carry a methodology record (pre-launch order 22, first tool)
- `f003eb60` fix: records — pre-launch order 22 stopped for the owner's layout approval after journal entry testing (report kept at needs-owner)
- `aba3748e` Sprint 1089: the keyword list is not printed, and the PDF separates thousands (pre-launch order 22, first tool)
- `d4d56c9b` Sprint 1090: the framework citations in the reference tables are registered (pre-launch order 22)
- `140ef846` Sprint 1091: AP payment testing workpapers carry a methodology record (pre-launch order 22)
- `18bf4055` Sprint 1092: Payroll testing workpapers carry a methodology record (pre-launch order 22)
- `027cd03f` Sprint 1093: Revenue testing workpapers carry a methodology record (pre-launch order 22)
- `20e6e8ac` Sprint 1094: AR aging workpapers carry a methodology record (pre-launch order 22)
- `b5ffe827` Sprint 1095: Fixed asset testing workpapers carry a methodology record (pre-launch order 22)
- `eddc7a30` Sprint 1096: Inventory testing workpapers carry a methodology record (pre-launch order 22)
- `de31f6d7` Sprint 1097: Three-way match workpapers carry a methodology record (pre-launch order 22)
- `99aabc38` Sprint 1098: Bank reconciliation workpapers carry a methodology record (pre-launch order 22)
- `57e05f28` Sprint 1099: Multi-period comparison workpapers carry a methodology record (pre-launch order 22)
- `6d16bbc7` Sprint 1100: Statistical sampling workpapers carry a methodology record (pre-launch order 22)
- `65cc8cb4` Sprint 1101: Segregation of duties workpapers carry a methodology record (pre-launch order 22)
- `c8796b4d` Sprint 1102: Intercompany elimination workpapers carry a methodology record (pre-launch order 22)
- `d9acc7af` Sprint 1103: W-2 / W-3 reconciliation workpapers carry a methodology record (pre-launch order 22)
- `4c8420a8` Sprint 1104: 1099 vendor threshold review workpapers carry a methodology record (pre-launch order 22)
- `3f30fb8d` Sprint 1105: Book-to-tax reconciliation workpapers carry a methodology record (pre-launch order 22)
- `c6f58caa` Sprint 1106: Cash flow projector workpapers carry a methodology record (pre-launch order 22)
- `b47a5c56` Sprint 1107: Trial balance diagnostics workpapers carry a methodology record (pre-launch order 22)
- `661489ab` fix: the trial balance byte comparison freezes the methodology record's clock (pre-launch order 22)

2. **FINISH WITH**

### Every tool

In every tool the analysis response gained a `methodology` block: tool, version identifier, each setting and fixed rule with its value and who set it, each test with its status and reason, the standards cited, application version and UTC run time. Every output below prints that same record.

| Tool | Outputs, besides the analysis response | Version | Settings / fixed rules / tests | Standards cited | Main files changed | Commit |
|---|---|---|---|---|---|---|
| Trial balance diagnostics | Diagnostic PDF (methodology section + appendix); **Excel workbook (Methodology sheet)**; trial balance CSV; anomalies CSV; financial statements PDF + Excel; population profile, expense category and accrual completeness memos + CSVs | `TB-r1-8083f866` | 5 / 119 / 31 | ISA 520, AU-C 520, AS 2305, AU-C 530, ISA 570, AU-C 570, ASC 205-40, 275-10, 450-20, 606, 842, 850 | `shared/methodology_trial_balance.py`, `audit/pipeline.py`, `pdf/orchestrator.py`, `export/serializers/*`, `excel_generator.py`, three section memos | `b47a5c56` |
| Multi-period comparison | PDF memo; movements CSV | `MP-r1-2ec3429d` | 5 / 26 / 2 | ISA 520, AS 2305 | `multi_period_comparison.py`, `multi_period_memo_generator.py`, `routes/multi_period.py`, `shared/analytical_procedures_score.py` | `57e05f28` |
| Journal entry testing | PDF memo; CSV | `JE-r1-28925f92` | 46 / 44 / 19 | AS 2401, ISA 240, Nigrini 2012, Iglewicz & Hoaglin 1993, 5 U.S.C. §6103 | `shared/methodology_je_testing.py`, `methodology_record.py`, `methodology_render.py`, `je_testing/analysis.py` | `fb5ea756`, `aba3748e` |
| AP payment testing | PDF memo; CSV | `AP-r1-ea159407` | 21 / 30 / 14 | ISA 240, ISA 500, AS 2401, ACFE 2026 | `ap_testing/analysis.py`, `ap_testing_memo_generator.py`, `shared/methodology_common.py`, `shared/methodology_specs.py` | `140ef846`, `18bf4055` |
| Bank reconciliation | PDF memo; CSV | `BR-r1-ab44768a` | 7 / 22 / 5 | ISA 500, ISA 240 | `bank_reconciliation.py`, `bank_reconciliation_memo_generator.py`, `routes/bank_reconciliation.py` | `99aabc38` |
| Payroll testing | PDF memo; CSV | `PR-r1-0c397008` | 17 / 33 / 13 | ISA 240, ISA 500, AS 2401 | `payroll_testing/analysis.py`, `payroll_testing_memo_generator.py` | `18bf4055` |
| Three-way match | PDF memo; CSV | `TWM-r1-0befea30` | 7 / 13 / 0 | ISA 500, AS 1105 | `three_way_match_engine.py`, `three_way_match_memo_generator.py`, `shared/csv_export.py` | `de31f6d7` |
| Revenue testing | PDF memo; CSV | `RV-r1-9393cb2e` | 22 / 33 / 18 | ISA 240, ISA 500, AS 2401, ASC 606, IFRS 15 | `revenue_testing/analysis.py`, `revenue_testing_memo_generator.py` | `027cd03f` |
| AR aging | PDF memo; CSV | `AR-r1-6bbdab68` | 23 / 28 / 12 | ISA 500, ISA 540, AS 2501, ASC 326, IFRS 9 | `ar_aging/analysis.py`, `ar_aging_memo_generator.py` | `20e6e8ac` |
| Fixed asset testing | PDF memo; CSV | `FA-r1-625e9a1c` | 14 / 29 / 11 | ISA 500, ISA 540, AS 2501, ASC 360, 360-10, 842, IAS 16, IFRS 16 | `fixed_asset_testing/analysis.py`, `fixed_asset_testing_memo_generator.py` | `b5ffe827` |
| Inventory testing | PDF memo; CSV | `IN-r1-bc6cee6a` | 15 / 26 / 10 | ISA 500, ISA 540, AS 2501, ASC 330, 330-10, IAS 2 | `inventory_testing/analysis.py`, `inventory_testing_memo_generator.py` | `eddc7a30` |
| Statistical sampling | Design memo; evaluation memo (prints both records); selection CSV | `SS-r1-d570a58a` | 9 / 6 / 2 | ISA 530, AS 2315, AICPA Guide, AICPA Guide Table A-1 | `sampling_engine.py`, `sampling_memo_generator.py`, `routes/sampling.py` | `6d16bbc7` |
| Segregation of duties | CSV | `SOD-r1-2d1db618` | 1 / 6 / 11 | SOC 1, COSO 2013 | `sod_engine.py`, `routes/sod.py`, `shared/methodology_schemas.py` | `65cc8cb4` |
| Intercompany elimination | CSV | `ICE-r1-72c6167c` | 1 / 6 / 0 | ASC 810, IFRS 10, ISA 600 | `intercompany_elimination_engine.py` and its route | `c8796b4d` |
| W-2 / W-3 reconciliation | CSV | `W2-r1-73408129` | 17 / 4 / 3 | IRC §6051, Forms W-2, W-3, 941 | `w2_reconciliation_engine.py` and its route | `d9acc7af` |
| 1099 vendor threshold review | CSV | `F1099-r1-50c747f4` | 9 / 8 / 4 | IRC §6041, §6041A, Pub 1220 | `form_1099_engine.py` and its route | `4c8420a8` |
| Book-to-tax reconciliation | CSV | `BTT-r1-e914f412` | 3 / 7 / 4 | Schedules M-1, M-3, ASC 740 | `book_to_tax_engine.py` and its route | `3f30fb8d` |
| Cash flow projector | CSV | `CFP-r1-6c6bceed` | 2 / 12 / 3 | None (ASC 230 is under your review) | `cash_flow_projector_engine.py` and its route | `c6f58caa` |

Every tool also changed its own `shared/methodology_<tool>.py`, `shared/methodology_specs.py`, `shared/methodology_revisions.json`, the response and export schemas, its page or type file, and `scripts/openapi-snapshot.json`. `git show --stat <commit>` gives the full list.

- **No result, score, flag, test or threshold changed.** Cut-offs written directly into the code were given names with the same values. The recorded engine outputs differ only by the new block.
- **Nothing new is stored on the server.** The page holds the record with the result and sends it back at export.
- **The record is built once, when the analysis runs.** Exceptions: the multi-period movements CSV and the CSVs of the six tools without a memo run the engine again at export, as they did before. They print the page's record when the two runs match, and otherwise the record of the run that produced the file.
- **Some memo wording changed,** because standards' titles and editions now come from the registry. Examples: "ISA 240 (Revised, July 2025)", the full titles of AS 2401, AS 2501 and ISA 540, the AS 1105 edition, and "— Overall" on ASC 360-10 and 330-10. The trial balance's fallback going-concern text gains the ISA 570 (Revised 2024) applicability date.
- **Excel:** only the trial balance has a results workbook, so only it has a Methodology sheet. Numbers are stored as numbers.

### Tests added

| File | Covers |
|---|---|
| `tests/test_methodology_rollout.py` | Every tool: each setting declared, version follows each default and rule, withheld lists absent, PDF and CSV print the record the analysis returned, page sends it back, citations come from the registry |
| `tests/test_sprint1088_methodology_record.py` | The record itself, and journal entry testing |
| `tests/test_sprint1090_framework_references.py` | The Authoritative References tables match the registry |
| `tests/test_sprint1107_tb_methodology.py` | Trial balance: PDF, CSV and workbook show identical values; skipped, unavailable and combined-sheet cases |

### What I did with your answers

| Answer | Done |
|---|---|
| 1. PDF layout | Kept as built, used for every memo |
| 2. Fixed rules, but not trigger lists | Lists are replaced by one line with their size and the version identifier, in the PDF, CSV, workbook **and the analysis response**. Contents stay in the fingerprint. Lists named below |
| 3. CSV layout | Kept, used for every CSV |
| 4. Version identifier | Kept |
| 5. Separators | PDF shows 10,000; CSV shows 10000; tests compare values |
| 6. Framework references | 36 registry entries added, listed under "For the owner to read" |
| A. Findings that name the matched word | Unchanged |
| B. Public methodology page | Unchanged; see "Needs the owner" |

### Lists withheld

| Tool | List |
|---|---|
| Trial balance | Suspense words (37, with weights); suspense name shapes (5); round-balance account names (115); related-party words (28), word pairs (2 patterns) and exclusions (4); intercompany words (6); equity words (4); expense category words (48); accrual words (54); lease words (34); cut-off words (28); lead-sheet rules (243); classifier keywords (272); contra patterns (107) |
| Multi-period | Selling-effort words (5); other-income words (11) |
| Journal entry | Suspicious keywords (24, with weights) |
| AP | Suspicious keywords (16) |
| Bank reconciliation | NSF patterns (11); suggested-entry phrases (26) |
| Payroll | Job titles (14) |
| Revenue | Manual entry types (6); contra words (12); over-time methods (6) |
| AR aging | Account-name patterns (29); exclusions (2) |
| Fixed assets | Lease patterns (8) |
| Segregation of duties | Permission combinations (11) |
| Intercompany | Phrases (26); words that are not an entity (5) |
| None withheld | Three-way match, inventory, sampling, W-2 / W-3, 1099, book-to-tax, cash flow projector |

Where I was unsure whether a list would help someone avoid detection, I withheld it.

### The rendered PDF section

The memo from an 800-line synthetic ledger, with the round-amount minimum raised to 25,000, numbering gaps switched off and Columbus Day left out. That copy was rendered before the separators were added; the extracts below show today's format. It has 13 pages; without the record it has 8. The PDF and page images are outside the repository: `D:\Dev\_order22_baseline\je_new.pdf`, `a.png` (pages 4, 10, 11), `b.png` (pages 12, 13).

Section II gains:

```text
Methodology Version .................... JE-r1-28925f92
Application Version ............................. 2.1.0
Run Time (UTC) ................... 2026-12-26T01:50:33Z
Tests ................ 16 ran, 1 skipped, 2 unavailable
Settings Changed from the Default ................... 3
Every setting, fixed rule, test and standard this run applied is listed in the appendix at the end of this memo.
```

The appendix starts on a new page (extracts; the PDF has every line):

```text
Appendix: Methodology Record
Tool ............................ Journal Entry Testing
Methodology Version .................... JE-r1-28925f92
Application Version ............................. 2.1.0
Run Time (UTC) ................... 2026-12-26T01:50:33Z

Tests
Test                          Status        Reason
Unbalanced Entries            Ran
Single-User High Volume       Unavailable   Requires posted_by column (not available).
After-Hours Postings          Unavailable   Requires timestamp data (date fields have no time component).
Sequential Numbering Gaps     Skipped       Test disabled.

Settings and fixed rules
Setting or rule                          Value          Unit                  Set by
Round Dollar Amounts
  Minimum amount                         25,000         amount                User-set (default 10,000)
  Most flags listed                      50             entries               Default
Unusual Amounts
  Flagged above                          3              standard deviations   Default
  High severity above                    5              standard deviations   Fixed rule
Holiday Postings
  Federal holidays left out              Columbus Day   holidays              User-set (default None)

Standards cited
Standard        Title                                  Edition                         Applicability
PCAOB AS 2401   Consideration of Fraud in a Finan...   Not stated                      Not stated
ISA 240         The Auditor's Responsibilities Re...   ISA 240 (Revised, July 2025)    Applies to periods beginning on or after 15 December 2026. ...
```

"Not stated" means the registry holds no edition or applicability note for that source.

### The CSV layout

Four sections after SUMMARY, each after a blank row, following the file's existing section style:

```text
METHODOLOGY
Tool,Journal Entry Testing
Methodology Version,JE-r1-28925f92
Application Version,2.1.0
Run Time (UTC),2026-06-30T12:00:00Z

METHODOLOGY TESTS
Test,Test Key,Status,Reason
Unbalanced Entries,unbalanced_entries,Ran,
After-Hours Postings,after_hours_postings,Unavailable,Requires timestamp data (date fields have no time component).

METHODOLOGY SETTINGS AND FIXED RULES
Test,Setting or Rule,Key,Value,Unit,Set By,Default
Unbalanced Entries,Debit and credit difference allowed,balance_tolerance,0.01,amount,Default,0.01
Unbalanced Entries,High severity above,unbalanced_high,1000,amount,Fixed rule,1000

METHODOLOGY STANDARDS
Standard,Title,Edition,Applicability
ISA 240,The Auditor's Responsibilities Relating to Fraud in an Audit of Financial Statements,"ISA 240 (Revised, July 2025)","Applies to periods beginning on or after 15 December 2026. ..."
```

### The version identifier

`JE-r1-28925f92` has three parts:

- `JE`: the tool.
- `r1`: the revision of the tests' logic. It is a number kept in `shared/methodology_revisions.json`, next to a fingerprint of the test code.
- `28925f92`: a fingerprint computed from the default settings, the fixed rules and the list of tests. It changes by itself when any of those changes.

A default or a list change can be detected automatically. A logic change can't be told apart from a harmless code tidy-up by a computer alone. So when the test code changes, a test fails until someone runs `scripts/methodology_version.py` and says which it was: `--logic-changed` raises the revision, `--no-logic-change` keeps it. Comments and layout don't trigger it. A user's own settings, wording and the application version never change the identifier.

**The weak point:** the revision depends on that answer being right. The alternative is to put the code fingerprint straight into the identifier. That needs no judgment, but the identifier would then also change on tidy-ups, which your prompt rules out.

### Sample reports and screenshots now out of date

I regenerated none of these; order 27 rebuilds them.

| File | Why |
|---|---|
| All five PDFs in `frontend/public/samples/` (trial balance, journal entry, AP, revenue, bank reconciliation) | No methodology record; some older standards wording |
| `sample-reports/01` to `14`, `17`, `18`, `19` | Same |
| `je-memo-proof-summary` images in `frontend/public/marketing/` and `frontend/public/screenshots/` | Picture of the memo's Section II without the identity lines |
| `f3-memo-p4` images in `frontend/public/marketing/` | Picture of a memo page |
| Page counts on `/demo` | Will rise when the samples carry the record |

`backend/generate_sample_reports.py` builds its results by hand, so it has no record to print. Order 27 needs to run the real engine.

### Citation conflicts

The full list is under "For the owner to read". I chose no side. The four already under your review are unchanged, and where one affects a record, the record leaves the disputed standard out: bank reconciliation does not cite ISA 505 or AS 2310, inventory does not cite ISA 501, and the cash flow projector cites nothing. AP's record prints the registry's ACFE 2026 edition.

3. **Tests run**

| Run, on the finished work | Result |
|---|---|
| Full backend suite (`-m "not slow"`, `-n 2`, 35 min) | 16,768 passed, 6 failed, 9 skipped |
| The one file with failures, after the fix, run alone | 7 passed |
| Slow-marked backend tests | 10 passed |
| Frontend tests (`--maxWorkers=2`) | 2,779 passed (289 files) |
| Frontend type check, lint, production build | Passed |
| ruff check; mypy (296 errors, allowed ceiling 1,011, none from this work's new modules) | Passed |
| API snapshot, methodology version, route wiring, accounting-policy, documentation and state-doc checks | Passed |

The 6 failures were all in `test_sprint1045_tb_prebuilt_response.py`:

- **Five** compare two trial balance runs byte for byte, and met the record's run time. The test now freezes that clock, as it already did for the analysis time (`661489ab`, test only).
- **One** is a timing check: the longest stall must be under half the old path's. In the full run it was 0.57 s against 1.13 s, a narrow miss. Run alone, it passed three times out of three. It also failed in the full run on 2026-12-25, before the trial balance changed, so I put it down to load on the PC. It could fail in CI for the same reason.

I did not run the full backend suite again after that test-only fix. Related tests were run before each tool's commit. Recorded snapshots were re-recorded only after checking that the differences were the intended ones. The browser end-to-end tests were not run.

## Needs the owner

None of these blocks anything. I left each one as it was, or took the safer choice.

1. **Check the 36 registry entries** (table below). They copy what the memos already printed; I did not check them against the published standards.
2. **The four citation conflicts already with you:** AP edition, bank reconciliation and ISA 505, inventory and ISA 501, cash flow projector and ASC 230. When you decide, the registry and `tools_registry.py` change, and the records follow.
3. **The public methodology page names six example keywords** (manual adjustment, override, reversal, dummy, related party, loan to officer). I recommend replacing them with a general description, for the reason you gave for withholding the list.
4. **Trigger words are still visible in a few other places.** The fixed asset memo's lease test describes its words "(lease, ROU, right-of-use, leasehold)", some other memo test descriptions name words, and the segregation of duties page shows its permission combinations to signed-in users. I recommend removing the words from the memos, which get shared with clients, and keeping the segregation of duties page, because users need it.
5. **Combined-sheet trial balance: classification quality shows 100 with 0 issues although that check did not run.** The record now says it did not run, so the two disagree on the same workpaper. I recommend showing "not run" instead of 100. This is the one I would fix first.
6. **Combined-sheet trial balance: an out-of-balance total adds no exception row and no risk points,** unlike a single-sheet analysis. I recommend making the two the same. This changes a score, so it needs your decision.
7. **Memo text that ignores changed settings.** The three-way match memo always describes "$0.01", "30 days" and "5%", and the AP memo says "Default threshold applied" even when it was changed. The record beside them shows the real values. I recommend correcting the text.
8. **Prior-period steps in the trial balance:** 7 steps always show "Unavailable", because the analysis takes no prior-period data. That is accurate, but it will appear in every workpaper.
9. **Outputs without a record:** the lead-sheet workbook, the flux expectations memo, the pre-flight exports and the side tools (currency, depreciation, leases, loans). I read them as outside "the 18 tools". Tell me if you want them added.
10. **Catalog standards no output cites:** AS 2310 for AR aging and ISA 315 for trial balance diagnostics. I did not add them to the records.

## For the owner to read

### Noticed and left alone

- `follow_up_procedures.py:119` prints, in the journal entry memo, that holiday postings are an "ISA 240 journal entry fraud risk indicator". The test's own description, the methodology page and the user guide say ISA 240 does not name it.
- The description of the Reciprocal Entries test (T14) shows "Sprint 686" to users.
- Settings that no test reads are left out of the records: `duplicate_name_similarity` (payroll), `benford_chi_sq_threshold` (revenue), `sampling_default_rate` (journal entry). `PAYROLL_SUSPICIOUS_KEYWORDS` is also unused.
- Data you enter is not shown as a setting: opening balance (cash flow projector), and book income, total assets and deferred tax balances (book-to-tax).
- For W-2 / W-3 and 1099, "default" means the figures of the tax year chosen. Every tabulated year is in the version identifier, so adding a year changes it.
- The multi-period composite score is calculated when the memo is exported, as before.
- The sampling memo's next-steps text also names ISA 505, 501, 450, 580, 320 and ASC 450-20, which its record does not cite.
- `source_currency.py`'s AU-C note lists six reviewed sections and not AU-C 530. Titles for ISA 315, 330 and 500 and AU-C 330 differ between the reference tables and the registry.
- Two existing test files fail in part when run on their own or in another order: `tests/test_form_1099_routes.py` and `tests/test_memo_render_equivalence.py` (bank reconciliation cases).
- The three-way match and bank reconciliation memos each have a per-test table that looks unreachable from the live export.
- Fixed asset and inventory memos print a fixed description in place of the engine's own, which often states the real value used.

### The 36 registry entries added in Sprint 1090

| Body | Code | Title | Memos that print it |
|---|---|---|---|
| FASB | ASC 205-40 | Presentation of Financial Statements — Going Concern | anomaly_summary |
| FASB | ASC 220-10 | Income Statement — Comprehensive Income | expense_category |
| FASB | ASC 230-10 | Statement of Cash Flows — Overall | bank_reconciliation |
| FASB | ASC 250-10 | Accounting Changes and Error Corrections — Overall | journal_entry_testing, multi_period_comparison |
| FASB | ASC 270-10 | Interim Reporting — Overall | multi_period_comparison |
| FASB | ASC 275-10 | Risks and Uncertainties — Overall | anomaly_summary |
| FASB | ASC 305-10 | Cash and Cash Equivalents — Overall | bank_reconciliation |
| FASB | ASC 310-10 | Receivables — Overall | ar_aging_testing |
| FASB | ASC 326-20 | Financial Instruments — Credit Losses (CECL) | ar_aging_testing |
| FASB | ASC 330-10 | Inventory — Overall | inventory_testing |
| FASB | ASC 360-10 | Property, Plant, and Equipment — Overall | fixed_asset_testing |
| FASB | ASC 405-20 | Liabilities — Extinguishments of Liabilities | ap_payment_testing, three_way_match |
| FASB | ASC 420-10 | Exit or Disposal Cost Obligations | accrual_completeness |
| FASB | ASC 450-20 | Contingencies — Loss Contingencies | ap_payment_testing, statistical_sampling, accrual_completeness |
| FASB | ASC 606-10 | Revenue from Contracts with Customers | accrual_completeness |
| FASB | ASC 606-10-25 | Revenue from Contracts with Customers — Recognition | revenue_testing |
| FASB | ASC 606-10-32 | Revenue from Contracts with Customers — Measurement | revenue_testing |
| FASB | ASC 710-10 | Compensation — General | payroll_testing |
| FASB | ASC 712-10 | Compensation — Nonretirement Postemployment Benefits | payroll_testing |
| FASB | ASC 720-10 | Other Expenses — Overall | expense_category |
| FASB | ASC 830-10 | Foreign Currency Matters — Overall | currency_conversion |
| FASB | ASC 830-30 | Foreign Currency Matters — Translation of Financial Statements | currency_conversion |
| FASB | ASC 835-30 | Interest — Imputation of Interest | accrual_completeness |
| FASB | ASC 842-20 | Leases — Lessee | fixed_asset_testing |
| FASB | ASC 850-10 | Related Party Disclosures — Overall | journal_entry_testing, anomaly_summary |
| GASB | GASB Statement No. 9 | Reporting Cash Flows of Proprietary and Nonexpendable Trust Funds | bank_reconciliation |
| GASB | GASB Statement No. 16 | Accounting for Compensated Absences | payroll_testing |
| GASB | GASB Statement No. 33 | Accounting and Financial Reporting for Nonexchange Transactions | revenue_testing |
| GASB | GASB Statement No. 34 | Basic Financial Statements — and Management's Discussion and Analysis — for State and Local Governments | journal_entry_testing, fixed_asset_testing, bank_reconciliation, flux_analysis |
| GASB | GASB Statement No. 42 | Accounting and Financial Reporting for Impairment of Capital Assets | fixed_asset_testing |
| GASB | GASB Statement No. 62 | Codification of Accounting and Financial Reporting Guidance | journal_entry_testing, ap_payment_testing, ar_aging_testing, inventory_testing, three_way_match, multi_period_comparison, statistical_sampling, expense_category, accrual_completeness, currency_conversion, anomaly_summary |
| GASB | GASB Statement No. 65 | Items Previously Reported as Assets and Liabilities | revenue_testing |
| GASB | GASB Statement No. 70 | Accounting and Financial Reporting for Nonexchange Financial Guarantees | ap_payment_testing |
| GASB | GASB Statement No. 73 | Accounting and Financial Reporting for Pensions and Related Assets That Are Not within the Scope of GASB Statement 68 | payroll_testing |
| GASB | GASB Statement No. 101 | Compensated Absences | payroll_testing |
| AICPA | AU-C 530 | Audit Sampling | statistical_sampling, population_profile |

### What each output carried before this work (commit `a07e236f`)

This came from reading the code. Only journal entry outputs were rendered.

#### Shared behaviour (codes used in the tables)

**M = memo built on `shared/memo_template.py:152`**
- Test table: name, tier, description (`memo_base.py:414-460`).
- Skipped tests: the description row gains "Not run: <reason>" (:430-434); a "Not in the score" line names them (:601-617); the summary counts them (`memo_template.py:142-147`).
- Standards: literal intro and `isa_reference`, plus a reference table from `shared/authoritative_language/{fasb,gasb}_scope_methodology.yml`. That table's columns are Body, Reference, Topic and Status ("Current"), with no edition (`shared/scope_methodology.py:228-278`).
- Footer: a "Sources and dates" line from `source_currency.py:431` with source labels and "checked" dates. This is read from code at export time.
- Stamp: "Generated <UTC>" (`memo_base.py:940-964`), plus a time-derived reference number (`pdf/components.py:113`).
- Reporting framework and reason are printed (`shared/export_framework.py:54`).

**S = non-default settings block** (`memo_base.py:515-598`): "This run" vs "Paciolus default", plus saved settings that were ignored. Values come from the echoed `settings_applied` / `settings_ignored`; the default column is re-read (the default column was read from the code at export time).

**C = testing CSV** (`shared/csv_export.py:72` + `shared/export_helpers.py:86-114`): flagged rows plus score, tier and counts. No thresholds, standards, version, timestamp or skipped tests.

#### Table 1: tools in the registry

| Tool / output | Route → generator | Thresholds printed | Value source | Skipped tests | Standards / edition | Version / time |
|---|---|---|---|---|---|---|
| **JE** memo | `/export/je-testing-memo` (`routes/export_memos.py:210`) → `je_testing_memo_generator.py:511` | S; plus values inside engine descriptions for the 13 of 19 tests with no static text | Echo, defaults re-read. "round_dollar_amounts" in the static dict (:41) does not match engine key `round_amounts`, so the engine text prints. Benford "0.006" is literal (:125) | M | AS 2401, ISA 240 (Revised), literal; "earlier versions apply" note (:73) | UTC stamp |
| JE CSV | `/export/csv/je-testing` (`routes/export_testing.py:296`) | None, except reciprocal rule text and window days (:111-131) | Echo | None | None | None |
| **AP** memo | `/export/ap-testing-memo` (:222) → `ap_testing_memo_generator.py:472` | S; "$10,000" default in PO text (:46) | Echo + literal | M | ISA 240 (Revised), ISA 500, AS 2401; ACFE 2026 in PO text; literal | UTC stamp |
| AP CSV | `export_testing.py:318` | None | - | None | None | None |
| **Payroll** memo | `/export/payroll-testing-memo` (:234) → `payroll_testing_memo_generator.py:648` | S; literal round-amount tiers (:32) | Echo + literal | M, but PR-T4, T5, T10, T11 are **omitted** from results when the column is missing (`tools_registry.py` PAYROLL_BATTERY), so the memo does not list them | ISA 240 (Revised), ISA 500, AS 2401; literal | UTC stamp |
| Payroll CSV | `export_testing.py:338` | None | - | None | None | None |
| **Revenue** memo | `/export/revenue-testing-memo` (:258) → `revenue_testing_memo_generator.py:781` | No block. Named only in text: $50,000, 30%, 3 days (:36-80) | **Hard-coded** | M (static text for all 18) | ISA 240 (Revised), ISA 500, AS 2401, ASC 606 / IFRS 15; literal | UTC stamp |
| Revenue CSV | `export_testing.py:358` | None | - | None | None | None |
| **AR** memo | `/export/ar-aging-memo` (:270) → `ar_aging_memo_generator.py:296` | No block. Text: 1%-10%, "e.g. >60%" (:34-38) | **Hard-coded**; `ar_sl_negative_invoice` uses engine text | M + "Tests Not Executed" in scope (:101-104) | ISA 500, ISA 540, AS 2501, IFRS 9 / ASC 326; literal, no edition | UTC stamp |
| AR CSV | `export_testing.py:378`, summary :275 | None | - | **Counts** run and skipped (:286-287), no names or reasons | None | None |
| **Fixed assets** memo | `/export/fixed-asset-memo` (:282) → `fixed_asset_testing_memo_generator.py:362` | No block. Text: 1%, 0.5-50 yrs, 30%, 5%/15% (:27-57) | **Hard-coded** | M | ASC 360-10, ISA 500, ISA 540, AS 2501, IAS 16, ASC 842/IFRS 16; literal, no edition | UTC stamp |
| FA CSV | `export_testing.py:399` | None | - | None | None | None |
| **Inventory** memo | `/export/inventory-memo` (:294) → `inventory_testing_memo_generator.py:198` | None; text says "configured threshold" without a number (:22-32) | Static text; `lcm_nrv_indicator` uses engine text | M | ASC 330-10, ISA 500, ISA 540, AS 2501; literal, no edition | UTC stamp |
| Inventory CSV | `export_testing.py:419` | None | - | None | None | None |
| **TWM** memo | `/export/three-way-match-memo` (:246) → `three_way_match_memo_generator.py:540` | 4 of 7 always: amount tolerance, price %, date window, fuzzy on/off (:595-606). Others only if non-default (S) or set for this run. Risk rule 90%/70%/5 is literal (:62-66) | Echoed `config`; **falls back to literals** 0.01/0.05/30/True (:595-598) | Not shown; test table unreachable (see Noticed and left alone) | ISA 500, AS 1105, ISA 240; literal, no edition | UTC stamp |
| TWM CSV | `export_testing.py:444` | None | - | n/a | None | None |
| **Bank rec** memo | `/export/bank-rec-memo` (:306) → `bank_reconciliation_memo_generator.py:777` | 6 of 7: both materialities, amount and date tolerance, transfer threshold and tolerance, each with origin (:505-535). Split-search bounds via note (:894) | Echoed `active_thresholds`; "Not available" if absent; the two transfer values fall back to engine constants (`bank_reconciliation.py:118-130`) | Not shown; generic methodology fallback | ISA 500, 505, 240, AS 2310; literal, no edition | UTC stamp |
| Bank rec CSV | `/export/csv/bank-rec` (`routes/bank_reconciliation.py:184`) → `bank_reconciliation.py:1399`, `:1569` | Same 6 with source (:1667-1701) | Same | Tests listed with counts; block missing = "Not available" | None | None |
| **Multi-period** memo | `/export/multi-period-memo` (:318) → `multi_period_memo_generator.py:983` | Significance %, amount, materiality (:229-244). **De minimis is received but not in this text** | Echoed; "Not available" if absent. Score recomputed at export if not supplied (:1136-1149) | n/a | ISA 520, AS 2305; literal, no edition | UTC stamp |
| Multi-period CSV | `/export/csv/movements` (`routes/multi_period.py:290`) → `multi_period_comparison.py:1546` | None | Engine re-run | n/a | None | Timestamp in filename only (:339) |
| **Sampling** design memo | `/export/sampling-design-memo` (:342) → `sampling_memo_generator.py:479` | Confidence and factor, TM, EM, interval, calculated and actual size, strata (:600-790). Random start is not declared in the export model or printed | Echo, but **export model defaults apply** (0.95, 3.0) if omitted (`export_schemas.py:548-572`) | n/a | ISA 530, AS 2315, AICPA Guide; literal in body, guide edition only via the footer register | UTC stamp |
| Sampling evaluation memo | `/export/sampling-evaluation-memo` (:462) → :511 | Confidence, TM, bounds, UEL derivation | Echo; incremental factors **recomputed from engine** (:29, :1892); fallback factor 3.0 (:1674) | n/a | + ISA 450, 580; literal | UTC stamp |
| Sampling selection CSV | `export_testing.py:518` | Method, population size and value only; no confidence, TM or interval | Echo | n/a | None | None |
| **SoD** CSV | `/audit/sod/analyze.csv` (`routes/sod.py:193`) → `sod_engine.py:473` | Rule code, title, severity and tier basis for conflicts found; not the rule library or score bands | Engine re-run | Unviolated rules not listed | None | None |
| **Intercompany** CSV | `/audit/intercompany-elimination/export.csv` (`routes/intercompany_elimination.py:111`) | None (tolerance not printed) | Engine re-run | n/a | None | None |
| **W-2** CSV | `/audit/w2-reconciliation/export.csv` (`routes/w2_reconciliation.py:318`) | Built-in statutory figures with citation, URL, quote and sign-off (`tax_figures_status.py:273`). Request-supplied figures say "Supplied with the request", **without the value**. Tolerance not printed | Re-run; figures from current `tax_tables` | **"Checks Not Run"** with reasons (:411-419) | IRS citations from `tax_tables` | Tax year; "sources read" date; no run time |
| **1099** CSV | `/audit/form-1099/export.csv` (`routes/form_1099.py:174`) | **All** thresholds for the year, with basis and "needs confirmation" (:258-274), plus sources | Re-run; figures from current tables | Notices listed | IRS citations from `tax_tables` | Tax year; "sources read" date |
| **Book-to-tax** CSV | `/audit/book-to-tax/export.csv` (`routes/book_to_tax.py:151`) | One "Tax Rate" and an effective rate; not the $10M M-3 trigger or state rate by name | Re-run | n/a; limitations listed (:221-225) | "Schedule M-1" as heading only | Tax year in filename only |
| **Cash flow** CSV | `/audit/cash-flow-projector/export.csv` (`routes/cash_flow_projector.py:125`) | None: no opening balance, minimum cash or scenario assumptions | Re-run | n/a | None | None |
| **TB diagnostic** PDF | `/export/pdf` (`routes/export_diagnostics.py:84`) → `pdf/orchestrator.py:52` | Materiality with purpose and origin (`pdf/sections/diagnostic.py:426-437`); thresholds of **triggered** going-concern indicators (:1220) | Echo | Going concern: explicit "not evaluated" (:1156, :1172); not-supplied sections say so | ISA 570 (Revised 2024) / AU-C 570 fallback literal, edition shown (:1263); engine text is preferred | UTC footer (:1336) |
| TB workpaper Excel | `/export/excel` (:105) → `excel_generator.py:1122` | Materiality with origin (:235, :423); ratio status only, not the cut-offs | Echo | n/a | None found | UTC (:216) |
| TB / anomalies CSV | :122, :135 → `export/serializers/csv.py:57`, `:125` | None | - | n/a | None | None |
| Lead sheets Excel | `/export/leadsheets` (:148) → `leadsheet_generator.py:243` | None (materiality reaches the object but is not printed) | Echo | n/a | None | Date only (:98) |
| Financial statements PDF/Excel | `/export/financial-statements` (:186) → `pdf/orchestrator.py:182`, `excel_generator.py:746` | None | Rebuilt at export from posted grouping | n/a | Placeholder "policy per ASC 606" in PDF notes (`pdf/sections/notes.py:23`) | UTC |
| **Currency** (side-car) memo | `/export/currency-conversion-memo` (:330) → `currency_memo_generator.py:87` | Rates applied, by pair (:198-228); no rate date column | Echo | n/a | IAS 21, ASC 830-30; literal, no edition | UTC stamp |

I found no Currency CSV or Excel export.

#### Table 2: other outputs

| Output | Route → generator | Thresholds / source | Standards | Version / time |
|---|---|---|---|---|
| Preflight memo | `export_memos.py:354` → `preflight_memo_generator.py:56` | 80% confidence is literal (:253). Balance check and tolerance (:170-195) are unreachable: `balance_check` is not in the export model (`export_schemas.py:623-632`) | ISA 500, 330, 315 | UTC |
| Population profile memo | :366 → `population_profile_memo.py:94` | Gini, Benford, 40% bands literal (:174, :413, :495) | AU-C 520, 530, AS 2305 | UTC |
| Expense category memo | :378 → `expense_category_memo.py:287` | Materiality and bands echoed; fallback literals 10/20 (:353-355) | AU-C 520, AS 2305 | UTC |
| Accrual memo | :390 → `accrual_completeness_memo.py:64` | Threshold % and its source; fallback 50 (:115-118) | ISA 520, ASC 606 | UTC |
| Flux expectations memo | :494 → `flux_expectations_memo.py:109` | Materiality (:222); not the 20% change heuristic | ISA 520, 330 | UTC |
| Four diagnostic CSVs | `export_diagnostics.py:198-248` → `export/serializers/csv.py:220-430` | Expense: materiality and bands. Accrual: threshold, no source. Preflight and population: none | None | None |
| Heatmap CSV | `routes/account_risk_heatmap.py:155` → engine :383 | None (weights and percentiles not printed) | None | None |
| Depreciation CSV | `routes/depreciation.py:132` | Asset name only; no method, life or tax rate | Heading "MACRS" | None |
| Lease CSV | `routes/lease_accounting.py:131` | Classification and weighted discount rate; not the 90%/75% tests | None | None |
| Loan CSV / XLSX / PDF | `routes/loan_amortization.py:136`, `:209`, `:228` | CSV none. XLSX "Inputs" sheet and PDF inputs block print the run's inputs (`loan_amortization_excel.py:177`; `pdf/sections/loan_amortization.py:239`) | None found | PDF UTC; others none |
| Anomaly summary PDF | `routes/engagements_exports.py:31` → `anomaly_summary_generator.py:235` | None. Missing count prints "Results unavailable" (:198) | ISA 265 / AS 1305 disclaimer | Run date per tool |
| Engagement ZIP | :69 → `engagement_export.py:111` | None | - | **App version**, `generated_at`, SHA-256 per file (:149-168) |
| Convergence CSV | :100 | None | None | None |
| Analytical expectations PDF | :140 → `analytical_expectation_memo_generator.py:178` | Precision thresholds from DB, per expectation; materiality | ISA 520, AS 2305, ISA 320, others; literal, no edition | Not fully checked |
| SUM schedule PDF | :180 → `sum_schedule_memo_generator.py:125` | Materiality cascade from DB | AU-C 450/320, ISA 450/320, AS 2810; literal | Not fully checked |

`engagement_dashboard_memo.py:43` has no route caller at this commit (tests only).

### Every citation conflict found

No side was chosen. File and line numbers are at `a07e236f`. **Changed since:** the memos and trial balance sections in this rollout now take the titles and editions of the standards in their methodology configuration from the registry, so rows about those lines may be resolved, and line numbers have moved. I did not go back through this list row by row. No conflict about which standard a tool should cite was settled. This list came from a search for standard codes in the code and documents, so a standard named without its code could be missing. Whether any citation is right against the published standard wasn't checked.

**Conventions**
- Types: (a) edition, (b) title, (c) not in the tool's tuple, or contradicts registry `usage`, (d) not in the registry, (e) date or applicability note.
- "Tuple" means the tool's `standards=` in `backend/tools_registry.py`.
- FASB = `backend/shared/authoritative_language/fasb_scope_methodology.yml`; GASB = the `gasb_` file beside it. YAML rows print in the memo's "Authoritative References" table (body, reference, topic, status; the `paragraph` field is not printed).
- `*_mg` = `backend/*_memo_generator.py`; guides = `frontend/src/content/tool-guides/`; MS = `frontend/src/content/methodology-sources.ts`.

#### 1. KNOWN (under owner review)

| Location | Says | Registry says | Type |
|---|---|---|---|
| CLAUDE.md:131 | AP-T14 "per ACFE 2024" | `ACFE 2026` (standards_registry:459; AP tuple tools_registry:286) | a, KNOWN |
| docs/01-product/PRODUCT_VISION.md:121 | Bank Rec (ISA 505, ISA 500) | tuple is ISA 500 only; "ISA 505 removed" (tools_registry:238-241) | c, KNOWN |
| docs/03-product/REPORT_STANDARDS_SPEC.md:448 | Bank Rec: ISA 500, ISA 505, AS 2310 | same | c, KNOWN |
| CLAUDE.md:135 | lists 505 and AS 2310 as "procedure standards cited in memos" | usage: "named as a separate procedure, not what the tool does" | c, KNOWN |
| bank_reconciliation_mg:1019, 1025, 1062; frontend/src/app/tools/bank-rec/page.tsx:326 | ISA 505 (1062 also AS 2310) as a separate confirmation procedure | agrees with `usage`, but not in tuple | KNOWN, consistent |
| PRODUCT_VISION.md:129 | Inventory (ISA 501, IAS 2, ASC 330) | tuple is ISA 500, IAS 2, ASC 330; "ISA 501 removed" (tools_registry:361) | c, KNOWN |
| PRODUCT_VISION.md:136 | Cash Flow Projector (ASC 230) | tuple is empty; "ASC 230 removed" (tools_registry:462-464) | c, KNOWN |
| docs/07-user-facing/USER_GUIDE.md:984 (user-visible) | "**Standards:** ASC 230." | same | c, KNOWN |
| features/status.json:359 | notes "ASC 230" for this tool | same | c, KNOWN |
| backend/source_currency.py:326-333 | `cash_flow_projector` in `used_by` of the FASB/IASB entry | tuple is empty | c, KNOWN (metadata) |

Statements that agree with the ASC 230 removal: guides/cash-flow-projector.ts:78 and MS:1821.


#### 2. User-visible disagreements

##### 2a. Edition / revision label (a)

| Location | Says | Registry says |
|---|---|---|
| je_testing_mg:70, 72 | "ISA 240 (Revised)" / "(Revised, Fraud)" | "ISA 240 (Revised, July 2025)" |
| ap_testing_mg:65, 67 | same | same |
| payroll_testing_mg:57, 60 | same | same |
| revenue_testing_mg:125, 132 | "ISA 240 (Revised)" / "(Revised; presumed fraud risk…)" | same |
| frontend/src/lib/citations.ts:21 (tooltip, guides) | "…240 (Revised)" | same |
| source_currency.py:454, published at source-dates.generated.ts:60 | "ISA 240 (Revised)" | same (internal note at source_currency.py:297 does say July 2025) |
| ar_aging_mg:59, 64, 197; fixed_asset_testing_mg:32, 44, 72, 77; inventory_testing_mg:28, 47, 52, 125 | "ISA 540", no edition | "ISA 540 (Revised)" (citations.ts:67 has it) |
| preflight_mg:386; engagement_dashboard_memo.py:240; shared/memo_base.py:121; FASB:193; GASB:180 | "ISA 315", no edition | "ISA 315 (Revised 2019)" (citations.ts:29 and tools/page.tsx:59 have it) |
| going_concern_engine.py:64, 67, 309, 376; ratio_engine.py:711, 1525 | "ISA 570", no edition | "ISA 570 (Revised 2024)" (the disclaimer at going_concern_engine:73 and pdf/sections/diagnostic.py:1263 match) |
| source_currency.py:115, published at source-dates.generated.ts:52 | AICPA Audit Sampling Guide "(2019 edition, values unchanged in 2023)" | registry entries have no edition |

Bare "ISA 240", "ISA 540" or "ISA 600" codes also appear in badges, guides and follow-up text. I treat those as shorthand and do not list them all; the ISA 240 ones for JE are in section 4.

##### 2b. Different title (b)

| Location | Says | Registry title |
|---|---|---|
| ar_aging_mg:61; fixed_asset_testing_mg:74; inventory_testing_mg:49 | AS 2501: "Auditing Accounting Estimates" | "…, Including Fair Value Measurements" |
| ar_aging_mg:59, 64; fixed_asset_testing_mg:72, 77; inventory_testing_mg:47, 52 | ISA 540: "Auditing Accounting Estimates" | "… and Related Disclosures" |
| payroll_testing_mg:58; revenue_testing_mg:127 | AS 2401: "Consideration of Fraud" | "Consideration of Fraud in a Financial Statement Audit" |
| je_testing_mg:72 | AS 2401 "(Fraud)"; ISA 240 "(Revised, Fraud)" | full titles (lines 69-70 match) |
| preflight_mg:386; engagement_dashboard_memo.py:240 | ISA 315 "(Risk Assessment)" | "Identifying and Assessing the Risks of Material Misstatement" |
| FASB:194; GASB:181 | ISA 315 "Identifying and Assessing Risks of…" | "…Assessing **the** Risks of…" |
| preflight_mg:386; engagement_dashboard_memo.py:240 | ISA 330 "(Auditor's Responses)" | "The Auditor's Responses to the Assessed Risks" |
| flux_expectations_memo.py:481; FASB:189; GASB:176 | ISA 330 "Auditor's Responses to Assessed Risks" | same |
| FASB:184; GASB:171 | ISA 500 "Audit Evidence — Data Reliability" | "Audit Evidence" |
| analytical_expectation_mg:59; anomaly_summary_generator.py:113; FASB:249; GASB:232 | AU-C 330 "Performing Audit Procedures in Response to Assessed Risks" | adds "and Evaluating the Audit Evidence Obtained" |
| anomaly_summary_generator.py:112 | AU-C 265 "Communicating Internal Control Related Matters" | adds "Identified in an Audit" |
| anomaly_summary_generator.py:115 | AS 1305 "Communications About Control Deficiencies" | adds "in an Audit of Financial Statements" |
| currency_mg:478 | IAS 21 "Effects of Changes in…" | "**The** Effects of Changes in…" |
| FASB:97 | ASC 326-20 "Financial Instruments — Credit Losses (CECL)" | "Credit Losses (CECL)" |
| ap_testing_mg:48; ap_testing/analysis.py:1962, 1985; payroll_testing/analysis.py:1048; source_currency.py:128-129; USER_GUIDE.md:334 (no year) | "Report to the Nations" | "Occupational Fraud 2026: A Report to the Nations" |

The YAML also adds subtopic suffixes ("— Overall"). I do not count those as title conflicts.

##### 2c. Cited for a tool but not in its tuple, or `usage` differs (c)

| Tool (tuple) | Extra citation → location |
|---|---|
| **AP** (ISA 240, ISA 500, ACFE 2026) | AS 2401 → ap_testing_mg:65, 67; guides/ap-testing.ts:21; MS:275; USER_GUIDE:359, 1242 (registry `usage` does list "AP testing memo"). **Nigrini 2012** → source_currency.py:157, shown at source-dates.generated.ts:34 and in the memo footer, though the AP battery has no Benford test |
| **Payroll** (ISA 240) | ISA 500 → payroll_testing_mg:58, 60; payroll page.tsx:32, 105; tools/page.tsx:54; guide:22; USER_GUIDE:462, 1244 (which list ISA 500 only and omit ISA 240). AS 2401 → mg:58, 60; guide:21; MS:393. Nigrini 2012 → MS:433; source-dates:49. ACFE 2026 → MS:465; payroll_testing/analysis.py:1048, 1070; source-dates:49 (registry `usage` names AP only) |
| **Revenue** (ASC 606, IFRS 15, ISA 240) | ISA 500 → revenue_testing_mg:127, 132; page.tsx:314, 316. AS 2401 → mg:127; guide:21; MS:495, 503, 519, 535, 567. ISA 520 → MS:551. Nigrini 2012 → MS:583 and memo_base.py:165 via mg:398, while source_currency.py:157 leaves revenue out, so its sources line names no outside source. ASC 275 → mg:167 |
| **AR** (ISA 540, ISA 500, AS 2310) | AS 2501 → ar_aging_mg:61, 197; guide:24; MS:661. ASC 326 and IFRS 9 → mg:30; ar_aging/analysis.py:1266; guide:93; MS:661, 685, 725 (`usage` for ASC 326 says "marketing copy" only). ISA 520 → MS:741. **Reverse gap:** AS 2310 is in the tuple with `usage` "AR aging memo", but that memo never cites it; it is also absent from tool-ledger.ts:139, tools/page.tsx:53 and ar-aging/page.tsx:427. Only guide:26 cites it |
| **Fixed assets** (ISA 500, IAS 16, ASC 360) | ISA 540 → fixed_asset_testing_mg:32, 44, 72, 77; page.tsx:29, 34, 81, 86; guide:20; MS:811, 843. AS 2501 → mg:74. ASC 842 / IFRS 16 → mg:49; MS:851; FASB:108 (ASC 842) |
| **Inventory** (ISA 500, IAS 2, ASC 330) | ISA 540 → inventory_testing_mg:28, 47, 52, 125; page.tsx:81, 87; guide:21; MS:921 (`usage` for ISA 540 does not name inventory). AS 2501 → mg:49 |
| **Bank rec** (ISA 500) | ISA 240 → bank_reconciliation_mg:106, 114, 1024; guide:22; follow_up_procedures.py:788, 864. ISA 320 → guide:21. ASC 230-10 → FASB:128 |
| **Three-way match** (ISA 500) | AS 1105 → three_way_match_mg:119, 710; guide:19. ISA 240 → mg:87; tools/page.tsx:48. ISA 330 → guide:20. **ISA 505** → REPORT_STANDARDS_SPEC.md:447, contradicted by the three_way_match_engine.py:18-19 docstring |
| **Sampling** (ISA 530, AS 2315, AICPA Table A-1) | ISA 500 → page.tsx:334, 336. ISA 505 → sampling_mg:138 (`usage` names only the bank rec memo). ISA 501 → mg:240 (matches `usage`). ISA 450 → mg:457, 1183; guide:21. ISA 320 → mg:716. ISA 580 → mg:464 for the representation letter (`usage` says "memo retention guidance"). ASC 330 / IAS 2 → mg:248. ASC 606 / IFRS 15 → mg:286. ASC 450-20 → mg:1123, 1125; FASB:174. No memo, guide or tool page says "Table A-1"; they cite the Guide generally. Outside the registries only PRODUCT_VISION.md:130 names it |
| **SoD** (SOC 1, COSO 2013) | ISA 315 → guides/sod.ts:19. ISA 265 → guide:21; page.tsx:121. AU-C 265 → page.tsx:121 (matches `usage`). AS 2401 → sod_engine.py:109 (rule rationale). tools/page.tsx:65 shows COSO only |
| **TB diagnostics** (ISA 520, ISA 315) | ISA 320 → guide:23; MS:1139. ISA 500 → page.tsx:280, 282. ISA 570 → guide:24; MS:1283. AU-C 570 → MS:1283. AS 2305 → MS:1251. ASC 275 → MS:1187, 1195. ASC 850 → MS:1203. ASC 842 / IFRS 16 → MS:1291. AS 2401 / ISA 240 → MS:1173 (note). **ISA 501** → USER_GUIDE.md:182 "ISA 501 cutoff risk tests", against MS:1301 ("does not cite ISA 501") and cutoff_risk/analysis.py:15 |
| **Multi-period** (ISA 520) | AS 2305 → multi_period_mg:1302; guide:19; MS:1365. ISA 320 → guide:20; MS:1328. ASC 250-10 → FASB:147 (`usage`: "classification validator notes") |
| **Cash flow projector** (empty) | ISA 570 and AU-C 570 → guides/cash-flow-projector.ts:18-19 |
| **W-2** (IRC §6051, W-2, W-3, 941) | IRC §3101, §3121, §402(g), §414(v), §223(b)(3) → MS:1622-1668; §223, §414(v), §4973 → w2_reconciliation_engine.py:660-688, 1162. Registry `usage` supports all. tool-ledger.ts:208 omits W-2 and W-3 |
| **1099** (§6041, §6041A, Pub 1220) | §6050N, §6045(f), §6049 → MS:1706, 1713, 1721 (`usage` supports). tool-ledger.ts:218 omits §6041A |
| **Book-to-tax** | tool-ledger.ts:228 omits Schedule M-3 from `standards` |

**Tuple entries missing from tool-ledger.ts:** Nigrini 2012 (:112), ACFE 2026 (:121), AS 2310 (:139), AICPA Table A-1 (:177), plus the tax rows above.

**Codes whose registry `usage` text no longer matches where they are cited**

| Code | Registry `usage` | Actual use |
|---|---|---|
| ISA 450, AU-C 450 | "(future Sprint 729 — SUM schedule)" | shipped: sum_schedule_mg:49-59, 475, 526; SumSchedulePanel.tsx:111 |
| AU-C 520 | "analytical expectations memo" | also expense_category_memo:832, population_profile_memo:369, 751, anomaly_summary_generator:114, FASB/GASB flux, accrual and anomaly blocks |
| ASC 850 | "TB diagnostics" | also the JE and anomaly-summary memos (FASB:43, 307) |
| ASC 450 | "sampling memo footnote" | also AP and accrual memos (FASB:55, 270); accrual_completeness_engine:117 |
| ISA 500 | AP, 3WM, FA, inventory memos | also bank rec, AR, payroll, revenue, preflight |
| ISA 315 | composite risk engine | also TB, preflight, dashboard, testing-memo legend |
| IAS 8 | "going concern PDF section (IAS 1.25-26 citation…)" | appears only in docstrings (section 3); neither code is in the rendered going-concern text. source_currency.py:337 also calls it a PDF citation |
| AS 1215 | "documentation/retention only — not a primary citation" | CLAUDE.md:135 agrees; trust.ts:212-213 names it only to disclaim |

##### 2d. Codes absent from the registry (d)

| Code | Location (memo or page) |
|---|---|
| **AU-C 530** | population_profile_memo.py:751; FASB:170, 207; GASB:157, 194 |
| ASC 405-20 | FASB:51 (AP), 136 (three-way match) |
| ASC 710-10, 712-10 | FASB:63, 67 (payroll) |
| ASC 310-10 | FASB:92 (AR) |
| ASC 305-10 | FASB:124 (bank rec) |
| ASC 270-10 | FASB:151 (multi-period) |
| ASC 220-10, 720-10 | FASB:230, 234 (expense category) |
| ASC 420-10, 835-30 | FASB:266, 278 (accrual) |
| ASC 958 | shared/export_framework.py:36 (framework disclosure text) |
| GASB 62 | GASB:36, 48, 90, 110, 130, 138, 161, 217, 253, 261, 274 |
| GASB 34 | GASB:40, 98, 122, 240 |
| GASB 70 / 101 / 16 / 73 / 33 / 65 / 42 / 9 | GASB:52 / 62 / 66 / 70 / 78 / 82 / 102 / 118 |
| IRC §11(b) | source_currency.py:220, shown at source-dates.generated.ts:37, 41 |
| IRS Publication 15 | source_currency.py:468, shown at source-dates.generated.ts:63 |
| AU-C 230 | content/trust.ts:212-213 (deliberately allowlisted in test_citation_consistency.py) |
| SOX 404 | sod/page.tsx:118; USER_GUIDE:754 |

That is 11 ASC topics above, plus ASC 855 (docstring only, section 3) and ASC 840 (code comment, classification_rules.py:263), which makes the 13 in my summary; read the user-visible count as 11. GASB has no registry body at all. IRC §408(p), §3102(f), §168 and the IRS Notices / Rev. Procs. are cited in code comments or tax-table metadata only.

##### 2e. Effective date / applicability (e)

| Location | Says | Registry says |
|---|---|---|
| ap_testing_mg:68, je_testing_mg:73, payroll_testing_mg:61, revenue_testing_mg:133 | "For periods beginning before 15 December 2026, the earlier versions apply." | matches the ISA 240 note, but the sentence follows a list that also names AS 2401 / ISA 500, which have no such note |
| pdf/sections/diagnostic.py:1263 | same sentence after "ISA 570 (Revised 2024) / AU-C 570" | only ISA 570 has the note; AU-C 570 has none |
| bank_reconciliation_mg:106, 114, 1024; three_way_match_mg:87; follow_up_procedures.py:119, 237, 242, 408, 788, 864, 1109 | cite ISA 240 with no applicability note in that text | note exists |
| citations.ts:21 | "(Revised)", date only in a code comment (:19-20) | note exists |
| guides citing ISA 240 or ISA 570 | no date note | note exists |
| three_way_match_mg:119, 710; guides/three-way-match.ts:19 | AS 1105, no amendment note | "As amended 2024…", effective FY beginning on/after 15 Dec 2025 |
| bank_reconciliation_mg:1062; guides/ar-aging.ts:26 | AS 2310, no date | effective FY ending on/after 15 June 2025 |
| KeyMetricsSection.tsx:263; ratio_engine.py:431 | IAS 1, no note | replaced by IFRS 18 from 1 January 2027 |
| all FASB YAML rows | Status "Current" | registry holds dated notes for some codes (e.g. ISA 315 edition) that the table cannot show |


#### 3. Code comments, docstrings and internal docs

| Location | Says | Registry says | Type |
|---|---|---|---|
| composite_risk_engine.py:3 | ISA 315 "Understanding the Entity and Its Environment" | "Identifying and Assessing the Risks of Material Misstatement" | b |
| services/audit/ar_aging/analysis.py:16-17; fixed_asset…:19; inventory…:17 | short ISA 540 / AS 2501 titles | full titles | b |
| shared/test_aggregator.py:27 | AS 2110 | not registered | d |
| bank_reconciliation.py:15 | AS 2301 (says it was removed) | not registered | d |
| fixed_asset_testing/analysis.py:16 | IAS 36 | not registered | d |
| cutoff_risk/analysis.py:15 | ASC 855 | not registered | d |
| audit/rules/relationships.py:125; engagement_model.py:158; classification_rules.py:658 | ISA 230; ISA 550; IFRS 7 | not registered | d |
| bank_reconciliation.py:14 | ISA 330 | not in bank rec tuple | c |
| going_concern_engine.py:42; pdf/sections/diagnostic.py:1142 | IAS 1.25–26 (IAS 8 from 2027) | matches registry; not rendered | – |
| shared/holiday_calendar.py:6 | holiday postings are "an ISA 240 journal entry fraud risk indicator" | not a registry conflict; contradicts the engine (section 4) | internal |
| source_currency.py:307 | AU-C list 265, 320, 330, 450, 520, 570 | matches; does not cover the AU-C 530 in use | d |
| docs/tos-section-8-draft.md:69 | ISA 230 (and AS 1215) | ISA 230 not registered | d |
| REPORT_STANDARDS_SPEC.md:440-457 | per-report standards | rows adding codes beyond tuples: AP and Payroll (AS 2401; Payroll also ISA 500), Revenue (ISA 500), FA and Inventory (ISA 540), 3WM (ISA 505), Multi-Period (AS 2305) | c |
| CLAUDE.md:135 | list of standards cited in memos | leaves out codes memos do cite: ISA 315, 320, 330, 450; AS 1105, 1305, 2810 | c |
| PRODUCT_VISION.md:123 | JE "sampling per AS 2315" | not in JE tuple | c |

docs/04-compliance (isa-450-coverage.md, isa-520-coverage.md, variance-formula-policy.md): every code cited is registered and I found no title conflict. They cite paragraph numbers, which the registry does not hold.


#### 4. Journal Entry Testing: every citation

Tuple: ISA 240, AS 2401, Nigrini 2012.

**User-visible**

| Location | Cites | Against the registries |
|---|---|---|
| je_testing_mg:46 (weekend description) | ISA 240 ("not a test named by") | ok |
| je_testing_mg:69 | AS 2401, full title | match |
| je_testing_mg:70 | ISA 240 (Revised), full title | a |
| je_testing_mg:72 (footer) | "AS 2401 (Fraud) and ISA 240 (Revised, Fraud)" | a, b |
| je_testing_mg:73 | earlier versions before 15 Dec 2026 | matches (see 2e) |
| memo_base.py:121 (score legend) | ISA 315 | c, no edition |
| memo_base.py:1029-1030 (Limitations) | AICPA / PCAOB standards, no code | – |
| memo footer via source_currency.py:152, 171 (memo_base:1003); page box via source-dates.generated.ts:46 | Nigrini 2012; 5 U.S.C. §6103 | §6103 not in tuple (`usage` names JE T19) |
| FASB:39 | **ASC 250-10** "Accounting Changes and Error Corrections — Overall" | c; `usage` is "classification validator notes" |
| FASB:43 | **ASC 850-10** "Related Party Disclosures — Overall" | c; `usage` is "TB diagnostics" |
| GASB:36 | **GASB 62** | d |
| GASB:40 | **GASB 34** | d |
| follow_up_procedures.py:119 (holiday, printed in memo) | "ISA 240 journal entry fraud risk indicator" | **contradicts** je_testing/analysis.py:2218, MS:223 and USER_GUIDE:288, which say ISA 240 does not name it |
| je_testing/analysis.py:1484, 1933, 2217-2218 (test descriptions) | ISA 240, AS 2401; 2217 also 5 U.S.C. 6103 | ok |
| journal-entry-testing/page.tsx:86 | ISA 240, AS 2401 | ok; Nigrini omitted |
| journal-entry-testing/page.tsx:302 | ISA 240, **ISA 530** | 530: c |
| journal-entry-testing/page.tsx:304 | **ISA 500** | c |
| journal-entry-testing/page.tsx:306 | ISA 240, 500, 530 | c; omits AS 2401, which the masthead shows |
| components/jeTesting/SamplingPanel.tsx:109 | **AS 2315, ISA 530** | c; MS:231 says this panel is "not a statistical sampling plan" and points to the Sampling tool |
| components/jeTesting/HolidayCalendarPanel.tsx:70 | 5 U.S.C. 6103 | not in tuple |
| guides/journal-entry-testing.ts:20, 21, 22 | ISA 240; AS 2401; **ISA 530** | 530: c |
| guides/journal-entry-testing.ts:84 | Nigrini (no year) | ok |
| guides/journal-entry-testing.ts:110 | ISA 265 (boundary) | matches `usage` |
| MS:77, 93, 125, 205, 213 | ISA 240, AS 2401 | ok |
| MS:79, 95, 119, 127, 143, 207, 215 (notes) | the two standards, by code or as "both standards" | ok |
| MS:103, 109, 111 | Nigrini 2012 | ok |
| MS:133, 135 | Iglewicz & Hoaglin 1993 | not in tuple; `usage` names JE T8 |
| MS:219, 221, 223 | 5 U.S.C. §6103; ISA 240 (223 says the memo attributes the test to ISA 240) | see holiday row |
| MS:231 | ISA 530, AS 2315 (pointer to other tool) | – |
| tools/page.tsx:50; tool-ledger.ts:112 | ISA 240, AS 2401 | Nigrini omitted |
| USER_GUIDE.md:278, 288 / 301 / 305, 1241 | ISA 240, AS 2401 / **AS 2315** / AS 2401, ISA 240 | 2315: c |

**JE CSV:** the export (routes/export_testing.py, shared/export_helpers.py:86) has no hard-coded standard. It has no citation footer or disclaimer.

**JE comments and internal docs:** je_testing_mg:5; je_testing/analysis.py:30, 38 (AS 2315), 39 (**ISA 330**), 40 (ISA 240), 41 (**ISA 520**), 113-115 (Nigrini), 129 and 1500 (Iglewicz & Hoaglin), 182, 1418, 1538, 1840-1841, 2240-2244, 3383; the docstring reference list at 37-41 omits AS 2401. Also shared/benford.py:20, 22 (ISA 520); shared/holiday_calendar.py:6, 8; routes/je_testing.py:64; HolidayCalendarPanel.tsx:7; types/jeTesting.ts:170; ARCHITECTURE.md:383; USER_PERSONAS.md:273; PRODUCT_VISION.md:123; REPORT_STANDARDS_SPEC.md:440; features/status.json:507, 511; CLAUDE.md:131.


#### 6. Two side findings (not registry conflicts)

- USER_GUIDE.md:539 cites ASC 606-10-25-**12** for modification treatment; revenue_testing/analysis.py:2122, follow_up_procedures.py:517 and FASB:82 use 25-**13**.
- citations.ts has no entry for ISA 265, 320, 330, 450, 570, 580 or 600, AU-C, COSO, SOC 1 or the AICPA guide. In guides these fall back to the issuing body's name instead of a title (ToolGuidePage.tsx:130).

### Working files

`D:\Dev\_order22_baseline\` is outside the repository. It holds before-change snapshots, two rendered outputs to look at (`tb.pdf`, `tb.xlsx`), logs and my scripts. It can be deleted.
