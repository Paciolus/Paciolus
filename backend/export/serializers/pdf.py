"""
PDF serializers for Paciolus diagnostic exports.

Converts audit result payloads into PDF byte streams by delegating to the
underlying PDF generator modules (generate_audit_report, generate_financial_statements_pdf).
Each function accepts a typed payload and returns raw PDF bytes.
"""

from pdf import generate_audit_report, generate_financial_statements_pdf
from shared.export_schemas import FinancialStatementsInput
from shared.schemas import AuditResultInput


def serialize_audit_pdf(audit_result: AuditResultInput) -> bytes:
    """Render an audit diagnostic result as a PDF report.

    Returns raw PDF bytes suitable for streaming to the client.
    """
    result_dict = audit_result.export_dict()
    return generate_audit_report(
        result_dict,
        audit_result.filename,
        prepared_by=audit_result.prepared_by,
        reviewed_by=audit_result.reviewed_by,
        workpaper_date=audit_result.workpaper_date.isoformat() if audit_result.workpaper_date else None,
        include_signoff=audit_result.include_signoff,
        client_name=audit_result.client_name,
        fiscal_year_end=audit_result.fiscal_year_end,
        engagement_period=audit_result.engagement_period,
        report_status=audit_result.report_status,
    )


def serialize_financial_statements_pdf(payload: FinancialStatementsInput, statements: object) -> bytes:
    """Render financial statements as a PDF report.

    Args:
        payload: The validated input with workpaper metadata.
        statements: Pre-built financial statement dict from FinancialStatementBuilder.

    Returns raw PDF bytes.
    """
    return generate_financial_statements_pdf(
        statements,
        prepared_by=payload.prepared_by,
        reviewed_by=payload.reviewed_by,
        workpaper_date=payload.workpaper_date.isoformat() if payload.workpaper_date else None,
        include_signoff=payload.include_signoff,
        report_status=payload.report_status,
        methodology=payload.model_dump(include={"methodology"})["methodology"],
    )
