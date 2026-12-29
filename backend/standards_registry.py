"""
Standards Registry — Sprint 717 single source of truth for cited audit / accounting standards.

Every standard cited on a customer-facing surface (marketing pages, trust page,
USER_GUIDE, memo PDFs) must appear in this registry. CI test
`tests/test_citation_consistency.py` enforces the contract.

Adding a new standard:
1. Add the entry below with `body`, `code`, `title`, and `usage` notes.
2. Cite it where it belongs in code/copy.
3. The CI test will pass.

A standard that is replaced moves to `SUPERSEDED`.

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
    title: str  # the issuing body's official title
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
        usage=(
            "multi-period comparison",
            "TB diagnostics (ratios, population profile, expense categories)",
            "flux expectations memo",
            "analytical expectations memo",
        ),
    ),
    Standard(
        body="PCAOB",
        code="AS 2310",
        # Sprint 975: the standard adopted in 2023 replaced "The Confirmation Process" for audits of
        # fiscal years ending on or after 15 June 2025 (pcaobus.org, AS 2310).
        title="The Auditor's Use of Confirmation",
        usage=(
            "AR aging — names confirming balances with customers as a separate procedure the auditor may perform",
            "bank reconciliation — named as a separate procedure, not what the tool does",
        ),
        edition="PCAOB AS 2310 (adopted 2023)",
        revision_note="Effective for audits of fiscal years ending on or after 15 June 2025.",
    ),
    Standard(
        body="PCAOB",
        code="AS 2315",
        title="Audit Sampling",
        usage=("statistical sampling (primary)",),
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
        usage=(
            "AR aging",
            "fixed asset testing",
            "inventory testing",
        ),
    ),
    # Sprint 813 (item 7): cited in memo PDFs, which the citation guard did not
    # scan until now.
    Standard(
        body="PCAOB",
        code="AS 1105",
        title="Audit Evidence",
        usage=("three-way match",),
        edition="PCAOB AS 1105 (as amended 2024)",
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
        title="Communicating Deficiencies in Internal Control to Those Charged with Governance and Management",
        usage=("Boundary reference in guides, pages and reports — what Paciolus does NOT classify",),
    ),
    Standard(
        body="ISA",
        code="ISA 315",
        title="Identifying and Assessing the Risks of Material Misstatement",
        usage=(
            "TB diagnostics",
            "segregation of duties (understanding control activities)",
            "composite risk and risk heatmap (separate inherent/control assessment; the combination table is a Paciolus convention)",
        ),
        edition="ISA 315 (Revised 2019)",
    ),
    Standard(
        body="ISA",
        code="ISA 320",
        title="Materiality in Planning and Performing an Audit",
        usage=(
            "materiality cascade",
            "uncorrected misstatements and analytical expectations memos",
            "statistical sampling and materiality settings — names the auditor's own materiality",
        ),
    ),
    Standard(
        body="ISA",
        code="ISA 330",
        title="The Auditor's Responses to the Assessed Risks",
        usage=(
            "composite risk page",
            "engagement dashboard memo",
        ),
    ),
    Standard(
        body="ISA",
        code="ISA 450",
        title="Evaluation of Misstatements Identified During the Audit",
        usage=(
            "uncorrected misstatements memo (primary)",
            "statistical sampling — names the auditor's evaluation of misstatements as a later step",
        ),
    ),
    Standard(
        body="ISA",
        code="ISA 500",
        title="Audit Evidence",
        usage=(
            "AP, payroll, revenue, AR, fixed asset and inventory testing",
            "three-way match",
            "bank reconciliation",
            "data quality pre-flight",
            "tool page disclaimers",
        ),
    ),
    Standard(
        body="ISA",
        code="ISA 501",
        title="Audit Evidence — Specific Considerations for Selected Items",
        usage=("statistical sampling — names inventory count attendance as a separate procedure the auditor performs",),
    ),
    Standard(
        body="ISA",
        code="ISA 505",
        title="External Confirmations",
        usage=(
            "bank reconciliation — named as a separate procedure, not what the tool does",
            "statistical sampling — names confirmation as a procedure the auditor performs on selected receivables",
        ),
    ),
    Standard(
        body="ISA",
        code="ISA 520",
        title="Analytical Procedures",
        usage=(
            "TB diagnostics",
            "multi-period comparison",
            "flux and analytical expectations memos",
            "accrual completeness memo",
        ),
    ),
    Standard(body="ISA", code="ISA 530", title="Audit Sampling", usage=("sampling engine + memo (primary)",)),
    Standard(
        body="ISA",
        code="ISA 540",
        title="Auditing Accounting Estimates and Related Disclosures",
        usage=(
            "AR aging",
            "fixed asset testing",
            "inventory testing",
        ),
        edition="ISA 540 (Revised)",
    ),
    Standard(
        body="ISA",
        code="ISA 570",
        title="Going Concern",
        usage=(
            "going concern indicators and PDF section",
            "cash flow projector (a projection the auditor may weigh in the going concern evaluation)",
        ),
        edition="ISA 570 (Revised 2024)",
        revision_note="Applies to periods beginning on or after 15 December 2026. For periods beginning before 15 December 2026, the earlier versions apply.",
    ),
    Standard(
        body="ISA",
        code="ISA 580",
        title="Written Representations",
        usage=("statistical sampling — names written representations as a later step the auditor performs",),
    ),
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
        usage=("disclosure boundary notes",),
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
        usage=(
            "TB diagnostics — lease indicators",
            "fixed asset testing — lease indicator",
        ),
    ),
    Standard(
        body="ASC",
        code="ASC 326",
        title="Financial Instruments — Credit Losses",
        usage=("AR aging — allowance tests",),
    ),
    # Sprint 813 (item 7): memo PDF citations.
    Standard(
        body="ASC",
        code="ASC 205",
        title="Presentation of Financial Statements",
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
        title="Contingencies",
        usage=("TB diagnostics",),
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
    Standard(
        body="IFRS",
        code="IFRS 16",
        title="Leases",
        usage=(
            "TB diagnostics — lease indicators",
            "fixed asset testing — lease indicator",
        ),
    ),
    Standard(
        body="IAS",
        code="IAS 1",
        title="Presentation of Financial Statements",
        usage=(
            "financial statement generator — disclosure framing",
            "ratio engine — equity-basis disclosure (unclosed current-period earnings)",
        ),
        revision_note="Replaced by IFRS 18 for periods beginning on or after 1 January 2027.",
    ),
    Standard(body="IAS", code="IAS 2", title="Inventories", usage=("inventory testing memo",)),
    Standard(
        body="IFRS",
        code="IFRS 18",
        title="Presentation and Disclosure in Financial Statements",
        usage=("named where IAS 1 is cited, as the standard that replaces it",),
        revision_note="Applies to periods beginning on or after 1 January 2027.",
    ),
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
        title="Financial Instruments",
        usage=("AR aging — allowance tests",),
    ),
    # ── AICPA / AU-C ─────────────────────────────────────────
    Standard(
        body="AICPA",
        code="AU-C 265",
        title="Communicating Internal Control Related Matters Identified in an Audit",
        usage=(
            "Boundary reference for reports — what Paciolus does NOT classify",
            "anomaly summary disclaimer",
            "SoD page and guide disclaimer, paired with ISA 265",
        ),
    ),
    Standard(
        body="AICPA",
        code="AU-C 450",
        title="Evaluation of Misstatements Identified During the Audit",
        usage=("uncorrected misstatements memo (primary)",),
    ),
    # Sprint 825 (S3/S6): cited without a table number for the evaluation rules —
    # basic precision with zero misstatements, and separate overstatement /
    # understatement upper limits that are not netted.
    Standard(
        body="AICPA",
        code="AICPA Audit Sampling Guide",
        title="Audit Guide: Audit Sampling",
        edition="AICPA Audit Sampling Guide (2019 edition, values unchanged in 2023)",
        usage=(
            "statistical sampling — reliability and expansion factors (`shared/audit_figure_registry.py`), basic precision, separate over/understatement limits",
        ),
    ),
    # Sprint 813 (item 7): memo PDF citations. AU-C 320 and 330 surfaced only once
    # the scanner learned the "AU-C § 330" spelling the memos use.
    Standard(
        body="AICPA",
        code="AU-C 320",
        title="Materiality in Planning and Performing an Audit",
        usage=("uncorrected misstatements memo",),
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
        usage=(
            "TB diagnostics (ratios, population profile, expense categories, accruals)",
            "flux and analytical expectations memos",
            "anomaly summary report",
        ),
    ),
    Standard(
        body="AICPA",
        code="AU-C 570",
        title="The Auditor's Consideration of an Entity's Ability to Continue as a Going Concern",
        usage=(
            "going concern section of the diagnostic PDF",
            "cash flow projector",
        ),
    ),
    # ── IRS / Tax / Forms ────────────────────────────────────
    Standard(
        body="IRS",
        code="IRC §6041",
        title="Information at source",
        usage=("1099 vendor threshold review tool",),
    ),
    Standard(
        body="IRS",
        code="IRC §6041A",
        title="Returns regarding payments of remuneration for services and direct sales",
        usage=("1099 vendor threshold review tool",),
    ),
    Standard(body="IRS", code="IRC §6051", title="Receipts for employees", usage=("W-2 reconciliation tool",)),
    # Sprint 826 (W1/W2): cited in the W-2 tool's catch-up findings and notices.
    Standard(
        body="IRS",
        code="IRC §223",
        title="Health savings accounts",
        usage=("W-2 reconciliation tool — HSA limit and age-55 catch-up",),
    ),
    Standard(
        body="IRS",
        code="IRC §414(v)",
        title="Catch-up contributions for individuals age 50 or over",
        usage=("W-2 reconciliation tool — 401(k) and SIMPLE IRA catch-up",),
    ),
    Standard(
        body="IRS",
        code="IRC §408(p)",
        title="Simple retirement accounts",
        usage=("W-2 reconciliation tool — SIMPLE IRA deferral limit",),
    ),
    Standard(
        body="IRS",
        code="IRC §4973",
        title="Tax on excess contributions to certain tax-favored accounts and annuities",
        usage=("W-2 reconciliation tool — HSA excess-contribution message",),
    ),
    Standard(body="IRS", code="Pub 946", title="How To Depreciate Property", usage=("depreciation calculator",)),
    Standard(
        body="IRS",
        code="Pub 969",
        title="Health Savings Accounts and Other Tax-Favored Health Plans",
        usage=("W-2 reconciliation tool — age-55 HSA catch-up",),
    ),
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
        title="Reconciliation of Income (Loss) per Books With Income per Return",
        usage=("book-to-tax reconciliation tool",),
    ),
    Standard(
        body="IRS",
        code="Form 1120 Schedule M-3",
        title="Net Income (Loss) Reconciliation for Corporations With Total Assets of $10 Million or More",
        usage=("book-to-tax reconciliation tool",),
    ),
    # ── Frameworks / Other ───────────────────────────────────
    Standard(
        body="COSO",
        code="COSO 2013",
        title="Internal Control — Integrated Framework",
        usage=("segregation of duties tool (Principle 10)",),
    ),
    Standard(
        body="ACFE",
        code="ACFE 2026",
        title="Occupational Fraud 2026: A Report to the Nations",
        usage=(
            "AP testing — invoices without a PO",
            "payroll testing — duplicate employee names",
        ),
    ),
    Standard(
        body="Nigrini",
        code="Nigrini 2012",
        title="Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection",
        usage=("Benford MAD conformity bands: JE, payroll and revenue testing, population profile",),
    ),
    Standard(
        body="Statistics",
        code="Iglewicz & Hoaglin 1993",
        title="How to Detect and Handle Outliers",
        usage=("JE testing T8 — month-end concentration compared with the client's own months",),
    ),
    # ── Methodology catalog (frontend/src/content/methodology-sources.ts) ──
    Standard(
        body="ASC",
        code="ASC 850",
        title="Related Party Disclosures",
        usage=(
            "TB diagnostics — related-party account flag",
            "follow-up procedures",
        ),
    ),
    Standard(
        body="IRS",
        code="IRC §3101",
        title="Rate of tax",
        usage=("W-2 reconciliation tool",),
    ),
    Standard(
        body="IRS",
        code="IRC §3121",
        title="Definitions",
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
        title="Additional contributions for individuals 55 or older",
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
        title="Return required in the case of payments to attorneys",
        usage=("1099 vendor threshold review tool — 1099-MISC attorney gross proceeds",),
    ),
    Standard(
        body="US Code",
        code="5 U.S.C. §6103",
        title="Holidays",
        usage=("JE testing T19 — holiday posting calendar",),
    ),
    # ── Authoritative References tables ───────────────────────
    # The framework citations the memos print. shared/authoritative_language/*.yml lists only codes;
    # titles, editions and status come from here. Sprint 1120 checked the titles against the issuing
    # bodies or a reputable secondary source (pre-launch order 45 report).
    Standard(
        body="ASC",
        code="ASC 205-40",
        title="Presentation of Financial Statements — Going Concern",
        usage=(
            "TB diagnostics — going concern follow-up",
            "follow-up procedures",
        ),
    ),
    Standard(
        body="ASC",
        code="ASC 220-10",
        title="Income Statement — Reporting Comprehensive Income — Overall",
        usage=("expense category memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 275-10",
        title="Risks and Uncertainties — Overall",
        usage=(
            "TB diagnostics — concentration follow-up",
            "follow-up procedures",
        ),
    ),
    Standard(
        body="ASC",
        code="ASC 305-10",
        title="Cash and Cash Equivalents — Overall",
        usage=("bank reconciliation memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 310-10",
        title="Receivables — Overall",
        usage=("AR aging memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 326-20",
        title="Financial Instruments — Credit Losses — Measured at Amortized Cost",
        usage=("AR aging memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 330-10",
        title="Inventory — Overall",
        usage=("inventory memo",),
    ),
    Standard(
        body="ASC",
        code="ASC 360-10",
        title="Property, Plant, and Equipment — Overall",
        usage=("fixed asset memo",),
    ),
    Standard(
        body="ASC",
        code="ASC 405-20",
        title="Liabilities — Extinguishments of Liabilities",
        usage=("AP testing memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 450-20",
        title="Contingencies — Loss Contingencies",
        usage=("accrual completeness memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 606-10-25",
        title="Revenue from Contracts with Customers — Recognition",
        usage=("revenue memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 606-10-32",
        title="Revenue from Contracts with Customers — Measurement",
        usage=("revenue memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 710-10",
        title="Compensation — General — Overall",
        usage=("payroll memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 830-10",
        title="Foreign Currency Matters — Overall",
        usage=("currency memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 830-30",
        title="Foreign Currency Matters — Translation of Financial Statements",
        usage=("currency memo (Authoritative References)",),
    ),
    Standard(
        body="ASC",
        code="ASC 842-20",
        title="Leases — Lessee",
        usage=("fixed asset memo (Authoritative References)",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 33",
        title="Accounting and Financial Reporting for Nonexchange Transactions",
        usage=("revenue memo, GASB (Authoritative References)",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 34",
        title="Basic Financial Statements — and Management's Discussion and Analysis — for State and Local Governments",
        usage=("fixed asset memo, GASB (Authoritative References)",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 62",
        title="Codification of Accounting and Financial Reporting Guidance Contained in Pre-November 30, 1989 FASB and AICPA Pronouncements",
        usage=("inventory, accrual completeness and currency memos, GASB — each names the topic it is cited for",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 65",
        title="Items Previously Reported as Assets and Liabilities",
        usage=("revenue memo, GASB (Authoritative References)",),
    ),
    Standard(
        body="GASB",
        code="GASB Statement No. 101",
        title="Compensated Absences",
        usage=("payroll memo, GASB (Authoritative References)",),
        revision_note="Applies to fiscal years beginning after 15 December 2023.",
    ),
    Standard(
        body="AICPA",
        code="AU-C 530",
        title="Audit Sampling",
        usage=("statistical sampling",),
    ),
)

# Codes that must not be cited as current, with what replaced them. test_citation_consistency.py
# fails when one appears on a page, in a memo or in a document customers read.
SUPERSEDED: Final[dict[str, str]] = {
    "GASB Statement No. 16": "GASB Statement No. 101, for fiscal years beginning after 15 December 2023",
    "Pub 1220": "The IRS retired the FIRE system it specifies in 2026; information returns are filed through IRIS",
}

# Standards a tool's outputs name without the tool's procedure being governed by them, each with the
# reason. The governing ones are the tool's `standards` in tools_registry.py. A memo that cites a
# standard in neither place fails test_citation_consistency.py. A topic covers its subtopics.
NAMED_BY_TOOL: Final[dict[str, dict[str, str]]] = {
    "trial_balance": {
        "ISA 330": "engagement dashboard: responses to the risks the results may bear on",
        "AS 2401": "round amounts are among the journal entry characteristics it lists",
        "ISA 240": "engagement dashboard threads: fraud risk is the auditor's assessment",
        "ISA 500": "the pre-flight checks bear on the reliability of client-prepared information",
        "ASC 205": "follow-up to going concern indicators (205-40)",
        "ASC 275": "follow-up to a concentration finding",
        "ASC 850": "related-party account flag",
        "ASC 842": "lease account checks and rent accrual",
        "IFRS 16": "lease account checks",
        "ASC 450": "legal accrual (450-20)",
        "ASC 606": "deferred revenue note in the accrual memo",
        "ASC 220": "expense categories are income statement presentation",
        "GASB Statement No. 62": "loss contingencies in the accrual memo, GASB framework",
        "ASC 505": "basis of equity in the ratios",
        "IAS 1": "basis of equity in the ratios; going concern paragraphs",
        "IAS 8": "going concern paragraphs from 2027",
        "IFRS 18": "named where IAS 1 is cited, as the standard that replaces it",
        "Nigrini 2012": "Benford conformity bands in the population profile",
    },
    "bank_reconciliation": {
        "ISA 505": "confirming balances with the bank, a separate procedure",
        "AS 2310": "confirming balances with the bank, a separate procedure",
        "ISA 240": "the auditor considers fraud risk for returned items and paired transfers",
        "ASC 305": "cash is the balance reconciled",
    },
    "ap_testing": {"ASC 405": "a payment settles the recorded liability (405-20)"},
    "ar_aging": {
        "ASC 310": "receivables are the balance tested",
        "ISA 520": "the DSO comparison is an analytical procedure",
    },
    "payroll_testing": {
        "ASC 710": "compensation is the expense tested",
        "GASB Statement No. 101": "compensated absences are part of the compensation tested, GASB framework",
    },
    "revenue_testing": {
        "ISA 520": "the comparison with the prior period is an analytical procedure",
        "ASC 275": "follow-up to a concentration finding",
        "ASC 205": "follow-up to a concentration finding (205-40)",
        "GASB Statement No. 33": "nonexchange revenue, GASB framework",
        "GASB Statement No. 65": "revenue reported as deferred inflows, GASB framework",
    },
    "fixed_asset_testing": {"GASB Statement No. 34": "capital asset reporting and depreciation, GASB framework"},
    "inventory_testing": {"GASB Statement No. 62": "inventory, GASB framework"},
    "statistical_sampling": {
        "ISA 320": "performance materiality, from which tolerable misstatement is drawn",
        "ISA 450": "the auditor accumulates and evaluates misstatements afterwards",
        "ISA 501": "attending the inventory count is a separate procedure",
        "ISA 505": "confirming selected receivables is a separate procedure",
        "ISA 580": "written representations are a separate, later procedure",
        "ASC 330": "what the auditor checks on a selected inventory item",
        "IAS 2": "what the auditor checks on a selected inventory item",
        "ASC 606": "what the auditor checks on a selected revenue item",
        "IFRS 15": "what the auditor checks on a selected revenue item",
    },
    "currency_rates": {"GASB Statement No. 62": "foreign currency transactions, GASB framework"},
    "journal_entry_testing": {
        "Iglewicz & Hoaglin 1993": "the modified z-score used for unusual amounts",
        "ISA 530": "the sample panel is a selection aid; sampling belongs to Statistical Sampling",
        "AS 2315": "the sample panel is a selection aid; sampling belongs to Statistical Sampling",
        "5 U.S.C. §6103": "the federal holidays in the holiday posting test",
    },
    "sod_checker": {"AS 2401": "management override through journal entries, the reason for one rule"},
    "w2_reconciliation": {
        "IRC §3101": "the Additional Medicare Tax rate and threshold",
        "IRC §3121": "the social security wage base",
        "IRC §402(g)": "elective deferral limit",
        "IRC §414(v)": "catch-up contribution limits",
        "IRC §408(p)": "SIMPLE IRA deferral limit",
        "IRC §223": "HSA contribution limit",
        "Pub 969": "states the age-55 HSA catch-up",
        "IRC §4973": "excise tax on an excess HSA contribution",
    },
    "form_1099": {
        "IRC §6045(f)": "payments to attorneys",
        "IRC §6049": "interest payments",
        "IRC §6050N": "royalty payments",
    },
    "cash_flow_projector": {"ASC 230": "what the forecast is not: a statement of cash flows"},
}

# Named only to say what no tool does: Paciolus does not classify control deficiencies.
NAMED_BY_EVERY_TOOL: Final[frozenset[str]] = frozenset({"ISA 265", "AU-C 265", "AS 1305"})


def may_cite(tool_standards: tuple[str, ...], slug: str) -> frozenset[str]:
    """Codes a tool's outputs may name: its registry tuple, NAMED_BY_TOOL, and the boundary codes."""
    return frozenset(tool_standards) | frozenset(NAMED_BY_TOOL.get(slug, {})) | NAMED_BY_EVERY_TOOL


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
