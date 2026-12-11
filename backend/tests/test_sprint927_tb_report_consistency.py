"""Sprint 927: the TB diagnostic report's counts, coverage and intake figures agree with what it shows.

Found on production 2026-12-11 (CEO's Sprint 925 check file, 19 accounts, one $50,000 round-dollar
exception, six materiality-coverage rows):

- "Flagged Value (Material) $508,900" against a $340,900 TB and "Risk-Weighted Coverage 100.0%": the
  PDF summed the coverage rows, which its own coverage section says are excluded from risk scoring.
- "Items Flagged 8 — 3 High, 5 Medium" (screen and PDF) for a TB whose score breakdown had one flag:
  the risk summary counted the coverage rows, plus a failed balance-sheet check no surface showed.
- The Data Intake Summary printed defaults ("0 unrecognized", "100%", "no issues") for every file,
  because the export input dropped ``data_quality``.
- "✓ OUT OF BALANCE".
"""

from __future__ import annotations

import io
import json
import logging

import pandas as pd
import pytest
from reportlab.platypus import Table

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming
from audit.risk_summary import build_risk_summary, material_exception_coverage, structural_findings
from pdf.sections.diagnostic import (
    NOT_CHECKED,
    NOT_REPORTED,
    render_data_intake_summary,
    render_executive_summary,
)
from pdf.styles import create_classical_styles
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.schemas import AuditResultInput

# The CEO's check file, as tab-separated text (Sprint 925 makes UTF-16 read the same).
_ROWS = [
    ("1000", "Cash - Operating", "48250.00", ""),
    ("1100", "Accounts Receivable", "31600.00", ""),
    ("1200", "Inventory", "22400.00", ""),
    ("1300", "Prepaid Expenses", "3150.00", ""),
    ("1500", "Equipment", "64000.00", ""),
    ("1510", "Accumulated Depreciation - Equipment", "", "18200.00"),
    ("2000", "Accounts Payable", "", "19850.00"),
    ("2100", "Accrued Liabilities", "", "6400.00"),
    ("2500", "Notes Payable", "", "40000.00"),
    ("3000", "Owner's Capital", "", "50000.00"),
    ("3100", "Retained Earnings", "", "23950.00"),
    ("4000", "Sales Revenue", "", "182500.00"),
    ("5000", "Cost of Goods Sold", "104300.00", ""),
    ("6000", "Salaries and Wages", "38700.00", ""),
    ("6100", "Rent Expense", "14400.00", ""),
    ("6200", "Utilities", "4100.00", ""),
    ("6300", "Cafe & Meals Expense", "1250.00", ""),
    ("6400", "Depreciation Expense", "6400.00", ""),
    ("6500", "Interest Expense", "2350.00", ""),
]
_TSV = ("Account Number\tAccount Name\tDebit\tCredit\n" + "".join("\t".join(r) + "\n" for r in _ROWS)).encode()


def _coverage(amount: float, severity: str = "high") -> dict:
    return {
        "account": "4000 — Sales Revenue",
        "anomaly_type": "revenue_concentration",
        "severity": severity,
        "materiality": "material",
        "coverage_analysis": True,
        "amount": amount,
    }


_EXCEPTION = {
    "account": "3000 — Owner's Capital",
    "anomaly_type": "rounding_anomaly",
    "severity": "medium",
    "materiality": "material",
    "amount": 50000.0,
}


@pytest.fixture(scope="module")
def analysis() -> dict:
    """The analysis as the app receives it: through the API response model, as JSON."""
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(_TSV, "check.txt", materiality_threshold=500.0)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


@pytest.fixture(scope="module")
def export_payload(analysis: dict) -> dict:
    """What the PDF renderer reads after the app posts the analysis back to /export/pdf."""
    return AuditResultInput.model_validate({**analysis, "filename": "check.txt"}).export_dict()


def _story_text(story: list) -> str:
    parts: list[str] = []
    for flow in story:
        if isinstance(flow, Table):
            for row in flow._cellvalues:
                parts.append(" | ".join(c.getPlainText() if hasattr(c, "getPlainText") else str(c) for c in row))
        elif hasattr(flow, "getPlainText"):
            parts.append(flow.getPlainText())
    return "\n".join(parts)


def _render(fn, payload: dict, *args) -> str:
    story: list = []
    fn(story, create_classical_styles(), payload, *args)
    return _story_text(story)


class TestRiskSummaryExcludesCoverageRows:
    def test_coverage_rows_are_not_counted(self):
        summary = build_risk_summary([_coverage(182500.0), _coverage(104300.0, "medium"), _EXCEPTION])
        assert summary["total_anomalies"] == 1
        assert (summary["high_severity"], summary["medium_severity"], summary["low_severity"]) == (0, 1, 0)

    def test_type_counts_still_include_them(self):
        summary = build_risk_summary([_coverage(182500.0), _EXCEPTION])
        assert summary["anomaly_types"]["revenue_concentration"] == 1

    def test_structural_findings(self):
        assert structural_findings([_coverage(1.0), _EXCEPTION]) == [_EXCEPTION]


class TestMaterialExceptionCoverage:
    def test_excludes_coverage_rows_and_the_out_of_balance_entry(self):
        oob = {"anomaly_type": "tb_out_of_balance", "materiality": "material", "amount": 999999.0}
        flagged, pct = material_exception_coverage([_coverage(458900.0), _EXCEPTION, oob], 340900)
        assert flagged == 50000
        assert round(float(pct), 1) == 14.7

    def test_capped_and_zero_safe(self):
        assert material_exception_coverage([_EXCEPTION], 1000)[1] == 100
        assert material_exception_coverage([_EXCEPTION], 0)[1] == 0


