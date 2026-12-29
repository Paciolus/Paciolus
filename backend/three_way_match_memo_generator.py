"""
Three-Way Match Testing Memo PDF Generator (Sprint 94 / Sprint 504 rewrite)

Auto-generated matching memo with reference to ISA 500 / PCAOB AS 1105.
Renaissance Ledger aesthetic consistent with existing PDF exports.

Sections:
1. Scope (documents matched, file counts, config)
2. Methodology (6 tests documented)
3. Match Results (match rates, risk assessment, benchmark, amount totals)
4. Results Summary (composite diagnostic score, tier, severity counts)
5. Material Variances (vendor, PO, invoice, amounts, net direction)
6. Key Findings (4+ findings with suggested procedures)
7. Unmatched Documents (detail tables per document type)
8. Authoritative References
9. Conclusion (4-tier risk scale)
"""

from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import (
    ClassicalColors,
    LedgerRule,
    create_leader_dots,
)
from security_utils import log_secure_operation
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    NOT_AVAILABLE,
    TESTING_MEMO_MARGINS,
    MemoContext,
    ProofFigures,
    build_disclaimer,
    build_intelligence_stamp,
    build_proof_summary_section,
    build_saved_settings_disclosure,
    build_workpaper_signoff,
    mean_confidence,
    render_memo,
    source_line,
)
from shared.memo_run_values import fill_run_values, run_values
from shared.methodology_record import applicability_note, standard_from_registry, standard_label
from shared.methodology_render import build_methodology_appendix, build_methodology_identity
from shared.plurals import counted
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text
from shared.saved_testing_config import engine_defaults_for_domain
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)

# =============================================================================
# CONSTANTS
# =============================================================================

# Sprint 886 (OUT-11): the engine's own classification (``summary.risk_assessment``),
# printed in its own words on screen, in this memo and in the CSV. The engine
# computes no composite score, so none is printed.
_RISK_LEVELS = ("low", "medium", "high")
RISK_ASSESSMENT_RULE = (
    "The engine classifies the run LOW when the match rate (full matches plus half of partial "
    "matches) is at least 90% with no material variances, MEDIUM when it is at least 70% with "
    "at most five material variances, and HIGH otherwise. These cut-offs are Paciolus conventions."
)

_TEST_DESCRIPTIONS: dict[str, str] = {
    "three_way_full_match": (
        "Structural. Tests whether each PO has a corresponding invoice and GRN. Within a "
        "matched set, totals may differ by up to {amount_tolerance} and the receipt may be up to "
        "{date_window_days} from the expected delivery date before a variance is reported. "
        "Three-way match is the primary control over unauthorized payments."
    ),
    "amount_variance": (
        "Statistical. Flags an invoice total that differs from the PO total by more than "
        "{amount_tolerance}, or a unit price that differs from the PO price by more than "
        "{price_variance_threshold}. May indicate unauthorized "
        "price changes, billing errors, or contract non-compliance."
    ),
    "date_variance": (
        "Structural. Flags a receipt dated more than {date_window_days} before or after the "
        "expected delivery date on the PO. Large gaps may indicate backdated documents or "
        "goods invoiced before delivery."
    ),
    "unmatched_documents": (
        "Structural. Identifies POs, invoices, and receipts with no corresponding "
        "match in the other two sources. Unmatched invoices are the highest fraud "
        "risk in this comparison \u2014 payment without an authorized PO."
    ),
    "duplicate_invoice_numbers": (
        "Advanced. Flags invoice numbers appearing more than once, indicating "
        "potential duplicate billing or invoice number reuse across vendors."
    ),
    "quantity_variance": (
        "Statistical. Flags cases where invoiced quantity differs from received "
        "quantity per GRN. May indicate billing for undelivered goods."
    ),
}

_MAX_UNMATCHED_ROWS = 20

# What the match rate alone says. The variances are read by the risk assessment, so no line here
# clears the run.
_MATCH_RATE_THRESHOLDS = [
    (0.90, "Match rate of 90% or more"),
    (0.85, "Match rate of 85% to below 90%"),
    (0.80, "Match rate of 80% to below 85% \u2014 look for a pattern in the unmatched documents"),
    (0.00, "Match rate below 80% \u2014 auditor judgment required to determine cause"),
]

