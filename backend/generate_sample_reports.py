"""
Generate Sample PDF Reports for All Paciolus Tools
===================================================
Creates realistic fictional data and produces PDFs for every memo generator.

Usage: python generate_sample_reports.py
Output: ../sample-reports/*.pdf
"""

import os
import sys

# Ensure backend is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sample-reports")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Shared fictional company metadata
CLIENT = "Example Company, Inc."
PERIOD = "FY 2025 (January 1 – December 31, 2025)"
PREPARED = "Preparer Name (sample)"
REVIEWED = "Reviewer Name (sample)"
WP_DATE = "2026-02-15"
ERP_NOTE = "Exported from the example company's accounting system on Jan 15, 2026"


def save_pdf(name: str, pdf_bytes: bytes) -> None:
    path = os.path.join(OUTPUT_DIR, name)
    with open(path, "wb") as f:
        f.write(pdf_bytes)
    print(f"  [OK] {name} ({len(pdf_bytes):,} bytes)")


# Shared cross-reference numbers for inter-report consistency
# Generated once and reused wherever reports cross-reference each other.
_SHARED_REFS: dict[str, str] = {}


# ─────────────────────────────────────────────────────────────────────
# 1. TRIAL BALANCE DIAGNOSTIC REPORT
# ─────────────────────────────────────────────────────────────────────
def gen_tb_diagnostic() -> None:
    from pdf import generate_audit_report

    audit_result = {
        "status": "success",
        "balanced": True,
        "total_debits": 12_847_392.50,
        "total_credits": 12_847_392.50,
        "difference": 0.00,
        "row_count": 247,
        "materiality_threshold": 50_000.00,
        "materiality_source": "entered",
        "materiality_basis": {"amount": 50_000.00, "purpose": "test_threshold", "origin": "entered"},
        "material_count": 3,
        "immaterial_count": 5,
        "risk_summary": {
            "total_anomalies": 8,
            # Severity counts of the eight items below (not material/immaterial counts).
            "high_severity": 3,
            "medium_severity": 1,
            "low_severity": 4,
            "anomaly_types": {
                "abnormal_balance": 2,
                "suspense_account": 1,
                "concentration_risk": 3,
                "rounding_anomaly": 2,
            },
        },
        "abnormal_balances": [
            {
                "account": "Accounts Receivable — Trade",
                "type": "Asset",
                "issue": "Credit balance of $23,400 — expected debit for trade receivable",
                "amount": -23_400.00,
                "debit": 0.00,
                "credit": 23_400.00,
                "materiality": "immaterial",
                "category": "Current Assets",
                "confidence": 0.92,
                "anomaly_type": "abnormal_balance",
                "severity": "medium",
            },
            {
                "account": "Suspense — Clearing Account",
                "type": "Other",
                "issue": "Suspense account with uncleared balance at period end",
                "amount": 67_850.00,
                "debit": 67_850.00,
                "credit": 0.00,
                "materiality": "material",
                "category": "Other",
                "confidence": 0.98,
                "anomaly_type": "suspense_account",
                "severity": "high",
            },
            {
                "account": "Revenue — Consulting Services",
                "type": "Revenue",
                "issue": "Single account represents 62% of total revenue — concentration risk",
                "amount": 4_250_000.00,
                "debit": 0.00,
                "credit": 4_250_000.00,
                "materiality": "material",
                "category": "Revenue",
                "confidence": 0.88,
                "anomaly_type": "concentration_risk",
                "severity": "high",
            },
            {
                "account": "Office Supplies",
                "type": "Expense",
                "issue": "Multiple round-number transactions ($5,000.00 exactly) — 8 occurrences",
                "amount": 40_000.00,
                "debit": 40_000.00,
                "credit": 0.00,
                "materiality": "immaterial",
                "category": "Operating Expenses",
                "confidence": 0.75,
                "anomaly_type": "rounding_anomaly",
                "severity": "low",
                "transaction_count": 8,
                "per_transaction_amount": 5_000.00,
            },
            {
                "account": "Prepaid Insurance",
                "type": "Asset",
                "issue": "Credit balance of $1,200 — expected debit for prepaid",
                "amount": -1_200.00,
                "debit": 0.00,
                "credit": 1_200.00,
                "materiality": "immaterial",
                "category": "Current Assets",
                "confidence": 0.90,
                "anomaly_type": "abnormal_balance",
                "severity": "low",
            },
            {
                "account": "Cost of Goods Sold",
                "type": "Expense",
                "issue": "Account represents 45% of total expenses — concentration risk",
                "amount": 2_890_000.00,
                "debit": 2_890_000.00,
                "credit": 0.00,
                "materiality": "material",
                "category": "Cost of Goods Sold",
                "confidence": 0.82,
                "anomaly_type": "concentration_risk",
                "severity": "high",
            },
            {
                "account": "Advertising Expense",
                "type": "Expense",
                "issue": "Round-dollar amount ($100,000.00) — estimate or manipulation indicator",
                "amount": 100_000.00,
                "debit": 100_000.00,
                "credit": 0.00,
                "materiality": "immaterial",
                "category": "Operating Expenses",
                "confidence": 0.70,
                "anomaly_type": "rounding_anomaly",
                "severity": "low",
            },
            {
                "account": "Intercompany Receivable",
                "type": "Asset",
                "issue": "Single counterparty concentration — 100% of intercompany balance",
                "amount": 325_000.00,
                "debit": 325_000.00,
                "credit": 0.00,
                "materiality": "immaterial",
                "category": "Current Assets",
                "confidence": 0.85,
                "anomaly_type": "concentration_risk",
                "severity": "low",
                # Change 6: Cross-reference to currency memo
                "cross_reference_note": (
                    "Note: Unconverted intercompany balances were also identified in the "
                    "Multi-Currency Conversion memo (Ref: MCY-2026-0215-042). These items "
                    "may relate to the same counterparty. Cross-reference recommended."
                ),
            },
        ],
        # Change 5: Category totals for Population Composition table
        "category_totals": {
            "total_assets": 4_892_000.00,
            "current_assets": 3_217_000.00,
            "inventory": 456_000.00,
            "total_liabilities": 3_180_392.50,
            "current_liabilities": 1_890_000.00,
            "total_equity": 2_524_000.00,
            "total_revenue": 6_850_000.00,
            "cost_of_goods_sold": 2_890_000.00,
            "total_expenses": 5_401_000.00,
        },
        "population_profile": {
            "account_count": 247,
            "section_density": [
                {"section_label": "Current Assets", "account_count": 42, "section_balance": 3_217_000.00},
                {"section_label": "Non-Current Assets", "account_count": 18, "section_balance": 1_675_000.00},
                {"section_label": "Current Liabilities", "account_count": 35, "section_balance": 1_890_000.00},
                {"section_label": "Non-Current Liabilities", "account_count": 12, "section_balance": 1_290_392.50},
                {"section_label": "Equity", "account_count": 8, "section_balance": 2_524_000.00},
                {"section_label": "Revenue", "account_count": 22, "section_balance": 6_850_000.00},
                {"section_label": "Cost of Sales", "account_count": 15, "section_balance": 2_890_000.00},
                {"section_label": "Operating Expenses", "account_count": 85, "section_balance": 2_511_000.00},
                {"section_label": "Other Income/Expense", "account_count": 10, "section_balance": 289_000.00},
            ],
        },
    }

    pdf = generate_audit_report(
        audit_result,
        "example_company_tb_fy2025.csv",
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
    )
    save_pdf("01_trial_balance_diagnostic.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 2. FINANCIAL STATEMENTS
# ─────────────────────────────────────────────────────────────────────
def gen_financial_statements() -> None:
    from financial_statement_builder import (
        CashFlowLineItem,
        CashFlowSection,
        CashFlowStatement,
        FinancialStatements,
        StatementLineItem,
    )
    from pdf import generate_financial_statements_pdf

    bs = [
        StatementLineItem("ASSETS", 0, indent_level=0),
        StatementLineItem("Current Assets", 0, indent_level=0),
        StatementLineItem("Cash and Cash Equivalents", 1_245_000.00, indent_level=1, lead_sheet_ref="A"),
        StatementLineItem("Accounts Receivable", 892_000.00, indent_level=1, lead_sheet_ref="B"),
        StatementLineItem("Inventory", 456_000.00, indent_level=1, lead_sheet_ref="C"),
        StatementLineItem("Prepaid Expenses", 78_000.00, indent_level=1, lead_sheet_ref="D"),
        StatementLineItem("Total Current Assets", 2_671_000.00, is_subtotal=True),
        StatementLineItem("Non-Current Assets", 0, indent_level=0),
        StatementLineItem("Property, Plant & Equipment", 3_420_000.00, indent_level=1, lead_sheet_ref="E"),
        StatementLineItem("Accumulated Depreciation", -1_180_000.00, indent_level=1, lead_sheet_ref="E"),
        StatementLineItem("Intangible Assets", 250_000.00, indent_level=1, lead_sheet_ref="F"),
        StatementLineItem("Total Non-Current Assets", 2_490_000.00, is_subtotal=True),
        StatementLineItem("TOTAL ASSETS", 5_161_000.00, is_total=True),
        StatementLineItem("LIABILITIES AND EQUITY", 0, indent_level=0),
        StatementLineItem("Current Liabilities", 0, indent_level=0),
        StatementLineItem("Accounts Payable", 634_000.00, indent_level=1, lead_sheet_ref="G"),
        StatementLineItem("Accrued Expenses", 289_000.00, indent_level=1, lead_sheet_ref="H"),
        StatementLineItem("Current Portion of Long-Term Debt", 120_000.00, indent_level=1, lead_sheet_ref="I"),
        StatementLineItem("Total Current Liabilities", 1_043_000.00, is_subtotal=True),
        StatementLineItem("Non-Current Liabilities", 0, indent_level=0),
        StatementLineItem("Long-Term Debt", 1_500_000.00, indent_level=1, lead_sheet_ref="J"),
        StatementLineItem("Deferred Tax Liability", 98_000.00, indent_level=1, lead_sheet_ref="K"),
        StatementLineItem("Total Non-Current Liabilities", 1_598_000.00, is_subtotal=True),
        StatementLineItem("TOTAL LIABILITIES", 2_641_000.00, is_total=True),
        StatementLineItem("Equity", 0, indent_level=0),
        StatementLineItem("Common Stock", 500_000.00, indent_level=1, lead_sheet_ref="L"),
        StatementLineItem("Retained Earnings", 2_020_000.00, indent_level=1, lead_sheet_ref="M"),
        StatementLineItem("TOTAL EQUITY", 2_520_000.00, is_total=True),
        StatementLineItem("TOTAL LIABILITIES AND EQUITY", 5_161_000.00, is_total=True),
    ]

    inc = [
        StatementLineItem("Revenue", 6_850_000.00, indent_level=1, lead_sheet_ref="N"),
        StatementLineItem("Cost of Goods Sold", 2_890_000.00, indent_level=1, lead_sheet_ref="O"),
        StatementLineItem("GROSS PROFIT", 3_960_000.00, is_subtotal=True),
        StatementLineItem("Salaries & Wages", 1_420_000.00, indent_level=1),
        StatementLineItem("Rent Expense", 360_000.00, indent_level=1),
        StatementLineItem("Depreciation Expense", 285_000.00, indent_level=1),
        StatementLineItem("Marketing & Advertising", 195_000.00, indent_level=1),
        StatementLineItem("Insurance Expense", 72_000.00, indent_level=1),
        StatementLineItem("Office & Supplies", 48_000.00, indent_level=1),
        StatementLineItem("Utilities", 36_000.00, indent_level=1),
        StatementLineItem("Professional Fees", 84_000.00, indent_level=1),
        StatementLineItem("TOTAL OPERATING EXPENSES", 2_500_000.00, is_subtotal=True),
        StatementLineItem("OPERATING INCOME", 1_460_000.00, is_subtotal=True),
        StatementLineItem("Interest Expense", 92_000.00, indent_level=1),
        StatementLineItem("Other Income", 15_000.00, indent_level=1),
        StatementLineItem("INCOME BEFORE TAX", 1_383_000.00, is_subtotal=True),
        StatementLineItem("Income Tax Expense", 345_750.00, indent_level=1),
        StatementLineItem("NET INCOME", 1_037_250.00, is_total=True),
    ]

    cf = CashFlowStatement(
        operating=CashFlowSection(
            label="Cash Flows from Operating Activities",
            items=[
                CashFlowLineItem("Net Income", 1_037_250.00),
                CashFlowLineItem("Depreciation & Amortization", 285_000.00),
                CashFlowLineItem("Increase in Accounts Receivable", -142_000.00),
                CashFlowLineItem("Decrease in Inventory", 38_000.00),
                CashFlowLineItem("Increase in Accounts Payable", 67_000.00),
                CashFlowLineItem("Increase in Accrued Expenses", 23_000.00),
            ],
            subtotal=1_308_250.00,
        ),
        investing=CashFlowSection(
            label="Cash Flows from Investing Activities",
            items=[
                CashFlowLineItem("Purchase of Equipment", -420_000.00),
                CashFlowLineItem("Purchase of Intangible Assets", -50_000.00),
            ],
            subtotal=-470_000.00,
        ),
        financing=CashFlowSection(
            label="Cash Flows from Financing Activities",
            items=[
                CashFlowLineItem("Repayment of Long-Term Debt", -120_000.00),
                CashFlowLineItem("Dividends Paid", -250_000.00),
            ],
            subtotal=-370_000.00,
        ),
        net_change=468_250.00,
        beginning_cash=776_750.00,
        ending_cash=1_245_000.00,
        is_reconciled=True,
        has_prior_period=True,
    )

    statements = FinancialStatements(
        balance_sheet=bs,
        income_statement=inc,
        total_assets=5_161_000.00,
        total_liabilities=2_641_000.00,
        total_equity=2_520_000.00,
        is_balanced=True,
        balance_difference=0.00,
        total_revenue=6_850_000.00,
        gross_profit=3_960_000.00,
        operating_income=1_460_000.00,
        net_income=1_037_250.00,
        depreciation_amount=285_000.00,
        interest_expense=92_000.00,
        cash_flow_statement=cf,
        entity_name=CLIENT,
        period_end="December 31, 2025",
    )

    pdf = generate_financial_statements_pdf(
        statements,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
    )
    save_pdf("02_financial_statements.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# Helper: Standard testing result dict
# ─────────────────────────────────────────────────────────────────────
def _make_testing_result(
    total_entries: int,
    tests: list[dict],
    score: float,
    risk_tier: str,
    top_findings: list | None = None,
    benford_result: dict | None = None,
    column_detection: dict | None = None,
    completeness_score: float = 94.2,
    null_fields: int = 12,
    amount_parse_errors: int = 3,
) -> dict:
    total_flagged = sum(t["entries_flagged"] for t in tests)
    high = sum(1 for t in tests if t["severity"] == "high" and t["entries_flagged"] > 0)
    medium = sum(1 for t in tests if t["severity"] == "medium" and t["entries_flagged"] > 0)
    low = sum(1 for t in tests if t["severity"] == "low" and t["entries_flagged"] > 0)

    result = {
        "composite_score": {
            "score": score,
            "risk_tier": risk_tier,
            "total_entries": total_entries,
            "tests_run": len(tests),
            "total_flagged": total_flagged,
            "flag_rate": total_flagged / total_entries if total_entries else 0,
            "flags_by_severity": {
                "high": sum(t["entries_flagged"] for t in tests if t["severity"] == "high"),
                "medium": sum(t["entries_flagged"] for t in tests if t["severity"] == "medium"),
                "low": sum(t["entries_flagged"] for t in tests if t["severity"] == "low"),
            },
            "top_findings": top_findings or [],
        },
        "data_quality": {
            "completeness_score": completeness_score,
            "null_fields": null_fields,
            "date_parse_errors": 0,
            "amount_parse_errors": amount_parse_errors,
        },
        "test_results": tests,
        "column_detection": column_detection or {"overall_confidence": 0.92},
    }
    if benford_result:
        result["benford_result"] = benford_result
    return result


def _test(
    name: str,
    key: str,
    tier: str,
    flagged: int,
    rate: float,
    severity: str,
    status: str = "warning",
    flagged_entries: list | None = None,
) -> dict:
    result = {
        "test_name": name,
        "test_key": key,
        "test_tier": tier,
        "status": "passed" if flagged == 0 else status,
        "entries_flagged": flagged,
        "flag_rate": rate,
        "severity": severity,
        "description": "",
    }
    if flagged_entries is not None:
        result["flagged_entries"] = flagged_entries
    return result


# ─────────────────────────────────────────────────────────────────────
# 3. JOURNAL ENTRY TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_je_testing() -> None:
    from je_testing_memo_generator import generate_je_testing_memo

    # Sample flagged entries for high-severity tests (BUG-02 fix)
    unbalanced_flagged = [
        {
            "entry": {
                "entry_id": "JE-2025-0847",
                "entry_date": "2025-03-15",
                "account": "4100 — Revenue",
                "debit": 125000.00,
                "credit": 124999.50,
                "description": "Q1 revenue accrual adjustment",
            },
            "details": {"difference": 0.50},
        },
        {
            "entry": {
                "entry_id": "JE-2025-1203",
                "entry_date": "2025-06-30",
                "account": "5200 — COGS",
                "debit": 87432.00,
                "credit": 87430.00,
                "description": "Inventory write-down reclassification",
            },
            "details": {"difference": 2.00},
        },
        {
            "entry": {
                "entry_id": "JE-2025-1891",
                "entry_date": "2025-11-28",
                "account": "6300 — Consulting",
                "debit": 45000.00,
                "credit": 44850.00,
                "description": "Year-end consulting accrual",
            },
            "details": {"difference": 150.00},
        },
    ]
    holiday_flagged = [
        {
            "entry": {
                "entry_id": "JE-2025-1756",
                "entry_date": "2025-11-27",
                "account": "5100 — Salaries",
                "debit": 34200.00,
                "credit": 0,
                "description": "Payroll correction",
                "posted_by": "M. Chen",
            },
            "details": {"holiday": "Thanksgiving Day"},
        },
        {
            "entry": {
                "entry_id": "JE-2025-1757",
                "entry_date": "2025-11-27",
                "account": "2100 — AP",
                "debit": 0,
                "credit": 12500.00,
                "description": "Vendor payment reversal",
                "posted_by": "M. Chen",
            },
            "details": {"holiday": "Thanksgiving Day"},
        },
        {
            "entry": {
                "entry_id": "JE-2025-1923",
                "entry_date": "2025-12-25",
                "account": "4100 — Revenue",
                "debit": 0,
                "credit": 78900.00,
                "description": "Revenue recognition adjustment",
                "posted_by": "S. Patel",
            },
            "details": {"holiday": "Christmas Day"},
        },
        {
            "entry": {
                "entry_id": "JE-2025-1924",
                "entry_date": "2025-12-25",
                "account": "1200 — AR",
                "debit": 78900.00,
                "credit": 0,
                "description": "AR reclassification",
                "posted_by": "S. Patel",
            },
            "details": {"holiday": "Christmas Day"},
        },
    ]

    tests = [
        _test(
            "Unbalanced Entries",
            "unbalanced_entries",
            "structural",
            3,
            0.002,
            "high",
            flagged_entries=unbalanced_flagged,
        ),
        _test("Missing Fields", "missing_fields", "structural", 12, 0.008, "medium"),
        _test("Duplicate Entries", "duplicate_entries", "structural", 7, 0.005, "medium"),
        _test("Round Dollar Amounts", "round_dollar_amounts", "statistical", 45, 0.030, "low"),
        _test("Unusual Amounts", "unusual_amounts", "statistical", 8, 0.005, "medium"),
        _test("Benford's Law", "benford_law", "statistical", 0, 0.000, "low"),
        _test("Weekend Postings", "weekend_postings", "structural", 23, 0.015, "low"),
        _test("Month-End Clustering", "month_end_clustering", "statistical", 156, 0.104, "medium"),
        _test("Holiday Postings", "holiday_postings", "advanced", 4, 0.003, "high", flagged_entries=holiday_flagged),
    ]

    benford = {
        "passed_prechecks": True,
        "eligible_count": 1_420,
        "mad": 0.00412,
        "conformity_level": "close_conformity",
        "expected_distribution": {
            "1": 0.30103,
            "2": 0.17609,
            "3": 0.12494,
            "4": 0.09691,
            "5": 0.07918,
            "6": 0.06695,
            "7": 0.05799,
            "8": 0.05115,
            "9": 0.04576,
        },
        "actual_distribution": {
            "1": 0.2985,
            "2": 0.1792,
            "3": 0.1248,
            "4": 0.0978,
            "5": 0.0801,
            "6": 0.0672,
            "7": 0.0589,
            "8": 0.0518,
            "9": 0.0417,
        },
        "deviation_by_digit": {
            "1": -0.00253,
            "2": 0.00311,
            "3": -0.00014,
            "4": 0.00089,
            "5": 0.00092,
            "6": 0.00025,
            "7": 0.00091,
            "8": 0.00065,
            "9": -0.00406,
        },
    }

    result = _make_testing_result(
        total_entries=1_500,
        tests=tests,
        score=18.4,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "journal_entry_testing",
                "test_key": "unbalanced_entries",
                "text": ("3 unbalanced journal entries detected — debits do not equal credits"),
            },
            {
                "tool": "journal_entry_testing",
                "test_key": "holiday_postings",
                "text": ("4 journal entries posted on US federal holidays (Thanksgiving, Christmas)"),
            },
            {
                "tool": "journal_entry_testing",
                "test_key": "month_end_clustering",
                "text": ("156 entries clustered in last 3 days of month (10.4% flag rate)"),
            },
            {
                "tool": "journal_entry_testing",
                "test_key": "missing_fields",
                "text": ("12 entries with missing critical fields (account or date)"),
            },
        ],
        benford_result=benford,
        completeness_score=96.8,
        column_detection={"overall_confidence": 0.95},
        null_fields=8,
        amount_parse_errors=2,
    )

    pdf = generate_je_testing_memo(
        result,
        "example_company_gl_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="General Ledger Detail — FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("03_journal_entry_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 4. AP PAYMENT TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_ap_testing() -> None:
    from ap_testing_memo_generator import generate_ap_testing_memo

    # Flagged entries for high-severity tests
    dup_flagged = [
        {
            "entry": {
                "vendor_name": "Apex Office Solutions",
                "invoice_number": "INV-8834",
                "payment_date": "2025-03-15",
                "amount": 7100,
                "check_number": "10234",
            },
            "details": {"payment_1_date": "2025-03-15", "payment_2_date": "2025-03-22"},
        },
        {
            "entry": {
                "vendor_name": "Apex Office Solutions",
                "invoice_number": "INV-8834",
                "payment_date": "2025-03-22",
                "amount": 7100,
                "check_number": "10291",
            },
            "details": {"payment_1_date": "2025-03-15", "payment_2_date": "2025-03-22"},
        },
    ]

    prepay_flagged = [
        {
            "entry": {
                "vendor_name": "Lakeside Catering",
                "invoice_number": "LC-2201",
                "invoice_date": "2025-06-10",
                "payment_date": "2025-05-28",
                "amount": 4500,
            },
            "details": {"days_early": 13},
        },
        {
            "entry": {
                "vendor_name": "QuickShip Logistics",
                "invoice_number": "QS-0477",
                "invoice_date": "2025-08-01",
                "payment_date": "2025-07-15",
                "amount": 12800,
            },
            "details": {"days_early": 17},
        },
        {
            "entry": {
                "vendor_name": "DataCore Systems",
                "invoice_number": "DC-9910",
                "invoice_date": "2025-11-05",
                "payment_date": "2025-10-22",
                "amount": 3200,
            },
            "details": {"days_early": 14},
        },
    ]

    reuse_flagged = [
        {
            "entry": {"invoice_number": "INV-5500"},
            "details": {
                "vendor_1_name": "Metro Supplies",
                "vendor_1_amount": 2340,
                "vendor_1_date": "2025-04-12",
                "vendor_2_name": "Metro Supply Co.",
                "vendor_2_amount": 2340,
                "vendor_2_date": "2025-07-19",
            },
        },
    ]

    threshold_flagged = [
        {
            "entry": {"vendor_name": "Apex Office Solutions", "payment_date": "2025-09-30", "amount": 9950},
            "details": {"threshold_amount": 10000, "amount_below_threshold": 50},
        },
        {
            "entry": {"vendor_name": "Apex Office Solutions", "payment_date": "2025-09-30", "amount": 9875},
            "details": {"threshold_amount": 10000, "amount_below_threshold": 125},
        },
        {
            "entry": {"vendor_name": "DataCore Systems", "payment_date": "2025-06-15", "amount": 9990},
            "details": {"threshold_amount": 10000, "amount_below_threshold": 10},
        },
        {
            "entry": {"vendor_name": "Lakeside Catering", "payment_date": "2025-12-20", "amount": 9800},
            "details": {"threshold_amount": 10000, "amount_below_threshold": 200},
        },
        {
            "entry": {"vendor_name": "QuickShip Logistics", "payment_date": "2025-12-20", "amount": 9925},
            "details": {"threshold_amount": 10000, "amount_below_threshold": 75},
        },
    ]

    vendor_var_flagged = [
        {
            "entry": {},
            "details": {
                "name_a": "Metro Supplies",
                "name_b": "Metro Supply Co.",
                "similarity": 0.91,
                "total_paid_a": 48200,
                "total_paid_b": 22100,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "Metro Supply Co.",
                "name_b": "Metro Supplies",
                "similarity": 0.91,
                "total_paid_a": 22100,
                "total_paid_b": 48200,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "Apex Office Solutions",
                "name_b": "Apex Office Soln.",
                "similarity": 0.87,
                "total_paid_a": 61500,
                "total_paid_b": 5400,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "Apex Office Soln.",
                "name_b": "Apex Office Solutions",
                "similarity": 0.87,
                "total_paid_a": 5400,
                "total_paid_b": 61500,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "DataCore Systems",
                "name_b": "Data Core Sys",
                "similarity": 0.82,
                "total_paid_a": 34600,
                "total_paid_b": 8900,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "Data Core Sys",
                "name_b": "DataCore Systems",
                "similarity": 0.82,
                "total_paid_a": 8900,
                "total_paid_b": 34600,
            },
        },
        {
            "entry": {},
            "details": {
                "name_a": "QuickShip Logistics",
                "name_b": "Quick Ship Log.",
                "similarity": 0.79,
                "total_paid_a": 29300,
                "total_paid_b": 3100,
            },
        },
    ]

    tests = [
        _test(
            "Exact Duplicate Payments",
            "exact_duplicate_payments",
            "structural",
            2,
            0.003,
            "high",
            flagged_entries=dup_flagged,
        ),
        _test("Missing Critical Fields", "missing_critical_fields", "structural", 5, 0.007, "medium"),
        _test("Check Number Gaps", "check_number_gaps", "structural", 8, 0.011, "low"),
        _test("Round Dollar Amounts", "round_dollar_amounts", "statistical", 34, 0.048, "low"),
        _test(
            "Payment Before Invoice",
            "payment_before_invoice",
            "structural",
            3,
            0.004,
            "high",
            flagged_entries=prepay_flagged,
        ),
        _test("Fuzzy Duplicate Payments", "fuzzy_duplicate_payments", "statistical", 6, 0.008, "medium"),
        _test(
            "Invoice Number Reuse",
            "invoice_number_reuse",
            "structural",
            1,
            0.001,
            "high",
            flagged_entries=reuse_flagged,
        ),
        _test("Unusual Payment Amounts", "unusual_payment_amounts", "statistical", 4, 0.006, "medium"),
        _test("Weekend Payments", "weekend_payments", "structural", 11, 0.015, "low"),
        _test("High-Frequency Vendors", "high_frequency_vendors", "statistical", 2, 0.003, "medium"),
        _test(
            "Vendor Name Variations",
            "vendor_name_variations",
            "statistical",
            7,
            0.010,
            "medium",
            flagged_entries=vendor_var_flagged,
        ),
        _test(
            "Just-Below-Threshold",
            "just_below_threshold",
            "advanced",
            5,
            0.007,
            "high",
            flagged_entries=threshold_flagged,
        ),
        _test("Suspicious Descriptions", "suspicious_descriptions", "advanced", 3, 0.004, "medium"),
    ]

    result = _make_testing_result(
        total_entries=710,
        tests=tests,
        score=24.7,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "ap_testing",
                "test_key": "exact_duplicate_payments",
                "text": ("2 exact duplicate payments totaling $14,200 to vendor 'Apex Office Solutions'"),
            },
            {
                "tool": "ap_testing",
                "test_key": "payment_before_invoice",
                "text": ("3 payments processed before invoice date — potential prepayment fraud"),
            },
            {
                "tool": "ap_testing",
                "test_key": "invoice_number_reuse",
                "text": ("1 invoice number reused across vendors 'Metro Supplies' and 'Metro Supply Co.'"),
            },
            {
                "tool": "ap_testing",
                "test_key": "just_below_threshold",
                "text": ("5 payments just below $10,000 approval threshold on same dates"),
            },
        ],
        completeness_score=91.5,
        column_detection={"overall_confidence": 0.88},
        null_fields=18,
        amount_parse_errors=5,
    )
    result["dpo_data"] = {
        "dpo": 80.1,
        "ap_balance": 634000,
        "cogs": 2890000,
    }

    pdf = generate_ap_testing_memo(
        result,
        "example_company_ap_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="AP Payment Register — FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("04_ap_payment_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 5. PAYROLL TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_payroll_testing() -> None:
    from payroll_testing_memo_generator import generate_payroll_testing_memo
    from services.audit.payroll_testing.analysis import SHARED_ACCOUNT_RULE

    # Flagged entries for HIGH severity tests (BUG-02: detail tables)
    pr_t1_flagged = [
        {
            "entry": {
                "employee_id": "EMP-1102",
                "employee_name": "Sarah Blake",
                "department": "Marketing",
                "pay_date": "2025-10-15",
                "gross_pay": 4850.00,
                "term_date": None,
                "bank_account": "",
            },
            "severity": "high",
            "issue": "Employee ID 'EMP-1102' has 2 different names",
            "details": {"names": ["michael torres", "sarah blake"], "entry_count": 24},
        },
    ]
    pr_t4_flagged = [
        {
            "entry": {
                "employee_id": "EMP-4421",
                "employee_name": "Robert Nguyen",
                "department": "Operations",
                "pay_date": "2025-12-15",
                "gross_pay": 4200.00,
                "term_date": "2025-11-22",
                "bank_account": "",
            },
            "severity": "high",
            "issue": "Payment 23 days after termination (2025-11-22)",
            "details": {"days_after": 23, "term_date": "2025-11-22"},
        },
        {
            "entry": {
                "employee_id": "EMP-4421",
                "employee_name": "Robert Nguyen",
                "department": "Operations",
                "pay_date": "2025-12-31",
                "gross_pay": 4200.00,
                "term_date": "2025-11-22",
                "bank_account": "",
            },
            "severity": "high",
            "issue": "Payment 39 days after termination (2025-11-22)",
            "details": {"days_after": 39, "term_date": "2025-11-22"},
        },
    ]
    pr_t9_flagged = [
        {
            "entry": {
                "employee_id": "EMP-3187",
                "employee_name": "Vacant",
                "department": "",
                "pay_date": "2025-01-15",
                "gross_pay": 3750.00,
                "term_date": None,
                "bank_account": "",
            },
            "severity": "high",
            "issue": "Ghost indicators: No department assignment; Single pay entry in period; Pay entries only in first/last month of period",
            "details": {
                "indicators": [
                    "No department assignment",
                    "Single pay entry in period",
                    "Pay entries only in first/last month of period",
                ],
                "indicator_count": 3,
                "employee_key": "emp-3187",
                "entry_count": 1,
            },
        },
    ]
    pr_t10_flagged = [
        {
            "entry": {
                "employee_id": "EMP-2901",
                "employee_name": "Lisa Chen",
                "department": "Finance",
                "pay_date": "2025-06-15",
                "gross_pay": 5100.00,
                "term_date": None,
                "bank_account": "****7743",
            },
            "severity": "high",
            "issue": "Bank account shared by 2 employees",
            "details": {
                "match_type": "bank_account",
                "account_masked": "****7743",
                "account_group": "B1",
                "employee_count": 2,
            },
        },
        {
            "entry": {
                "employee_id": "EMP-5512",
                "employee_name": "David Chen",
                "department": "Engineering",
                "pay_date": "2025-06-15",
                "gross_pay": 6300.00,
                "term_date": None,
                "bank_account": "****7743",
            },
            "severity": "high",
            "issue": "Bank account shared by 2 employees",
            "details": {
                "match_type": "bank_account",
                "account_masked": "****7743",
                "account_group": "B1",
                "employee_count": 2,
            },
        },
    ]

    tests = [
        _test("Duplicate Employee IDs", "PR-T1", "structural", 1, 0.002, "high", flagged_entries=pr_t1_flagged),
        _test("Missing Critical Fields", "PR-T2", "structural", 8, 0.015, "medium"),
        _test("Round Salary Amounts", "PR-T3", "statistical", 22, 0.042, "low"),
        _test("Pay After Termination", "PR-T4", "structural", 2, 0.004, "high", flagged_entries=pr_t4_flagged),
        _test("Check Number Gaps", "PR-T5", "structural", 5, 0.010, "low"),
        _test("Unusual Pay Amounts", "PR-T6", "statistical", 6, 0.012, "medium"),
        _test("Pay Frequency Anomalies", "PR-T7", "statistical", 3, 0.006, "medium"),
        _test("Benford's Law — Gross Pay", "PR-T8", "statistical", 0, 0.000, "low"),
        _test("Ghost Employee Indicators", "PR-T9", "advanced", 1, 0.002, "high", flagged_entries=pr_t9_flagged),
        {
            **_test("Duplicate Bank Accounts", "PR-T10", "advanced", 2, 0.004, "high", flagged_entries=pr_t10_flagged),
            # Sprint 1037: the shared account is listed once; each flag names its group.
            "shared_account_groups": [
                {
                    "group_id": "B1",
                    "match_type": "bank_account",
                    "account_masked": "****7743",
                    "employees": ["david chen", "lisa chen"],
                    "employee_count": 2,
                    "flagged_rows": 2,
                    "rule": SHARED_ACCOUNT_RULE,
                }
            ],
        },
        _test("Duplicate Tax IDs", "PR-T11", "advanced", 0, 0.000, "low"),
    ]

    # Override Benford description to include MAD score (IMPROVEMENT-03)
    for t in tests:
        if t["test_key"] == "PR-T8":
            t["description"] = "First-digit distribution analysis (MAD=0.0042, close_conformity, \u03c7\u00b2=4.81)"

    result = _make_testing_result(
        total_entries=520,
        tests=tests,
        score=28.3,
        risk_tier="elevated",
        top_findings=[
            {
                "tool": "payroll_testing",
                "test_key": "PR-T4",
                "employee": "EMP-4421 (Robert Nguyen)",
                "issue": "2 payments totaling $8,400.00 after termination date (2025-11-22)",
            },
            {
                "tool": "payroll_testing",
                "test_key": "PR-T9",
                "employee": "EMP-3187 (Vacant \u2014 No Department)",
                "issue": "Ghost employee indicators: no department, single entry, boundary month",
            },
            {
                "tool": "payroll_testing",
                "test_key": "PR-T10",
                "employee": "EMP-2901 / EMP-5512",
                "issue": "Shared bank account ending in 7743",
            },
            {
                "tool": "payroll_testing",
                "test_key": "PR-T1",
                "employee": "EMP-1102 (Sarah Blake)",
                "issue": "Duplicate employee ID mapped to different name in Q3 vs Q4",
            },
        ],
        completeness_score=89.3,
        column_detection={"overall_confidence": 0.86},
        null_fields=24,
        amount_parse_errors=1,
    )

    # Enrichment data (IMPROVEMENT-01, 02, 04)
    result["payroll_register_total"] = 1_387_450.00
    result["gl_salaries_wages"] = 1_420_000.00
    result["department_summary"] = [
        {"department": "Engineering", "employee_count": 42, "total_gross_pay": 498_200.00, "pct_of_total": 35.9},
        {"department": "Operations", "employee_count": 35, "total_gross_pay": 374_400.00, "pct_of_total": 27.0},
        {"department": "Finance", "employee_count": 18, "total_gross_pay": 221_100.00, "pct_of_total": 15.9},
        {"department": "Marketing", "employee_count": 15, "total_gross_pay": 180_250.00, "pct_of_total": 13.0},
        {"department": "HR", "employee_count": 8, "total_gross_pay": 96_000.00, "pct_of_total": 6.9},
        {
            "department": "No Department / Unassigned",
            "employee_count": 2,
            "total_gross_pay": 17_500.00,
            "pct_of_total": 1.3,
        },
    ]
    result["headcount_rollforward"] = {
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "beginning_headcount": 112,
        "new_hires": 14,
        "terminations": 8,
        "computed_ending": 118,
        "final_period_headcount": 117,
        "variance": 1,
    }
    result["column_detection"]["has_hire_dates"] = True
    result["column_detection"]["has_term_dates"] = True

    pdf = generate_payroll_testing_memo(
        result,
        "example_company_payroll_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Payroll Register \u2014 FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("05_payroll_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 6. REVENUE TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_revenue_testing() -> None:
    from revenue_testing_memo_generator import generate_revenue_testing_memo

    # Flagged entries for HIGH severity tests (IMPROVEMENT-01: detail tables)
    cutoff_flagged = [
        {
            "entry": {
                "date": "2025-12-31",
                "amount": -185000.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Example Enterprise Q4 license",
                "reference": "RV-2025-0812",
                "posted_by": "admin",
                "row_number": 801,
            },
            "severity": "high",
            "issue": "Revenue $185,000.00 near period end (2025-12-31)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-31",
                "period_end": "2025-12-31",
                "days_from_boundary": 0,
            },
        },
        {
            "entry": {
                "date": "2025-12-30",
                "amount": -142500.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Apex Corp annual renewal",
                "reference": "RV-2025-0808",
                "posted_by": "admin",
                "row_number": 798,
            },
            "severity": "high",
            "issue": "Revenue $142,500.00 near period end (2025-12-30)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-30",
                "period_end": "2025-12-31",
                "days_from_boundary": 1,
            },
        },
        {
            "entry": {
                "date": "2025-12-30",
                "amount": -98000.00,
                "account_name": "Service Revenue",
                "account_number": "4100",
                "description": "Year-end consulting engagement",
                "reference": "RV-2025-0809",
                "posted_by": "jsmith",
                "row_number": 799,
            },
            "severity": "high",
            "issue": "Revenue $98,000.00 near period end (2025-12-30)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-30",
                "period_end": "2025-12-31",
                "days_from_boundary": 1,
            },
        },
        {
            "entry": {
                "date": "2025-12-29",
                "amount": -76500.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Summit Industries implementation",
                "reference": "RV-2025-0805",
                "posted_by": "admin",
                "row_number": 795,
            },
            "severity": "high",
            "issue": "Revenue $76,500.00 near period end (2025-12-29)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-29",
                "period_end": "2025-12-31",
                "days_from_boundary": 2,
            },
        },
        {
            "entry": {
                "date": "2025-12-29",
                "amount": -62000.00,
                "account_name": "Service Revenue",
                "account_number": "4100",
                "description": "Northwind Q4 support",
                "reference": "RV-2025-0806",
                "posted_by": "jsmith",
                "row_number": 796,
            },
            "severity": "medium",
            "issue": "Revenue $62,000.00 near period end (2025-12-29)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-29",
                "period_end": "2025-12-31",
                "days_from_boundary": 2,
            },
        },
        {
            "entry": {
                "date": "2025-12-29",
                "amount": -45000.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "BlueStar license upgrade",
                "reference": "RV-2025-0807",
                "posted_by": "admin",
                "row_number": 797,
            },
            "severity": "medium",
            "issue": "Revenue $45,000.00 near period end (2025-12-29)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-29",
                "period_end": "2025-12-31",
                "days_from_boundary": 2,
            },
        },
        {
            "entry": {
                "date": "2025-12-29",
                "amount": -38500.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Cascade Partners onboarding",
                "reference": "RV-2025-0804",
                "posted_by": "admin",
                "row_number": 794,
            },
            "severity": "medium",
            "issue": "Revenue $38,500.00 near period end (2025-12-29)",
            "details": {
                "boundary_type": "period end",
                "entry_date": "2025-12-29",
                "period_end": "2025-12-31",
                "days_from_boundary": 2,
            },
        },
    ]
    recognition_flagged = [
        {
            "entry": {
                "date": "2025-11-15",
                "amount": -225000.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Platform deployment — implementation in progress",
                "reference": "RV-2025-0714",
                "posted_by": "admin",
                "row_number": 714,
            },
            "severity": "high",
            "issue": "Revenue recognized 45 days before obligation satisfaction date (2025-12-30) — risk indicator for premature recognition (ASC 606-10-25-30)",
            "details": {"delta_days": 45, "entry_date": "2025-11-15", "satisfaction_date": "2025-12-30"},
        },
        {
            "entry": {
                "date": "2025-10-01",
                "amount": -180000.00,
                "account_name": "Service Revenue",
                "account_number": "4100",
                "description": "Annual support contract — Q4 deliverables pending",
                "reference": "RV-2025-0648",
                "posted_by": "jsmith",
                "row_number": 648,
            },
            "severity": "high",
            "issue": "Revenue recognized 90 days before obligation satisfaction date (2025-12-31) — risk indicator for premature recognition (ASC 606-10-25-30)",
            "details": {"delta_days": 90, "entry_date": "2025-10-01", "satisfaction_date": "2025-12-31"},
        },
        {
            "entry": {
                "date": "2025-09-15",
                "amount": -95000.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Custom module — delivery Dec 2025",
                "reference": "RV-2025-0589",
                "posted_by": "admin",
                "row_number": 589,
            },
            "severity": "high",
            "issue": "Revenue recognized 107 days before obligation satisfaction date (2025-12-31) — risk indicator for premature recognition (ASC 606-10-25-30)",
            "details": {"delta_days": 107, "entry_date": "2025-09-15", "satisfaction_date": "2025-12-31"},
        },
        {
            "entry": {
                "date": "2025-12-01",
                "amount": -67000.00,
                "account_name": "Service Revenue",
                "account_number": "4100",
                "description": "Training program — sessions scheduled Jan 2026",
                "reference": "RV-2025-0762",
                "posted_by": "jsmith",
                "row_number": 762,
            },
            "severity": "high",
            "issue": "Revenue recognized 31 days before obligation satisfaction date (2026-01-01) — risk indicator for premature recognition (ASC 606-10-25-30)",
            "details": {"delta_days": 31, "entry_date": "2025-12-01", "satisfaction_date": "2026-01-01"},
        },
    ]
    sign_anomalies_flagged = [
        {
            "entry": {
                "date": "2025-06-30",
                "amount": 87500.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Revenue adjustment — reclass",
                "reference": "RV-2025-0392",
                "posted_by": "admin",
                "row_number": 392,
            },
            "severity": "high",
            "issue": "Debit balance in revenue: $87,500.00 — Product Revenue",
            "details": {"amount": 87500.00, "account": "Product Revenue"},
        },
        {
            "entry": {
                "date": "2025-09-15",
                "amount": 23000.00,
                "account_name": "Service Revenue",
                "account_number": "4100",
                "description": "Reversal — client credit",
                "reference": "RV-2025-0594",
                "posted_by": "jsmith",
                "row_number": 594,
            },
            "severity": "medium",
            "issue": "Debit balance in revenue: $23,000.00 — Service Revenue",
            "details": {"amount": 23000.00, "account": "Service Revenue"},
        },
    ]
    concentration_flagged = [
        {
            "entry": {
                "date": "2025-12-15",
                "amount": -2603000.00,
                "account_name": "Product Revenue",
                "account_number": "4000",
                "description": "Example Enterprise — master agreement",
                "reference": "RV-2025-0788",
                "posted_by": "admin",
                "row_number": 788,
            },
            "severity": "high",
            "issue": "Account 'example enterprise' represents 38.0% of total revenue ($2,603,000.00/$6,850,000.00)",
            "details": {
                "account": "example enterprise",
                "account_total": 2_603_000.00,
                "total_revenue": 6_850_000.00,
                "concentration_pct": 0.38,
            },
        },
    ]

    tests = [
        _test("Large Manual Entries", "large_manual_entries", "structural", 4, 0.005, "medium"),
        _test(
            "Year-End Concentration",
            "year_end_concentration",
            "structural",
            18,
            0.022,
            "medium",
            flagged_entries=[
                {
                    "entry": {
                        "date": f"2025-12-{25 + i}",
                        "amount": -(120000.0 + i * 15000),
                        "account_name": "Product Revenue",
                        "reference": f"RV-2025-08{i:02d}",
                        "posted_by": "admin",
                        "row_number": 780 + i,
                    },
                    "severity": "medium",
                    "issue": f"Revenue entry in last 7 days: ${120000 + i * 15000:,.2f}",
                    "details": {
                        "concentration_pct": 0.32,
                        "last_week_revenue": 2_192_000.00,
                        "total_revenue": 6_850_000.00,
                    },
                }
                for i in range(18)
            ],
        ),
        _test("Round Amounts", "round_revenue_amounts", "structural", 28, 0.034, "low"),
        _test(
            "Sign Anomalies", "sign_anomalies", "structural", 2, 0.002, "high", flagged_entries=sign_anomalies_flagged
        ),
        _test("Unclassified Entries", "unclassified_entries", "structural", 6, 0.007, "medium"),
        _test("Z-Score Outliers", "zscore_outliers", "statistical", 5, 0.006, "medium"),
        _test("Revenue Trend Variance", "trend_variance", "statistical", 3, 0.004, "medium"),
        _test(
            "Concentration Risk",
            "concentration_risk",
            "statistical",
            1,
            0.001,
            "high",
            flagged_entries=concentration_flagged,
        ),
        _test("Cut-Off Risk", "cutoff_risk", "statistical", 7, 0.009, "high", flagged_entries=cutoff_flagged),
        _test("Benford's Law", "benford_law", "statistical", 0, 0.000, "low"),
        _test("Duplicate Entries", "duplicate_entries", "advanced", 3, 0.004, "medium"),
        _test(
            "Contra-Revenue Anomalies",
            "contra_revenue_anomalies",
            "advanced",
            2,
            0.002,
            "medium",
            flagged_entries=[
                {
                    "entry": {
                        "date": "2025-04-15",
                        "amount": 42000.00,
                        "account_name": "Sales Returns",
                        "reference": "RV-2025-0221",
                        "posted_by": "admin",
                        "row_number": 221,
                    },
                    "severity": "medium",
                    "issue": "Contra-revenue: $42,000.00",
                    "details": {"contra_pct": 0.013, "contra_total": 89_050.00, "gross_revenue": 6_850_000.00},
                },
                {
                    "entry": {
                        "date": "2025-08-22",
                        "amount": 47050.00,
                        "account_name": "Allowances",
                        "reference": "RV-2025-0498",
                        "posted_by": "jsmith",
                        "row_number": 498,
                    },
                    "severity": "medium",
                    "issue": "Contra-revenue: $47,050.00",
                    "details": {"contra_pct": 0.013, "contra_total": 89_050.00, "gross_revenue": 6_850_000.00},
                },
            ],
        ),
        _test(
            "Recognition Timing",
            "recognition_before_satisfaction",
            "contract",
            4,
            0.005,
            "high",
            flagged_entries=recognition_flagged,
        ),
        _test("Contract Obligation Linkage", "missing_obligation_linkage", "contract", 2, 0.002, "medium"),
        _test("Modification Treatment", "modification_treatment_mismatch", "contract", 1, 0.001, "medium"),
        _test("SSP Allocation", "allocation_inconsistency", "contract", 0, 0.000, "low"),
    ]

    # Override Benford description to include MAD score (IMPROVEMENT-02)
    for t in tests:
        if t["test_key"] == "benford_law":
            t["description"] = "First-digit distribution analysis (MAD=0.0038, close_conformity, \u03c7\u00b2=5.12)"

    result = _make_testing_result(
        total_entries=820,
        tests=tests,
        score=22.1,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "revenue_testing",
                "test_key": "cutoff_risk",
                "text": (
                    "Cut-Off Risk: 7 entries flagged (0.9%) \u2014 revenue recorded within 3 days of period end (aggregate value: $647,500)"
                ),
            },
            {
                "tool": "revenue_testing",
                "test_key": "recognition_before_satisfaction",
                "text": (
                    "Recognition Before Satisfaction: 4 entries flagged (0.5%) \u2014 ASC 606 performance obligation not satisfied (aggregate value: $567,000)"
                ),
            },
            {
                "tool": "revenue_testing",
                "test_key": "year_end_concentration",
                "text": (
                    "Year-End Concentration: 18 entries flagged (2.2%) \u2014 December revenue clustering (aggregate value: $2,192,000)"
                ),
            },
            {
                "tool": "revenue_testing",
                "test_key": "concentration_risk",
                "text": (
                    "Concentration Risk: 1 entry flagged (0.1%) \u2014 single customer represents 38% of total revenue (estimated revenue: $2,603,000 based on $6,850,000 total)"
                ),
            },
        ],
        completeness_score=97.1,
        column_detection={"overall_confidence": 0.94},
        null_fields=6,
        amount_parse_errors=0,
    )

    # Revenue enrichment data (IMPROVEMENT-03, IMPROVEMENT-04)
    result["total_revenue"] = 6_850_000.00
    # Sprint 884: |amount| of every entry tested — the base for the shares of flagged amounts
    result["amount_tested"] = 10_412_500.00
    result["contra_revenue_total"] = 89_050.00

    pdf = generate_revenue_testing_memo(
        result,
        "example_company_revenue_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Revenue Transaction Detail \u2014 FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("06_revenue_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 7. AR AGING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_ar_aging() -> None:
    from ar_aging_memo_generator import generate_ar_aging_memo
    from pdf import generate_reference_number

    # Generate and store AR aging reference for cross-report consistency
    _SHARED_REFS["ar_aging"] = generate_reference_number("ARA")

    tests = [
        _test("Sign Anomalies", "sign_anomalies", "structural", 3, 0.008, "medium"),
        _test("Missing Allowance", "missing_allowance", "structural", 0, 0.000, "low"),
        _test("Negative Aging Buckets", "negative_aging_buckets", "structural", 2, 0.005, "medium"),
        _test("Unreconciled Detail", "unreconciled_detail", "structural", 1, 0.003, "high"),
        _test("Aging Bucket Concentration", "aging_bucket_concentration", "statistical", 0, 0.000, "low"),
        _test("Past-Due Concentration", "past_due_concentration", "statistical", 4, 0.011, "medium"),
        _test("Allowance Adequacy Ratio", "allowance_adequacy_ratio", "statistical", 1, 0.003, "high"),
        _test("Customer Concentration", "customer_concentration", "statistical", 2, 0.005, "medium"),
        _test("DSO Trend Variance", "dso_trend_variance", "statistical", 1, 0.003, "medium"),
        _test("Roll-Forward Reconciliation", "roll_forward_reconciliation", "advanced", 0, 0.000, "low"),
        _test("Credit Limit Breaches", "credit_limit_breaches", "advanced", 3, 0.008, "high"),
    ]

    result = _make_testing_result(
        total_entries=375,
        tests=tests,
        score=19.8,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "ar_aging",
                "test_key": "allowance_adequacy",
                "text": ("Allowance-to-receivable ratio of 2.1% — below industry benchmark of 3-5%"),
            },
            {
                "tool": "ar_aging",
                "test_key": "credit_limit_breaches",
                "text": ("3 customers exceeding credit limits (totaling $142,000 over-limit)"),
            },
            {
                "tool": "ar_aging",
                "test_key": "unreconciled_detail",
                "text": ("TB-to-sub-ledger reconciling difference of $8,450"),
            },
            {
                "tool": "ar_aging",
                "test_key": "past_due_concentration",
                "text": ("4 past-due accounts representing 28% of receivables balance"),
            },
        ],
        completeness_score=92.7,
        column_detection={"overall_confidence": 0.90},
        null_fields=14,
        amount_parse_errors=2,
    )
    # AR results carry two column detections (TB and sub-ledger), not ``column_detection``.
    result.pop("column_detection", None)
    result["tb_column_detection"] = {"overall_confidence": 0.94}
    result["sl_column_detection"] = {"overall_confidence": 0.86}

    pdf = generate_ar_aging_memo(
        result,
        "example_company_ar_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Accounts Receivable Aging Schedule — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("07_ar_aging_analysis.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 8. FIXED ASSET TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_fixed_asset_testing() -> None:
    from fixed_asset_testing_memo_generator import generate_fixed_asset_testing_memo

    # Flagged entries for high-severity tests (BUG-03: detail tables)
    over_depr_flagged = [
        {
            "entry": {
                "asset_id": "FA-0142",
                "description": "HVAC System — Building A",
                "cost": 185000.00,
                "accumulated_depreciation": 212750.00,
                "acquisition_date": "2015-03-22",
                "useful_life": 15.0,
                "category": "Building Improvements",
                "net_book_value": -27750.00,
                "row_number": 42,
            },
            "test_name": "Over-Depreciation",
            "test_key": "over_depreciation",
            "test_tier": "structural",
            "severity": "high",
            "issue": "Depreciation exceeds cost by 15.0%",
            "confidence": 0.90,
            "details": {
                "cost": 185000.00,
                "accumulated_depreciation": 212750.00,
                "excess": 27750.00,
                "excess_pct": 0.15,
            },
        },
        {
            "entry": {
                "asset_id": "FA-0218",
                "description": "Warehouse Shelving Units",
                "cost": 42000.00,
                "accumulated_depreciation": 46620.00,
                "acquisition_date": "2017-08-10",
                "useful_life": 7.0,
                "category": "Equipment",
                "net_book_value": -4620.00,
                "row_number": 118,
            },
            "test_name": "Over-Depreciation",
            "test_key": "over_depreciation",
            "test_tier": "structural",
            "severity": "high",
            "issue": "Depreciation exceeds cost by 11.0%",
            "confidence": 0.90,
            "details": {"cost": 42000.00, "accumulated_depreciation": 46620.00, "excess": 4620.00, "excess_pct": 0.11},
        },
    ]

    duplicate_flagged = [
        {
            "entry": {
                "asset_id": "FA-0087",
                "description": "Dell Latitude 5540",
                "cost": 1250.00,
                "accumulated_depreciation": 625.00,
                "acquisition_date": "2023-06-15",
                "useful_life": 3.0,
                "category": "IT Equipment",
                "net_book_value": 625.00,
                "row_number": 87,
            },
            "test_name": "Duplicate Assets",
            "test_key": "duplicate_assets",
            "test_tier": "advanced",
            "severity": "high",
            "issue": "Potential duplicate: $1,250.00, 'dell latitude 5540', acquired 2023-06-15 (2 occurrences)",
            "confidence": 0.85,
            "details": {
                "duplicate_count": 2,
                "cost": 1250.00,
                "description": "dell latitude 5540",
                "acquisition_date": "2023-06-15",
            },
        },
        {
            "entry": {
                "asset_id": "FA-0088",
                "description": "Dell Latitude 5540",
                "cost": 1250.00,
                "accumulated_depreciation": 625.00,
                "acquisition_date": "2023-06-15",
                "useful_life": 3.0,
                "category": "IT Equipment",
                "net_book_value": 625.00,
                "row_number": 88,
            },
            "test_name": "Duplicate Assets",
            "test_key": "duplicate_assets",
            "test_tier": "advanced",
            "severity": "high",
            "issue": "Potential duplicate: $1,250.00, 'dell latitude 5540', acquired 2023-06-15 (2 occurrences)",
            "confidence": 0.85,
            "details": {
                "duplicate_count": 2,
                "cost": 1250.00,
                "description": "dell latitude 5540",
                "acquisition_date": "2023-06-15",
            },
        },
    ]

    negative_flagged = [
        {
            "entry": {
                "asset_id": "FA-0193",
                "description": "Server Rack — Data Center",
                "cost": -15400.00,
                "accumulated_depreciation": 0.00,
                "acquisition_date": "2024-01-18",
                "useful_life": 5.0,
                "category": "IT Equipment",
                "net_book_value": -15400.00,
                "row_number": 193,
            },
            "test_name": "Negative Values",
            "test_key": "negative_values",
            "test_tier": "structural",
            "severity": "high",
            "issue": "Negative cost: $-15,400.00",
            "confidence": 0.95,
            "details": {"cost": -15400.00, "accumulated_depreciation": 0.00},
        },
    ]

    tests = [
        _test("Fully Depreciated Still in Use", "fully_depreciated", "structural", 12, 0.048, "medium"),
        _test("Missing Required Fields", "missing_fields", "structural", 3, 0.012, "medium"),
        _test(
            "Negative Cost/Accum. Depr.",
            "negative_values",
            "structural",
            1,
            0.004,
            "high",
            flagged_entries=negative_flagged,
        ),
        _test(
            "Depreciation Exceeds Cost",
            "over_depreciation",
            "structural",
            2,
            0.008,
            "high",
            flagged_entries=over_depr_flagged,
        ),
        _test("Useful Life Outliers", "useful_life_outliers", "statistical", 5, 0.020, "medium"),
        _test("Cost Z-Score Outliers", "cost_zscore_outliers", "statistical", 3, 0.012, "medium"),
        _test("Asset Age Concentration", "age_concentration", "statistical", 0, 0.000, "low"),
        _test("Duplicate Assets", "duplicate_assets", "advanced", 2, 0.008, "high", flagged_entries=duplicate_flagged),
        _test("Residual Value Anomalies", "residual_value_anomalies", "advanced", 4, 0.016, "medium"),
        _test("Lease Asset Indicators", "lease_indicators", "advanced", 0, 0.000, "low"),
    ]

    # IMP-03: Aggregate cost of fully depreciated assets
    fully_depr_aggregate_cost = 187_500.00  # Sum of 12 fully depreciated assets' original costs

    result = _make_testing_result(
        total_entries=250,
        tests=tests,
        score=21.5,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "fixed_asset_testing",
                "test_key": "over_depreciation",
                "text": ("2 assets with accumulated depreciation exceeding original cost"),
            },
            {
                "tool": "fixed_asset_testing",
                "test_key": "fully_depreciated",
                "text": (
                    f"12 fully depreciated assets still in use — aggregate original cost ${fully_depr_aggregate_cost:,.2f} "
                    "(net book value: $0) — potential impairment indicator"
                ),
            },
            {
                "tool": "fixed_asset_testing",
                "test_key": "duplicate_assets",
                "text": ("2 potential duplicate assets ('Dell Latitude 5540' — same cost, same date)"),
            },
            {
                "tool": "fixed_asset_testing",
                "test_key": "negative_values",
                "text": ("1 asset with negative cost value (data entry error suspected)"),
            },
        ],
        completeness_score=93.6,
        column_detection={"overall_confidence": 0.91},
        null_fields=10,
        amount_parse_errors=1,
    )

    # Sprint 886: no roll-forward, depreciation-rate or category data — the engine
    # computes none of it, so the sample memo no longer shows sections a real run cannot.

    # Column detection with category
    result["column_detection"] = {
        "asset_id_column": "Asset ID",
        "cost_column": "Cost",
        "accumulated_depreciation_column": "Accum Depr",
        "category_column": "Asset Category",
        "overall_confidence": 0.95,
    }

    pdf = generate_fixed_asset_testing_memo(
        result,
        "example_company_fixed_assets_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Fixed Asset Register — FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("08_fixed_asset_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 9. INVENTORY TESTING MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_inventory_testing() -> None:
    from inventory_testing_memo_generator import generate_inventory_testing_memo

    tests = [
        _test("Missing Required Fields", "missing_fields", "structural", 7, 0.009, "medium"),
        _test("Negative Quantities/Costs", "negative_values", "structural", 2, 0.003, "high"),
        _test("Extended Value Mismatch", "value_mismatch", "structural", 4, 0.005, "medium"),
        _test("Unit Cost Z-Score Outliers", "cost_outliers", "statistical", 6, 0.008, "medium"),
        _test("Quantity Z-Score Outliers", "qty_outliers", "statistical", 3, 0.004, "medium"),
        _test("Slow-Moving Inventory", "slow_moving", "statistical", 89, 0.116, "medium"),
        _test("Category Concentration", "category_concentration", "statistical", 1, 0.001, "low"),
        _test("Duplicate Items", "duplicate_items", "advanced", 5, 0.007, "high"),
        _test("Zero-Value Items", "zero_value", "advanced", 14, 0.018, "low"),
    ]

    result = _make_testing_result(
        total_entries=768,
        tests=tests,
        score=15.2,
        risk_tier="moderate",
        top_findings=[  # Sprint 887: explicit tool/test identifiers (OUT-17)
            {
                "tool": "inventory_testing",
                "test_key": "slow_moving",
                "text": ("89 items with no movement in 180+ days — potential obsolescence ($234,500 value)"),
            },
            {
                "tool": "inventory_testing",
                "test_key": "duplicate_items",
                "text": ("5 potential duplicate items (identical description + unit cost)"),
            },
            {
                "tool": "inventory_testing",
                "test_key": "value_mismatch",
                "text": ("4 items where extended value ≠ quantity × unit cost"),
            },
            {
                "tool": "inventory_testing",
                "test_key": "zero_value_items",
                "text": ("14 items with zero recorded value but positive quantity on hand"),
            },
        ],
        completeness_score=88.4,
        column_detection={"overall_confidence": 0.85},
        null_fields=32,
        amount_parse_errors=7,
    )

    pdf = generate_inventory_testing_memo(
        result,
        "example_company_inventory_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Inventory Listing — FY2025 Export",
        source_context_note=ERP_NOTE,
    )
    save_pdf("09_inventory_testing.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 10. BANK RECONCILIATION MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_bank_rec() -> None:
    from bank_reconciliation_memo_generator import generate_bank_rec_memo

    # Outstanding deposit items (bank-only) with dates for aging
    outstanding_deposits = [
        {"date": "2025-12-31", "days_outstanding": 0, "description": "Wire transfer - Atlas Corp", "amount": 12500.00},
        {
            "date": "2025-12-30",
            "days_outstanding": 1,
            "description": "ACH deposit - Quarterly rebate",
            "amount": 3200.00,
        },
        {"date": "2025-12-29", "days_outstanding": 2, "description": "Check deposit #4521", "amount": 1850.00},
        {"date": "2025-12-28", "days_outstanding": 3, "description": "Wire - Pinnacle Partners", "amount": 4100.00},
        {
            "date": "2025-12-27",
            "days_outstanding": 4,
            "description": "ACH deposit - Insurance refund",
            "amount": 750.00,
        },
        {"date": "2025-12-24", "days_outstanding": 7, "description": "Check deposit #4519", "amount": 2300.00},
        {"date": "2025-12-22", "days_outstanding": 9, "description": "Wire - Example Sub LLC", "amount": 1450.00},
        {"date": "2025-12-20", "days_outstanding": 11, "description": "ACH deposit - Tenant rent", "amount": 3800.00},
        {"date": "2025-12-18", "days_outstanding": 13, "description": "Check deposit #4515", "amount": 920.00},
        {"date": "2025-12-15", "days_outstanding": 16, "description": "Wire - Consulting fee", "amount": 2700.00},
        {"date": "2025-12-12", "days_outstanding": 19, "description": "ACH deposit - Royalty pmt", "amount": 1600.00},
        {"date": "2025-12-10", "days_outstanding": 21, "description": "Check deposit #4510", "amount": 850.00},
        {
            "date": "2025-12-05",
            "days_outstanding": 26,
            "description": "Wire - Year-end bonus refund",
            "amount": 3100.00,
        },
        {"date": "2025-12-01", "days_outstanding": 30, "description": "ACH deposit - Service fee", "amount": 1950.00},
        {
            "date": "2025-11-25",
            "days_outstanding": 36,
            "description": "Check deposit #4501 - Overdue",
            "amount": 1200.00,
        },
        {"date": "2025-11-18", "days_outstanding": 43, "description": "Wire - Settlement proceeds", "amount": 2100.00},
        {"date": "2025-11-01", "days_outstanding": 60, "description": "ACH - Disputed refund", "amount": 800.00},
        {"date": "2025-10-15", "days_outstanding": 77, "description": "Check #4488 - Old deposit", "amount": 500.00},
    ]

    # Outstanding check items (ledger-only) with dates for aging
    outstanding_checks = [
        {
            "date": "2025-12-30",
            "days_outstanding": 1,
            "description": "Check #8901 - Office supplies",
            "amount": -1250.00,
        },
        {
            "date": "2025-12-28",
            "days_outstanding": 3,
            "description": "Check #8899 - Contractor pmt",
            "amount": -4500.00,
        },
        {"date": "2025-12-24", "days_outstanding": 7, "description": "Check #8895 - Utilities", "amount": -2100.00},
        {"date": "2025-12-20", "days_outstanding": 11, "description": "ACH pmt - Vendor A", "amount": -3400.00},
        {"date": "2025-12-15", "days_outstanding": 16, "description": "Check #8888 - Insurance", "amount": -5600.00},
        {"date": "2025-12-10", "days_outstanding": 21, "description": "ACH pmt - Payroll tax", "amount": -8200.00},
        {"date": "2025-12-01", "days_outstanding": 30, "description": "Check #8875 - Lease pmt", "amount": -3800.00},
        {"date": "2025-11-15", "days_outstanding": 46, "description": "Check #8860 - Legal fees", "amount": -2400.00},
        {"date": "2025-11-01", "days_outstanding": 60, "description": "Check #8845 - Equipment", "amount": -1900.00},
        {"date": "2025-09-15", "days_outstanding": 107, "description": "Check #8790 - Old vendor", "amount": -3200.00},
        {"date": "2025-08-20", "days_outstanding": 133, "description": "Check #8755 - Stale pmt", "amount": -1570.00},
        {"date": "2025-07-01", "days_outstanding": 183, "description": "Check #8700 - Uncashed", "amount": -1000.00},
    ]

    # 8 test results for methodology table
    test_results = [
        {
            "test_name": "Exact Match Reconciliation",
            "test_key": "exact_match",
            "test_tier": "structural",
            "entries_flagged": 0,
            "flag_rate": 0.0,
            "severity": "low",
        },
        {
            "test_name": "Bank-Only Items",
            "test_key": "bank_only_items",
            "test_tier": "structural",
            "entries_flagged": 18,
            "flag_rate": 0.048,
            "severity": "medium",
        },
        {
            "test_name": "Ledger-Only Items",
            "test_key": "ledger_only_items",
            "test_tier": "structural",
            "entries_flagged": 12,
            "flag_rate": 0.032,
            "severity": "medium",
        },
        {
            "test_name": "Stale Deposits (>10 days)",
            "test_key": "stale_deposits",
            "test_tier": "structural",
            "entries_flagged": 11,
            "flag_rate": 0.030,
            "severity": "high",
        },
        {
            "test_name": "Stale Checks (>90 days)",
            "test_key": "stale_checks",
            "test_tier": "structural",
            "entries_flagged": 3,
            "flag_rate": 0.008,
            "severity": "medium",
        },
        {
            "test_name": "NSF / Returned Items",
            "test_key": "nsf_items",
            "test_tier": "advanced",
            "entries_flagged": 0,
            "flag_rate": 0.0,
            "severity": "low",
        },
        {
            "test_name": "Interbank Transfers",
            "test_key": "interbank_transfers",
            "test_tier": "advanced",
            "entries_flagged": 0,
            "flag_rate": 0.0,
            "severity": "low",
        },
        {
            "test_name": "High Value (>Materiality)",
            "test_key": "high_value_transactions",
            "test_tier": "statistical",
            "entries_flagged": 0,
            "flag_rate": 0.0,
            "severity": "low",
        },
    ]

    # rec_tests (engine output format) — mirrors test_results for the 5 engine tests
    rec_tests = [
        {
            "test_name": "Stale Deposits (>10 days)",
            "test_key": "stale_deposits",
            "flagged_count": 11,
            "severity": "high",
            "flagged_items": [
                {
                    "test_name": "Stale Deposits",
                    "description": "Deposit outstanding 11 days",
                    "amount": 3800.00,
                    "date": "2025-12-20",
                    "severity": "medium",
                    "details": {"age_days": 11},
                },
                {
                    "test_name": "Stale Deposits",
                    "description": "Deposit outstanding 77 days",
                    "amount": 500.00,
                    "date": "2025-10-15",
                    "severity": "high",
                    "details": {"age_days": 77},
                },
            ],
        },
        {
            "test_name": "Stale Checks (>90 days)",
            "test_key": "stale_checks",
            "flagged_count": 3,
            "severity": "medium",
            "flagged_items": [
                {
                    "test_name": "Stale Checks",
                    "description": "Check outstanding 107 days",
                    "amount": -3200.00,
                    "date": "2025-09-15",
                    "severity": "medium",
                    "details": {"age_days": 107},
                },
                {
                    "test_name": "Stale Checks",
                    "description": "Check outstanding 133 days",
                    "amount": -1570.00,
                    "date": "2025-08-20",
                    "severity": "medium",
                    "details": {"age_days": 133},
                },
                {
                    "test_name": "Stale Checks",
                    "description": "Check outstanding 183 days",
                    "amount": -1000.00,
                    "date": "2025-07-01",
                    "severity": "medium",
                    "details": {"age_days": 183},
                },
            ],
        },
        {"test_name": "NSF / Returned Items", "flagged_count": 0, "severity": "low", "flagged_items": []},
        {"test_name": "Interbank Transfers", "flagged_count": 0, "severity": "low", "flagged_items": []},
        {"test_name": "High Value (>Materiality)", "flagged_count": 0, "severity": "low", "flagged_items": []},
    ]

    # Composite risk score
    # Reconciling difference present (+15), outstanding > 20 (+8), stale deposits (+6),
    # stale checks (+4) = 33 => ELEVATED
    composite_score = {
        "score": 33.0,
        "risk_tier": "elevated",
        "total_flagged": 44,
        "flag_rate": 0.118,
        "flags_by_severity": {"high": 4, "medium": 37, "low": 3},
        "tests_run": len(rec_tests),
        "total_entries": 372,
        "top_findings": [
            "Stale Deposits (>10 days): 11 items flagged",
            "Stale Checks (>90 days): 3 items flagged",
        ],
    }

    # Sprint 886 (OUT-10): the engine's own aging shape (``outstanding_aging``)
    # and the thresholds it applied — the memo no longer reads the old
    # ``aging_summary`` / ``outstanding_deposits`` lists, which no run produces.
    outstanding_aging = [
        {
            "category": "bank_only",
            # Counted from the outstanding_deposits list above.
            "total_count": 18,
            "over_10_days": 11,
            "over_30_days": 4,
            "oldest_item_days": 77,
            "oldest_item_date": "2025-10-15",
            "oldest_item_amount": 500.00,
        },
        {
            "category": "ledger_only",
            # Counted from the outstanding_checks list above.
            "total_count": 12,
            "over_10_days": 9,
            "over_30_days": 5,
            "oldest_item_days": 183,
            "oldest_item_date": "2025-07-01",
            "oldest_item_amount": -1000.00,
        },
    ]
    active_thresholds = {
        "materiality": 50_000.00,
        "performance_materiality": 37_500.00,
        "amount_tolerance": 0.01,
        "date_tolerance_days": 3,
        "materiality_source": "caller",
        "threshold_sources": {"materiality": "caller", "performance_materiality": "caller"},
    }

    rec_result = {
        "summary": {
            "matched_count": 342,
            "bank_only_count": 18,
            "ledger_only_count": 12,
            "matched_amount": 4_782_340.00,
            "bank_only_amount": 45_670.00,
            "ledger_only_amount": 38_920.00,
            # Sprint 969 (A-01): signed, as the engine computes them — the 12
            # outstanding checks are payments (negative), so ledger activity is
            # 4,782,340 - 38,920 and the difference is 45,670 + 38,920.
            "reconciling_difference": 84_590.00,
            "total_bank": 4_828_010.00,
            "total_ledger": 4_743_420.00,
            # Unmatched items split by sign, for the ending-balance bridge: the
            # 18 bank-only items are credits not yet in the books, the 12
            # ledger-only items are outstanding checks.
            "deposits_in_transit": 0.00,
            "outstanding_checks": -38_920.00,
            "bank_credits_not_in_books": 45_670.00,
            "bank_charges_not_in_books": 0.00,
        },
        "bank_column_detection": {"overall_confidence": 0.95},
        "ledger_column_detection": {"overall_confidence": 0.91},
        "data_quality": {
            "completeness_score": 95.4,
            "null_fields": 4,
            "date_parse_errors": 0,
            "amount_parse_errors": 1,
        },
        "column_detection": {"overall_confidence": 0.93},
        "test_results": test_results,
        "composite_score": composite_score,
        "rec_tests": rec_tests,
        "outstanding_aging": outstanding_aging,
        "active_thresholds": active_thresholds,
        "ending_balance_reconciliation": {
            # GL cash agrees to the sample balance sheet (1,245,000).
            # Bridge: 1,329,590 - 38,920 = 1,290,670 = 1,245,000 + 45,670 (reconciles).
            "bank_ending_balance": 1_329_590.00,
            "gl_ending_balance": 1_245_000.00,
        },
        "ar_cross_reference": {
            "ar_reconciling_difference": 8_450.00,
            "ar_reference": _SHARED_REFS.get("ar_aging", "ARA-2026-0316-789"),
        },
    }

    pdf = generate_bank_rec_memo(
        rec_result,
        "example_company_bank_rec_dec2025.csv",
        client_name=CLIENT,
        period_tested="December 2025",
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Bank Statement — December 2025",
        source_context_note="Statement from First National Bank, Acct #****7842",
    )
    save_pdf("10_bank_reconciliation.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 11. THREE-WAY MATCH MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_three_way_match() -> None:
    from three_way_match_memo_generator import generate_three_way_match_memo

    twm_result = {
        "summary": {
            "total_pos": 156,
            "total_invoices": 148,
            "total_receipts": 139,
            "full_match_count": 118,
            "partial_match_count": 21,
            "full_match_rate": 0.756,
            "partial_match_rate": 0.135,
            "material_variances_count": 7,
            "net_variance": 23_450.00,
            "risk_assessment": "medium",
            "total_po_amount": 1_842_000.00,
            "total_invoice_amount": 1_865_450.00,
            "total_receipt_amount": 1_831_200.00,
        },
        "variances": [
            {
                "field": "amount",
                "po_value": 45000.00,
                "invoice_value": 47500.00,
                "variance_amount": 2500.00,
                "severity": "high",
                "vendor": "Example Supply Co.",
                "po_number": "PO-2025-0812",
                "invoice_number": "INV-47832",
            },
            {
                "field": "amount",
                "po_value": 12000.00,
                "invoice_value": 13200.00,
                "variance_amount": 1200.00,
                "severity": "medium",
                "vendor": "Atlas Industrial",
                "po_number": "PO-2025-0834",
                "invoice_number": "INV-48201",
            },
            {
                "field": "amount",
                "po_value": 8500.00,
                "invoice_value": 9100.00,
                "variance_amount": 600.00,
                "severity": "medium",
                "vendor": "Pacific Materials Group",
                "po_number": "PO-2025-0819",
                "invoice_number": "INV-47956",
            },
            {
                "field": "amount",
                "po_value": 67000.00,
                "invoice_value": 72000.00,
                "variance_amount": 5000.00,
                "severity": "high",
                "vendor": "Consolidated Equipment Ltd.",
                "po_number": "PO-2025-0847",
                "invoice_number": "INV-48445",
            },
            {
                "field": "date",
                "po_value": "2025-10-15",
                "invoice_value": "2025-12-20",
                "variance_amount": 66,
                "severity": "high",
                "vendor": "Consolidated Equipment Ltd.",
                "po_number": "PO-2025-0847",
                "invoice_number": "INV-48445",
            },
            {
                "field": "amount",
                "po_value": 23000.00,
                "invoice_value": 24150.00,
                "variance_amount": 1150.00,
                "severity": "medium",
                "vendor": "Northern Components Inc.",
                "po_number": "PO-2025-0856",
                "invoice_number": "INV-48612",
            },
            {
                "field": "amount",
                "po_value": 5400.00,
                "invoice_value": 5800.00,
                "variance_amount": 400.00,
                "severity": "medium",
                "vendor": "Western Fabrication",
                "po_number": "PO-2025-0861",
                "invoice_number": "INV-48720",
            },
        ],
        "test_results": [
            {
                "test_key": "three_way_full_match",
                "test_name": "Three-Way Full Match",
                "test_tier": "structural",
                "entries_flagged": 38,
                "flag_rate": 0.244,
                "severity": "medium",
                "description": "",
            },
            {
                "test_key": "amount_variance",
                "test_name": "Amount Variance",
                "test_tier": "statistical",
                "entries_flagged": 6,
                "flag_rate": 0.038,
                "severity": "high",
                "description": "",
            },
            {
                "test_key": "date_variance",
                "test_name": "Date Variance",
                "test_tier": "structural",
                "entries_flagged": 1,
                "flag_rate": 0.006,
                "severity": "high",
                "description": "",
            },
            {
                "test_key": "unmatched_documents",
                "test_name": "Unmatched Documents",
                "test_tier": "structural",
                "entries_flagged": 17,
                "flag_rate": 0.109,
                "severity": "high",
                "description": "",
            },
            {
                "test_key": "duplicate_invoice_numbers",
                "test_name": "Duplicate Invoice Numbers",
                "test_tier": "advanced",
                "entries_flagged": 0,
                "flag_rate": 0.0,
                "severity": "low",
                "description": "",
            },
            {
                "test_key": "quantity_variance",
                "test_name": "Quantity Variance",
                "test_tier": "statistical",
                "entries_flagged": 0,
                "flag_rate": 0.0,
                "severity": "low",
                "description": "",
            },
        ],
        "composite_score": {
            "score": 66.0,
            "risk_tier": "high",
            "total_flagged": 62,
            "flag_rate": 0.397,
            "tests_run": 6,
            "flags_by_severity": {"high": 18, "medium": 38, "low": 6},
            "top_findings": [
                "7 Material Variances — Net Overbilling $23,450.00 (invoice amounts exceed PO-authorized amounts)",
                "75.6% Full Match Rate — Below 80% best practice threshold; investigate matching patterns "
                "(auditor judgment required to determine cause)",
                "5 Unmatched Invoices — Unauthorized payment risk; do not release payment until PO authorization is confirmed",
                "66-Day Date Gap — Potential backdating on PO-2025-0847 (PO date 2025-10-15, invoice 2025-12-20)",
            ],
        },
        "config": {
            "amount_tolerance": 0.01,
            "price_variance_threshold": 0.05,
            "date_window_days": 30,
            "enable_fuzzy_matching": True,
        },
        "data_quality": {"overall_quality_score": 91.5},
        "column_detection": {
            "po": {"overall_confidence": 0.93},
            "invoice": {"overall_confidence": 0.90},
            "receipt": {"overall_confidence": 0.88},
        },
        "partial_matches": [{"id": i} for i in range(21)],
        "unmatched_pos": [
            {"po_number": "PO-2025-0901", "vendor": "Delta Logistics", "po_date": "2025-11-15", "po_amount": 12500.00},
            {"po_number": "PO-2025-0903", "vendor": "Summit Hardware", "po_date": "2025-11-18", "po_amount": 7800.00},
            {
                "po_number": "PO-2025-0907",
                "vendor": "Apex Electrical Supply",
                "po_date": "2025-11-22",
                "po_amount": 19200.00,
            },
            {
                "po_number": "PO-2025-0912",
                "vendor": "Greenfield Chemical Co.",
                "po_date": "2025-11-28",
                "po_amount": 4350.00,
            },
            {
                "po_number": "PO-2025-0918",
                "vendor": "Ironclad Fasteners",
                "po_date": "2025-12-02",
                "po_amount": 2100.00,
            },
            {
                "po_number": "PO-2025-0921",
                "vendor": "Coastal Freight Services",
                "po_date": "2025-12-05",
                "po_amount": 15600.00,
            },
            {
                "po_number": "PO-2025-0925",
                "vendor": "Pinnacle Safety Products",
                "po_date": "2025-12-08",
                "po_amount": 6900.00,
            },
            {
                "po_number": "PO-2025-0930",
                "vendor": "Redwood Timber Inc.",
                "po_date": "2025-12-12",
                "po_amount": 31400.00,
            },
            {
                "po_number": "PO-2025-0934",
                "vendor": "BlueLine Plumbing Supply",
                "po_date": "2025-12-15",
                "po_amount": 5250.00,
            },
        ],
        "unmatched_invoices": [
            {
                "invoice_number": "INV-49001",
                "vendor": "Unknown Vendor A",
                "invoice_date": "2025-12-15",
                "amount": 8750.00,
            },
            {
                "invoice_number": "INV-49015",
                "vendor": "Atlas Industrial",
                "invoice_date": "2025-12-18",
                "amount": 3200.00,
            },
            {
                "invoice_number": "INV-49023",
                "vendor": "Unknown Vendor B",
                "invoice_date": "2025-12-20",
                "amount": 14500.00,
            },
            {
                "invoice_number": "INV-49038",
                "vendor": "Example Supply Co.",
                "invoice_date": "2025-12-22",
                "amount": 1850.00,
            },
            {
                "invoice_number": "INV-49044",
                "vendor": "Unknown Vendor C",
                "invoice_date": "2025-12-28",
                "amount": 6100.00,
            },
        ],
        "unmatched_receipts": [
            {
                "receipt_number": "GRN-8801",
                "vendor": "Pacific Materials Group",
                "receipt_date": "2025-12-20",
                "amount": 3200.00,
            },
            {
                "receipt_number": "GRN-8815",
                "vendor": "Northern Components Inc.",
                "receipt_date": "2025-12-23",
                "amount": 9400.00,
            },
            {
                "receipt_number": "GRN-8822",
                "vendor": "Summit Hardware",
                "receipt_date": "2025-12-27",
                "amount": 2750.00,
            },
        ],
    }

    pdf = generate_three_way_match_memo(
        twm_result,
        "example_company_procurement_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Procurement Documents — FY2025 Export",
        source_context_note="PO register, invoice log, and receiving log from the example company's accounting system",
    )
    save_pdf("11_three_way_match.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 12. MULTI-PERIOD COMPARISON MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_multi_period() -> None:
    from multi_period_memo_generator import compute_apc_risk_score, generate_multi_period_memo
    from shared.testing_enums import score_to_risk_tier

    # All movements — full TB population for ratio computation (BUG-01 fix)
    # Only accounts relevant for ratio trends are listed; minor accounts omitted
    all_movements = [
        # Revenue accounts (total: $5,800,000 / $6,850,000)
        {
            "account_name": "Revenue — Consulting Services",
            "account_type": "revenue",
            "lead_sheet": "L",  # Sprint 945: as the comparison places it
            "prior_balance": 3_600_000,
            "current_balance": 4_250_000,
            "change_amount": 650_000,
            "change_percent": 18.1,
            "movement_type": "increase",
            "significance": "material",
        },
        {
            "account_name": "Revenue — Software Licensing",
            "account_type": "revenue",
            "lead_sheet": "L",  # Sprint 945: as the comparison places it
            "prior_balance": 1_450_000,
            "current_balance": 1_720_000,
            "change_amount": 270_000,
            "change_percent": 18.6,
            "movement_type": "increase",
            "significance": "material",
        },
        {
            "account_name": "Revenue — Support & Maintenance",
            "account_type": "revenue",
            "lead_sheet": "L",  # Sprint 945: as the comparison places it
            "prior_balance": 750_000,
            "current_balance": 880_000,
            "change_amount": 130_000,
            "change_percent": 17.3,
            "movement_type": "increase",
            "significance": "significant",
        },
        # COGS
        {
            "account_name": "Cost of Goods Sold",
            "account_type": "expense",
            "lead_sheet": "M",  # Sprint 945: as the comparison places it
            "prior_balance": 2_400_000,
            "current_balance": 2_890_000,
            "change_amount": 490_000,
            "change_percent": 20.4,
            "movement_type": "increase",
            "significance": "material",
        },
        # Operating expenses
        {
            "account_name": "Salaries & Wages",
            "account_type": "expense",
            "lead_sheet": "N",  # Sprint 945: as the comparison places it
            "prior_balance": 1_180_000,
            "current_balance": 1_420_000,
            "change_amount": 240_000,
            "change_percent": 20.3,
            "movement_type": "increase",
            "significance": "material",
        },
        {
            "account_name": "Marketing & Advertising",
            "account_type": "expense",
            "lead_sheet": "N",  # Sprint 945: as the comparison places it
            "prior_balance": 120_000,
            "current_balance": 195_000,
            "change_amount": 75_000,
            "change_percent": 62.5,
            "movement_type": "increase",
            "significance": "material",
        },
        # Assets
        {
            "account_name": "Cash and Cash Equivalents",
            "account_type": "asset",
            "lead_sheet": "A",  # Sprint 945: as the comparison places it
            "prior_balance": 776_750,
            "current_balance": 1_245_000,
            "change_amount": 468_250,
            "change_percent": 60.3,
            "movement_type": "increase",
            "significance": "material",
        },
        {
            "account_name": "Accounts Receivable — Trade",
            "account_type": "asset",
            "lead_sheet": "B",  # Sprint 945: as the comparison places it
            "prior_balance": 750_000,
            "current_balance": 892_000,
            "change_amount": 142_000,
            "change_percent": 18.9,
            "movement_type": "increase",
            "significance": "material",
        },
        {
            "account_name": "Inventory",
            "account_type": "asset",
            "lead_sheet": "C",  # Sprint 945: as the comparison places it
            "prior_balance": 494_000,
            "current_balance": 456_000,
            "change_amount": -38_000,
            "change_percent": -7.7,
            "movement_type": "decrease",
            "significance": "significant",
        },
        {
            "account_name": "Property, Plant & Equipment",
            "account_type": "asset",
            "lead_sheet": "E",  # Sprint 945: as the comparison places it
            "prior_balance": 2_100_000,
            "current_balance": 2_240_000,
            "change_amount": 140_000,
            "change_percent": 6.7,
            "movement_type": "increase",
            "significance": "significant",
        },
        {
            "account_name": "Prepaid Insurance",
            "account_type": "asset",
            "lead_sheet": "D",  # Sprint 945: as the comparison places it
            "prior_balance": 45_000,
            "current_balance": 52_000,
            "change_amount": 7_000,
            "change_percent": 15.6,
            "movement_type": "increase",
            "significance": "significant",
        },
        # Liabilities
        {
            "account_name": "Long-Term Debt",
            "account_type": "liability",
            "lead_sheet": "I",  # Sprint 945: as the comparison places it
            "prior_balance": 1_620_000,
            "current_balance": 1_500_000,
            "change_amount": -120_000,
            "change_percent": -7.4,
            "movement_type": "decrease",
            "significance": "significant",
        },
        {
            "account_name": "Accounts Payable",
            "account_type": "liability",
            "lead_sheet": "G",  # Sprint 945: as the comparison places it
            "prior_balance": 567_000,
            "current_balance": 634_000,
            "change_amount": 67_000,
            "change_percent": 11.8,
            "movement_type": "increase",
            "significance": "significant",
        },
        # Sign change account (BUG-03)
        {
            "account_name": "Deferred Revenue — Project Alpha",
            "account_type": "liability",
            "lead_sheet": "H",  # Sprint 945: as the comparison places it
            "prior_balance": -85_000,
            "current_balance": 42_000,
            "change_amount": 127_000,
            "change_percent": -149.4,
            "movement_type": "sign_change",
            "significance": "significant",
        },
    ]

    # Significant movements (material + significant, sorted by abs change)
    significant_movements = [m for m in all_movements if m.get("significance") in ("material", "significant")]

    # Risk score computation
    risk_score = compute_apc_risk_score(
        material_movement_count=8,
        sign_change_count=1,
        cash_increase_pct=0.603,
        cogs_growth_vs_revenue=True,  # 20.4% vs 18.1%
        single_account_revenue_pct=0.62,  # Consulting $4.25M / $6.85M total
        high_growth_accounts=2,  # Marketing 62.5%, Cash 60.3%
        dormant_count=3,
        new_closed_count=6,
    )
    risk_tier = score_to_risk_tier(risk_score).value

    # Dormant accounts with prior balances (BUG-04)
    dormant_accounts = [
        {"account_name": "Note Payable — Equipment Lease", "prior_balance": 28_500},
        {"account_name": "Deferred Tax Liability — State", "prior_balance": 12_200},
        {"account_name": "Accrued Interest — Line of Credit", "prior_balance": 3_850},
    ]

    # New accounts with current balances (IMP-05)
    new_accounts_detail = [
        {"account_name": "Cloud Infrastructure Services", "current_balance": 185_000, "account_type": "expense"},
        {"account_name": "Revenue — API Subscriptions", "current_balance": 320_000, "account_type": "revenue"},
        {"account_name": "Deferred Revenue — Annual Contracts", "current_balance": 95_000, "account_type": "liability"},
        {"account_name": "Intangible Assets — Customer Lists", "current_balance": 450_000, "account_type": "asset"},
    ]

    # Closed accounts with prior balances (IMP-05)
    closed_accounts_detail = [
        {"account_name": "Legacy Software Licenses", "prior_balance": 67_000, "account_type": "asset"},
        {"account_name": "Lease Obligation — Office Suite B", "prior_balance": 142_000, "account_type": "liability"},
    ]

    comparison_result = {
        "prior_label": "FY 2024",
        "current_label": "FY 2025",
        "budget_label": None,
        "total_accounts": 247,
        "dormant_account_count": 3,
        # Sprint 887: the thresholds the engine reports (engine defaults + a materiality figure).
        "active_thresholds": {
            "significant_variance_percent": 10.0,
            "significant_variance_amount": 10000.0,
            "materiality_threshold": 50000.0,
        },
        "movements_by_type": {
            "new_account": 4,
            "closed_account": 2,
            "sign_change": 1,
            "increase": 142,
            "decrease": 95,
            "unchanged": 3,
        },
        "movements_by_significance": {
            "material": 8,
            "significant": 22,
            "minor": 217,
        },
        "significant_movements": significant_movements,
        "all_movements": all_movements,
        "dormant_accounts": dormant_accounts,
        "new_accounts": new_accounts_detail,
        "closed_accounts": closed_accounts_detail,
        "composite": {
            "score": risk_score,
            "risk_tier": risk_tier,
        },
        "lead_sheet_summaries": [
            {
                "lead_sheet": "A",
                "lead_sheet_name": "Cash & Equivalents",
                "account_count": 3,
                "prior_total": 776_750,
                "current_total": 1_245_000,
                "net_change": 468_250,
            },
            {
                "lead_sheet": "B",
                "lead_sheet_name": "Receivables",
                "account_count": 5,
                "prior_total": 750_000,
                "current_total": 892_000,
                "net_change": 142_000,
            },
            {
                "lead_sheet": "E",
                "lead_sheet_name": "Fixed Assets",
                "account_count": 18,
                "prior_total": 2_100_000,
                "current_total": 2_240_000,
                "net_change": 140_000,
            },
            {
                "lead_sheet": "G",
                "lead_sheet_name": "Payables",
                "account_count": 8,
                "prior_total": 567_000,
                "current_total": 634_000,
                "net_change": 67_000,
            },
            {
                "lead_sheet": "N",
                "lead_sheet_name": "Revenue",
                "account_count": 6,
                "prior_total": 5_800_000,
                "current_total": 6_850_000,
                "net_change": 1_050_000,
            },
        ],
    }

    pdf = generate_multi_period_memo(
        comparison_result,
        "example_company_multi_period.csv",
        client_name=CLIENT,
        period_tested="FY 2024 vs. FY 2025",
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Trial Balance Comparison — FY2024 vs FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("12_multi_period_comparison.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 13. SAMPLING DESIGN MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_sampling_design() -> None:
    from sampling_memo_generator import generate_sampling_design_memo

    design_result = {
        "method": "mus",
        "confidence_level": 0.95,
        "confidence_factor": 3.0,
        "tolerable_misstatement": 75_000.00,
        "expected_misstatement": 15_000.00,
        "population_size": 1_240,
        "population_value": 4_850_000.00,
        "sampling_interval": 16_666.67,
        "calculated_sample_size": 291,
        "actual_sample_size": 207,
        "high_value_count": 42,
        "high_value_total": 2_100_000.00,
        "remainder_count": 1_198,
        "remainder_sample_size": 165,
        "population_type": "AR",
        "population_value_note": (
            "Population value of $4,850,000.00 represents aggregate invoice activity "
            "for FY2025 per the AR sub-ledger (1,240 transactions). This differs from "
            "the ending AR balance of $892,000 (per Trial Balance) which represents "
            "the outstanding balance at December 31, 2025. The sampling population "
            "is recorded invoice activity. Monetary unit sampling selects recorded "
            "amounts, so it addresses overstatement (occurrence of recorded sales); "
            "it does not test completeness."
        ),
        "strata_summary": [
            {
                "stratum": "High Value (100%)",
                "threshold": ">$25,000",
                "count": 42,
                "total_value": 2_100_000.00,
                "sample_size": 42,
            },
            {
                "stratum": "Remainder (MUS)",
                "threshold": "≤$25,000",
                "count": 1_198,
                "total_value": 2_750_000.00,
                "sample_size": 165,
            },
        ],
        "selected_items": [
            {
                "item_id": "INV-0012",
                "description": "Example Holdings — Q1 Retainer",
                "recorded_amount": 85_000.00,
                "stratum": "high_value",
                "selection_method": "high_value_100pct",
            },
            {
                "item_id": "INV-0047",
                "description": "Apex Solutions — Cloud Infrastructure",
                "recorded_amount": 62_500.00,
                "stratum": "high_value",
                "selection_method": "high_value_100pct",
            },
            {
                "item_id": "INV-0103",
                "description": "Pinnacle Partners — Annual License",
                "recorded_amount": 48_200.00,
                "stratum": "high_value",
                "selection_method": "high_value_100pct",
            },
            {
                "item_id": "INV-0218",
                "description": "Sterling Corp — Project Milestone 3",
                "recorded_amount": 37_800.00,
                "stratum": "high_value",
                "selection_method": "high_value_100pct",
            },
            {
                "item_id": "INV-0344",
                "description": "Vanguard Tech — Hardware Procurement",
                "recorded_amount": 31_450.00,
                "stratum": "high_value",
                "selection_method": "high_value_100pct",
            },
            {
                "item_id": "INV-0512",
                "description": "Crestview Industries — Consulting Fee",
                "recorded_amount": 18_750.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-0687",
                "description": "Atlas Logistics — Shipping Services",
                "recorded_amount": 12_400.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-0891",
                "description": "Horizon Media — Advertising Campaign",
                "recorded_amount": 9_800.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-1024",
                "description": "Summit Engineering — Design Review",
                "recorded_amount": 7_250.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-1156",
                "description": "Pacific Trading — Component Supply",
                "recorded_amount": 4_600.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-1289",
                "description": "Granite Construction — Site Assessment",
                "recorded_amount": 3_200.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
            {
                "item_id": "INV-1403",
                "description": "Beacon Analytics — Data Processing",
                "recorded_amount": 2_100.00,
                "stratum": "remainder",
                "selection_method": "mus_interval",
            },
        ],
    }

    pdf = generate_sampling_design_memo(
        design_result,
        "example_company_ar_subledger.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="AR Sub-Ledger — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("13_sampling_design.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 14. SAMPLING EVALUATION MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_sampling_evaluation() -> None:
    from sampling_memo_generator import generate_sampling_evaluation_memo

    design_result = {
        "method": "mus",
        "confidence_level": 0.95,
        "confidence_factor": 3.0,
        "tolerable_misstatement": 75_000.00,
        "expected_misstatement": 15_000.00,
        "population_size": 1_240,
        "population_value": 4_850_000.00,
        "sampling_interval": 16_666.67,
        "calculated_sample_size": 291,
        "actual_sample_size": 207,
        "high_value_count": 42,
        "high_value_total": 2_100_000.00,
        "remainder_count": 1_198,
        "remainder_sample_size": 165,
        "population_type": "AR",
        "population_value_note": (
            "Population value of $4,850,000.00 represents aggregate invoice activity "
            "for FY2025 per the AR sub-ledger (1,240 transactions). This differs from "
            "the ending AR balance of $892,000 (per Trial Balance) which represents "
            "the outstanding balance at December 31, 2025. The sampling population "
            "is recorded invoice activity. Monetary unit sampling selects recorded "
            "amounts, so it addresses overstatement (occurrence of recorded sales); "
            "it does not test completeness."
        ),
        "strata_summary": [
            {
                "stratum": "High Value (100%)",
                "threshold": ">$25,000",
                "count": 42,
                "total_value": 2_100_000.00,
                "sample_size": 42,
            },
            {
                "stratum": "Remainder (MUS)",
                "threshold": "\u2264$25,000",
                "count": 1_198,
                "total_value": 2_750_000.00,
                "sample_size": 165,
            },
        ],
    }

    # Stringer bound computation (self-consistent with engine formulas):
    # SI = (TM - EM) / (CF * (1 + EM/TM)) = 60000 / 3.6 = $16,666.67
    # BP = SI * CF = $16,666.67 * 3.0 = $50,000.00
    # Taintings ranked desc: 0.2797, 0.2500, 0.0725
    # Projected = sum(tainting * SI) = $10,036.67
    # Incremental = sum(tainting * SI * (factor - 1.0)):
    #   0.2797 * 16666.67 * 0.58 = $2,703.77
    #   0.2500 * 16666.67 * 0.30 = $1,250.00
    #   0.0725 * 16666.67 * 0.15 = $181.25
    #   Total = $4,135.02
    # UEL = 50000 + 10036.67 + 4135.02 = $64,171.69
    # UEL ($64,171.69) < TM ($75,000) => PASS

    evaluation_result = {
        "method": "mus",
        "confidence_level": 0.95,
        "sample_size": 207,
        "sampling_interval": 16_666.67,
        "errors_found": 3,
        "total_misstatement": 4_230.00,
        "expected_misstatement": 15_000.00,
        "projected_misstatement": 10_036.67,
        "basic_precision": 50_000.00,
        "incremental_allowance": 4_135.02,
        "upper_error_limit": 64_171.69,
        "tolerable_misstatement": 75_000.00,
        "conclusion": "pass",
        "conclusion_detail": (
            "The upper error limit ($64,171.69) does not exceed the tolerable "
            "misstatement ($75,000.00). Based on this sample, the population is "
            "accepted at the 95% confidence level. The 3 errors identified are "
            "individually immaterial and represent pricing differences."
        ),
        "errors": [
            {
                "item_id": "INV-2847",
                "recorded_amount": 3_450.00,
                "audited_amount": 3_200.00,
                "misstatement": 250.00,
                "tainting": 0.0725,
                "error_nature": "Pricing error",
                "direction": "Overstatement",
            },
            {
                "item_id": "INV-4102",
                "recorded_amount": 12_800.00,
                "audited_amount": 9_220.00,
                "misstatement": 3_580.00,
                "tainting": 0.2797,
                "error_nature": "Pricing error",
                "direction": "Overstatement",
            },
            {
                "item_id": "INV-5391",
                "recorded_amount": 1_600.00,
                "audited_amount": 1_200.00,
                "misstatement": 400.00,
                "tainting": 0.2500,
                "error_nature": "Pricing error",
                "direction": "Overstatement",
            },
        ],
    }

    pdf = generate_sampling_evaluation_memo(
        evaluation_result,
        design_result,
        "example_company_ar_subledger.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="AR Sub-Ledger — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("14_sampling_evaluation.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 15. CURRENCY CONVERSION MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_currency_conversion() -> None:
    from currency_memo_generator import generate_currency_conversion_memo

    # Sprint 509: Fixed unconverted_count (was 12, only 4 items — now 4),
    # added currency_exposure, fixed source_context_note (user-provided rates, not Reuters)
    conversion_result = {
        "presentation_currency": "USD",
        "total_accounts": 247,
        "converted_count": 235,
        "unconverted_count": 4,
        "currencies_found": ["USD", "EUR", "GBP", "CAD", "JPY"],
        "rates_applied": {
            "EUR/USD": "1.0842",
            "GBP/USD": "1.2715",
            "CAD/USD": "0.7423",
            "JPY/USD": "0.006689",
        },
        "currency_exposure": [
            {
                "currency": "USD",
                "account_count": 140,
                "foreign_total": 8_450_000.00,
                "rate": "1.0000",
                "usd_equivalent": 8_450_000.00,
                "pct_of_total": 62.3,
            },
            {
                "currency": "EUR",
                "account_count": 45,
                "foreign_total": 2_150_000.00,
                "rate": "1.0842",
                "usd_equivalent": 2_331_030.00,
                "pct_of_total": 17.2,
            },
            {
                "currency": "GBP",
                "account_count": 28,
                "foreign_total": 1_120_000.00,
                "rate": "1.2715",
                "usd_equivalent": 1_424_080.00,
                "pct_of_total": 10.5,
            },
            {
                "currency": "CAD",
                "account_count": 15,
                "foreign_total": 980_000.00,
                "rate": "0.7423",
                "usd_equivalent": 727_454.00,
                "pct_of_total": 5.4,
            },
            {
                "currency": "JPY",
                "account_count": 7,
                "foreign_total": 93_500_000.00,
                "rate": "0.006689",
                "usd_equivalent": 625_421.50,
                "pct_of_total": 4.6,
            },
        ],
        "unconverted_items": [
            {
                "account_number": "5100",
                "account_name": "Intercompany — Singapore",
                "original_currency": "SGD",
                "issue": "missing_rate",
                "severity": "high",
            },
            {
                "account_number": "5110",
                "account_name": "Intercompany — Brazil",
                "original_currency": "BRL",
                "issue": "missing_rate",
                "severity": "high",
            },
            {
                "account_number": "5120",
                "account_name": "Foreign Subsidiary — Korea",
                "original_currency": "KRW",
                "issue": "missing_rate",
                "severity": "medium",
            },
            {
                "account_number": "1400",
                "account_name": "Vendor Deposit — India",
                "original_currency": "INR",
                "issue": "missing_rate",
                "severity": "medium",
            },
        ],
    }

    pdf = generate_currency_conversion_memo(
        conversion_result,
        "example_company_tb_multicurrency.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Multi-Currency Trial Balance — FY2025",
        source_context_note="Closing rates provided by practitioner as of Dec 31, 2025",
    )
    save_pdf("15_currency_conversion.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 16. PRE-FLIGHT MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_preflight() -> None:
    from preflight_memo_generator import generate_preflight_memo

    preflight_result = {
        "readiness_score": 82.5,
        "readiness_label": "Ready",
        "row_count": 247,
        "column_count": 7,
        "columns": [
            {"role": "account_name", "detected_name": "Account Description", "confidence": 0.98, "status": "found"},
            {"role": "debit", "detected_name": "Debit Balance", "confidence": 0.95, "status": "found"},
            {"role": "credit", "detected_name": "Credit Balance", "confidence": 0.95, "status": "found"},
            {"role": "account_number", "detected_name": "Acct #", "confidence": 0.88, "status": "found"},
            {"role": "account_type", "detected_name": "Category", "confidence": 0.72, "status": "low_confidence"},
            {"role": "currency", "detected_name": None, "confidence": 0.0, "status": "not_found"},
        ],
        "balance_check": {
            "total_debits": 12_847_392.50,
            "total_credits": 12_847_392.50,
            "difference": 0.00,
            "balanced": True,
            "tolerance": 0.01,
        },
        "score_breakdown": [
            {"component": "tb_balance", "weight": 0.25, "score": 100.0, "contribution": 25.0},
            {"component": "column_detection", "weight": 0.20, "score": 75.0, "contribution": 15.0},
            {"component": "null_values", "weight": 0.15, "score": 87.5, "contribution": 13.1},
            {"component": "duplicates", "weight": 0.10, "score": 100.0, "contribution": 10.0},
            {"component": "encoding", "weight": 0.05, "score": 100.0, "contribution": 5.0},
            {"component": "mixed_signs", "weight": 0.15, "score": 100.0, "contribution": 15.0},
            {"component": "zero_balance", "weight": 0.10, "score": 75.0, "contribution": 7.5},
        ],
        "issues": [
            {
                "category": "column_detection",
                "severity": "medium",
                "message": "Column detection confidence is moderate (85%) — Currency column not detected, defaulting to USD",
                "affected_count": 247,
                "remediation": "Add a 'Currency' column if multi-currency TB. Verify Account_Type mapping is correct.",
                "downstream_impact": "All diagnostic tools depend on correct column mapping. Currency-dependent tests will default to USD for all 247 accounts.",
                "affected_items": [],
                "affected_items_truncated": False,
                "affected_items_total": 0,
                "tests_affected": 12,
            },
            {
                "category": "null_values",
                "severity": "medium",
                "message": "15 rows have blank account descriptions",
                "affected_count": 15,
                "remediation": "Fill in missing account names to improve classification accuracy",
                "downstream_impact": "Missing values in critical columns produce incomplete trial balance totals, skewed ratio calculations, and may cause accounts to be silently excluded from testing tools.",
                "affected_items": [
                    "4100",
                    "4110",
                    "4120",
                    "4200",
                    "4210",
                    "4300",
                    "4310",
                    "4320",
                    "4400",
                    "4410",
                ],
                "affected_items_truncated": True,
                "affected_items_total": 15,
                "tests_affected": 6,
            },
            {
                "category": "zero_balance",
                "severity": "low",
                "message": "18 rows have zero balance in both debit and credit columns (7% of rows)",
                "affected_count": 18,
                "remediation": "Zero-balance rows add noise to the analysis. Consider filtering them out if they represent closed or inactive accounts.",
                "downstream_impact": "Zero-balance rows add noise to statistical tests (Benford's Law, sampling), inflate account counts, and reduce the signal-to-noise ratio in anomaly detection.",
                "affected_items": [
                    "Closed Account A",
                    "Closed Account B",
                    "Inactive - Supplies",
                    "Dormant Receivable",
                    "Old Equipment",
                    "Legacy Fund",
                    "Former Tenant Deposit",
                    "Retired Debt",
                    "Expired Prepaid",
                    "Archive Payable",
                ],
                "affected_items_truncated": True,
                "affected_items_total": 18,
                "tests_affected": 4,
            },
            {
                "category": "encoding",
                "severity": "low",
                "message": "2 account names contain non-ASCII characters (0.8% of rows)",
                "affected_count": 2,
                "remediation": "Non-ASCII characters may cause matching issues. Consider normalizing account names to ASCII.",
                "downstream_impact": "Non-ASCII characters can cause account matching failures in lead sheet mapping, classification rules, and cross-period comparisons.",
                "affected_items": ["Café Equipment Lease", "Möbius Capital Reserve"],
                "affected_items_truncated": False,
                "affected_items_total": 2,
                "tests_affected": 3,
            },
        ],
    }

    pdf = generate_preflight_memo(
        preflight_result,
        "example_company_tb_fy2025.xlsx",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Trial Balance Upload — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("16_preflight_report.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 17. POPULATION PROFILE MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_population_profile() -> None:
    from population_profile_memo import generate_population_profile_memo

    # Sprint 511: Self-consistent sample data.
    # Total = sum of all bucket sums = $12,847,392.50
    # Bucket sums: 17,750 + 387,250 + 2,245,000 + 3,047,392.50 + 7,150,000 = 12,847,392.50
    # Account counts: 36 + 78 + 95 + 35 + 3 = 247
    profile_result = {
        "account_count": 247,
        "total_abs_balance": 12_847_392.50,
        "gini_coefficient": 0.7823,
        "gini_interpretation": "High",
        "mean_abs_balance": 52_012.52,
        "median_abs_balance": 18_450.00,
        "std_dev_abs_balance": 198_750.00,
        "min_abs_balance": 125.00,
        "max_abs_balance": 4_250_000.00,
        "p25": 4_200.00,
        "p75": 67_500.00,
        # Sprint 887 (OUT-22): the shape statistics the engine reports (P75 + 1.5 x IQR = 162,450).
        "skewness": 14.82,
        "upper_fence": 162_450.00,
        "accounts_above_upper_fence": 19,
        "buckets": [
            {"label": "Zero (<$0.01)", "count": 4, "percent_count": 1.6, "sum_abs": 0.00},
            {"label": "<$1K", "count": 32, "percent_count": 13.0, "sum_abs": 17_750.00},
            {"label": "$1K–$10K", "count": 78, "percent_count": 31.6, "sum_abs": 387_250.00},
            {"label": "$10K–$100K", "count": 95, "percent_count": 38.5, "sum_abs": 2_245_000.00},
            {"label": "$100K–$1M", "count": 35, "percent_count": 14.2, "sum_abs": 3_047_392.50},
            {"label": ">$1M", "count": 3, "percent_count": 1.2, "sum_abs": 7_150_000.00},
        ],
        "top_accounts": [
            {
                "rank": 1,
                "account": "Revenue — Consulting Services",
                "account_number": "4000",
                "category": "Revenue",
                "net_balance": -4_250_000.00,
                "percent_of_total": 33.1,
            },
            {
                "rank": 2,
                "account": "Cost of Goods Sold",
                "account_number": "5000",
                "category": "Expense",
                "net_balance": 1_650_000.00,
                "percent_of_total": 12.8,
            },
            {
                "rank": 3,
                "account": "Property, Plant & Equipment",
                "account_number": "1500",
                "category": "Asset",
                "net_balance": 1_250_000.00,
                "percent_of_total": 9.7,
            },
            {
                "rank": 4,
                "account": "Long-Term Debt",
                "account_number": "2300",
                "category": "Liability",
                "net_balance": -875_000.00,
                "percent_of_total": 6.8,
            },
            {
                "rank": 5,
                "account": "Salaries & Wages",
                "account_number": "6100",
                "category": "Expense",
                "net_balance": 742_000.00,
                "percent_of_total": 5.8,
            },
            {
                "rank": 6,
                "account": "Accounts Receivable — Trade",
                "account_number": "1200",
                "category": "Asset",
                "net_balance": 485_000.00,
                "percent_of_total": 3.8,
            },
            {
                "rank": 7,
                "account": "Rent Expense",
                "account_number": "6200",
                "category": "Expense",
                "net_balance": 324_000.00,
                "percent_of_total": 2.5,
            },
            {
                "rank": 8,
                "account": "Accounts Payable",
                "account_number": "2000",
                "category": "Liability",
                "net_balance": -298_000.00,
                "percent_of_total": 2.3,
            },
            {
                "rank": 9,
                "account": "Depreciation Expense",
                "account_number": "6300",
                "category": "Expense",
                "net_balance": 275_000.00,
                "percent_of_total": 2.1,
            },
            {
                "rank": 10,
                "account": "Cash and Cash Equivalents",
                "account_number": "1000",
                "category": "Asset",
                "net_balance": 215_000.00,
                "percent_of_total": 1.7,
            },
        ],
        # Sprint 511: Account type stratification
        "account_type_stratification": [
            {
                "account_type": "Asset",
                "count": 52,
                "pct_of_accounts": 21.1,
                "total_balance": 3_217_000.00,
                "pct_of_population": 25.0,
            },
            {
                "account_type": "Liability",
                "count": 38,
                "pct_of_accounts": 15.4,
                "total_balance": 1_890_000.00,
                "pct_of_population": 14.7,
            },
            {
                "account_type": "Equity",
                "count": 12,
                "pct_of_accounts": 4.9,
                "total_balance": 824_392.50,
                "pct_of_population": 6.4,
            },
            {
                "account_type": "Revenue",
                "count": 28,
                "pct_of_accounts": 11.3,
                "total_balance": 5_325_000.00,
                "pct_of_population": 41.4,
            },
            {
                "account_type": "Expense",
                "count": 117,
                "pct_of_accounts": 47.4,
                "total_balance": 1_591_000.00,
                "pct_of_population": 12.4,
            },
        ],
        # Sprint 511: Benford's Law analysis (shared.benford output format)
        "benford_analysis": {
            "passed_prechecks": True,
            "precheck_message": None,
            "eligible_count": 243,
            "total_count": 247,
            "expected_distribution": {
                "1": 0.30103,
                "2": 0.17609,
                "3": 0.12494,
                "4": 0.09691,
                "5": 0.07918,
                "6": 0.06695,
                "7": 0.05799,
                "8": 0.05115,
                "9": 0.04576,
            },
            "actual_distribution": {
                "1": 0.30864,
                "2": 0.16461,
                "3": 0.13169,
                "4": 0.09465,
                "5": 0.08230,
                "6": 0.06996,
                "7": 0.05761,
                "8": 0.04527,
                "9": 0.04527,
            },
            "actual_counts": {
                "1": 75,
                "2": 40,
                "3": 32,
                "4": 23,
                "5": 20,
                "6": 17,
                "7": 14,
                "8": 11,
                "9": 11,
            },
            "deviation_by_digit": {
                "1": 0.00761,
                "2": -0.01148,
                "3": 0.00675,
                "4": -0.00226,
                "5": 0.00312,
                "6": 0.00301,
                "7": -0.00038,
                "8": -0.00588,
                "9": -0.00049,
            },
            "mad": 0.00455,
            "chi_squared": 2.347,
            "conformity_level": "conforming",
            "most_deviated_digits": [2, 8],
        },
        # Sprint 511: Exception flags
        "exception_flags": {
            "normal_balance_violations": [
                {
                    "account_number": "1210",
                    "account": "Accumulated Depreciation — Vehicles",
                    "account_type": "Asset",
                    "expected": "Debit",
                    "actual": "Credit",
                    "balance": -47_250.00,
                },
                {
                    "account_number": "1220",
                    "account": "Accumulated Depreciation — Equipment",
                    "account_type": "Asset",
                    "expected": "Debit",
                    "actual": "Credit",
                    "balance": -128_500.00,
                },
                {
                    "account_number": "4500",
                    "account": "Sales Returns & Allowances",
                    "account_type": "Revenue",
                    "expected": "Credit",
                    "actual": "Debit",
                    "balance": 18_750.00,
                },
            ],
            "zero_balance_accounts": [
                {
                    "account_number": "1150",
                    "account": "Short-Term Investments",
                    "account_type": "Asset",
                    "balance": 0.00,
                    "is_zero": True,
                },
                {
                    "account_number": "2450",
                    "account": "Warranty Reserve",
                    "account_type": "Liability",
                    "balance": 0.00,
                    "is_zero": True,
                },
                {
                    "account_number": "6800",
                    "account": "Bad Debt Expense",
                    "account_type": "Expense",
                    "balance": 0.00,
                    "is_zero": True,
                },
                {
                    "account_number": "7200",
                    "account": "Discontinued Operations",
                    "account_type": "Expense",
                    "balance": 0.00,
                    "is_zero": True,
                },
            ],
            "near_zero_accounts": [
                {
                    "account_number": "1160",
                    "account": "Petty Cash",
                    "account_type": "Asset",
                    "balance": 75.00,
                    "is_zero": False,
                },
                {
                    "account_number": "6950",
                    "account": "Miscellaneous Expense",
                    "account_type": "Expense",
                    "balance": 50.00,
                    "is_zero": False,
                },
            ],
            "dominant_accounts": [
                {
                    "account": "Revenue — Consulting Services",
                    "account_number": "4000",
                    "balance": -4_250_000.00,
                    "pct_of_total": 33.1,
                    "risk_note": "Account represents 33.1% of total population value. Apply substantive procedures and obtain management representation.",
                },
                {
                    "account": "Cost of Goods Sold",
                    "account_number": "5000",
                    "balance": 1_650_000.00,
                    "pct_of_total": 12.8,
                    "risk_note": "Account represents 12.8% of total population value. Apply substantive procedures and obtain management representation.",
                },
            ],
        },
        # Sprint 511: Suggested procedures (dynamically generated from findings)
        "suggested_procedures": [
            {
                "priority": "High",
                "area": "Normal Balance Violations",
                "procedure": "3 account(s) carry balances contrary to their expected normal balance. Obtain management explanation and verify intentionality (e.g., contra accounts, reclassifications).",
            },
            {
                "priority": "High",
                "area": "Concentration Risk",
                "procedure": "Gini coefficient of 0.7823 indicates High concentration. Top account (Revenue — Consulting Services) represents 33.1% of population. Apply substantive procedures to accounts exceeding 10% of total population value.",
            },
            {
                "priority": "High",
                "area": "Dominant Accounts",
                "procedure": "2 account(s) exceed 10% of total population value. Perform detailed testing on each dominant account, including independent substantive analytical procedures per AS 2305.",
            },
            {
                "priority": "Low",
                "area": "Zero-Balance Accounts",
                "procedure": "4 zero-balance account(s) identified. Confirm whether accounts should be closed or retained for ongoing activity.",
            },
            {
                "priority": "Low",
                "area": "Near-Zero Accounts",
                "procedure": "2 near-zero account(s) (balance ≤ $100) identified. Evaluate whether these represent stale or orphaned accounts.",
            },
        ],
        # Sprint 511: Data quality score (computed, not hardcoded placeholder)
        "data_quality": {
            "overall_score": 94.8,
            "completeness_score": 100.0,
            "violation_score": 87.4,
            "zero_balance_score": 98.4,
        },
    }

    pdf = generate_population_profile_memo(
        profile_result,
        "example_company_tb_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Trial Balance — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("17_population_profile.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 18. EXPENSE CATEGORY MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_expense_category() -> None:
    from typing import cast

    from expense_category_engine import change_band
    from expense_category_memo import generate_expense_category_memo

    # Prior revenue: $6,200,000 (FY2024)
    # Current revenue: $6,850,000 (FY2025) → 10.5% growth
    prior_revenue = 6_200_000.00
    report_result = {
        "categories": [
            {
                "label": "Cost of Goods Sold",
                "amount": 2_890_000.00,
                "pct_of_revenue": 42.19,
                "prior_amount": 2_400_000.00,
                "prior_pct_of_revenue": 38.71,
                "dollar_change": 490_000.00,
                "exceeds_threshold": True,
            },
            {
                "label": "Payroll & Benefits",
                "amount": 1_420_000.00,
                "pct_of_revenue": 20.73,
                "prior_amount": 1_180_000.00,
                "prior_pct_of_revenue": 19.03,
                "dollar_change": 240_000.00,
                "exceeds_threshold": True,
            },
            {
                "label": "Depreciation & Amortization",
                "amount": 285_000.00,
                "pct_of_revenue": 4.16,
                "prior_amount": 260_000.00,
                "prior_pct_of_revenue": 4.19,
                "dollar_change": 25_000.00,
                "exceeds_threshold": False,
            },
            {
                "label": "Interest & Tax",
                "amount": 437_750.00,
                "pct_of_revenue": 6.39,
                "prior_amount": 398_000.00,
                "prior_pct_of_revenue": 6.42,
                "dollar_change": 39_750.00,
                "exceeds_threshold": False,
            },
            {
                "label": "Other Operating Expenses",
                "amount": 795_000.00,
                "pct_of_revenue": 11.61,
                "prior_amount": 642_000.00,
                "prior_pct_of_revenue": 10.35,
                "dollar_change": 153_000.00,
                "exceeds_threshold": True,
            },
        ],
        "total_expenses": 5_827_750.00,
        "total_revenue": 6_850_000.00,
        "revenue_available": True,
        "prior_available": True,
        "materiality_threshold": 50_000.00,
        "category_count": 5,
        "prior_revenue": prior_revenue,
        "prior_total_expenses": 4_880_000.00,
        "change_thresholds": {"pct_both": 20.0, "pct_either": 10.0, "materiality": 50_000.00},
    }
    # Sprint 887: % change and change band as the engine computes them.
    for cat in cast(list[dict], report_result["categories"]):
        pct = round((cat["amount"] - cat["prior_amount"]) / cat["prior_amount"] * 100, 2)
        cat["pct_change"] = pct
        cat["change_band"] = change_band(pct, cat["exceeds_threshold"])

    pdf = generate_expense_category_memo(
        report_result,
        "example_company_tb_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Trial Balance — FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("18_expense_category.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 19. ACCRUAL COMPLETENESS MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_accrual_completeness() -> None:
    from accrual_completeness_memo import generate_accrual_completeness_memo

    # Corrected: Deferred Revenue excluded from accrual population
    prior_opex = 5_827_750.00
    monthly_rr = prior_opex / 12  # ~485,646
    accrual_total = 228_450.00  # Accruals + Provisions only (no Deferred Revenue)
    ratio = (accrual_total / monthly_rr) * 100  # ~47.0%
    payroll_expected = prior_opex * 0.25 / 12
    payroll_var_pct = (142_000 - payroll_expected) / payroll_expected

    report_result = {
        "accrual_accounts": [
            {
                "account_name": "Accrued Payroll",
                "balance": 142_000.00,
                "matched_keyword": "accrued payroll",
                "classification": "Accrued Liability",
            },
            {
                "account_name": "Accrued Legal Fees",
                "balance": 35_000.00,
                "matched_keyword": "accrued",
                "classification": "Accrued Liability",
            },
            {
                "account_name": "Accrued Interest Payable",
                "balance": 24_500.00,
                "matched_keyword": "accrued interest",
                "classification": "Accrued Liability",
            },
            {
                "account_name": "Warranty Reserve",
                "balance": 18_750.00,
                "matched_keyword": "reserve",
                "classification": "Provision / Reserve",
            },
            {
                "account_name": "Accrued Utilities",
                "balance": 8_200.00,
                "matched_keyword": "accrued",
                "classification": "Accrued Liability",
            },
        ],
        "total_accrued_balance": accrual_total,
        "accrual_account_count": 5,
        "deferred_revenue_accounts": [
            {
                "account_name": "Deferred Revenue",
                "balance": 60_550.00,
                "matched_keyword": "deferred revenue",
                "classification": "Deferred Revenue",
            },
        ],
        "total_deferred_revenue": 60_550.00,
        "monthly_run_rate": round(monthly_rr, 2),
        "accrual_to_run_rate_pct": round(ratio, 2),
        "threshold_pct": 50.0,
        "threshold_source": "default",  # Sprint 887: as the engine reports it
        "meets_threshold": ratio >= 50.0,
        "below_threshold": ratio < 50.0,
        "prior_available": True,
        "prior_operating_expenses": prior_opex,
        "narrative": (
            f"Identified 5 accrued liability accounts with a combined balance of ${accrual_total:,.2f}. "
            f"Deferred Revenue of $60,550.00 has been excluded from the accrual-to-run-rate "
            f"calculation and is analyzed separately. "
            f"The monthly expense run-rate based on prior-period operating expenses is ${monthly_rr:,.2f}. "
            f"The accrual-to-run-rate ratio is {ratio:.1f}% (threshold: 50%). "
            f"The accrued balance is below the 50% minimum threshold "
            f"of the monthly expense run-rate ({ratio:.1f}% vs 50% threshold)."
        ),
        "reasonableness_results": [
            {
                "account_name": "Accrued Payroll",
                "recorded_balance": 142_000.00,
                "annual_driver": prior_opex * 0.25,
                "driver_source": "Estimated from operating expenses (25% allocation)",
                "months_to_accrue": 1,
                "expected_balance": round(payroll_expected, 2),
                "variance": round(142_000 - payroll_expected, 2),
                "variance_pct": round(payroll_var_pct, 4),
                "status": "Moderate Variance \u2014 Inquire",
            },
            {
                "account_name": "Accrued Interest Payable",
                "recorded_balance": 24_500.00,
                "annual_driver": None,
                "driver_source": "Reasonableness not derivable from TB \u2014 practitioner should evaluate whether a debt schedule is available",
                "months_to_accrue": 1,
                "expected_balance": None,
                "variance": None,
                "variance_pct": None,
                "status": "Driver Unavailable \u2014 Auditor Judgment Required",
            },
            {
                "account_name": "Accrued Utilities",
                "recorded_balance": 8_200.00,
                "annual_driver": round(prior_opex * 0.02, 2),
                "driver_source": "Estimated from operating expenses (2% allocation)",
                "months_to_accrue": 1,
                "expected_balance": round(prior_opex * 0.02 / 12, 2),
                "variance": round(8_200 - (prior_opex * 0.02 / 12), 2),
                "variance_pct": round((8_200 - (prior_opex * 0.02 / 12)) / (prior_opex * 0.02 / 12), 4),
                "status": "Reasonable",
            },
            {
                "account_name": "Accrued Legal Fees",
                "recorded_balance": 35_000.00,
                "annual_driver": None,
                "driver_source": "Legal obligations may be present \u2014 practitioner should evaluate whether legal confirmation is warranted",
                "months_to_accrue": 1,
                "expected_balance": None,
                "variance": None,
                "variance_pct": None,
                "status": "Driver Unavailable \u2014 Auditor Judgment Required",
            },
            {
                "account_name": "Warranty Reserve",
                "recorded_balance": 18_750.00,
                "annual_driver": None,
                "driver_source": "Reasonableness typically relies on warranty claims history \u2014 practitioner should evaluate whether claims data is available",
                "months_to_accrue": 1,
                "expected_balance": None,
                "variance": None,
                "variance_pct": None,
                "status": "Driver Unavailable \u2014 Auditor Judgment Required",
            },
        ],
        "expected_accrual_checklist": [
            {
                "expected_name": "Payroll Accrual",
                "detected": True,
                "balance": 142_000.00,
                "risk_if_absent": "Understated labor costs",
                "basis": "Payroll expense \u00d7 stub period",
                "recommended_action": "",
            },
            {
                "expected_name": "Interest Accrual",
                "detected": True,
                "balance": 24_500.00,
                "risk_if_absent": "Understated financing costs",
                "basis": "Debt \u00d7 rate \u00d7 stub period",
                "recommended_action": "",
            },
            {
                "expected_name": "Tax Accrual",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated tax liabilities",
                "basis": "Current period tax provision",
                "recommended_action": "Verify entity tax status (LLC pass-through may explain absence)",
            },
            {
                "expected_name": "Rent Accrual",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated occupancy costs",
                "basis": "Lease obligations under ASC 842",
                "recommended_action": "Confirm no lease obligations exist under ASC 842",
            },
            {
                "expected_name": "Utilities Accrual",
                "detected": True,
                "balance": 8_200.00,
                "risk_if_absent": "Understated operating costs",
                "basis": "Utility expense stub period",
                "recommended_action": "",
            },
            {
                "expected_name": "Insurance Accrual",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated insurance obligations",
                "basis": "Insurance premium obligations",
                "recommended_action": "Confirm insurance premium payment timing",
            },
            {
                "expected_name": "Warranty Accrual",
                "detected": True,
                "balance": 18_750.00,
                "risk_if_absent": "Understated contingent liabilities",
                "basis": "Historical warranty claim rate \u00d7 sales",
                "recommended_action": "",
            },
            {
                "expected_name": "Bonus Accrual",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated compensation",
                "basis": "Performance-based compensation",
                "recommended_action": "Confirm no bonus or incentive arrangements exist",
            },
            {
                "expected_name": "Legal Accrual",
                "detected": True,
                "balance": 35_000.00,
                "risk_if_absent": "Understated legal obligations",
                "basis": "ASC 450-20 loss contingencies",
                "recommended_action": "",
            },
            {
                "expected_name": "Professional Fees",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated service obligations",
                "basis": "Professional services",
                "recommended_action": "Confirm no unpaid professional service obligations",
            },
            {
                "expected_name": "Vacation / PTO",
                "detected": False,
                "balance": None,
                "risk_if_absent": "Understated PTO liability",
                "basis": "Estimated unused PTO liability",
                "recommended_action": "Inquire whether entity accrues PTO liability",
            },
        ],
        "deferred_revenue_analysis": {
            "deferred_balance": 60_550.00,
            "total_revenue": 6_850_000.00,
            "deferred_pct_of_revenue": round((60_550 / 6_850_000) * 100, 4),
        },
        "findings": [
            {
                "area": "Accrual Completeness",
                "finding": f"Accrual-to-run-rate ratio of {ratio:.1f}% is below the 50% threshold after excluding Deferred Revenue",
                "risk": "High",
                "action_required": "The auditor may consider requesting management's schedule of accrued liabilities.",
            },
            {
                "area": "Accrued Payroll",
                "finding": f"Balance of $142,000 exceeds expected estimate by {abs(payroll_var_pct):.0%}",
                "risk": "Moderate",
                "action_required": "The auditor may consider requesting the accrued payroll accrual schedule.",
            },
            {
                "area": "Missing Accruals",
                "finding": "6 expected accrual type(s) not identified in TB: Tax Accrual, Rent Accrual, Insurance Accrual, Bonus Accrual, Professional Fees and 1 more",
                "risk": "High",
                "action_required": "The auditor may consider asking management whether these accrual types apply to the entity.",
            },
            {
                "area": "Deferred Revenue",
                "finding": "Deferred Revenue balance of $60,550 (contract liabilities, ASC 606) is excluded from the ratio and listed separately",
                "risk": "Moderate",
                "action_required": "The auditor may consider requesting the deferred revenue rollforward schedule.",
            },
            {
                "area": "Reasonableness Testing",
                "finding": "3 account(s) could not be tested against a run-rate driver",
                "risk": "Low",
                "action_required": "The auditor may consider requesting supporting documentation for these accounts.",
            },
        ],
        "suggested_procedures": [
            {
                "priority": "High",
                "area": "Accrual Completeness",
                "procedure": f"Accrual-to-run-rate ratio of {ratio:.1f}% is below the 50% minimum threshold. Request management's accrual schedule and supporting calculations for all identified accrual accounts. Perform cutoff testing around the period end date.",
            },
            {
                "priority": "High",
                "area": "Missing Accruals",
                "procedure": "6 expected accrual type(s) not identified in the trial balance. Inquire with management regarding Tax Accrual, Rent Accrual, Insurance Accrual, Bonus Accrual, and 2 other categories. Obtain written representation regarding completeness of accrued liabilities.",
            },
            {
                "priority": "Moderate",
                "area": "Deferred Revenue",
                "procedure": "Deferred Revenue balance of $60,550 requires ASC 606 completeness verification. Obtain the deferred revenue rollforward. Confirm all balances relate to unfulfilled performance obligations as of the balance sheet date.",
            },
            {
                "priority": "Moderate",
                "area": "Accrued Payroll",
                "procedure": "Obtain accrued payroll accrual schedule. Compare to management's accrual methodology documentation.",
            },
            {
                "priority": "Moderate",
                "area": "General Completeness",
                "procedure": "Review post-period-end disbursements for items that should have been accrued at period end. Scan unrecorded liability search results for omitted accruals.",
            },
        ],
    }

    pdf = generate_accrual_completeness_memo(
        report_result,
        "example_company_tb_fy2025.csv",
        client_name=CLIENT,
        period_tested=PERIOD,
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Trial Balance \u2014 FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("19_accrual_completeness.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 20. FLUX EXPECTATIONS MEMO
# ─────────────────────────────────────────────────────────────────────
def gen_flux_expectations() -> None:
    from flux_expectations_memo import generate_flux_expectations_memo

    flux_result = {
        "items": [
            {
                "account": "Revenue — Consulting Services",
                "type": "Revenue",
                "prior": 3_600_000.00,
                "current": 4_250_000.00,
                "delta_amount": 650_000.00,
                "display_percent": "+18.1%",
                "risk_level": "high",
                "variance_indicators": ["material_change", "exceeds_threshold"],
                "account_note": "(largest revenue line; total entity revenue = $6,850,000)",
            },
            {
                "account": "Marketing & Advertising",
                "type": "Expense",
                "prior": 120_000.00,
                "current": 195_000.00,
                "delta_amount": 75_000.00,
                "display_percent": "+62.5%",
                "risk_level": "high",
                "variance_indicators": ["material_change", "percentage_outlier"],
                "footnote": (
                    "Marketing & Advertising may represent a sub-account within Other Operating "
                    "Expenses ($795,000). Auditor should confirm account hierarchy and verify "
                    "the balance is not double-counted in the expense category analysis (see WP-ECA)."
                ),
            },
            {
                "account": "Cash and Cash Equivalents",
                "type": "Asset",
                "prior": 776_750.00,
                "current": 1_245_000.00,
                "delta_amount": 468_250.00,
                "display_percent": "+60.3%",
                "risk_level": "medium",
                "variance_indicators": ["material_change"],
            },
            {
                "account": "Accounts Receivable",
                "type": "Asset",
                "prior": 520_000.00,
                "current": 680_000.00,
                "delta_amount": 160_000.00,
                "display_percent": "+30.8%",
                "risk_level": "medium",
                "variance_indicators": ["material_change"],
            },
            {
                "account": "Professional Development & Training",
                "type": "Expense",
                "prior": 85_000.00,
                "current": 128_000.00,
                "delta_amount": 43_000.00,
                "display_percent": "+50.6%",
                "risk_level": "medium",
                "variance_indicators": ["percentage_outlier"],
            },
            {
                "account": "Technology & Software",
                "type": "Expense",
                "prior": 145_000.00,
                "current": 198_000.00,
                "delta_amount": 53_000.00,
                "display_percent": "+36.6%",
                "risk_level": "medium",
                "variance_indicators": ["material_change"],
            },
            {
                "account": "Rent & Occupancy",
                "type": "Expense",
                "prior": 240_000.00,
                "current": 295_000.00,
                "delta_amount": 55_000.00,
                "display_percent": "+22.9%",
                "risk_level": "medium",
                "variance_indicators": ["material_change"],
            },
            {
                "account": "Accrued Liabilities",
                "type": "Liability",
                "prior": 180_000.00,
                "current": 255_000.00,
                "delta_amount": 75_000.00,
                "display_percent": "+41.7%",
                "risk_level": "medium",
                "variance_indicators": ["material_change"],
            },
        ],
        "summary": {
            "total_items": 247,
            "high_risk_count": 2,
            "medium_risk_count": 6,
            "threshold": 50_000,
        },
    }

    expectations = {
        "Revenue — Consulting Services": {
            "auditor_expectation": (
                "Revenue was expected to increase approximately 10-15% based on the "
                "new enterprise client contracts signed in Q2 2025 and the expanded "
                "scope of the Apex Industries engagement."
            ),
            "auditor_explanation": (
                "The 18.1% increase exceeds initial expectations. Per discussion with "
                "management, the additional growth is attributable to two unplanned "
                "project extensions with Northwind Corp ($180K) and early recognition "
                "of the Phase 2 deliverables on the Titan project. Management has "
                "provided supporting contracts and milestone documentation."
            ),
        },
        "Marketing & Advertising": {
            "auditor_expectation": (
                "Marketing spend was expected to remain flat or increase modestly "
                "(5-10%) based on the approved FY2025 budget."
            ),
            "auditor_explanation": (
                "The 62.5% increase is primarily driven by the Q3 brand repositioning "
                "campaign ($45K) and the October industry conference sponsorship ($22K). "
                "Both items were approved by the Board in July 2025 as an amendment to "
                "the original marketing budget. Supporting approvals have been obtained."
            ),
        },
        "Cash and Cash Equivalents": {
            "auditor_expectation": (
                "Cash was expected to increase moderately due to improved operating "
                "cash flow from revenue growth, partially offset by debt repayments."
            ),
            "auditor_explanation": (
                "The 60.3% increase is consistent with strong operating cash flows "
                "($1.3M) less capital expenditures ($470K) and debt service ($370K). "
                "The increase reconciles to the cash flow statement within $0 variance."
            ),
        },
    }

    pdf = generate_flux_expectations_memo(
        flux_result,
        expectations,
        "example_company_flux_analysis.csv",
        client_name=CLIENT,
        period_tested="FY 2024 vs. FY 2025",
        prepared_by=PREPARED,
        reviewed_by=REVIEWED,
        workpaper_date=WP_DATE,
        source_document_title="Flux Analysis — FY2024 vs FY2025",
        source_context_note=ERP_NOTE,
    )
    save_pdf("20_flux_expectations.pdf", pdf)


# ─────────────────────────────────────────────────────────────────────
# 21. ANOMALY SUMMARY REPORT
# ─────────────────────────────────────────────────────────────────────
def gen_anomaly_summary() -> None:
    """Render the anomaly summary through the production generator.

    Sprint 813: this used to rebuild the PDF by hand (~230 lines) because the
    real ``AnomalySummaryGenerator`` loads its inputs from the database. The
    copy drifted — its disclaimer no longer matched production, and it
    ignored Enterprise branding. ``render_anomaly_summary_pdf`` is the
    database-free half of the real generator, so the sample now shows exactly
    what a customer receives.
    """
    from datetime import date, datetime
    from types import SimpleNamespace

    from anomaly_summary_generator import render_anomaly_summary_pdf
    from engagement_model import ToolName, ToolRunStatus
    from follow_up_items_model import FollowUpSeverity

    engagement = SimpleNamespace(period_start=date(2025, 1, 1), period_end=date(2025, 12, 31))

    run_log = [
        (ToolName.TRIAL_BALANCE, ["2026-02-09 16:05", "2026-02-10 14:32"]),
        (ToolName.JOURNAL_ENTRY_TESTING, ["2026-02-10 17:40", "2026-02-11 09:15"]),
        (ToolName.AP_TESTING, ["2026-02-11 10:48"]),
        (ToolName.PAYROLL_TESTING, ["2026-02-11 11:22"]),
        (ToolName.REVENUE_TESTING, ["2026-02-11 15:10", "2026-02-12 08:45"]),
        (ToolName.AR_AGING, ["2026-02-12 10:30"]),
        (ToolName.FIXED_ASSET_TESTING, ["2026-02-12 16:20", "2026-02-13 09:40", "2026-02-13 14:05"]),
        (ToolName.BANK_RECONCILIATION, ["2026-02-13 16:55", "2026-02-14 09:00"]),
    ]
    # Sprint 887 (OUT-20): each run's status and flag count, as the recorder stores them.
    # Payroll flagged nothing; the first bank rec run failed and the rerun flagged 2 items
    # that were not captured as follow-up items.
    flag_counts = {
        ToolName.TRIAL_BALANCE: 18,
        ToolName.JOURNAL_ENTRY_TESTING: 163,
        ToolName.AP_TESTING: 10,
        ToolName.PAYROLL_TESTING: 0,
        ToolName.REVENUE_TESTING: 8,
        ToolName.AR_AGING: 5,
        ToolName.FIXED_ASSET_TESTING: 14,
        ToolName.BANK_RECONCILIATION: 2,
    }
    tool_runs: list[SimpleNamespace] = []
    for n, (tool, stamps) in enumerate(run_log, 1):
        for run_number, stamp in enumerate(stamps, 1):
            failed = tool == ToolName.BANK_RECONCILIATION and run_number == 1
            tool_runs.append(
                SimpleNamespace(
                    id=len(tool_runs) + 1,
                    tool_name=tool,
                    run_number=run_number,
                    run_at=datetime.strptime(stamp, "%Y-%m-%d %H:%M"),
                    status=ToolRunStatus.FAILED if failed else ToolRunStatus.COMPLETED,
                    flag_count=None if failed else flag_counts[tool],
                )
            )

    high, medium, low = FollowUpSeverity.HIGH, FollowUpSeverity.MEDIUM, FollowUpSeverity.LOW
    anomalies = [
        (ToolName.JOURNAL_ENTRY_TESTING, high, "3 unbalanced journal entries where debits do not equal credits"),
        (
            ToolName.JOURNAL_ENTRY_TESTING,
            high,
            "4 journal entries posted on US federal holidays (Thanksgiving, Christmas)",
        ),
        (
            ToolName.JOURNAL_ENTRY_TESTING,
            medium,
            "156 entries clustered in last 3 days of each month (10.4% flag rate)",
        ),
        (ToolName.AP_TESTING, high, "2 exact duplicate payments totaling $14,200 to vendor 'Apex Office Solutions'"),
        (ToolName.AP_TESTING, high, "3 payments processed before invoice date — potential prepayment anomaly"),
        (ToolName.AP_TESTING, medium, "5 payments just below $10,000 approval threshold on consecutive dates"),
        (
            ToolName.REVENUE_TESTING,
            medium,
            "7 entries with potential cut-off risk — revenue recorded within 3 days of period end",
        ),
        (ToolName.REVENUE_TESTING, medium, "Single customer represents 38% of total revenue — concentration risk"),
        (ToolName.FIXED_ASSET_TESTING, medium, "2 assets with accumulated depreciation exceeding original cost"),
        (
            ToolName.FIXED_ASSET_TESTING,
            low,
            "12 fully depreciated assets still in use — potential impairment indicator",
        ),
        (ToolName.AR_AGING, low, "Allowance-to-receivable ratio of 2.1% — below industry benchmark of 3–5%"),
        (ToolName.AR_AGING, low, "3 customers exceeding credit limits totaling $142,000 over-limit"),
    ]
    follow_up_items = [
        SimpleNamespace(tool_source=tool.value, severity=severity, description=description)
        for tool, severity, description in anomalies
    ]

    pdf_bytes = render_anomaly_summary_pdf(CLIENT, engagement, tool_runs, follow_up_items)
    save_pdf("21_anomaly_summary.pdf", pdf_bytes)


# ─────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────
GENERATORS = [
    ("Trial Balance Diagnostic", gen_tb_diagnostic),
    ("Financial Statements", gen_financial_statements),
    ("Journal Entry Testing", gen_je_testing),
    ("AP Payment Testing", gen_ap_testing),
    ("Payroll & Employee Testing", gen_payroll_testing),
    ("Revenue Testing", gen_revenue_testing),
    ("AR Aging Analysis", gen_ar_aging),
    ("Fixed Asset Testing", gen_fixed_asset_testing),
    ("Inventory Testing", gen_inventory_testing),
    ("Bank Reconciliation", gen_bank_rec),
    ("Three-Way Match", gen_three_way_match),
    ("Multi-Period Comparison", gen_multi_period),
    ("Sampling — Design Phase", gen_sampling_design),
    ("Sampling — Evaluation Phase", gen_sampling_evaluation),
    ("Currency Conversion", gen_currency_conversion),
    ("Pre-Flight Report", gen_preflight),
    ("Population Profile", gen_population_profile),
    ("Expense Category Analytics", gen_expense_category),
    ("Accrual Completeness", gen_accrual_completeness),
    ("Flux Expectations", gen_flux_expectations),
    ("Anomaly Summary", gen_anomaly_summary),
]


if __name__ == "__main__":
    print("\nPaciolus Sample Report Generator")
    print(f"{'=' * 50}")
    print(f"Client: {CLIENT}")
    print(f"Output: {OUTPUT_DIR}\n")

    success = 0
    failed = 0

    for name, fn in GENERATORS:
        try:
            print(f"Generating: {name}...")
            fn()
            success += 1
        except Exception as e:
            print(f"  [FAIL] {name}: {e}")
            import traceback

            traceback.print_exc()
            failed += 1

    print(f"\n{'=' * 50}")
    print(f"Complete: {success} succeeded, {failed} failed")
    print(f"PDFs saved to: {OUTPUT_DIR}")