class TestTheCheckFile:
    def test_screen_counts(self, analysis):
        rs = analysis["risk_summary"]
        # Owner's Capital round amount + the failed balance-sheet check; no coverage rows.
        assert (rs["total_anomalies"], rs["high_severity"], rs["medium_severity"]) == (2, 0, 2)
        assert analysis["material_count"] == 1

    def test_the_export_keeps_data_quality_and_the_balance_sheet_check(self, export_payload):
        assert export_payload["data_quality"]["unrecognized_types"] == 1
        assert export_payload["data_quality"]["null_account_codes"] == 0
        bsv = export_payload["balance_sheet_validation"]
        assert bsv["is_balanced"] is False
        assert float(bsv["current_period_earnings"]) == 15100.0

    def test_pdf_coverage_matches_the_exceptions(self, export_payload):
        text = _render(render_executive_summary, export_payload)
        assert "$50,000.00" in text and "14.7%" in text
        assert "$508,900.00" not in text and "100.0%" not in text

    def test_pdf_shows_the_balance_sheet_check_it_counts(self, export_payload):
        text = _render(render_executive_summary, export_payload)
        assert "Balance Sheet Equation Check" in text
        assert "Liabilities + Equity + Current-Period Earnings" in text
        assert "1 unclassified account totalling $4,100.00 is not in these totals" in text

    def test_pdf_intake_reports_the_unclassified_account(self, export_payload):
        text = _render(render_data_intake_summary, export_payload, "check.txt")
        assert "Unrecognized Account Types | 1" in text
        assert f"Duplicate Account Codes | {NOT_CHECKED}" in text
        assert "No data quality issues" not in text
        assert "1 account could not be classified" in text


class TestIntakeWithoutDataQuality:
    def test_values_not_supplied_are_not_printed_as_zero(self):
        text = _render(render_data_intake_summary, {"row_count": 10}, "old.csv")
        assert f"Unrecognized Account Types | {NOT_REPORTED}" in text
        assert f"Null / Blank Account Codes | {NOT_REPORTED}" in text
        assert f"Data Completeness | {NOT_REPORTED}" in text
        assert "No data quality issues" not in text

    def test_a_clean_file_still_says_so(self):
        dq = {"totals_rows_excluded": 0, "null_account_codes": 0, "unrecognized_types": 0, "completeness_score": 100}
        text = _render(render_data_intake_summary, {"row_count": 10, "data_quality": dq}, "clean.csv")
        assert "No data quality issues were identified" in text
        assert "Rows Accepted | 10" in text

    def test_an_excluded_totals_row_is_skipped_not_accepted(self):
        dq = {"totals_rows_excluded": 1, "null_account_codes": 0, "unrecognized_types": 0, "completeness_score": 100}
        text = _render(render_data_intake_summary, {"row_count": 11, "data_quality": dq}, "totals.csv")
        assert "Rows Submitted | 11" in text and "Rows Accepted | 10" in text
        assert "Rows Rejected / Skipped | 1" in text


class TestExecutiveSummaryBadge:
    def _payload(self, balanced: bool) -> dict:
        return {
            "balanced": balanced,
            "difference": 0 if balanced else 100,
            "total_debits": 1000,
            "total_credits": 1000 if balanced else 900,
            "row_count": 2,
            "materiality_threshold": 0,
            "abnormal_balances": [],
        }

    def test_no_check_mark_when_out_of_balance(self):
        text = _render(render_executive_summary, self._payload(False))
        assert "OUT OF BALANCE" in text and "✓" not in text

    def test_check_mark_when_balanced(self):
        assert "✓" in _render(render_executive_summary, self._payload(True))

    def test_no_balance_sheet_section_when_the_check_passed_or_is_absent(self):
        payload = self._payload(True)
        assert "Balance Sheet Equation Check" not in _render(render_executive_summary, payload)
        payload["balance_sheet_validation"] = {"is_balanced": True}
        assert "Balance Sheet Equation Check" not in _render(render_executive_summary, payload)


def test_multi_sheet_counts_exclude_coverage_rows():
    """The consolidated path never had the Sprint 668 split: its counts and score took coverage rows."""
    output = io.BytesIO()
    accounts = pd.DataFrame(
        {
            "Account Name": [
                "Cash",
                "Accounts Receivable",
                "Accounts Payable",
                "Common Stock",
                "Sales Revenue",
                "Cost of Goods Sold",
            ],
            "Debit": [60000, 20000, 0, 0, 0, 70000],
            "Credit": [0, 0, 30000, 50000, 70000, 0],
        }
    )
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        accounts.to_excel(writer, sheet_name="A", index=False)
        accounts.to_excel(writer, sheet_name="B", index=False)
    logging.disable(logging.CRITICAL)
    try:
        result = audit_trial_balance_multi_sheet(
            file_bytes=output.getvalue(), filename="m.xlsx", selected_sheets=["A", "B"], materiality_threshold=500
        )
    finally:
        logging.disable(logging.NOTSET)
    coverage = [ab for ab in result["abnormal_balances"] if ab.get("coverage_analysis")]
    assert coverage, "fixture must produce coverage rows"
    structural = [ab for ab in result["abnormal_balances"] if not ab.get("coverage_analysis")]
    assert result["risk_summary"]["total_anomalies"] == len(structural)
    assert result["material_count"] == sum(1 for ab in structural if ab.get("materiality") == "material")