# Conclusion text by the engine's risk assessment (Sprint 886, OUT-11).
_RISK_CONCLUSION_SUFFIXES: dict[str, str] = {
    # PR #235 review: the classification is a summary, not a statement about each variance.
    "low": ("Review any variances flagged above; a LOW assessment does not mean no variance exceeded a threshold."),
    "medium": (
        "Select variances and unmatched documents should be reviewed for proper authorization and documentation."
    ),
    "high": (
        "Significant variances and/or unmatched documents were detected that require "
        "detailed investigation. The engagement team should evaluate whether additional "
        "substantive procedures are appropriate per ISA 500 and PCAOB AS 1105."
    ),
}


def _build_risk_conclusion(risk_assessment: str | None) -> str:
    """The conclusion, in the engine's classification (Sprint 886, OUT-11)."""
    if risk_assessment not in _RISK_LEVELS:
        return (
            "No risk assessment was available for this memo. Review the match results, "
            "variances and unmatched documents above."
        )
    return (
        f"Based on the automated three-way matching procedures applied, the procurement cycle "
        f"returned a {risk_assessment.upper()} risk assessment. {_RISK_CONCLUSION_SUFFIXES[risk_assessment]}"
    )


# =============================================================================
# SECTION BUILDERS
# =============================================================================


def _build_methodology_table(
    story: list,
    styles: dict,
    doc_width: float,
    test_results: list[dict],
    values: dict[str, str],
) -> None:
    """Build Section II: Methodology table with all 6 tests."""
    story.append(Paragraph("II. Methodology", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    story.append(
        Paragraph(
            "The following automated procurement validation tests were applied "
            "to the purchase order register, invoice log, and receiving log. "
            "Each test is classified by tier (structural, statistical, or advanced) "
            "and described below:",
            styles["MemoBody"],
        )
    )
    story.append(Spacer(1, 4))

    method_data = [["Test", "Tier", "Description"]]
    for tr in test_results:
        test_key = tr.get("test_key", "")
        known = _TEST_DESCRIPTIONS.get(test_key)
        desc = fill_run_values(known, values) if known else str(tr.get("description", ""))
        method_data.append(
            [
                Paragraph(user_text(tr.get("test_name", "")), styles["MemoTableCell"]),
                Paragraph(user_text(tr.get("test_tier", "structural").title()), styles["MemoTableCell"]),
                Paragraph(user_text(desc), styles["MemoTableCell"]),
            ]
        )

    method_table = Table(method_data, colWidths=[1.5 * inch, 0.8 * inch, 4.3 * inch], repeatRows=1)
    method_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
        )
    )
    story.append(method_table)
    story.append(Spacer(1, 8))


