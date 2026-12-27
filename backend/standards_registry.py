"""
Standards Registry — Sprint 717 single source of truth for cited audit / accounting standards.

Every standard cited on a customer-facing surface (marketing pages, trust page,
USER_GUIDE, memo PDFs) must appear in this registry. CI test
`tests/test_citation_consistency.py` enforces the contract.

Adding a new standard:
1. Add the entry below with `body`, `code`, `title`, and `usage` notes.
2. Cite it where it belongs in code/copy.
3. The CI test will pass.

Removing a standard:
1. Find every citing surface (CI test will list them on a removal attempt).
2. Replace or remove citations.
3. Then remove the registry entry.

Origin: agent-sweep 2026-04-24 — Hallucination Audit C-4 + Accounting Methodology
Audit Rank-1 found "PCAOB AS 1215" cited on 5 customer-facing files where the
correct standard is AS 2401 (the platform's actual JE-testing reference).
The registry exists so this drift is mechanically detectable next time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final


@dataclass(frozen=True)
class Standard:
    """A single cited audit / accounting standard."""

    body: str  # 'PCAOB' / 'ISA' / 'IAASB' / 'AICPA' / 'ASC' / 'GASB' / 'IFRS' / 'IAS' / 'IRS'
    code: str  # 'AS 2401' / 'ISA 240' / 'ASC 606' / etc.
    title: str  # short human-readable title
    usage: tuple[str, ...] = field(default_factory=tuple)  # where the platform uses it
    # Sprint 975 (figure currency): the version cited and anything the next review
    # must know — a revision already in force, or one taking effect on a known date.
    # Reviewed with the standards' entries in backend/source_currency.py.
    edition: str = ""
    revision_note: str = ""


# ───────────────────────── Registry ─────────────────────────

STANDARDS: Final[tuple[Standard, ...]] = (
    # ── PCAOB Auditing Standards ─────────────────────────────
    Standard(
        body="PCAOB",
        code="AS 1215",
        title="Audit Documentation",
        usage=("Workpaper retention guidance only — not currently a primary citation on any tool.",),
        revision_note="Amended with QC 1000: documentation assembly 45 -> 14 days, postponed to 15 December 2026.",
    ),
    Standard(
        body="PCAOB",
        code="AS 2305",
        title="Substantive Analytical Procedures",
        usage=("flux engine", "ratio engine", "multi-period TB"),
    ),
    Standard(
        body="PCAOB",
        code="AS 2310",
        # Sprint 975: the 2024 standard replaced "The Confirmation Process" for audits of
        # fiscal years ending on or after 15 June 2025 (pcaobus.org, AS 2310).
        title="The Auditor's Use of Confirmation",
        usage=("AR aging memo", "bank reconciliation memo — named as a separate procedure, not what the tool does"),
        edition="2024 standard (replaced 'The Confirmation Process')",
        revision_note="Effective for audits of fiscal years ending on or after 15 June 2025.",
    ),
    Standard(
        body="PCAOB",
        code="AS 2315",
        title="Audit Sampling",
        usage=("sampling engine", "sampling memo generator"),
    ),
    Standard(
        body="PCAOB",
        code="AS 2401",
        title="Consideration of Fraud in a Financial Statement Audit",
        usage=(
            "JE testing engine + memo (primary)",
            "AP testing memo",
            "payroll testing memo",
            "revenue testing memo",
        ),
    ),
    Standard(
        body="PCAOB",
        code="AS 2501",
        title="Auditing Accounting Estimates, Including Fair Value Measurements",
        usage=("AR aging memo", "fixed asset memo", "inventory memo"),
    ),
    # Sprint 813 (item 7): cited in memo PDFs, which the citation guard did not
    # scan until now.
    Standard(
        body="PCAOB",
        code="AS 1105",
        title="Audit Evidence",
        usage=("three-way match memo",),
        edition="As amended 2024 (technology-assisted analysis)",
        revision_note="Amendments effective for fiscal years beginning on or after 15 December 2025.",
    ),
    Standard(
        body="PCAOB",
        code="AS 2810",
        title="Evaluating Audit Results",
        usage=("summary of uncorrected misstatements memo",),
    ),
    Standard(
        body="PCAOB",
        code="AS 1305",
        title="Communications About Control Deficiencies in an Audit of Financial Statements",
        usage=("anomaly summary report — cited only to disclaim deficiency classification",),
    ),
    # ── ISA / IAASB ──────────────────────────────────────────
    Standard(
        body="ISA",
        code="ISA 240",
        title="The Auditor's Responsibilities Relating to Fraud in an Audit of Financial Statements",
        usage=("JE testing", "AP testing", "payroll testing", "revenue testing"),
        edition="ISA 240 (Revised, July 2025)",
        revision_note="Applies to periods beginning on or after 15 December 2026. For periods beginning before 15 December 2026, the earlier versions apply.",
    ),
    Standard(
        body="ISA",
        code="ISA 265",
        title="Communicating Deficiencies in Internal Control",
        usage=("Boundary reference for memo language — what we do NOT classify",),
    ),
    Standard(
        body="ISA",
        code="ISA 315",
        title="Identifying and Assessing the Risks of Material Misstatement",
        usage=("composite risk engine (separate IR/CR assessment; the combination table is a Paciolus convention)",),
        edition="ISA 315 (Revised 2019)",
    ),
    Standard(
        body="ISA",
        code="ISA 320",
        title="Materiality in Planning and Performing an Audit",
        usage=("engagement-layer materiality cascade",),
    ),
    Standard(
        body="ISA",
        code="ISA 330",
        title="The Auditor's Responses to the Assessed Risks",
        usage=("composite risk follow-on",),
    ),
    Standard(
        body="ISA",
        code="ISA 450",
        title="Evaluation of Misstatements Identified During the Audit",
        usage=("(future Sprint 729 — SUM schedule)",),
    ),
    Standard(
        body="ISA", code="ISA 500", title="Audit Evidence", usage=("AP, three-way match, fixed asset, inventory memos",)
    ),
    Standard(
        body="ISA",
        code="ISA 501",
        title="Audit Evidence — Specific Considerations for Selected Items",
        # Sprint 887: the inventory memo cited it only inside a High-tier directive (removed, OUT-13).
        usage=("sampling memo",),
    ),
    Standard(
        body="ISA",
        code="ISA 505",
        title="External Confirmations",
        usage=("bank reconciliation memo — named as a separate procedure, not what the tool does",),
    ),
    Standard(
        body="ISA",
        code="ISA 520",
        title="Analytical Procedures",
        usage=("flux engine", "ratio engine", "multi-period TB", "TB diagnostics"),
    ),
    Standard(body="ISA", code="ISA 530", title="Audit Sampling", usage=("sampling engine + memo (primary)",)),
    Standard(
        body="ISA",
        code="ISA 540",
        title="Auditing Accounting Estimates and Related Disclosures",
        usage=("AR aging memo", "fixed asset depreciation memo"),
        edition="ISA 540 (Revised)",
    ),
    Standard(
        body="ISA",
        code="ISA 570",
        title="Going Concern",
        usage=("going concern engine + PDF section",),
        edition="ISA 570 (Revised 2024)",
        revision_note="Applies to periods beginning on or after 15 December 2026. For periods beginning before 15 December 2026, the earlier versions apply.",
    ),
    Standard(body="ISA", code="ISA 580", title="Written Representations", usage=("memo retention guidance",)),
    Standard(
        body="ISA",
        code="ISA 600",
        # Sprint 975: ISA 600 (Revised), in force for periods beginning on or after
        # 15 December 2023, carries the longer title.
        title="Special Considerations — Audits of Group Financial Statements (Including the Work of Component Auditors)",
        usage=("intercompany elimination tool",),
        edition="ISA 600 (Revised)",
        revision_note="In force for periods beginning on or after 15 December 2023.",
    ),
    # ── ASC (FASB Codification) ───────────────────────────────
    Standard(
        body="ASC",
        code="ASC 230",
        title="Statement of Cash Flows",
        usage=("cash flow statement generator (indirect method)",),
    ),
    Standard(
        body="ASC",
        code="ASC 250",
        title="Accounting Changes and Error Corrections",
        usage=("classification validator notes",),
    ),
    Standard(body="ASC", code="ASC 330", title="Inventory", usage=("inventory testing memo",)),
    Standard(
        body="ASC",
        code="ASC 360",
        title="Property, Plant, and Equipment",
        usage=("fixed asset memo", "depreciation calculator"),
    ),
    Standard(
        body="ASC",
        code="ASC 606",
        title="Revenue from Contracts with Customers",
        usage=("revenue testing engine + memo (contract-aware)",),
    ),
    Standard(body="ASC", code="ASC 740", title="Income Taxes", usage=("book-to-tax reconciliation tool",)),
    Standard(body="ASC", code="ASC 810", title="Consolidation", usage=("intercompany elimination tool",)),
    Standard(body="ASC", code="ASC 830", title="Foreign Currency Matters", usage=("multi-currency conversion tool",)),
    Standard(
        body="ASC",
        code="ASC 842",
        title="Leases",
        usage=("lease classification indicator", "fixed asset memo lease flag"),
    ),
    Standard(
        body="ASC",
        code="ASC 326",
        title="Credit Losses (CECL)",
        usage=("AR aging — collectibility risk references in marketing copy",),
    ),
    # Sprint 813 (item 7): memo PDF citations.
    Standard(
        body="ASC",
        code="ASC 205",
        title="Presentation of Financial Statements (205-40 Going Concern)",
        usage=("follow-up procedures in memo PDFs",),
    ),
    Standard(
        body="ASC",
        code="ASC 275",
        title="Risks and Uncertainties",
        usage=("revenue testing memo", "follow-up procedures in memo PDFs"),
    ),
    # Sprint 832: equity-basis disclosure beside equity-based ratios.
    Standard(
        body="ASC",
        code="ASC 505",
        title="Equity",
        usage=("ratio engine — equity-basis disclosure (unclosed current-period earnings)",),
    ),
    Standard(
        body="ASC",
        code="ASC 450",
        title="Contingencies (450-20 Loss Contingencies)",
        usage=("sampling memo footnote",),
    ),
    # ── IFRS / IAS ───────────────────────────────────────────
    Standard(
        body="IFRS", code="IFRS 10", title="Consolidated Financial Statements", usage=("intercompany elimination tool",)
    ),
    Standard(
        body="IFRS",
        code="IFRS 15",
        title="Revenue from Contracts with Customers",
        usage=("revenue testing engine + memo (contract-aware)",),
    ),
    Standard(body="IFRS", code="IFRS 16", title="Leases", usage=("lease classification indicator (IFRS-aligned)",)),
    Standard(
        body="IAS",
        code="IAS 1",
        title="Presentation of Financial Statements",
        usage=(
            "financial statement generator — disclosure framing",
            "ratio engine — equity-basis disclosure (unclosed current-period earnings)",
        ),
        revision_note="Replaced by IFRS 18 for periods beginning on or after 1 January 2027; going concern is cited as IAS 1.25–26 (IAS 8 from 2027).",
    ),
    Standard(body="IAS", code="IAS 2", title="Inventories", usage=("inventory testing memo",)),
    Standard(
        body="IAS",
        code="IAS 8",
        title="Basis of Preparation of Financial Statements",
        usage=("going concern PDF section (IAS 1.25-26 citation, IAS 8 from 2027)",),
        edition="IAS 8 as amended by IFRS 18 (periods beginning on or after 1 January 2027)",
        revision_note="Takes over IAS 1's going concern paragraphs from 1 January 2027; earlier title 'Accounting Policies, Changes in Accounting Estimates and Errors'.",
    ),
    Standard(
        body="IAS",
        code="IAS 7",
        title="Statement of Cash Flows",
        usage=("cash flow statement generator (indirect method)",),
    ),
    Standard(
        body="IAS",
        code="IAS 16",
        title="Property, Plant and Equipment",
        usage=("fixed asset memo", "depreciation calculator"),
    ),
    Standard(
        body="IAS",
        code="IAS 21",
        title="The Effects of Changes in Foreign Exchange Rates",
        usage=("multi-currency conversion tool",),
    ),
    # Sprint 813 (item 7): memo PDF citation.
    Standard(
        body="IFRS",
        code="IFRS 9",
        title="Financial Instruments (expected credit losses)",
        usage=("AR aging memo", "follow-up procedures in memo PDFs"),
    ),
    # ── AICPA / AU-C ─────────────────────────────────────────
    Standard(
        body="AICPA",
        code="AU-C 265",
        title="Communicating Internal Control Related Matters Identified in an Audit",
        usage=(
            "Boundary reference for memo language — what we do NOT classify",
            "SoD tool page disclaimer, paired with ISA 265",
        ),
    ),
    Standard(
        body="AICPA",
        code="AU-C 450",
        title="Evaluation of Misstatements Identified During the Audit",
        usage=("(future Sprint 729 — SUM schedule)",),
    ),
    Standard(
        body="AICPA",
        code="AICPA Audit Sampling Guide Table A-1",
        title="Confidence factor / expansion factor table",
        usage=("sampling engine — `shared/aicpa_tables.py`", "sampling memo"),
    ),
    # Sprint 825 (S3/S6): cited without a table number for the evaluation rules —
    # basic precision with zero misstatements, and separate overstatement /
    # understatement upper limits that are not netted.
    Standard(
        body="AICPA",
        code="AICPA Audit Sampling Guide",
        title="Audit Guide: Audit Sampling — MUS evaluation (basic precision; separate over/understatement limits)",
        usage=("sampling engine evaluation", "sampling memo methodology and UEL derivation"),
    ),
    # Sprint 813 (item 7): memo PDF citations. AU-C 320 and 330 surfaced only once
    # the scanner learned the "AU-C § 330" spelling the memos use.
    Standard(
        body="AICPA",
        code="AU-C 320",
        title="Materiality in Planning and Performing an Audit",
        usage=("summary of uncorrected misstatements memo",),
    ),
    Standard(
        body="AICPA",
        code="AU-C 330",
        title="Performing Audit Procedures in Response to Assessed Risks and Evaluating the Audit Evidence Obtained",
        usage=("analytical expectations memo", "anomaly summary report"),
    ),
    Standard(
        body="AICPA",
        code="AU-C 520",
        title="Analytical Procedures",
        usage=("analytical expectations memo",),
    ),
    Standard(
        body="AICPA",
        code="AU-C 570",
        title="The Auditor's Consideration of an Entity's Ability to Continue as a Going Concern",
        usage=("going concern section of the diagnostic PDF",),
    ),
    # ── IRS / Tax / Forms ────────────────────────────────────
    Standard(
        body="IRS",
        code="IRC §6041",
        title="Information returns at source",
        usage=("1099 vendor threshold review tool",),
    ),
    Standard(
        body="IRS",
        code="IRC §6041A",
        title="Information returns regarding services",
        usage=("1099 vendor threshold review tool",),
    ),
    Standard(body="IRS", code="IRC §6051", title="Receipts for employees (W-2)", usage=("W-2 reconciliation tool",)),
    # Sprint 826 (W1/W2): cited in the W-2 tool's catch-up findings and notices.
    Standard(
        body="IRS",
        code="IRC §223",
        title="Health savings accounts (incl. §223(b)(3) age-55 additional contribution)",
        usage=("W-2 reconciliation tool — HSA limit and age-55 catch-up",),
    ),
    Standard(
        body="IRS",
        code="IRC §414(v)",
        title="Catch-up contributions for individuals age 50 or over (incl. SECURE 2.0 age 60-63)",
        usage=("W-2 reconciliation tool — 401(k) and SIMPLE IRA catch-up",),
    ),
    Standard(
        body="IRS",
        code="IRC §4973",
        title="Tax on excess contributions to certain tax-favored accounts",
        usage=("W-2 reconciliation tool — HSA excess-contribution message",),
    ),
    Standard(
        body="IRS",
        code="Pub 1220",
        title="Specifications for Electronic Filing of Information Returns",
        usage=("1099 vendor threshold review tool",),
    ),
    Standard(body="IRS", code="Pub 946", title="How To Depreciate Property", usage=("depreciation calculator",)),
    Standard(body="IRS", code="Form W-2", title="Wage and Tax Statement", usage=("W-2 reconciliation tool",)),
    Standard(
        body="IRS", code="Form W-3", title="Transmittal of Wage and Tax Statements", usage=("W-2 reconciliation tool",)
    ),
    Standard(
        body="IRS", code="Form 941", title="Employer's Quarterly Federal Tax Return", usage=("W-2 reconciliation tool",)
    ),
    Standard(
        body="IRS",
        code="Form 1120 Schedule M-1",
        title="Reconciliation of Income (Loss) per Books",
        usage=("book-to-tax reconciliation tool",),
    ),
    Standard(
        body="IRS",
        code="Form 1120 Schedule M-3",
        title="Net Income (Loss) Reconciliation",
        usage=("book-to-tax reconciliation tool",),
    ),
    # ── Frameworks / Other ───────────────────────────────────
    Standard(
        body="COSO",
        code="COSO 2013",
        title="Internal Control — Integrated Framework",
        usage=("segregation of duties tool",),
    ),
    Standard(
        body="AICPA",
        code="SOC 1",
        title="Reporting on Controls at a Service Organization",
        usage=("segregation of duties tool",),
    ),
    Standard(
        body="ACFE",
        code="ACFE 2026",
        title="Occupational Fraud 2026: A Report to the Nations",
        usage=("AP testing engine — fraud-pattern coverage rationale",),
    ),
    Standard(
        body="Nigrini",
        code="Nigrini 2012",
        title="Benford's Law: Applications for Forensic Accounting",
        usage=("Benford MAD conformity bands; informs the Paciolus minimum population",),
    ),
    Standard(
        body="Statistics",
        code="Iglewicz & Hoaglin 1993",
        title="How to Detect and Handle Outliers (modified z-score)",
        usage=("JE testing T8 — month-end concentration compared with the client's own months",),
    ),
    # ── Methodology catalog (frontend/src/content/methodology-sources.ts) ──
    Standard(
        body="ASC",
        code="ASC 850",
        title="Related Party Disclosures",
        usage=("TB diagnostics — related-party account flag",),
    ),
    Standard(
        body="IRS",
        code="IRC §3101",
        title="Tax on employees (FICA: Social Security, Medicare, Additional Medicare Tax)",
        usage=("W-2 reconciliation tool",),
    ),
    Standard(
        body="IRS",
        code="IRC §3121",
        title="Definitions (wages; Social Security wage base)",
        usage=("W-2 reconciliation tool",),
    ),
    Standard(
        body="IRS",
        code="IRC §402(g)",
        title="Limitation on exclusion for elective deferrals",
        usage=("W-2 reconciliation tool — 401(k) deferral limit",),
    ),
    Standard(
        body="IRS",
        code="IRC §223(b)(3)",
        title="HSA additional contributions for individuals age 55 or older",
        usage=("W-2 reconciliation tool — HSA catch-up",),
    ),
    Standard(
        body="IRS",
        code="IRC §6049",
        title="Returns regarding payments of interest",
        usage=("1099 vendor threshold review tool — 1099-INT",),
    ),
    Standard(
        body="IRS",
        code="IRC §6050N",
        title="Returns regarding payments of royalties",
        usage=("1099 vendor threshold review tool — 1099-MISC royalties",),
    ),
    Standard(
        body="IRS",
        code="IRC §6045(f)",
        title="Returns relating to payments to attorneys",
        usage=("1099 vendor threshold review tool — 1099-MISC attorney gross proceeds",),
    ),
    Standard(
        body="US Code",
        code="5 U.S.C. §6103",
        title="Federal holidays",
        usage=("JE testing T19 — holiday posting calendar",),
    ),
    # ── Authoritative References tables (Sprint 1090) ─────────
    # The framework citations the memos print, exactly as shared/authoritative_language/*.yml gives
    # them (chosen at export by reporting framework). Registering one is not a check of it: the
    # owner's review of these entries is open (pre-launch order 22 report).
    Standard(
        body="ASC",
        code="ASC 205-40",
        title="Presentation of Financial Statements — Going Concern",
        usage=("Authoritative References table: anomaly_summary",),
    ),
    Standard(
        body="ASC",
        code="ASC 220-10",
        title="Income Statement — Comprehensive Income",
        usage=("Authoritative References table: expense_category",),
    ),
    Standard(
        body="ASC",
        code="ASC 230-10",
        title="Statement of Cash Flows — Overall",
        usage=("Authoritative References table: bank_reconciliation",),
    ),
    Standard(
        body="ASC",
        code="ASC 250-10",
        title="Accounting Changes and Error Corrections — Overall",
        usage=("Authoritative References table: journal_entry_testing, multi_period_comparison",),
    ),
    Standard(
        body="ASC",
        code="ASC 270-10",
        title="Interim Reporting — Overall",
        usage=("Authoritative References table: multi_period_comparison",),
    ),
    Standard(
        body="ASC",
        code="ASC 275-10",
        title="Risks and Uncertainties — Overall",
        usage=("Authoritative References table: anomaly_summary",),
    ),
    Standard(
        body="ASC",
        code="ASC 305-10",
        title="Cash and Cash Equivalents — Overall",
        usage=("Authoritative References table: bank_reconciliation",),
    ),
    Standard(
        body="ASC",
        code="ASC 310-10",
        title="Receivables — Overall",
        usage=("Authoritative References table: ar_aging_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 326-20",
        title="Financial Instruments — Credit Losses (CECL)",
        usage=("Authoritative References table: ar_aging_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 330-10",
        title="Inventory — Overall",
        usage=("Authoritative References table: inventory_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 360-10",
        title="Property, Plant, and Equipment — Overall",
        usage=("Authoritative References table: fixed_asset_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 405-20",
        title="Liabilities — Extinguishments of Liabilities",
        usage=("Authoritative References table: ap_payment_testing, three_way_match",),
    ),
    Standard(
        body="ASC",
        code="ASC 420-10",
        title="Exit or Disposal Cost Obligations",
        usage=("Authoritative References table: accrual_completeness",),
    ),
    Standard(
        body="ASC",
        code="ASC 450-20",
        title="Contingencies — Loss Contingencies",
        usage=("Authoritative References table: ap_payment_testing, statistical_sampling, accrual_completeness",),
    ),
    Standard(
        body="ASC",
        code="ASC 606-10",
        title="Revenue from Contracts with Customers",
        usage=("Authoritative References table: accrual_completeness",),
    ),
    Standard(
        body="ASC",
        code="ASC 606-10-25",
        title="Revenue from Contracts with Customers — Recognition",
        usage=("Authoritative References table: revenue_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 606-10-32",
        title="Revenue from Contracts with Customers — Measurement",
        usage=("Authoritative References table: revenue_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 710-10",
        title="Compensation — General",
        usage=("Authoritative References table: payroll_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 712-10",
        title="Compensation — Nonretirement Postemployment Benefits",
        usage=("Authoritative References table: payroll_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 720-10",
        title="Other Expenses — Overall",
        usage=("Authoritative References table: expense_category",),
    ),
    Standard(
        body="ASC",
        code="ASC 830-10",
        title="Foreign Currency Matters — Overall",
        usage=("Authoritative References table: currency_conversion",),
    ),
    Standard(
        body="ASC",
        code="ASC 830-30",
        title="Foreign Currency Matters — Translation of Financial Statements",
        usage=("Authoritative References table: currency_conversion",),
    ),
    Standard(
        body="ASC",
        code="ASC 835-30",
        title="Interest — Imputation of Interest",
        usage=("Authoritative References table: accrual_completeness",),
    ),
    Standard(
        body="ASC",
        code="ASC 842-20",
        title="Leases — Lessee",
        usage=("Authoritative References table: fixed_asset_testing",),
    ),
    Standard(
        body="ASC",
        code="ASC 850-10",
        title="Related Party Disclosures — Overall",
        usage=("Authoritative References table: journal_entry_testing, anomaly_summary",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 9",
        title="Reporting Cash Flows of Proprietary and Nonexpendable Trust Funds",
        usage=("Authoritative References table: bank_reconciliation",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 16",
        title="Accounting for Compensated Absences",
        usage=("Authoritative References table: payroll_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 33",
        title="Accounting and Financial Reporting for Nonexchange Transactions",
        usage=("Authoritative References table: revenue_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 34",
        title="Basic Financial Statements — and Management's Discussion and Analysis — for State and Local Governments",
        usage=(
            "Authoritative References table: journal_entry_testing, fixed_asset_testing, bank_reconciliation, flux_analysis",
        ),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 42",
        title="Accounting and Financial Reporting for Impairment of Capital Assets",
        usage=("Authoritative References table: fixed_asset_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 62",
        title="Codification of Accounting and Financial Reporting Guidance",
        usage=(
            "Authoritative References table: journal_entry_testing, ap_payment_testing, ar_aging_testing, inventory_testing, three_way_match, multi_period_comparison, statistical_sampling, expense_category, accrual_completeness, currency_conversion, anomaly_summary",
        ),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 65",
        title="Items Previously Reported as Assets and Liabilities",
        usage=("Authoritative References table: revenue_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 70",
        title="Accounting and Financial Reporting for Nonexchange Financial Guarantees",
        usage=("Authoritative References table: ap_payment_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 73",
        title="Accounting and Financial Reporting for Pensions and Related Assets That Are Not within the Scope of GASB Statement 68",
        usage=("Authoritative References table: payroll_testing",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 101",
        title="Compensated Absences",
        usage=("Authoritative References table: payroll_testing",),
    ),
    Standard(
        body="AICPA",
        code="AU-C 530",
        title="Audit Sampling",
        usage=("Authoritative References table: statistical_sampling, population_profile",),
    ),
)

STANDARDS_BY_CODE: Final[dict[str, Standard]] = {s.code: s for s in STANDARDS}


def is_registered(code: str) -> bool:
    """Return True if `code` is a registered standard."""
    return code in STANDARDS_BY_CODE


def get(code: str) -> Standard:
    """Return the registered standard or raise KeyError."""
    return STANDARDS_BY_CODE[code]


def all_codes() -> tuple[str, ...]:
    """Return every registered code in registration order."""
    return tuple(s.code for s in STANDARDS)
