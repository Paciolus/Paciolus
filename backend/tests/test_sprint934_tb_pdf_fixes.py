"""Sprint 934: TB diagnostic PDF — what the 2026-12-11 evaluation found on the page.

``reports/tb-evaluation-2026-12-11.md``:
- P2-1  the Going Concern bullets printed raw markup (``<b>Net Liability Position</b><br/>...``),
        and the metric line had no "$" ("Net Liability Position: -109,000.00").
- P2-2  "Population Composition" was in the contents but never rendered (the export model keeps
        the category totals under ``analytics`` only).
- P2-3  the exception tables said amounts were signed; they are unsigned. The side is now marked.
- P2-15 a failed analysis exported a PDF of defaults ("OUT OF BALANCE - Variance of $0.00",
        "LOW (0.0/100)"); the exports now refuse it.
- P3    "$-155,000.00"; "Rows Analyzed 19" beside "Rows Accepted 18"; headings at a page foot.

Each PDF test runs the real round trip: pipeline -> response model -> JSON -> export model -> PDF.
"""

from __future__ import annotations

import io
import json
import logging
from unittest.mock import patch

import httpx
import pypdf
import pytest

from audit.pipeline import audit_trial_balance_streaming
from export.serializers.pdf import serialize_audit_pdf
from going_concern_engine import _usd
from pdf.sections.diagnostic import _balance_side, _gc_metric_line, _money
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.schemas import AuditResultInput

# The evaluation's distressed TB (c15): net liabilities, a working-capital deficit and a loss.
_DISTRESS = b"""Account Number,Account Name,Debit,Credit
1000,Cash,3000,
1100,Accounts Receivable,20000,
1500,Equipment,50000,
1510,Accumulated Depreciation,,30000
2000,Accounts Payable,,70000
2100,Line of Credit,,60000
2700,Long-Term Debt,,40000
3000,Common Stock,,10000
3100,Retained Earnings,74000,
4000,Sales,,120000
5000,Cost of Goods Sold,90000,
6000,Wages,60000,
6100,Rent,18000,
6200,Interest Expense,9000,
6300,Depreciation Expense,6000,
"""

# Abnormal balances on both sides (c08): credit Cash, debit Accounts Payable.
_ABNORMAL = b"""Account Number,Account Name,Debit,Credit
1000,Cash,,4200
1100,Accounts Receivable,20000,
1200,Inventory,30000,
2000,Accounts Payable,3100,
3000,Common Stock,,20000
4000,Sales Revenue,,60000
5000,Cost of Goods Sold,31100,
"""


def _api(csv: bytes, materiality: float = 1000.0) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(csv, "tb.csv", materiality_threshold=materiality)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


def _pdf_text(api: dict) -> str:
    pdf = serialize_audit_pdf(AuditResultInput.model_validate({**api, "filename": "tb.csv"}))
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    return "\n".join(f"=====PAGE {i + 1}=====\n" + (p.extract_text() or "") for i, p in enumerate(reader.pages))


@pytest.fixture(scope="module")
def distress_text() -> str:
    return _pdf_text(_api(_DISTRESS))


@pytest.fixture(scope="module")
def abnormal_text() -> str:
    return _pdf_text(_api(_ABNORMAL))


class TestGoingConcernBullets:
    def test_no_markup_is_printed(self, distress_text):
        assert "<b>" not in distress_text
        assert "<br/>" not in distress_text
        assert "<font" not in distress_text

    def test_the_metric_is_named_and_in_dollars(self, distress_text):
        assert "Total equity: -$127,000.00" in distress_text
        assert "Net Liability Position: -" not in distress_text

    @pytest.mark.parametrize(
        ("name", "metric", "threshold", "expected"),
        [
            ("Working Capital Deficit", -107000.0, 0.0, "Working capital: -$107,000.00 (threshold: $0.00)"),
            ("Net Loss", -63000.0, None, "Net income: -$63,000.00"),
            ("Revenue Decline", -25.0, -10.0, "Revenue change: -25.0% (threshold: -10.0%)"),
            ("High Leverage", 15.46, 3.0, "Debt-to-equity: 15.46x (threshold: 3.00x)"),
            ("Debt Covenant Breach", 2.0, None, "Covenants breached: 2"),
            ("Some Future Indicator", 1.5, None, "Some Future Indicator: 1.50"),
        ],
    )
    def test_metric_lines(self, name, metric, threshold, expected):
        assert _gc_metric_line(name, metric, threshold) == expected

    def test_an_indicator_without_a_metric_has_no_line(self):
        assert _gc_metric_line("Net Loss", None, None) == ""