def _build_match_results(
    story: list,
    styles: dict,
    doc_width: float,
    summary: dict,
) -> None:
    """Build Section III: Match Results with benchmark context."""
    story.append(Paragraph("III. Match Results", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    full_count = summary.get("full_match_count", 0)
    partial_count = summary.get("partial_match_count", 0)
    full_rate = summary.get("full_match_rate", 0)
    partial_rate = summary.get("partial_match_rate", 0)

    risk_assessment = summary.get("risk_assessment")
    risk_label = risk_assessment.upper() if risk_assessment in _RISK_LEVELS else NOT_AVAILABLE

    result_lines = [
        create_leader_dots("Full Matches (3-way)", f"{full_count:,} ({full_rate:.1%})"),
        create_leader_dots("Partial Matches (2-way)", f"{partial_count:,} ({partial_rate:.1%})"),
        create_leader_dots("Material Variances", f"{summary.get('material_variances_count', 0):,}"),
        create_leader_dots("Net Variance", f"${summary.get('net_variance', 0):,.2f}"),
        create_leader_dots("Risk Assessment", risk_label),
    ]

    for line in result_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Paragraph(RISK_ASSESSMENT_RULE, styles["MemoBodySmall"]))
    story.append(Spacer(1, 4))

    # Match rate benchmark
    benchmark_assessment = ""
    for threshold, assessment in _MATCH_RATE_THRESHOLDS:
        if full_rate >= threshold:
            benchmark_assessment = assessment
            break
    if not benchmark_assessment:
        benchmark_assessment = _MATCH_RATE_THRESHOLDS[-1][1]

    story.append(
        Paragraph(
            create_leader_dots("  Full Match Rate", benchmark_assessment),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            "The full match rate does not consider variances. The risk assessment above considers both.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 6))

    # Amount totals table
    receipts = summary.get("total_receipt_amount")
    amount_data = [
        ["Document Type", "Total Amount"],
        ["Purchase Orders", f"${summary.get('total_po_amount', 0):,.2f}"],
        ["Invoices", f"${summary.get('total_invoice_amount', 0):,.2f}"],
        ["Receipts", f"${receipts:,.2f}" if receipts else "Quantities only"],
    ]
    amount_table = Table(amount_data, colWidths=[3.0 * inch, 2.5 * inch])
    amount_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    story.append(amount_table)
    story.append(Spacer(1, 8))


_VARIANCE_FIELD_LABELS = {"quantity": "Qty", "billed_quantity": "Billed Qty"}


def _fmt_qty(value: Any, suffix: str = "") -> str:
    return f"{value:,.2f}{suffix}" if value is not None else "—"


def _build_material_variances(
    story: list,
    styles: dict,
    doc_width: float,
    variances: list[dict],
    summary: dict,
) -> None:
    """Build Section V: Material Variances with vendor/doc columns and net direction."""
    material_variances = [v for v in variances if v.get("severity") in ("high", "medium")]
    if not material_variances:
        return

    story.append(Paragraph("IV. Material Variances", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    story.append(
        Paragraph(
            f"{len(material_variances)} material "
            f"{'variance was' if len(material_variances) == 1 else 'variances were'} identified requiring review:",
            styles["MemoBody"],
        )
    )

    # Enriched table with vendor and document columns
    var_data = [["Vendor", "PO Number", "Invoice Number", "Field", "PO Value", "Invoice Value", "Variance", "Severity"]]
    for v in sorted(material_variances, key=lambda x: x.get("variance_amount", 0), reverse=True)[:15]:
        field = v.get("field", "amount")
        po_val = v.get("po_value")
        inv_val = v.get("invoice_value")
        rec_val = v.get("receipt_value")

        if field == "date":
            # The engine gives the days between the two dates, shown under Variance.
            po_str = inv_str = "\u2014"
            var_str = f"{v.get('variance_amount', 0):.0f} days"
        elif field in ("quantity", "billed_quantity"):
            # Sprint 829: quantities are counts compared against the receipt \u2014
            # they were printed as dollars with the received figure missing.
            if field == "quantity":
                po_str, inv_str = _fmt_qty(po_val), _fmt_qty(rec_val, " rcvd")
            else:
                po_str, inv_str = _fmt_qty(rec_val, " rcvd"), _fmt_qty(inv_val)
            var_str = f"{v.get('variance_amount', 0):,.2f} units"
        else:
            po_str = f"${po_val:,.2f}" if po_val is not None else "\u2014"
            inv_str = f"${inv_val:,.2f}" if inv_val is not None else "\u2014"
            var_str = f"${v.get('variance_amount', 0):,.2f}"

        var_data.append(
            [
                Paragraph(user_text(v.get("vendor") or "\u2014"), styles["MemoTableCell"]),
                Paragraph(user_text(v.get("po_number") or "\u2014"), styles["MemoTableCell"]),
                Paragraph(user_text(v.get("invoice_number") or "\u2014"), styles["MemoTableCell"]),
                _VARIANCE_FIELD_LABELS.get(field, field.title()),
                po_str,
                inv_str,
                var_str,
                v.get("severity", "low").upper(),
            ]
        )

    var_table = Table(
        var_data,
        colWidths=[1.05 * inch, 1.0 * inch, 1.0 * inch, 0.55 * inch, 0.8 * inch, 0.8 * inch, 0.75 * inch, 0.65 * inch],
        repeatRows=1,
    )
    var_table.setStyle(TableStyle(ledger_table_style(font_size=8, extra=[("ALIGN", (4, 0), (-1, -1), "RIGHT")])))
    story.append(var_table)

    if len(material_variances) > 15:
        story.append(
            Paragraph(
                f"+ {user_text(len(material_variances) - 15)} additional material variances, not listed here. "
                "The match table on screen and the CSV export give each match's total variance.",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 6))

    # Net variance direction statement
    po_total = summary.get("total_po_amount", 0)
    inv_total = summary.get("total_invoice_amount", 0)
    net_var = inv_total - po_total

    story.append(Paragraph("Net Variance Direction", styles["MemoSection"]))
    net_lines = [
        create_leader_dots("PO-Authorized Total", f"${po_total:,.2f}"),
        create_leader_dots("Invoice Total", f"${inv_total:,.2f}"),
    ]
    if net_var >= 0:
        net_lines.append(
            create_leader_dots("Net Overbilling", f"${net_var:,.2f}  (vendors billed above PO-authorized amounts)")
        )
    else:
        net_lines.append(
            create_leader_dots(
                "Net Underbilling", f"${abs(net_var):,.2f}  (vendors billed below PO-authorized amounts)"
            )
        )

    for line in net_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 8))


def _build_unmatched_documents(
    story: list,
    styles: dict,
    doc_width: float,
    twm_result: dict,
) -> None:
    """Build Section VII: Unmatched Documents with detail tables."""
    unmatched_pos = twm_result.get("unmatched_pos", [])
    unmatched_invoices = twm_result.get("unmatched_invoices", [])
    unmatched_receipts = twm_result.get("unmatched_receipts", [])
    total_unmatched = len(unmatched_pos) + len(unmatched_invoices) + len(unmatched_receipts)

    if total_unmatched == 0:
        return

    story.append(Paragraph("V. Unmatched Documents", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    unmatched_lines = [
        create_leader_dots("Unmatched POs", str(len(unmatched_pos))),
        create_leader_dots("Unmatched Invoices", str(len(unmatched_invoices))),
        create_leader_dots("Unmatched Receipts", str(len(unmatched_receipts))),
    ]
    for line in unmatched_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 6))

    # Unmatched Invoices detail table (HIGHEST RISK)
    if unmatched_invoices:
        story.append(
            Paragraph(
                f"Unmatched Invoices ({counted(len(unmatched_invoices), 'item')}) \u2014 HIGHEST RISK",
                styles["MemoBody"],
            )
        )
        cell_style = styles["MemoTableCell"]
        inv_data = [["Invoice Number", "Vendor", "Invoice Date", "Amount"]]
        for inv in unmatched_invoices[:_MAX_UNMATCHED_ROWS]:
            doc_dict = inv.get("document", inv)
            inv_data.append(
                [
                    Paragraph(user_text(str(doc_dict.get("invoice_number", "\u2014"))), cell_style),
                    Paragraph(user_text(str(doc_dict.get("vendor", "\u2014"))), cell_style),
                    Paragraph(user_text(str(doc_dict.get("invoice_date", "\u2014"))), cell_style),
                    Paragraph(
                        f"${doc_dict.get('amount', doc_dict.get('total_amount', 0)):,.2f}"
                        if doc_dict.get("amount") or doc_dict.get("total_amount")
                        else "\u2014",
                        cell_style,
                    ),
                ]
            )
        inv_table = Table(inv_data, colWidths=[1.3 * inch, 2.0 * inch, 1.2 * inch, 1.3 * inch], repeatRows=1)
        inv_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (3, 0), (-1, -1), "RIGHT")]))
        story.append(inv_table)
        if len(unmatched_invoices) > _MAX_UNMATCHED_ROWS:
            story.append(
                Paragraph(
                    f"+ {user_text(len(unmatched_invoices) - _MAX_UNMATCHED_ROWS)} additional unmatched invoices",
                    styles["MemoBodySmall"],
                )
            )
        story.append(
            Paragraph(
                "<i>Do not release payment until PO authorization is confirmed.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 6))

    # Unmatched POs detail table
    if unmatched_pos:
        story.append(
            Paragraph(
                f"Unmatched Purchase Orders ({counted(len(unmatched_pos), 'item')})",
                styles["MemoBody"],
            )
        )
        cell_style_po = styles["MemoTableCell"]
        po_data = [["PO Number", "Vendor", "PO Date", "PO Amount"]]
        for po in unmatched_pos[:_MAX_UNMATCHED_ROWS]:
            doc_dict = po.get("document", po)
            po_data.append(
                [
                    Paragraph(user_text(str(doc_dict.get("po_number", "\u2014"))), cell_style_po),
                    Paragraph(user_text(str(doc_dict.get("vendor", "\u2014"))), cell_style_po),
                    Paragraph(
                        user_text(str(doc_dict.get("po_date", doc_dict.get("order_date", "\u2014")))), cell_style_po
                    ),
                    Paragraph(
                        f"${doc_dict.get('po_amount', doc_dict.get('total_amount', 0)):,.2f}"
                        if doc_dict.get("po_amount") or doc_dict.get("total_amount")
                        else "\u2014",
                        cell_style_po,
                    ),
                ]
            )
        po_table = Table(po_data, colWidths=[1.3 * inch, 2.0 * inch, 1.2 * inch, 1.3 * inch], repeatRows=1)
        po_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (3, 0), (-1, -1), "RIGHT")]))
        story.append(po_table)
        if len(unmatched_pos) > _MAX_UNMATCHED_ROWS:
            story.append(
                Paragraph(
                    f"+ {user_text(len(unmatched_pos) - _MAX_UNMATCHED_ROWS)} additional unmatched POs",
                    styles["MemoBodySmall"],
                )
            )
        story.append(
            Paragraph(
                "<i>Confirm whether open orders are awaiting invoice or should be closed.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 6))

    # Unmatched Receipts detail table
    if unmatched_receipts:
        story.append(
            Paragraph(
                f"Unmatched Receipts ({counted(len(unmatched_receipts), 'item')})",
                styles["MemoBody"],
            )
        )
        cell_style_rec = styles["MemoTableCell"]
        rec_data = [["GRN Number", "Vendor", "Receipt Date", "Amount"]]
        for rec in unmatched_receipts[:_MAX_UNMATCHED_ROWS]:
            doc_dict = rec.get("document", rec)
            rec_data.append(
                [
                    Paragraph(
                        user_text(str(doc_dict.get("receipt_number", doc_dict.get("grn_number", "\u2014")))),
                        cell_style_rec,
                    ),
                    Paragraph(user_text(str(doc_dict.get("vendor", "\u2014"))), cell_style_rec),
                    Paragraph(user_text(str(doc_dict.get("receipt_date", "\u2014"))), cell_style_rec),
                    Paragraph(
                        f"${doc_dict.get('amount', doc_dict.get('total_amount', 0)):,.2f}"
                        if doc_dict.get("amount") or doc_dict.get("total_amount")
                        else "\u2014",
                        cell_style_rec,
                    ),
                ]
            )
        rec_table = Table(rec_data, colWidths=[1.3 * inch, 2.0 * inch, 1.2 * inch, 1.3 * inch], repeatRows=1)
        rec_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (3, 0), (-1, -1), "RIGHT")]))
        story.append(rec_table)
        if len(unmatched_receipts) > _MAX_UNMATCHED_ROWS:
            story.append(
                Paragraph(
                    f"+ {user_text(len(unmatched_receipts) - _MAX_UNMATCHED_ROWS)} additional unmatched receipts",
                    styles["MemoBodySmall"],
                )
            )
        story.append(
            Paragraph(
                "<i>Confirm whether an accrual is required for goods received but not invoiced.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 6))

    story.append(Spacer(1, 4))


# =============================================================================
# MAIN GENERATOR
# =============================================================================


def generate_three_way_match_memo(
    twm_result: dict[str, Any],
    filename: str = "three_way_match",
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
) -> bytes:
    """Generate a PDF testing memo for three-way match results.

    Args:
        twm_result: ThreeWayMatchResult.to_dict() output
        filename: Base filename for the report
        client_name: Client/entity name
        period_tested: Period description (e.g., "FY 2025")
        prepared_by: Preparer name
        reviewed_by: Reviewer name
        workpaper_date: Date string (ISO format)

    Returns:
        PDF bytes
    """
    log_secure_operation("twm_memo_generate", f"Generating three-way match memo: {filename}")

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        summary = twm_result.get("summary", {})
        variances = twm_result.get("variances", [])
        config = twm_result.get("config", {})
        data_quality = twm_result.get("data_quality", {})
        test_results = twm_result.get("test_results", [])

        # ---- I. SCOPE ----
        story.append(Paragraph("I. Scope", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        source_scope_lines: list[str] = []
        source = source_line(source_document_title, filename)
        if source:
            source_scope_lines.append(source)

        scope_lines = source_scope_lines + [
            create_leader_dots("Purchase Orders", f"{summary.get('total_pos', 0):,}"),
            create_leader_dots("Invoices", f"{summary.get('total_invoices', 0):,}"),
            create_leader_dots("Receipts / GRNs", f"{summary.get('total_receipts', 0):,}"),
        ]
        if period_tested:
            scope_lines.insert(0, create_leader_dots("Period Tested", period_tested))

        # The settings this run applied, as its methodology record prints them.
        values = run_values("three_way_match", twm_result)
        fuzzy = config.get("enable_fuzzy_matching", True)

        scope_lines.extend(
            [
                create_leader_dots("Amount Tolerance", values["amount_tolerance"]),
                create_leader_dots("Price Variance Threshold", values["price_variance_threshold"]),
                create_leader_dots("Date Window", values["date_window_days"]),
                create_leader_dots("Fuzzy Matching", "Enabled" if fuzzy else "Disabled"),
            ]
        )

        for line in scope_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))
        story.append(Spacer(1, 4))

        # Scope statement (framework-aware)
        build_scope_statement(
            story,
            styles,
            doc_width,
            tool_domain="three_way_match",
            framework=resolved_framework,
            domain_label="three-way match validation",
        )

        # Proof summary — the figures the screen's extractTWMProof shows (Sprint 886).
        col_detection = twm_result.get("column_detection") or {}
        unmatched = {
            key: len(twm_result.get(key) or []) for key in ("unmatched_pos", "unmatched_invoices", "unmatched_receipts")
        }
        categories = [
            len(twm_result.get("partial_matches") or []),
            summary.get("material_variances_count", 0),
            *unmatched.values(),
        ]
        build_proof_summary_section(
            story,
            styles,
            doc_width,
            twm_result,
            figures=ProofFigures(
                # The engine's score is a share (0 to 1); the figure is a percentage.
                completeness=(data_quality.get("overall_quality_score") or 0) * 100 if data_quality else None,
                column_confidence=mean_confidence(
                    *((col_detection.get(k) or {}).get("overall_confidence") for k in ("po", "invoice", "receipt"))
                ),
                tests_executed=1 + len(categories),
                tests_clear=1 + sum(1 for c in categories if c == 0),
                items_for_review=sum(unmatched.values()),
            ),
        )

        # ---- II. METHODOLOGY ----
        if test_results:
            _build_methodology_table(story, styles, doc_width, test_results, values)

        # Sprint 836: tolerances that differed from the Paciolus defaults.
        build_saved_settings_disclosure(
            story, styles, doc_width, twm_result, defaults=engine_defaults_for_domain("three_way_match")
        )

        # Sprint 1097: which methodology ran; the full record is the appendix.
        build_methodology_identity(story, styles, twm_result.get("methodology"))

        # Methodology statement (interpretive context)
        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="three_way_match",
            framework=resolved_framework,
            domain_label="three-way match validation",
        )

        # ---- III. MATCH RESULTS ----
        _build_match_results(story, styles, doc_width, summary)

        # ---- IV. MATERIAL VARIANCES ----
        _build_material_variances(story, styles, doc_width, variances, summary)

        # ---- V. UNMATCHED DOCUMENTS ----
        _build_unmatched_documents(story, styles, doc_width, twm_result)

        # ---- VI. AUTHORITATIVE REFERENCES ----
        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="three_way_match",
            framework=resolved_framework,
            domain_label="three-way match validation",
            section_label="VI.",
        )

        # ---- VII. CONCLUSION ----
        story.append(Paragraph("VII. Summary of Results", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        assessment = _build_risk_conclusion(summary.get("risk_assessment"))
        story.append(Paragraph(assessment, styles["MemoBody"]))
        story.append(Spacer(1, 12))

        # ---- WORKPAPER SIGN-OFF ----
        build_workpaper_signoff(
            story, styles, doc_width, prepared_by, reviewed_by, workpaper_date, include_signoff=include_signoff
        )

        # ---- INTELLIGENCE STAMP ----
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # ---- DISCLAIMER ----
        build_disclaimer(
            story,
            styles,
            sources_tool="three_way_match",
            domain="three-way match validation",
            isa_reference=(
                f"{standard_label('ISA 500')} ({standard_from_registry('ISA 500').title}) "
                f"and {standard_label('AS 1105')} ({standard_from_registry('AS 1105').title}). "
                f"{applicability_note('AS 1105').rstrip('.')}"
            ),
        )

        # ---- APPENDIX ----
        build_methodology_appendix(story, styles, doc_width, twm_result.get("methodology"))

    pdf_bytes = render_memo(
        "Three-Way Match Validator Memo",
        "TWM",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "fiscal_year_end": fiscal_year_end or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
        },
        margins=TESTING_MEMO_MARGINS,
    )

    log_secure_operation("twm_memo_complete", f"TWM memo generated: {len(pdf_bytes)} bytes")
    return pdf_bytes
