"""
Thin orchestrator that assembles complete PDFs by calling section renderers.

Two public entry points mirror the original pdf_generator API:
  - generate_audit_report()      -- diagnostic intelligence summary
  - generate_financial_statements_pdf() -- balance sheet / income / cash flow
"""

import io
from datetime import UTC, datetime
from typing import Any, Optional

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Spacer

from pdf.chrome import draw_diagnostic_watermark, draw_fs_decorations
from pdf.components import DoubleRule, LedgerRule, format_classical_date, generate_reference_number

# Section renderers -- financial statements
from pdf.sections.balance_sheet import render_balance_sheet
from pdf.sections.cash_flow import render_cash_flow

# Section renderers -- diagnostic
from pdf.sections.diagnostic import (
    render_anomaly_details,
    render_classical_footer,
    render_data_intake_summary,
    render_executive_summary,
    render_going_concern_indicators,
    render_limitations,
    render_methodology,
    render_population_composition,
    render_risk_summary,
    render_table_of_contents,
)
from pdf.sections.income_statement import render_income_statement
from pdf.sections.mapping_trace import render_mapping_trace
from pdf.sections.notes import render_notes
from pdf.sections.ratios import render_quality_of_earnings, render_ratios
from pdf.sections.workpaper_signoff import render_workpaper_signoff
from pdf.styles import ClassicalColors, create_classical_styles
from security_utils import log_secure_operation
from shared.document_properties import pdf_document_properties
from shared.pdf_fonts import build_pdf
from shared.safe_paragraph import Paragraph, escape_markup, user_text

# ═══════════════════════════════════════════════════════════════════════════
# Diagnostic Intelligence Summary
# ═══════════════════════════════════════════════════════════════════════════


def _append_methodology(story: list, doc_width: float, record: Optional[dict[str, Any]]) -> None:
    """The analysis's methodology record as the last appendix (Sprint 1107)."""
    from shared.memo_base import create_memo_styles  # both import pdf
    from shared.methodology_render import build_methodology_appendix

    build_methodology_appendix(story, create_memo_styles(), doc_width, record)


