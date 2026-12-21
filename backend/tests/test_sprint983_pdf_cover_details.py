"""Sprint 983: the TB page's Engagement Details reach the PDF covers.

The panel's client name, fiscal year end, period, prepared by, reviewer and status
never left the page, and ``AuditResultInput`` did not declare most of them, so the
TB Diagnostic Summary cover read "—" whatever the user typed. The same gap applied to
the financial statements PDF and the four memos the TB page offers (pre-flight,
population profile, expense category, accrual completeness), whose covers did not
print the preparer and reviewer.

Each test reads the generated PDF's first page (the cover) back with pypdf.
"""

from __future__ import annotations

import io

import httpx
import pypdf
import pytest
from pydantic import ValidationError

from accrual_completeness_memo import generate_accrual_completeness_memo
from expense_category_memo import generate_expense_category_memo
from export.serializers.pdf import serialize_audit_pdf, serialize_financial_statements_pdf
from financial_statement_builder import FinancialStatementBuilder
from population_profile_memo import generate_population_profile_memo
from preflight_memo_generator import generate_preflight_memo
from shared.export_schemas import FinancialStatementsInput
from shared.schemas import AuditResultInput
from tests.test_export_pdf_contract import (
    _ACCRUAL_COMPLETENESS_FIXTURE,
    _POPULATION_PROFILE_FIXTURE,
    EXPENSE_CATEGORY_SAMPLE,
    _make_preflight_result,
)

EM_DASH = "\u2014"

BASE_AUDIT = {
    "status": "balanced",
    "balanced": True,
    "total_debits": 100000.0,
    "total_credits": 100000.0,
    "difference": 0.0,
    "row_count": 2,
    "message": "Balanced",
    "abnormal_balances": [],
    "has_risk_alerts": False,
    "materiality_threshold": 1000.0,
    "material_count": 0,
    "immaterial_count": 0,
    "filename": "tb.csv",
    "all_accounts": [
        {"account": "Cash", "debit": 100000.0, "credit": 0.0, "type": "asset"},
        {"account": "Revenue", "debit": 0.0, "credit": 100000.0, "type": "revenue"},
    ],
}

DETAILS = {
    "client_name": "Northwind Supply Co",
    "fiscal_year_end": "December 31, 2025",
    "engagement_period": "Year ended December 31, 2025",
    "prepared_by": "J. Preparer",
    "reviewed_by": "R. Reviewer",
    "report_status": "Final",
}

FS_PAYLOAD = {
    "lead_sheet_grouping": {"summaries": [{"category": "Assets", "debit": 50000.0, "credit": 0.0}]},
    "filename": "tb.csv",
}


def _fs_pdf(payload: FinancialStatementsInput) -> bytes:
    """The export pipeline's PDF path, without the streaming response."""
    statements = FinancialStatementBuilder(
        payload.lead_sheet_grouping.model_dump(exclude_unset=True),
        entity_name=payload.entity_name or "",
        period_end=payload.period_end or "",
    ).build()
    return serialize_financial_statements_pdf(payload, statements)


