# TB Diagnostic evaluation — 2026-12-11 (overnight)

**Why:** on 2026-12-11 the CEO's Sprint 925 check file (a correct 19-account TB) produced a PDF with contradictory
figures (fixed in Sprint 927). The CEO asked for further scrutiny of the primary tool. An independent evaluator
(skeptical-CPA brief, read-only, no knowledge of the fixes beyond a do-not-report list) built 24 trial balances with
hand-computed answers and ran each through the real path: pipeline → API response model (JSON) → export model → PDF /
Excel / CSV, plus the financial-statement builder.

## Status (updated by the session, 2026-12-11)

| Finding | Verified by the session | Fixed in |
|---|---|---|
| P1-5 blank Account Name crashes the analysis (500) | **Yes** — reproduced (`6400,,9000,` and a trailing `,,,` row) | Sprint 929 |
| P1-6 Excel/CSV still list coverage rows as material risks | **Yes** — read the code, then fixed and re-exported | Sprint 927 (#418) |
| P1-2 wrong-type names (part): Bank Loan / Bank Overdraft → asset, Sales Commissions → revenue, Allowance for Bad Debts / Doubtful, Accumulated Amortization | **Yes** | Sprint 928 |
| P1-2 remainder (Owner's Investment, AOCI, Income Taxes, Vehicle Expense, Credit Card Fees, construction, nonprofit) | not yet | open — needs a sprint |
| P1-3 Checking / Savings / Undeposited Funds left out of current assets | **Yes** — `ratio_engine.CURRENT_ASSET_KEYWORDS` | open |
| P1-4 multi-sheet AR and AP consolidated as $0 | **Yes** — `audit/pipeline.py` consolidation omits both | open |
| P1-1 unclassified accounts silently dropped from net income / going concern | partly (the Sprint 927 PDF now names unclassified balances in the balance-sheet check; going-concern text still uncaveated) | open |
| Codex P2 on #418 — a structural finding on a coverage account was dropped | **Yes** | Sprint 927 (#418) |
| P2 / P3 items | not yet verified by the session | open |

Also found by the session (not in the evaluator's list): **CV-4 "Account Number Gaps" flags every 100-step** in an
ordinary chart (12 "gaps" on the 19-account check file, numbered 1000, 1100, 1200 …) — noise on the screen (P2).

Input files and outputs named below were in the session scratchpad (temporary); each finding states its input.

---


Scratchpad root: `scratchpad/eval/` (called `$E` below).
Inputs: `$E/in/<case>.csv|xlsx`. Outputs: `$E/out/<case>.api.json` (API model JSON), `<case>.pdf`, `<case>.pdf.txt`, `<case>.exports.txt` (Excel/CSV), `<case>.fs.json` (financial statements).
Scripts: `$E/harness.py` (audit_trial_balance_streaming/multi_sheet -> apply_section_density as routes/audit_pipeline.py:221 does -> TrialBalanceResponse JSON -> AuditResultInput -> serialize_audit_pdf -> pypdf), `$E/gen.py`, `$E/gen2.py`, `$E/exp.py`, `$E/fs.py`. Hand-computed expectations: `$E/expected.json`.
Every finding below was reproduced on a re-run. Defects already known (Sprint 927 list, Sprint 928 list, screen not showing the failed balance-sheet check) are excluded. The Sprint 928 expense names (Utilities, Insurance, Rent, Telephone, Office Supplies, Repairs and Maintenance, Travel, Postage, Freight, Commissions, Software, Internet, Fuel, Contract Labor), "Bank Charges" and "Bad Debt" are not reported as classification findings.

---------------------------------------------------------------------
## RANKED FINDINGS
---------------------------------------------------------------------

### P1-1. Accounts the classifier leaves "unknown" are silently dropped from net income, ratios and the going-concern indicators, which then state false facts
Input: `$E/in/c13_nonprofit.csv` (materiality 10,000; fully balanced 16-account nonprofit TB). Also c03_qb, c10_suspense, c11_related, c12_construction, c15_distress.
Expected (hand): revenue 250,000+150,000+60,000 = 460,000; expenses 300,000+70,000+30,000+20,000 = 420,000; net surplus +40,000; net assets 390,000 + 40,000 = 430,000.
Actual: `going_concern.indicators`: "Net loss of $180,000.00 ... (revenue $150,000.00 minus expenses $330,000.00)" TRIGGERED, and "High Leverage ... Total equity is negative ($-180,000.00)" TRIGGERED; `analytics.effective_equity` = -180,000; `category_totals.total_equity` = 0.00; ROA -39.6%. PDF page 7-8 "Going Concern Indicators: Indicators Triggered 2". Six accounts (net assets x2, Contributions, Program Service Fees, Management and General, Depreciation) were unclassified.
The only caveat is the Data Intake line "6 accounts could not be classified and are left out of the category totals, ratios and balance-sheet check" on page 2. The going-concern section, the ratios, the Excel Key Ratios tab and the API narrative state the figures as fact.
Other instances:
- c03_qb: net income stated as $33,400 (true 23,300; 10,100 of expense unclassified), ROE 65.6%, net margin 19.6% (true 13.7%).
- c11_related: net income $142,000 (true 53,000, because "Payroll" 80,000 and "Management Fees to Related Party" 9,000 are unknown); balance sheet difference -89,000.
- c15_distress: GC text says "Total liabilities ($170,000.00) exceed total assets ($43,000.00) by $127,000.00. Total equity is $-109,000.00" - two figures in one sentence that cannot both be true (the 18,000 gap is the unclassified Rent).
Code: `ratio_engine.py` `extract_category_totals` (~2790-2900) skips category "unknown"; going-concern and ratio builders do not read `analytics.excluded_accounts.count`. The engine already has the count; nothing gates on it. Suggested rule: when excluded count > 0, suppress or caveat every indicator and ratio that depends on the omitted side.

### P1-2. Misclassified account names (wrong type, not merely unknown), producing false "natural balance violation" findings and wrong totals
Input: `$E/in/c14_battery.csv` (222 account names, natural-sign amounts). Result: `$E/out/battery_mismatch.txt` (87 mismatches; 25 are *wrong* type rather than unknown). Confirmed by rerun. Wrong-type cases that matter:
| Name | Got | Should be | Effect (API) |
| Owner's Investment | asset | equity | high-severity "Net Credit balance (should be Debit)" on a normal equity credit (c03_qb); +8 score; total assets understated 25,000; FS shows "Other Assets & Intangibles -25,000" |
| Bank Loan | asset | liability | false abnormal balance |
| Bank Overdraft | asset | liability | false abnormal balance |
| Accumulated Other Comprehensive Income | revenue | equity | counted in revenue |
| Provision for Income Taxes, Income Taxes | revenue | expense | false "debit balance in revenue account", revenue understated |
| Sales Commissions | revenue | expense | same |
| Credit Card Fees | liability | expense | same |
| Vehicle Expense, Equipment Rental | asset | expense | expense added to total assets |
| Equipment Depreciation (c12) | asset | expense | depreciation 30,000 added to total assets |
| Allowance for Bad Debts | liability | contra-asset | nets against liabilities |
| Loan to Shareholder (c20_rp) | liability | asset | false "debit balance in liability account" and not flagged as related party |
| Costs and Estimated Earnings in Excess of Billings (c12) | expense | asset (contract asset) | |
| Billings in Excess of Costs and Estimated Earnings (c12) | expense | liability (contract liability) | high "Net Credit balance (should be Debit)" false positive, 50,000 |
Cause (single-keyword, highest-weight-wins rules with no expense/qualifier handling): `classification_rules.py:144` "bank" ASSET 0.85 beats "loan" 0.75 (:202); `:154` "vehicle", "equipment" (:151) beat "expense" (:309, 0.50); `:252` bare "income" REVENUE 0.55 catches "Income Taxes"; `:208` "credit card" LIABILITY 0.80 beats "fees"; "costs" -> expense.
Also **unknown** (not in the Sprint 928 list), each dropped from totals (see P1-1): Allowance for Doubtful Accounts, Allowance for Credit Losses, Accumulated Amortization, Accumulated Depletion, Reserve for Obsolescence, Lease Liability, Deferred Tax Asset/Liability, Right-of-Use Asset, Intangible Assets, Leasehold Improvements, Construction in Progress, Raw Materials/Work in Process/Finished Goods, Supplies, Money Market Account, Payroll Liabilities, Customer Credits, Warranty Reserve, Pension Liability, Employee Withholdings, Members' Equity, Opening Balance Equity, Accumulated Deficit, Owner's Draw, Owner Withdrawals, Consulting Fees, Membership Dues, Contributions, Gain on Disposal, Purchases, Purchase Discounts, Payroll, Employee Benefits, Marketing, Accounting Fees, Meals and Entertainment, Travel and Entertainment, Depreciation, Amortization, Interest Paid, Merchant Fees, Subcontractors, Direct Labor, General and Administrative, Research and Development, Health Insurance, Workers Compensation, Repairs, Training, Donations, Net Assets With/Without Donor Restrictions, Program Service Fees, Management and General, Costs/Billings in excess (construction).
Concrete damage: c06_contra - "Allowance for Doubtful Accounts" (6,000), "Accumulated Amortization" (10,000) and "Purchase Discounts" (4,000) unknown: total assets 440,000 vs correct 424,000; balance-sheet check fails by 20,000 on a balanced TB; net income 49,000 vs 53,000; AR in DSO is gross 90,000 not net 84,000. Note: the financial-statement builder (lead sheets) gets this TB right (424,000, NI 53,000), see P2-9.

### P1-3. Cash accounts with common non-"cash" names are excluded from current assets; credit card and bonds are mis-bucketed; current ratio / quick ratio / working-capital indicator are wrong
Input: `$E/in/c03_qb.csv` (QuickBooks names, no account numbers, materiality 1,000).
Expected current assets: Checking 25,000 + Savings 10,000 + Undeposited Funds 2,000 + AR 18,000 + Inventory 15,000 + Prepaid 1,800 = 71,800.
Actual `category_totals.current_assets` = 34,800 (only AR + Inventory + Prepaid). Checking, Savings and Undeposited Funds are classified asset but are not in current assets. Current ratio 1.05 (cash-only correction gives 71,800/33,300 = 2.16), quick ratio 0.59 (correct (71,800-15,000)/33,300 = 1.71); "Working capital is $1,500" (correct 38,500). Excel Key Ratios tab prints the same.
Code: `ratio_engine.py:2584` `CURRENT_ASSET_KEYWORDS` = cash, bank, receivable, inventory, prepaid, supplies, short-term, current, marketable securities - no "checking", "savings", "money market", "undeposited". Same root: `Credit Card` (liability) has no "payable" so it is non-current (`ratio_engine.py` ~2842-2850; current liabilities 33,300 vs total 36,800, long_term_debt_ratio 0.05 is the credit card); `Bonds Payable` (c06_contra) contains "payable" so it is *current*: current liabilities 137,000 vs AP 45,000, current ratio 2.04 (correct 274,000/45,000 = 6.09 on the tool's own AR-net basis), long-term debt ratio 0.00, working capital text "$143,000 (current ratio 2.04)". "Loan Payable" is current but "Equipment Loans" (c12) is non-current: same concept, two buckets.

### P1-4. Multi-sheet (consolidated) workbook: AR and AP totals are zero, so DSO/DPO/receivables turnover are wrong
Input: `$E/in/c18_twosheet.xlsx` sheets "Entity A", "Entity B", run through `audit_trial_balance_multi_sheet(selected_sheets=[both])`.
Expected: AR 30,000 + 8,000.50 = 38,000.50; AP 25,000 + 6,000.25 = 31,000.25.
Actual `category_totals.accounts_receivable` = 0.00, `accounts_payable` = 0.00; ratios: DSO "0 days - No accounts receivable - cash basis or fully collected", DPO "0 days - No accounts payable identified", receivables turnover "N/A: No accounts receivable identified", CCC 54 days; common-size `accounts_receivable_pct` 0.0. All other totals (assets 188,346.17, liabilities 76,000.25, equity 73,845.92, revenue 247,000, earnings 38,500) are correct.
Code: `audit/pipeline.py:682-693` adds 12 fields from each sheet's CategoryTotals into the consolidated object but omits `accounts_receivable` and `accounts_payable`.
Also in this path: `classified_accounts` is null and `data_quality` lacks `unrecognized_types`/`null_account_codes`, so the PDF intake prints "Not reported" (honest, but the consolidated report has no unclassified-account disclosure at all; the balance-sheet-check text depends on it).

### P1-5. A blank Account Name cell crashes the analysis (HTTP 500 path)
Inputs: `$E/in/c17_blankname.csv` (one row `6400,,9000,`) and `$E/in/c16_blankrow.csv` (c01 plus a trailing `,,,` row - what Excel-saved CSVs often carry). Both: `AttributeError: 'float' object has no attribute 'lower'`.
Cause: `audit/streaming_auditor.py:463` (also the sibling loop at ~450 for account type): `chunk[col].astype(str).str.strip()` yields NaN floats under pandas 3.1.1 (verified: `pd.Series(['a',None]).astype(str)` -> `['a', nan]`), then `.lower()`. `routes/audit_pipeline.py:265` catches only ValueError/KeyError/TypeError, so this is an unhandled 500 rather than a 400. Any TB with an unnamed account row or a trailing blank row fails.

### P1-6. Excel and CSV exports still print the Sprint-927 defect: "flagged" totals made of coverage rows
Input: `$E/in/c01_clean.csv` (clean, balanced, total debits 342,000, materiality 1,000). Output `$E/out/c01_clean.exports.txt`.
- Excel "Flagged Accounts" sheet: "MATERIAL RISKS (8)" listing the 6 coverage rows (text says "coverage observation, not an anomaly") plus the 2 round-dollar items; "Subtotal - material 535,000", "Total - all flags 535,000". 535,000 is larger than the whole TB (342,000) and mixes assets, liabilities, revenue and expense; the correct material exception total is 50,000.
- Same workbook, Summary sheet: "Material Anomalies 2". So 2 vs 8 on one workbook.
- CSV anomalies: "Material Count 2", "Total Anomalies 8", then "RISK BREAKDOWN Total Anomalies 2". Three counts in one file.
Code: `excel_generator.py:441` (heading), `:470`/`:503` (subtotals), `:236` (summary); `export/serializers/csv.py:177`. They do not use `audit.risk_summary.structural_findings` / `material_exception_coverage`, which the PDF now uses.

### P2-1. Going Concern section of the PDF prints raw markup
Input: any TB that triggers an indicator, e.g. `$E/in/c15_distress.csv`, `c13_nonprofit.csv`, `c08_abnormal.csv`. `$E/out/c15_distress.pdf.txt` page 7:
`•  <b>Net Liability Position</b><br/><font size="8">Net Liability Position: -109,000.00</font><br/><font size="8" color="#616161"><i>Total liabilities ($170,000.00) exceed ...`
Code: `pdf/sections/diagnostic.py:996` wraps the already-assembled template string in `user_text(''.join(bullet_parts))` (the Sprint 885 escaping then prints the template tags literally). The inner values are already escaped at :988-992. Also the metric line prints no currency symbol ("-109,000.00") and the section is the one a reader most scrutinises.

### P2-2. PDF "Population Composition" section never renders though the table of contents lists it
Every PDF made through `AuditResultInput` (all cases, e.g. `c01_clean.pdf.txt` p.2 lists "3. Population Composition"; no such section appears).
Cause: `pdf/sections/diagnostic.py:339-342` reads top-level `category_totals`; `shared/schemas.py:113` only keeps `category_totals` inside `AnalyticsInput`, so the export payload has `category_totals = None` and the function returns early. (`pdf/sections/diagnostic.py:41` hard-codes the TOC.) The TOC numbers 4-7 are therefore also off by one relative to the rendered sections.

### P2-3. Exception tables say amounts are signed; they are not
`pdf/sections/diagnostic.py:835`: "Amounts shown reflect signed balances. Negative values indicate credit balances." In `c08_abnormal.pdf.txt` p.5-6 the credit-balance Cash (-4,200), the debit-balance Accounts Payable and the credit Retained Earnings/COGS rows all print positive ("$4,200.00", "$3,100.00"); API `abnormal_balances[].amount` is absolute. "TOTAL $23,000.00" sums debit-natured and credit-natured absolute values. In `c01_clean.pdf.txt` p.5 the coverage table prints Sales Revenue "$200,000.00" (a credit) and "TOTAL $485,000.00" of mixed assets/liabilities/revenue/expense (meaningless total, same family as Sprint 927).

### P2-4. Ratios computed on abnormal-sign balances are printed as calculable with confident interpretations
Input: `$E/in/c08_abnormal.csv` (credit Cash -4,200, credit AR -1,500, debit AP 3,100, credit COGS -1,200; materiality 1,000).
API/Excel: DSO "-6 days - Excellent collection efficiency", DPO "943 days" (= -3,100 / -1,200 x 365, two negatives), DIO "-10,646 days - Rapid inventory turnover", CCC "-11,595 days", inventory turnover -0.03x, receivables turnover -58.67x, gross margin 101.3%, quick ratio -0.17. `is_calculable` is true for all. Negative-equity cases are handled ("Not meaningful"), the negative-AR/AP/COGS cases are not. The anomaly list does flag the accounts, but the ratios carry no caveat.

### P2-5. Same exception gets a HIGHER severity when it is below materiality
Input `$E/in/c01_clean.csv`: Inventory $20,000 round amount is "low / material" at threshold 1,000 and "medium / immaterial" at 25,000; AR $30,000 is "low/material" at 1,000/25,000 and "medium/immaterial" at 250,000 (PDF "Items Flagged 2: 0 High, 2 Medium"). Code: `audit/rules/rounding.py:118` `pattern_severity if abs_balance >= materiality_threshold else "medium"`.

### P2-6. Normal debit-balance equity accounts flagged as high-severity abnormal balances
`$E/in/c14_battery.csv` / `c19_large.csv`: Dividends, Distributions, Member Distributions, Shareholder Distributions get "Net Debit balance (should be Credit)", severity high, +8 each (c19_large risk score 66 "high" is mostly these). Only "dividends declared" and treasury stock are treated as contra-equity (`classification_rules.py` ~934).

### P2-7. "Allowance for Obsolete Inventory" is reported as a suspense account
`$E/in/c19_large.csv`: "1210 Allowance for Obsolete Inventory" -> `suspense_account`, high, "Investigate and clear this suspense account", +8 plus "+5 Suspense balance at period end". Keyword "obsolete" at `classification_rules.py:387` (also "disputed", "write-off"). A standard valuation reserve is not a suspense account. Conversely (c10_suspense) "Ask My Accountant" and "Uncategorized Expense/Income" (QuickBooks's real suspense accounts) are not flagged.

### P2-8. Concentration percentages contradict the report's own totals
`c01_clean.pdf.txt` p.5: Equipment "Represents 34.9% of total assets" while total assets are $148,000 (60,000/148,000 = 40.5%); Sales Revenue "98.5% of total revenues" while net revenue is $197,000 (200,000/197,000 = 101.5%). The denominator is the sum of absolute balances, which counts accumulated depreciation (12,000) and sales returns (3,000) as positive. Code `audit/rules/concentration.py:~98`.

### P2-9. Diagnostic screen/PDF and the Financial Statements disagree on the same TB
- Current vs non-current: `c01_clean`: Notes Payable 40,000 is "Long-term Debt" in the financial statements (current liabilities 30,000) but current in the diagnostics (`current_liabilities` 70,000, current ratio 1.43). The statements imply 3.33.
- `c03_qb` FS (`$E/out/c03_qb.fs.json`): "Other Assets & Intangibles -25,000" (Owner's Investment), "Stockholders' Equity 5,500", net income 31,000 (true 23,300), `is_balanced` false, difference -5,500, on a TB that balances.
- `c06_contra`: FS total assets 424,000 / NI 53,000 (correct); diagnostics 440,000 / 49,000 (see P1-2).
- `c12_construction`: FS total assets 525,000, liabilities 160,000, difference -320,000 vs expected 655,000 / 310,000.
Two classifiers (lead_sheet_mapping.py vs classification_rules.py) produce different answers.

### P2-10. Related-party and intercompany wording / coverage
`c20_rp.csv`: "Loan from Officer", "Loans from Directors", "Note Payable - Owner" are not flagged as related party; "Loan to Shareholder" is classified as a liability (see P1-2). `c11_related.csv`: "Management Fee Income - Affiliate" (revenue, credit) is described "Intercompany payable to Affiliate - no offsetting receivable found" (`audit/rules/relationships.py:195-197`). Keyword list `classification_rules.py:775-795` only has "due to/from X", "X loan", "note payable - X".

### P2-11. Data-quality score and "Data Completeness 100%" ignore unclassified accounts
`c10_suspense`: 4 of 13 accounts unclassified, `data_quality.overall_score` 100.0 / completeness 100.0, PDF intake "Unrecognized Account Types 4 ... Data Completeness 100%". c14_battery: 76 of 222 unrecognised, overall 95.2. The "completeness" metric only measures null cells.

### P2-12. Silent merge of duplicate account numbers with different names
`$E/in/c24_dupnum.csv`: three different accounts share code 1000 (Cash - Operating 30,000, Petty Cash Fund 20,000, Rent Expense 12,000 debit). Result: one account "1000 Rent Expense", net debit 62,000, classified expense; total assets drop to 98,000, expenses rise to 229,000, balance-sheet check passes. The PDF says "Duplicate Account Codes Not checked" (honest) but nothing warns that two accounts of different names were combined and the last name won. Same-name duplicates (`c23_dup.csv`) aggregate correctly.

### P2-13. Totals-row labels not recognised: totals double-counted
`$E/in/c22_totlabel.csv` (c01 + row `,Total Debits/Credits,342000,342000`): total debits/credits $684,000 (true 342,000), "BALANCED", coverage 7.3% instead of 14.6%. `shared/intake_utils.py:205` `is_total_label` recognises Total/Totals/Grand Total/TB Total but not "Total Debits/Credits", "Total Debits", "Net Total", "Subtotal", "Report Total". Only "Null/Blank Account Codes 1" hints at it. (A recognised totals row is dropped correctly, c09_totalrow.)

### P2-14. Score decomposition double counts abnormal asset balances
`c03_qb`/`c08_abnormal`: per-account "+8 Owner's Investment: credit balance in asset account" and an extra unnamed "+3 Credit balance in asset account" for the same condition (`shared/tb_diagnostic_constants.py:580-583`). The PDF decomposition prints the unnamed +3 line.

### P2-15. PDF for a failed analysis prints contradictory defaults
`c05_signed.csv` (single signed "Balance" column; `status: "failed"`, "required Debit and Credit columns could not be identified"). `serialize_audit_pdf` has no status guard (`export/pipeline.py`, `export/serializers/pdf.py:14`), and renders "OUT OF BALANCE - Variance of $0.00 identified", "Diagnostic Tier LOW (0.0/100)", "No items exceeded the configured thresholds", "Assets do not equal Liabilities + Equity" with 0/0. Reachability from the UI not verified (the API accepts it). Separately: a signed single-column TB is unsupported (rejected with a clear message).

### P3 items
- `c09_totalrow`: PDF "Rows Analyzed 19" vs "Rows Accepted 18" (API `row_count` 19 includes the dropped totals row; `population_profile.account_count` 18).
- Negative money format "$-155,000.00" (PDF exec summary, GC text "$-180,000.00") instead of "-$155,000.00".
- `c10_suspense` balance-sheet note "4 unclassified accounts totalling $27,400.00" is a gross sum of both sides; net effect is 22,800.
- Layout: section heading orphaned at page bottom ("Executive Summary / BALANCED" p.2, "Score Decomposition" p.3, "Items Above Materiality" p.4), the "Items Flagged" header row separated from its data row, Ref column wraps "TB-M0 / 01" (c08_abnormal.pdf.txt p.4-5).
- Excel Key Ratios tab "Category Totals (Used in Calculations)" shows Total Equity 60,000 while D/E 0.90 uses 78,000 (70,000/60,000 = 1.17); the note below explains, the label does not.
- `c11_related`: round Rent Expense $20,000 is labelled "informational / immaterial" at a 5,000 threshold (it is above the threshold).
- Cutoff test (API only, not in PDF): round AP/accrued balances rated severity "high".
- Gross margin "100.0% - Strong gross margin" when no COGS accounts are recognised (c12 construction "Job Costs", c13 nonprofit); c12 equity ratio 1.38.

---------------------------------------------------------------------
## CHECKED AND CORRECT
---------------------------------------------------------------------
- c01_clean (18 accts, pre-closing) hand-checked: total assets 148,000 (contra netted), liabilities 70,000, book equity 60,000, revenue 197,000 (returns netted), COGS 110,000, opex 67,000, interest 2,000, NI 18,000, effective equity 78,000, current ratio 1.43, quick 1.14, D/E 0.90, gross margin 44.2%, net margin 9.1%, operating margin 10.2%, interest coverage 10.0x, DuPont ROE 23.08% (= 18,000/78,000), balance-sheet equation, PDF debit/credit totals and coverage 14.6% (= 50,000/342,000).
- c02_postclosing: no P&L, margin ratios "Cannot calculate", current 3.82, quick 3.16, D/E 0.88, GC indicators sensible.
- c04b_parens (parenthesised contra in the Debit column), c04c (`$` and comma strings): parsed and netted correctly; "Acct #"/"Description" headers detected (low-confidence note shown).
- c06_contra: Treasury Stock netted in equity (234,000 book equity), Discount on Bonds netted in liabilities (137,000), Sales Returns/Discounts netted in revenue (480,000), Accumulated Depreciation netted; FS builder total assets 424,000 and NI 53,000.
- c07_oob: out-of-balance 3,500 detected, "OUT OF BALANCE" text, balance-sheet check difference 3,500, anomalies correct.
- c08/c10/c11/c15: natural-balance violations (credit cash/AR/COGS, debit AP/RE/income) flagged correctly; suspense and clearing accounts flagged; related-party "Due to/from Shareholder/Parent" flagged; negative-equity ratios marked "Not meaningful"; DSO/DPO/CCC on normal data arithmetic correct (c03 DSO 39 = 18,000/170,000 x 365; DPO 55; DIO 68).
- c09_totalrow: labelled "Total" row matching the sums is excluded; intake shows 1 skipped.
- c18: consolidated totals other than AR/AP (see P1-4), balanced flag and per-sheet results correct.
- c19_large (135 accounts, ~1.2 s): all category totals match hand sums (A 1,152,423.58; L 1,082,392.72; book equity 1,289,866.99; revenue 579,988.28; expenses 1,799,824.41; NI -1,219,836.13); balance-sheet check balanced.
- c23_dup (same number and name on two rows) aggregates correctly.
- Materiality sweep 0 / 1,000 / 25,000 / 250,000: Flagged Value and coverage % consistent with the exceptions listed at each threshold.
- Sprint 927 fixes hold on the CEO-style file: coverage rows excluded from PDF Flagged Value/coverage; balance-sheet check shown and unclassified note present.
