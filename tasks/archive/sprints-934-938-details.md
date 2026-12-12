# Sprints 934–938 Details

> Archived from `tasks/todo.md` Active Phase on 2026-12-12.

---

### Sprint 938: Financial statements follow the TB analysis's classification (evaluation P2-9)
**Status:** COMPLETE — merged 2026-12-12 in merge commit `5268d76a` (#426–#430 chain), verified live on Render 2026-12-12. **Priority:** P2 (screen and statements disagreed). **Agents:** Executor, Accounting.
Branch `sprint-938-statements-follow-classifier`, stacked on Sprint 937. Backend only, no migration.
**CEO decision 2026-12-11:** the statements follow the diagnostic classifier (recommended option).
- [x] One current / non-current rule, `ratio_engine.is_current` (subtype, non-current names, receivable allowance,
      unlabeled debt, current keywords), used by the ratio totals (refactor, no behaviour change) and the lead sheets.
- [x] `group_by_lead_sheet(..., follow_classifier=True, subtypes=...)` from both TB pipelines: the account type is
      the analysis's (it decides the statement section); the side (current / non-current) follows `is_current`;
      keywords still pick the line within the side, else "Other current" (D / H), "Other assets" (F), Long-term
      Debt (I, borrowings) or Other long-term (J). An unclassified account goes to Z, not a keyword guess ("Taxes
      and Licenses" was an asset). Other callers (multi-period) are unchanged.
- [x] On the evaluator's seven files the statements now equal the diagnostics (total and current assets and
      liabilities, net income); before, c03 had Credit Card / Payroll Liabilities long-term, Loan Payable current,
      Owner's Investment an asset, and c12 total assets $585,000 against $655,000.
- [x] Out-of-balance statements say why when lead sheet Z holds accounts (PDF and Excel balance sheet), and print
      "-$32,350.70" rather than "$-32,350.70". `unclassified_count` / `unclassified_net` on the statements.
- [x] Tests: `test_sprint938_statements_follow_classifier.py` (24; the evaluator's synthetic c03/c12 files are
      fixtures). Lead sheet, statements, ratio, export, snapshot and Sprint 8xx/9xx tests (2,259) pass locally.
- [ ] Follow-up: multi-period comparison still groups by keywords (it has no classification per period).
- [ ] CEO merges; post-merge: the c03-style QuickBooks TB → statements' current liabilities equal the diagnostics'.


---

### Sprint 937: TB intake — duplicate account numbers, labelled totals rows (evaluation P2-12, P2-13)
**Status:** COMPLETE — merged 2026-12-12 in merge commit `5268d76a` (#426–#430 chain), verified live on Render 2026-12-12. **Priority:** P2 (wrong totals with no warning). **Agents:** Executor, Critic.
Branch `sprint-937-intake-duplicates-totals`, stacked on Sprint 936. Backend only, no migration.
- [x] **P2-12** One account number used for different names: each name is its own account ("1000 (2) — Petty Cash
      Fund"; the first name keeps the number, the same name in any case/spacing still aggregates). The evaluator's
      file had Cash, Petty Cash and Rent under 1000 summed into one $62,000 "Rent Expense" (assets $98,000, expenses
      $229,000); now $148,000 / $179,000. `data_quality.duplicate_accounts` / `duplicate_account_codes` report it,
      and the PDF intake reads "Duplicate Account Codes Yes: 1000 (3 names). Each name is analysed as a separate
      account" (was "Not checked"). Only with an Account Name column; multi-sheet files are not reported yet.
- [x] **P2-13** Totals-row labels: "Total Debits/Credits", "Total Debits & Credits", "Total Debits", "Total Credits",
      "Net Total", "Report Total", "Total for the Period" (the row is still dropped only when its amounts equal the
      sums of every other row). On the evaluator's file debits were $684,000 on a $342,000 TB.
- [x] Tests: `test_sprint937_intake_duplicates_totals.py` (23); a Sprint 927 assertion now expects "No" for the
      duplicate check (it is performed). Intake, pipeline, export, classification and Sprint 9xx tests (1,727) pass.
- [ ] Not here: subtotal rows ("Subtotal - Assets") still add to the totals (evaluation c21) — they never equal the
      full sums, so they need a different rule.
- [ ] CEO merges; post-merge: upload a TB with two names under one number → both accounts listed, PDF names the number.


---

### Sprint 936: Ratios on wrong-signed balances, data completeness, going-concern debt basis (evaluation P2)
**Status:** COMPLETE — merged 2026-12-12 in merge commit `5268d76a` (#426–#430 chain), verified live on Render 2026-12-12. **Priority:** P2. **Agents:** Executor, Accounting.
Branch `sprint-936-ratios-data-quality`, stacked on Sprint 935. Backend only, no migration.
- [x] **P2-4** A ratio whose component has the wrong sign (credit receivables / inventory / cost of sales, debit
      payables, negative current or quick assets, debit revenue) is withheld ("N/M", not calculable) and names the
      component — DSO, DPO, DIO, receivables and inventory turnover, gross margin, quick and current ratio; the cash
      conversion cycle is withheld with its components. On the evaluator's c08 these read "DSO -6 days - Excellent
      collection efficiency", "DPO 943 days", "CCC -11,595 days", "gross margin 101.3%".
- [x] **P2-11** Data completeness counts an account with no type as a missing field (name, balance, type per
      account) when the profile has classifications: no more "Data Completeness 100%" beside unrecognised types.
- [x] **P3** Gross margin with no cost of sales identified is "Cannot calculate", not "100.0% - Strong gross margin".
- [x] **Sprint 933 follow-up** The going-concern working-capital indicator carries the debt-basis note (loans with no
      term in the name are counted non-current), as the ratios do.
- [x] Tests: `test_sprint936_ratios_data_quality.py` (18); `test_ratio_core` no-COGS case updated (it pinned 100%).
      Ratio, going-concern, population, export, snapshot and Sprint 9xx tests (1,541) pass locally.
- [ ] CEO merges; post-merge: a TB with a credit-balance Accounts Receivable shows DSO "N/M" with the reason.


---

### Sprint 935: TB anomaly rules — severity, contra equity, suspense, concentration, related party (evaluation P2)
**Status:** COMPLETE — merged 2026-12-12 in merge commit `5268d76a` (#426–#430 chain), verified live on Render 2026-12-12. **Priority:** P2. **Agents:** Executor, Accounting, Critic.
Branch `sprint-935-anomaly-rules`, stacked on Sprint 934. Backend only, no migration. From
`reports/tb-evaluation-2026-12-11.md`, each reproduced with the evaluator's harness and re-checked after the fix.
- [x] **P2-5** A round amount below materiality is "low" (was "medium" — higher than the same amount above it).
- [x] **P2-6** Dividends / Distributions (member, shareholder, owner) are debit-balance equity: no more "should be
      Credit", high, +8. Only an equity account is checked, so Dividends Payable / Dividend Income are unaffected.
- [x] **P2-7** "obsolete", "disputed", "write-off" do not make a valuation reserve (allowance / reserve / provision) a
      suspense account. QuickBooks's "Ask My Accountant" and "Uncategorized …" accounts are suspense.
- [x] **P2-8** Concentration shares are of the net category total the report states (contra accounts reduce it and
      are never a concentration): Equipment 40.5% of $148,000 (was 34.9%); the issue text says "net of contra accounts".
- [x] **P2-10** Related party: a borrowing / advance / due-to word with a party word (officer, director, shareholder,
      owner, member, partner, principal) in any order and with any separator — "Loan from Officer", "Loans from
      Directors", "Note Payable - Owner", "Loan to Shareholder". Income and expense accounts are no longer paired as
      intercompany payables/receivables ("Management Fee Income - Affiliate" stays a related-party item).
- [x] **P2-14** A material credit-balance asset already named in the score decomposition (+8) no longer adds the
      unnamed "+3 Credit balance in asset account".
- [x] **CV-4** A number gap counts only beyond three times the chart's median step (a 100-step chart had a "gap" at
      every account).
- [x] **P3** Cutoff: a round thousand is at most "medium" (was "high" above twice materiality).
- [x] Test fixture: the anomaly framework's clean TB moved $20,000 from P&E and its accumulated depreciation (net
      unchanged) — P&E was 26.9% of net assets, over the 25% coverage threshold. Two cutoff tests updated.
- [x] Tests: `test_sprint935_anomaly_rules.py` (32). Pipeline, export, snapshot, anomaly and Sprint 8xx/9xx tests
      (1,752 + 1,054) pass locally (apart from the known local-only `variance_basis` failure).
- [ ] Not here (P3): a round above-materiality Rent balance is "informational / immaterial" — the informational tier
      sets the materiality bucket; changing it moves risk scores. Needs a decision on how informational items score.
- [ ] CEO merges; post-merge: a TB with "Member Distributions" (debit) shows no abnormal-balance finding.


---

### Sprint 934: TB diagnostic PDF — markup, missing section, unsigned amounts, failed-analysis exports (evaluation P2)
**Status:** COMPLETE — merged 2026-12-12 in merge commit `5268d76a` (#426–#430 chain), verified live on Render 2026-12-12. **Priority:** P2 (every TB PDF). **Agents:** Executor, Critic, Accounting.
Branch `sprint-934-tb-pdf-fixes`. Backend only, no migration. From `reports/tb-evaluation-2026-12-11.md`, each reproduced
first with the evaluator's harness. Plan for the rest of the evaluation: 935 anomaly rules (P2-5/6/7/8/10/14, CV-4 gaps),
936 ratios + data quality (P2-4, P2-11, gross margin with no COGS, going-concern debt note), 937 intake (P2-12, P2-13);
P2-9 (two classifiers) goes to the CEO with a recommendation.
- [x] **P2-1** Going Concern bullets printed raw markup (the assembled `<b>…<br/>` string was escaped a second time).
      The metric line names the figure and formats it: "Total equity: -$127,000.00", "Debt-to-equity: 15.46x
      (threshold: 3.00x)", "Revenue change: -25.0%" (was "Net Liability Position: -127,000.00").
- [x] **P2-2** Population Composition renders: the totals are read from `analytics.category_totals` (the export model
      has no top-level copy) and the counts from `all_accounts`; unclassified accounts show their absolute balance.
      Columns renamed "Balance" / "% of Total" with a footnote that says they are net category totals.
- [x] **P2-3** Exception tables: amounts are marked Dr / Cr (they are unsigned; the footnote claimed "signed balances,
      negative = credit"). The total row is "SUM", explained as dollars flagged, not a TB figure.
- [x] **P2-15** `/export/pdf`, `/export/excel`, `/export/csv/trial-balance`, `/export/csv/anomalies` refuse a failed
      analysis (422 with the analysis's own message) instead of printing defaults.
- [x] **P3** Money prints "-$155,000.00" (PDF and going-concern text); "Rows Analyzed" excludes a dropped totals row
      (agrees with "Rows Accepted"); headings no longer end a page (conditional page breaks; each exception table is kept
      with its heading); the Ref column no longer wraps "TB-M0 / 01".
- [x] Snapshots regenerated for the TB diagnostic only (memo render + route export pipeline).
- [x] Tests: `test_sprint934_tb_pdf_fixes.py` (28, real pipeline → response → export model → PDF round trip). PDF,
      export, going-concern and Sprint 9xx tests (2,274) pass locally.
- [ ] CEO merges; post-merge: export a TB PDF with a going-concern indicator → no markup, "Population Composition" present.


---