def _cover_text(pdf_bytes: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    # Collapse whitespace: the cover table may wrap a value across lines.
    return " ".join((reader.pages[0].extract_text() or "").split())


# ---------------------------------------------------------------------------
# TB Diagnostic Summary (/export/pdf)
# ---------------------------------------------------------------------------


class TestDiagnosticPdfCover:
    def test_cover_prints_the_entered_details(self):
        pdf = serialize_audit_pdf(AuditResultInput.model_validate({**BASE_AUDIT, **DETAILS}))
        cover = _cover_text(pdf)
        assert "Client Northwind Supply Co" in cover
        assert "Fiscal Year End December 31, 2025" in cover
        assert "Period Year ended December 31, 2025" in cover
        assert "Prepared by (entered by user) J. Preparer" in cover
        assert "Reviewer (entered by user) R. Reviewer" in cover
        assert "Status (entered by user) Final" in cover

    def test_blank_details_print_a_dash(self):
        cover = _cover_text(serialize_audit_pdf(AuditResultInput.model_validate(BASE_AUDIT)))
        assert f"Client {EM_DASH}" in cover
        assert f"Fiscal Year End {EM_DASH}" in cover
        assert f"Prepared by (entered by user) {EM_DASH}" in cover
        assert f"Reviewer (entered by user) {EM_DASH}" in cover
        assert "Status (entered by user) Draft" in cover
        assert "Period " not in cover  # the period row is left out when blank

    def test_signoff_block_still_needs_include_signoff(self):
        """The cover prints the names; the deprecated signoff section stays off."""
        reader = pypdf.PdfReader(
            io.BytesIO(serialize_audit_pdf(AuditResultInput.model_validate({**BASE_AUDIT, **DETAILS})))
        )
        later = " ".join(" ".join((p.extract_text() or "").split()) for p in reader.pages[1:])
        assert "J. Preparer" not in later

    @pytest.mark.parametrize(
        "field", ["client_name", "fiscal_year_end", "engagement_period", "prepared_by", "reviewed_by"]
    )
    def test_free_text_fields_are_capped_at_200(self, field):
        AuditResultInput.model_validate({**BASE_AUDIT, field: "x" * 200})
        with pytest.raises(ValidationError):
            AuditResultInput.model_validate({**BASE_AUDIT, field: "x" * 201})

    def test_status_is_draft_or_final_only(self):
        with pytest.raises(ValidationError):
            AuditResultInput.model_validate({**BASE_AUDIT, "report_status": "Approved"})

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    async def test_route_round_trip(self, override_auth_verified):
        from main import app

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/export/pdf", json={**BASE_AUDIT, **DETAILS})
            too_long = await client.post("/export/pdf", json={**BASE_AUDIT, "prepared_by": "x" * 201})

        assert response.status_code == 200
        cover = _cover_text(response.content)
        assert "Client Northwind Supply Co" in cover
        assert "Prepared by (entered by user) J. Preparer" in cover
        assert "Reviewer (entered by user) R. Reviewer" in cover
        assert too_long.status_code == 422


# ---------------------------------------------------------------------------
# Financial statements PDF (/export/financial-statements?format=pdf)
# ---------------------------------------------------------------------------


class TestFinancialStatementsPdfCover:
    def test_cover_prints_the_entered_details(self):
        payload = FinancialStatementsInput.model_validate(
            {
                **FS_PAYLOAD,
                "entity_name": "Northwind Supply Co",
                "period_end": "December 31, 2025",
                "prepared_by": "J. Preparer",
                "reviewed_by": "R. Reviewer",
                "report_status": "Final",
            }
        )
        cover = _cover_text(_fs_pdf(payload))
        assert "Client Northwind Supply Co" in cover
        assert "Fiscal Year End December 31, 2025" in cover
        assert "Prepared by (entered by user) J. Preparer" in cover
        assert "Reviewer (entered by user) R. Reviewer" in cover
        assert "Status (entered by user) Final" in cover

    def test_blank_details_print_a_dash(self):
        cover = _cover_text(_fs_pdf(FinancialStatementsInput.model_validate(FS_PAYLOAD)))
        # Was "Client Financial Statements" (the title fallback), not a dash.
        assert f"Client {EM_DASH}" in cover
        assert f"Prepared by (entered by user) {EM_DASH}" in cover
        assert "Status (entered by user) Draft" in cover

    @pytest.mark.parametrize("field", ["entity_name", "period_end", "prepared_by", "reviewed_by"])
    def test_free_text_fields_are_capped_at_200(self, field):
        with pytest.raises(ValidationError):
            FinancialStatementsInput.model_validate({**FS_PAYLOAD, field: "x" * 201})


# ---------------------------------------------------------------------------
# The four memos on the TB page
# ---------------------------------------------------------------------------

_MEMOS = [
    pytest.param(generate_preflight_memo, _make_preflight_result, id="preflight"),
    pytest.param(generate_population_profile_memo, lambda: _POPULATION_PROFILE_FIXTURE, id="population_profile"),
    pytest.param(generate_expense_category_memo, lambda: EXPENSE_CATEGORY_SAMPLE, id="expense_category"),
    pytest.param(generate_accrual_completeness_memo, lambda: _ACCRUAL_COMPLETENESS_FIXTURE, id="accrual_completeness"),
]


@pytest.mark.parametrize("generate, fixture", _MEMOS)
def test_tb_page_memo_cover_prints_the_entered_details(generate, fixture):
    pdf = generate(
        fixture(),
        filename="tb.csv",
        client_name="Northwind Supply Co",
        period_tested="Year ended December 31, 2025",
        fiscal_year_end="December 31, 2025",
        prepared_by="J. Preparer",
        reviewed_by="R. Reviewer",
    )
    cover = _cover_text(pdf)
    assert "Client Northwind Supply Co" in cover
    assert "Fiscal Year End December 31, 2025" in cover
    assert "Prepared by (entered by user) J. Preparer" in cover
    assert "Reviewer (entered by user) R. Reviewer" in cover


@pytest.mark.parametrize("generate, fixture", _MEMOS)
def test_tb_page_memo_cover_blank_prints_a_dash(generate, fixture):
    cover = _cover_text(generate(fixture(), filename="tb.csv"))
    assert f"Prepared by (entered by user) {EM_DASH}" in cover
    assert f"Reviewer (entered by user) {EM_DASH}" in cover
