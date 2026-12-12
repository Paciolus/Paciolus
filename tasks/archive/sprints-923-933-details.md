# Sprints 923–933 Details

> Archived from `tasks/todo.md` Active Phase on 2026-12-11.

---

### Sprint 923: Sign-in and password forms submit with POST
**Status:** COMPLETE — merged 2026-12-08 as `ca326036` (#411). **Priority:** P1.
Found in the 2026-12-08 sandbox rehearsal: clicking sign-in before the page finished loading sent
`/login?email=…&password=…` — a `<form>` without `method` submits as GET before React hydrates, putting the password
in browser history, server/proxy logs and Referer headers. Fix: `method="post"` on login, register, reset-password,
forgot-password and the shared-export passcode form. Guard: `src/__tests__/SensitiveFormsPostMethod.test.ts` (fails on
the old code: 2 of 3). Checks: tsc clean, eslint clean, jest 2,309/2,309, `npm run build` passes.
- [x] Post-merge (2026-12-08): Vercel deploy of `ca326036` succeeded; live HTML of `/login`, `/register` and
      `/forgot-password` shows `method="post"` on the form (`/reset-password` renders no form without a token).


---

### Sprint 929: A blank Account Name cell no longer crashes the TB analysis
**Status:** COMPLETE — merged `8a362543` (#420), live 2026-12-11. **Priority:** P0 (production defect — HTTP 500). **Agents:** Executor, Critic.
Branch `sprint-929-blank-name-crash`. Backend only, no migration. Found 2026-12-11 by the overnight evaluation
(`reports/tb-evaluation-2026-12-11.md`, P1-5) and reproduced by the session.
- [x] With an Account Number + Account Name file, a row with an empty name — or a trailing empty row, which Excel
      exports often carry — raised AttributeError (`'float' object has no attribute 'lower'`): under pandas 3
      `astype(str)` keeps a missing cell as NaN, and the route catches only ValueError / KeyError / TypeError, so the
      user got a 500. `streaming_auditor._text()` reads the account, name, type, currency and subtype columns with a
      missing cell as "". The unnamed account is kept under its number.
- [x] Tests: `test_sprint929_blank_name_cells.py` (4; both input files crashed on the old code).
- [x] CEO merges — #420 merged 2026-12-11 as `8a362543`; Render live at `8a362543` (verified 17:08 UTC).
- [ ] Post-merge: upload a CSV with a trailing empty row (`,,,`) → the analysis runs.


---

### Sprint 931: Going concern indicators are withheld when unclassified balances exceed materiality
**Status:** COMPLETE — merged `9a63f852` (#422, chain merge), live 2026-12-11. **Priority:** P1. **Agents:** Executor, Critic, Accounting Expert.
Branch `sprint-931-gc-unclassified`. Backend only, no migration. From the 2026-12-11 evaluation
(`reports/tb-evaluation-2026-12-11.md`, P1-1): accounts the classifier leaves "unknown" are outside every category
total, so on a balanced nonprofit TB with a $40,000 surplus the going-concern section stated "Net loss of $180,000"
and "Total equity is negative" as fact.
- [x] `compute_going_concern_profile` takes the unclassified count and absolute balance. An unknown account could sit
      on any side, so when their balance exceeds materiality (or any balance with no materiality set) no indicator is
      computed: `evaluated: false` and `unclassified_note` says why and what to do. At or below materiality the
      indicators run and the note names what the totals leave out. `audit/pipeline.py` passes materiality and the
      `summarize_unclassified` result (now computed once, before the profile).
- [x] Export schema `GoingConcernInput` carries `evaluated` / `unclassified_note` (a not-evaluated profile cannot
      carry indicators; pre-931 profiles still validate). The PDF prints the reason instead of "No going concern
      indicators identified", and prints the note on an evaluated profile with nothing triggered.
- [x] Excel Key Ratios tab: says how many unclassified accounts (and what absolute balance) the ratios and category
      totals exclude, as the screen has since Sprint 829; `AnalyticsInput.excluded_accounts` is typed. (The
      diagnostic PDF prints no ratios.)
- [x] Tests: `test_sprint931_gc_unclassified.py` (14; the 11 going-concern tests all fail on the old code).
- [ ] CEO merges; post-merge: a TB with a large unclassified account → the PDF's going-concern section says it was
      not evaluated.


---

### Sprint 927: TB report — counts, coverage and intake figures agree with what the report shows
**Status:** COMPLETE — merged `58e0d382` (#418), live 2026-12-11. **Priority:** P1 (production defect on every TB PDF). **Agents:** Executor, Critic, Accounting.
Branch `sprint-927-tb-report-coverage-metric`. Backend only, no migration. Found 2026-12-11 on the CEO's Sprint 925
check PDF (19 accounts, one $50,000 round-dollar exception, six coverage rows).
- [x] **Coverage metric:** the PDF summed the coverage rows (which its own section says are excluded from scoring):
      "Flagged Value $508,900" on a $340,900 TB, "Risk-Weighted Coverage 100.0%". Now $50,000 / 14.7%. One helper,
      `audit/risk_summary.material_exception_coverage`, serves the pipeline score and the PDF.
- [x] **Items Flagged:** `build_risk_summary` counted coverage rows — screen and PDF said "8 items, 3 high" for one
      exception. Totals and severity counts now exclude them (type counts still include them). The multi-sheet path
      never had the Sprint 668 split at all (counts, score, coverage); it now uses the same helpers.
- [x] **Balance-sheet check:** a failed check was counted under Items Flagged but shown nowhere. The PDF Executive
      Summary now shows it (assets, L + E + current-period earnings, difference) and names unclassified balances that
      are left out of the totals. `current_period_earnings` (Sprint 829) declared on the response — it was stripped.
- [x] **Data Intake Summary:** `AuditResultInput` dropped `data_quality`, so every PDF printed defaults ("0
      unrecognized", "100%", "No data quality issues"). Declared; a value not reported prints "Not reported", duplicate
      codes (never checked by the TB analysis) "Not checked"; rows skipped = excluded totals rows; blank account cells
      now reported (`null_account_codes`). "No issues" only when every count was reported and clean.
- [x] "✓ OUT OF BALANCE" — the check mark only on a balanced TB.
- [x] **Excel + CSV exports** (evaluation P1-6): the Flagged Accounts sheet listed coverage rows as "MATERIAL RISKS"
      with subtotals larger than the TB, and the CSV said "Total Anomalies 8". Coverage rows now have their own
      section / "Coverage" label outside the totals; the CSV count reads "Flagged Accounts (rows above)" and a failed
      balance-sheet check gets its own line. Coverage rows use the reference prefix TB-C in all three exports (the PDF
      gave them TB-I, the same as items below materiality).
- [x] **Codex P2 on #418:** a structural finding on an account already listed for coverage (a round $40,000 Notes
      Payable that is also the largest liability) was merged into the coverage row and dropped by the new count
      filter. It is now its own row beside the coverage row (both statements stand; `audit/rules/merger.py`). On the
      check file this surfaces the hidden finding: 2 material exceptions ($90,000, 26.4%), 6 coverage rows.
- [x] OpenAPI snapshot regenerated (three additive optional fields).
- [x] Tests: `test_sprint927_tb_report_consistency.py` (17); on the old code the file cannot import, and the old
      behaviour was shown directly (8 items, `data_quality` dropped, $508,900, "Unrecognized 0" + "no issues").
      Snapshots regenerated for the TB diagnostic only (route export pipeline + memo render). Related tests (91
      files, 3,332) pass locally; the full suite runs in CI.
- [ ] CEO merges; post-merge: re-export the Sprint 925 check file's PDF → coverage 14.7%, Items Flagged 2, a
      "Balance Sheet Equation Check" naming the $4,100 unclassified account.
- [ ] Follow-up (screen): the app does not show the failed balance-sheet check either; its anomaly count includes it.


---

### Sprint 928: Common expense names classified; the account number never overrides the name
**Status:** COMPLETE — merged `5c7c428d` (#419), live 2026-12-11. **Priority:** P1 (feeds every category total, ratio and the balance-sheet
check). **Agents:** Executor, Accounting, Critic. Branch `sprint-928-classifier-expense-names`. No migration.
Found 2026-12-11: "6200 Utilities" was **unknown**, so a balanced pre-closing TB failed the balance-sheet check by its
$4,100. **CEO decisions 2026-12-11:** (1) these names are expenses; (2) the number range never overrides the name, and
a disagreement is flagged to the user (the account may be misused or mislabelled).
- [x] Expense phrases (whole words, so "rent" never matches "Current"): Utilities, Utility, Electricity, Insurance,
      Rent, Telephone, Internet, Office Supplies, Supplies (0.60, review), Repairs, Maintenance, Postage, Travel,
      Freight, Commission(s), Sales Commissions, Software, Fuel, Contract Labor, **Bank Charges** (was asset), **Bad
      Debt** (was liability). Bare words weigh 0.70 — under accrued/payable (0.75), receivable (0.80) and prepaid
      (0.85) — so Accrued Utilities, Insurance Payable, Rent Receivable and Prepaid Insurance keep their category.
      Counter-forms added: Rent/Commission/Freight Income, Bad Debt Recovery (revenue); Deferred Rent, **Bank Loan**,
      **Bank Overdraft** (liability — "bank" made them assets); Allowance for Bad Debts / Doubtful / Uncollectible,
      Accumulated Amortization, Travel Advances (asset).
- [x] **Number never overrides the name** (`account_classifier.py`): the range adds weight only to a category the
      name already points to (settles "6100 Sales Commissions"); a name with no usable signal takes the range at 0.45
      (classified, flagged for review). Sprint 918's ambiguous "Deposits" rule unchanged.
- [x] **CV-7 Number/Name Mismatch** (`classification_validator.py`, low severity; app label "Number/Name Mismatch"):
      "Account number 1450 is in the 1000–1999 range a standard chart uses for assets, but the name reads as expense".
      Suppressed when more than a quarter of a chart's numbered accounts disagree (another numbering scheme).
- [x] Tests: `test_sprint928_classifier_expense_names.py` (53; on the old classifier 20 of the 21 expense names were
      wrong). `test_sprint_916_…`: "1599 ????-UNIDENTIFIED" is now an asset by its number (credit balance flagged);
      the suspense flag that test guards still holds. Classification-related tests (2,363) pass locally apart from the
      known local-only failures (stale `paciolus.db`, leftover `_pytest_tmp`).
- [ ] CEO merges (after #418); post-merge: the Sprint 925 check file shows Balanced on the balance-sheet check and no
      unclassified account.
- [ ] Not in this sprint (found by the 2026-12-11 evaluation, `reports/tb-evaluation-2026-12-11.md`): other wrong-type
      names (Owner's Investment → asset, AOCI / Income Taxes → revenue, Vehicle Expense / Equipment Rental → asset,
      Credit Card Fees → liability, construction contract accounts, nonprofit net assets).


---

### Sprint 932: Account names read as the wrong category or left unknown (evaluation P1-2)
**Status:** COMPLETE — merged `fba26614` (#423), live 2026-12-11. **Priority:** P1 (feeds every category total, ratio, abnormal-balance finding and the
balance-sheet check). **Agents:** Executor, Critic, Accounting Expert. Branch `sprint-932-classifier-names-p1-2`
(built on Sprint 928; rebase after #419 merges). Backend only, no migration.
- [x] **Root cause of most wrong readings:** a word naming the object an account is about ("equipment", "vehicle",
      "investment", "asset") outweighed the word saying what it is. New step in `AccountClassifier.classify`: when
      the asset reading rests on `OBJECT_NOUNS` and another category's own words score at least 0.5 and more than
      what is left, that category wins — "Vehicle Expense", "Equipment Rental/Depreciation", and (found by the
      session) "Equipment Loan", "Vehicle Loan", "Investment Income", "Gain/Loss on Sale of Equipment". "Equipment",
      "Accumulated Depreciation - Equipment" and "Equipment at Cost" stay assets.
- [x] **Wrong category, by rule:** Owner's Investment / Contribution → equity; AOCI / OCI → equity; Income Taxes,
      Provision for Income Taxes → expense; Credit Card Fees, Merchant Fees → expense; Loan(s) to → asset, Loan(s)
      from → liability; construction contract asset ("in excess of billings") and liability ("billings in excess").
- [x] **Unknown → classified** (~55 names): lease / deferred tax / payroll / pension / warranty liabilities,
      withholdings, customer credits, asset retirement obligations; ROU assets, intangibles, leasehold improvements,
      CIP, raw materials / WIP / finished goods, money market, deferred tax asset, allowance for credit losses,
      accumulated depletion / impairment, obsolescence reserves; members' / opening balance equity, accumulated
      deficit, owner / partner draws and withdrawals, noncontrolling interest, nonprofit net assets; program service
      fees, gains; payroll, benefits, marketing, meals and entertainment, depreciation / amortization, interest,
      purchases, labor, subcontractors, G&A, R&D, workers' compensation, training, dues, management and general,
      fundraising.
- [x] **Ambiguous names** ("Consulting Fees", "Contributions", "Donations") join `AMBIGUOUS_KEYWORDS`: the chart's
      number range decides, flagged for review. Fees with no number → expense (review); contributions / donations
      with no number stay unclassified (nonprofit revenue, a for-profit expense, or capital — not guessed).
- [x] Contra accounts: draws / withdrawals (equity), purchase discounts / returns (new contra-expense list),
      accumulated depletion; the validator's contra list (CV reversed-sign and CV-7 checks) matches.
- [x] Old-vs-new diff over every account name in the test fixtures (168): 18 changed, all corrections.
- [x] Tests: `test_sprint932_classifier_names.py` (149; 85 fail on the old code — the rest guard names that must
      not change). The accumulated-* contra phrases now weigh 2.0: on the first draft "amortization" + "software"
      outweighed "Accumulated Amortization - Software" (caught by the Sprint 928 tests). Classifier-dependent subset
      (4,287) passes apart from failures that reproduce without this change (stale local `paciolus.db`).
- [x] **CEO decision 2026-12-11:** "Contributions" / "Donations" with no account number stay unclassified (nonprofit
      revenue, a for-profit expense or capital — not guessed; the going-concern section then says it was not
      evaluated). With a number, the range decides. No whole-TB inference from "Net Assets" accounts.
- [ ] CEO merges; post-merge: the evaluation's c03_qb file → Owner's Investment is equity, no abnormal-balance finding.


---

### Sprint 930: Current-asset / current-liability buckets; multi-sheet AR and AP
**Status:** COMPLETE — merged `9a63f852` (#421, chain merge), live 2026-12-11. **Priority:** P1 (wrong current ratio, quick ratio, DSO, DPO).
**Agents:** Executor, Accounting. Branch `sprint-930-current-buckets-multisheet-ar-ap`. Backend only, no migration.
Found 2026-12-11 by the overnight evaluation (`reports/tb-evaluation-2026-12-11.md`, P1-3 and P1-4), verified by the
session against the evaluator's hand-computed answers.
- [x] Current assets: Checking, Savings, Undeposited Funds, Money Market and "A/R" names count as current (QuickBooks
      cash names carry no "cash"/"bank"; on the evaluator's QuickBooks TB current assets were $34,800 against $71,800
      and the current ratio 1.05 against 1.95).
- [x] Current liabilities: a credit card balance and "A/P" are current; bonds payable are non-current (a "current
      portion of bonds payable" is still current — that marker is checked first).
- [x] Multi-sheet: the consolidated totals sum every `CategoryTotals` field (`dataclasses.fields`) — the hand-written
      list omitted accounts receivable and payable, so a two-sheet workbook reported AR and AP as $0 and DSO/DPO as "no
      receivables" (now AR $38,000.50, as hand-computed).
- [x] Tests: `test_sprint930_current_buckets_multisheet.py` (3; all fail on the old code).
- [ ] CEO merges; post-merge: a QuickBooks-style TB with a Checking account shows it in current assets.
- [ ] Not here: "Money Market" is not classified as an asset at all (classifier gap; Sprint 928 follow-up list).


---

### Sprint 933: Inventory stages and name-only current items land in the current buckets (evaluation P1-3 remainder)
**Status:** COMPLETE — merged `9a63f852` (#424, chain merge), live 2026-12-11. **Priority:** P1 (current ratio, quick ratio, working-capital going-concern indicator).
**Agents:** Executor, Accounting. Branch `sprint-933-current-buckets-names`, stacked on Sprint 930 (#421); rebase after
it merges. Backend only, no migration. Pairs with Sprint 932 (#423), which classifies these names in the first place.
- [x] Current assets / inventory: Raw Materials, Work in Process / Progress, Finished Goods, Merchandise and the
      obsolescence reserve (contra) count as current assets **and** inventory (the quick ratio takes them out);
      employee / travel advances and the construction contract asset ("in excess of billings") are current.
- [x] Current liabilities with no "payable" / "accrued": Payroll Liabilities, Withholdings, Customer Credits, Sales
      Tax, Bank Overdraft, Billings in Excess (contract liability), Gift Card liabilities, Customer Advances.
- [x] Non-current by nature: pension liabilities, asset retirement obligations (a "current portion" stays current).
- [x] **Unlabeled debt — CEO decision 2026-12-11: non-current, disclosed.** "Notes Payable" / "Loan Payable" were
      current (they contain "payable") while "Equipment Loan" / "SBA Loan" were non-current. Now any loan, note or
      lease liability whose name says neither current nor long-term is non-current; "Current Portion of ...",
      "- Current", "Short-term", "due within one year", lines of credit and accrued interest stay current, and a
      supplied subtype still decides. `analytics.unlabeled_debt` + `debt_basis_note` ("N loan, note or lease accounts
      ($X) carry no current or long-term label and are treated as non-current ...") — on the screen under the ratios
      and on the Excel Key Ratios tab; `AnalyticsInput.debt_basis_note` typed (OpenAPI snapshot regenerated).
- [x] Tests: `test_sprint933_current_bucket_names.py` (37); `KeyMetricsSection.test.tsx` (+2).
- [ ] CEO merges; post-merge: a manufacturer TB with Raw Materials / WIP / Finished Goods → inventory and quick ratio
      match a hand computation.


---