class TestNegativeMoney:
    def test_sign_before_the_symbol(self):
        assert _money(-155000) == "-$155,000.00"
        assert _money(155000) == "$155,000.00"
        assert _money(None) == "$0.00"
        assert _usd(-180000.0) == "-$180,000.00"
        assert _usd(0.0) == "$0.00"

    def test_no_dollar_minus_in_the_report(self, distress_text):
        assert "$-" not in distress_text


class TestPopulationComposition:
    def test_the_section_listed_in_the_contents_renders(self, distress_text):
        assert "Population Composition" in distress_text.split("=====PAGE 3=====")[-1]
        assert "Account Type Count Balance % of Total" in distress_text

    def test_counts_come_from_every_account(self, abnormal_text):
        section = abnormal_text.split("Account Type Count Balance % of Total")[1].split("Each type's balance")[0]
        assert "Asset 3 " in section
        assert "Liability 1 " in section
        assert "Total 7 " in section

    def test_unclassified_accounts_carry_their_balance(self):
        api = _api(_ABNORMAL + b"9200,Zorbex Holding,4000,\n4100,Other,,4000\n")
        text = _pdf_text(api)
        assert api["analytics"]["excluded_accounts"]["count"] >= 1
        assert "Other / Unclassified" in text
        row = next(line for line in text.splitlines() if line.startswith("Other / Unclassified"))
        assert "$0.00" not in row


class TestExceptionAmounts:
    def test_no_claim_of_signed_amounts(self, abnormal_text):
        assert "signed balances" not in abnormal_text
        assert "Negative values indicate credit balances" not in abnormal_text

    def test_side_is_marked(self, abnormal_text):
        assert "$4,200.00 Cr" in abnormal_text  # credit-balance Cash
        assert "$3,100.00 Dr" in abnormal_text  # debit-balance Accounts Payable
        assert "\nSUM $" in abnormal_text
        assert "\nTOTAL $" not in abnormal_text

    @pytest.mark.parametrize(
        ("row", "side"),
        [
            ({"debit": 0.0, "credit": 4200.0, "amount": 4200.0}, " Cr"),
            ({"debit": 3100.0, "credit": 0.0, "amount": 3100.0}, " Dr"),
            ({"amount": -23400.0}, " Cr"),  # an older payload with a signed amount
            ({"amount": 23400.0}, ""),  # unsigned, side unknown
            ({"debit": 100.0, "credit": 100.0, "amount": 0.0}, ""),
        ],
    )
    def test_balance_side(self, row, side):
        assert _balance_side(row) == side


class TestRowsAnalyzed:
    def test_a_totals_row_is_not_counted_as_analyzed(self):
        text = _pdf_text(_api(_ABNORMAL + b",Total,84200,84200\n"))
        assert "Rows Accepted 7" in text
        analyzed = next(line for line in text.splitlines() if line.startswith("Rows Analyzed"))
        assert analyzed.endswith(" 7")


class TestHeadings:
    @pytest.mark.parametrize("fixture", ["distress_text", "abnormal_text"])
    def test_no_page_ends_on_a_heading(self, fixture, request):
        text = request.getfixturevalue(fixture)
        headings = {
            "Executive Summary",
            "Population Composition",
            "Diagnostic Score",
            "Exception Details",
            "Going Concern Indicators",
            "Limitations",
        }
        for page in text.split("=====PAGE ")[1:]:
            lines = [line.strip() for line in page.splitlines()[1:] if line.strip()]
            assert lines, "empty page"
            assert lines[-1] not in headings
            assert not lines[-1].startswith(("Items Above Materiality (", "Items Below Materiality ("))


_FAILED = {
    "status": "failed",
    "balanced": False,
    "total_debits": 0.0,
    "total_credits": 0.0,
    "difference": 0.0,
    "row_count": 0,
    "message": "ANALYSIS COULD NOT BE COMPLETED - The required Debit and Credit columns could not be identified.",
    "abnormal_balances": [],
    "has_risk_alerts": False,
    "materiality_threshold": 1000.0,
    "material_count": 0,
    "immaterial_count": 0,
    "filename": "signed.csv",
}


@pytest.mark.usefixtures("bypass_csrf")
class TestFailedAnalysisIsNotExported:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "path", ["/export/pdf", "/export/excel", "/export/csv/trial-balance", "/export/csv/anomalies"]
    )
    async def test_refused_with_the_analysis_message(self, override_auth_verified, path):
        from main import app

        with patch("export.serializers.pdf.generate_audit_report") as gen:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(path, json=_FAILED)
        assert response.status_code == 422, response.text
        assert "could not be identified" in response.text
        gen.assert_not_called()