def generate_audit_report(
    audit_result: dict[str, Any],
    filename: str = "diagnostic",
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    include_signoff: bool = False,
    client_name: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    engagement_period: Optional[str] = None,
    report_status: Optional[str] = None,
) -> bytes:
    """
    Generate a PDF diagnostic report from audit results.

    Sprint 53: Added workpaper fields for professional documentation.
    Sprint 7: Signoff deprecated -- gated by include_signoff (default False).
    Sprint 679 (completion): reads the active ``PDFBrandingContext`` via
    ``current_pdf_branding()`` — Enterprise firms receive their logo on
    the cover and their header/footer on every non-cover page. Route
    handlers wrap the call in ``apply_pdf_branding(...)``.
    """
    log_secure_operation("pdf_generator_init", f"Initializing Classical PDF generator for: {filename}")

    styles = create_classical_styles()
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=1.0 * inch,
        bottomMargin=1.0 * inch,
        **pdf_document_properties("Trial Balance Diagnostic Summary", author=prepared_by if include_signoff else None),
    )

    story: list = []

    # Cover page (shared chrome)
    from shared.pdf_branding import current_pdf_branding
    from shared.report_chrome import (
        ReportMetadata,
        build_cover_page,
        find_logo,
        make_branded_page_footer,
    )

    branding = current_pdf_branding()
    custom_logo_bytes = branding.effective_logo_bytes()

    logo_path = find_logo()
    reference_number = generate_reference_number()

    metadata = ReportMetadata(
        title="TRIAL BALANCE DIAGNOSTIC SUMMARY",
        subtitle=f"Analysis Report for {user_text(filename)}",
        source_document=filename,
        reference=reference_number,
        # Sprint 983: the Engagement Details the user entered ("—" when blank).
        client_name=client_name or "",
        fiscal_year_end=fiscal_year_end or "",
        engagement_period=engagement_period or "",
        prepared_by=prepared_by or "",
        reviewed_by=reviewed_by or "",
        report_status=report_status or "Draft",
    )
    build_cover_page(story, styles, metadata, doc.width, logo_path, custom_logo_bytes=custom_logo_bytes)

    # Sections
    methodology = audit_result.get("methodology")
    render_table_of_contents(story, styles, methodology=bool(methodology))
    render_data_intake_summary(story, styles, audit_result, filename)
    render_executive_summary(story, styles, audit_result)

    story.append(LedgerRule(color=ClassicalColors.GOLD_INSTITUTIONAL, thickness=0.5, spaceBefore=12, spaceAfter=12))
    render_population_composition(story, styles, audit_result)

    story.append(LedgerRule(color=ClassicalColors.GOLD_INSTITUTIONAL, thickness=0.5, spaceBefore=12, spaceAfter=12))
    render_risk_summary(story, styles, audit_result)

    story.append(LedgerRule(color=ClassicalColors.GOLD_INSTITUTIONAL, thickness=0.5, spaceBefore=12, spaceAfter=12))
    render_anomaly_details(story, styles, audit_result)

    story.append(LedgerRule(color=ClassicalColors.GOLD_INSTITUTIONAL, thickness=0.5, spaceBefore=12, spaceAfter=12))
    render_going_concern_indicators(story, styles, audit_result)

    render_workpaper_signoff(
        story,
        styles,
        prepared_by,
        reviewed_by,
        workpaper_date=workpaper_date,  # Sprint 887 (OUT-29): never today's date by default
        include_signoff=include_signoff,
    )

    render_methodology(story, styles, methodology)
    render_limitations(story, styles)
    render_classical_footer(story, styles)
    _append_methodology(story, doc.width, methodology)

    # Page decorations — Sprint 679: swap in the branded footer factory when
    # an Enterprise user has supplied header_text / footer_text. Factory
    # returns the default footer callback when both are absent, so unbranded
    # flows are unaffected.
    branded_footer_cb = make_branded_page_footer(
        header_text=branding.effective_header_text(),
        footer_text=branding.effective_footer_text(),
    )

    def _on_first_page(canvas: Any, doc: Any) -> None:
        draw_diagnostic_watermark(canvas)
        branded_footer_cb(canvas, doc)

    def _on_later_pages(canvas: Any, doc: Any) -> None:
        draw_diagnostic_watermark(canvas)
        branded_footer_cb(canvas, doc)

    log_secure_operation("pdf_generate_start", "Starting Classical PDF generation")
    build_pdf(doc, story, onFirstPage=_on_first_page, onLaterPages=_on_later_pages)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    log_secure_operation("pdf_generate_complete", f"Classical PDF generated: {len(pdf_bytes)} bytes")
    return pdf_bytes


# ═══════════════════════════════════════════════════════════════════════════
# Financial Statements PDF
# ═══════════════════════════════════════════════════════════════════════════


def generate_financial_statements_pdf(
    statements: Any,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    include_signoff: bool = False,
    report_status: Optional[str] = None,
    methodology: Optional[dict[str, Any]] = None,
) -> bytes:
    """
    Generate a PDF with Balance Sheet, Income Statement, Cash Flow, Ratios,
    Notes, and Account Mapping Trace.

    Sprint 71: Financial Statements PDF using Renaissance Ledger aesthetic.
    Sprint 679 (completion): reads the active ``PDFBrandingContext`` via
    ``current_pdf_branding()`` — Enterprise firms receive their logo on
    the cover and their header/footer on every non-cover page. Custom
    footer layers above the standard FS disclaimer so Paciolus attribution
    is always preserved.
    """
    buffer = io.BytesIO()
    styles = create_classical_styles()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=1.0 * inch,
        bottomMargin=1.0 * inch,
        **pdf_document_properties("Financial Statements", author=prepared_by if include_signoff else None),
    )

    story: list = []
    page_counter = [0]

    # Cover page
    from shared.pdf_branding import current_pdf_branding
    from shared.report_chrome import ReportMetadata, build_cover_page, find_logo

    branding = current_pdf_branding()
    custom_logo_bytes = branding.effective_logo_bytes()
    custom_header = branding.effective_header_text()
    custom_footer = branding.effective_footer_text()

    entity_name = statements.entity_name or "Financial Statements"
    fs_logo_path = find_logo()
    fs_metadata = ReportMetadata(
        title="FINANCIAL STATEMENTS",
        subtitle=user_text(entity_name),
        # Sprint 983: "—" when no client was entered, not the "Financial Statements" fallback.
        client_name=statements.entity_name or "",
        engagement_period=statements.period_end or "",
        fiscal_year_end=statements.period_end or "",
        # Sprint 983: the Engagement Details the user entered ("—" when blank).
        prepared_by=prepared_by or "",
        reviewed_by=reviewed_by or "",
        report_status=report_status or "Draft",
    )
    build_cover_page(story, styles, fs_metadata, doc.width, fs_logo_path, custom_logo_bytes=custom_logo_bytes)

    # Header
    story.append(Paragraph("FINANCIAL STATEMENTS", styles["ClassicalTitle"]))
    story.append(Paragraph("\u2500\u2500\u2500 \u25c6 \u2500\u2500\u2500", styles["SectionOrnament"]))
    story.append(Paragraph(escape_markup(entity_name), styles["ClassicalSubtitle"]))

    if statements.period_end:
        story.append(Paragraph(f"Period Ending {user_text(statements.period_end)}", styles["DocumentRef"]))

    ref_number = generate_reference_number()
    classical_date = format_classical_date()
    story.append(
        Paragraph(f"Prepared {user_text(classical_date)}  \u00b7  Ref: {user_text(ref_number)}", styles["DocumentRef"])
    )
    story.append(DoubleRule(width=6.5 * inch, color=ClassicalColors.GOLD_INSTITUTIONAL, spaceAfter=16))

    # Sections
    render_balance_sheet(story, styles, statements)
    render_income_statement(story, styles, statements)
    render_cash_flow(story, styles, statements)

    has_ratios = render_ratios(story, styles, statements)
    render_quality_of_earnings(story, styles, statements, has_ratios)

    render_notes(story, styles)
    render_mapping_trace(story, styles, statements)

    render_workpaper_signoff(
        story,
        styles,
        prepared_by,
        reviewed_by,
        workpaper_date=workpaper_date,
        include_signoff=include_signoff,
        section_ornament=True,
    )

    # Footer
    story.append(Spacer(1, 24))
    story.append(DoubleRule(width=6.5 * inch, color=ClassicalColors.LEDGER_RULE, thick=0.5, thin=0.25, spaceAfter=8))
    story.append(Paragraph('"Particularis de Computis et Scripturis"', styles["FooterMotto"]))
    story.append(Spacer(1, 8))
    timestamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    story.append(Paragraph(f"Generated by Paciolus  \u00b7  {user_text(timestamp)}", styles["Footer"]))
    story.append(
        Paragraph(
            "Uploaded files are processed in memory and not kept after analysis. See paciolus.com/data-handling.",
            styles["Footer"],
        )
    )
    # Sprint 1107: the record of the analysis whose lead sheets these statements add up.
    _append_methodology(story, doc.width, methodology)

    # Build with page decorations — Sprint 679 passes custom header/footer
    # through to draw_fs_decorations so branding layers onto every page.
    def _fs_deco(canvas: Any, doc: Any) -> None:
        draw_fs_decorations(
            canvas,
            doc,
            page_counter,
            custom_header=custom_header,
            custom_footer=custom_footer,
        )

    build_pdf(doc, story, onFirstPage=_fs_deco, onLaterPages=_fs_deco)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    log_secure_operation(
        "financial_statements_pdf_complete", f"Financial statements PDF generated: {len(pdf_bytes)} bytes"
    )

    return pdf_bytes
