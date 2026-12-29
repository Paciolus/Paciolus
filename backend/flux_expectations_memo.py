"""
Paciolus — ISA 520 Flux Expectations Memo Generator
Sprint 297: Phase XL | Sprint 514: Report Enrichment

Renders a PDF documenting auditor-authored expectations alongside observed
flux variances. Pattern B (custom body on shared.memo_base.render_memo) following population_profile_memo.py.

CRITICAL GUARDRAIL: Expectation fields are user-authored text only.
Paciolus NEVER auto-populates these fields. The memo explicitly states
that expectations are practitioner-documented, not system-generated.

Sections: Header -> ISA 520 Disclaimer -> Scope -> Completion Tracker ->
          Expectation Items (with stubs) -> Methodology -> References ->
          Sign-Off -> Intelligence Stamp -> Disclaimer
"""

from typing import Optional

from reportlab.lib.colors import HexColor
from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import (
    ClassicalColors,
    DoubleRule,
    LedgerRule,
    create_leader_dots,
    format_classical_date,
)
from shared.drill_down import ECONOMIC_BASIS_NOTE, format_balance
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    MemoContext,
    build_disclaimer,
    build_intelligence_stamp,
    render_memo,
    source_line,
)
from shared.methodology_record import standard_citation
from shared.safe_paragraph import Paragraph, escape_markup, user_text
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)


def _label(item: dict) -> str:
    """The account number with its name, when the payload carries it."""
    return str(item.get("account_label") or item.get("account", "Unknown"))


def _change(item: dict) -> str:
    """The change and its % on the economic basis (the raw figures when the payload has no other)."""
    amount = item.get("display_change_amount")
    if amount is None:
        amount, pct = item.get("delta_amount", 0), item.get("display_percent") or "N/m"
    else:
        value = item.get("display_change_percent")
        pct = "N/m" if value is None else f"{value:.1f}%"
    return f"{'-' if amount < 0 else ''}${abs(amount):,.2f} ({pct})"


# Badge colors
_AMBER = HexColor("#B8860B")
_AMBER_BG = HexColor("#FFF8DC")


def _risk_sort_key(item: dict) -> tuple:
    """Sort key: High Risk first, then Medium, then Low; within tier by abs(variance) desc."""
    risk = item.get("risk_level", "low").lower()
    order = {"high": 0, "medium": 1, "low": 2, "none": 3}
    return (order.get(risk, 3), -abs(item.get("delta_amount", 0)))


def _render_badge(text: str, styles: dict) -> Table:
    """Render a small amber badge with text."""
    badge = Table(
        [[Paragraph(f"<font color='#B8860B'><b>{user_text(text)}</b></font>", styles["MemoBody"])]],
        colWidths=[None],
    )
    badge.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _AMBER_BG),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    badge.hAlign = "LEFT"
    return badge


def _render_conclusion_block(styles: dict) -> list:
    """Render the structured multi-option conclusion block."""
    elements = []
    elements.append(Spacer(1, 4))
    elements.append(Paragraph("<b>Conclusion:</b>", styles["MemoBody"]))

    options = [
        "[ ] Variance explained \u2014 no further procedures required",
        "[ ] Variance partially explained \u2014 additional procedures planned (describe below)",
        "[ ] Variance unexplained \u2014 escalate to engagement partner",
        "[ ] Inconclusive \u2014 awaiting management response",
    ]
    for opt in options:
        elements.append(Paragraph(f"&nbsp;&nbsp;&nbsp;{user_text(opt)}", styles["MemoBody"]))

    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "Notes: ________________________________________________________",
            styles["MemoBody"],
        )
    )
    elements.append(
        Paragraph(
            "Initials: _______ &nbsp;&nbsp; Date: ___/___/______",
            styles["MemoBody"],
        )
    )
    return elements


def generate_flux_expectations_memo(
    flux_result: dict,
    expectations: dict[str, dict],
    filename: str = "flux_analysis",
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
    """Generate ISA 520 Flux Expectations Memo PDF.

    Args:
        flux_result: Dict with 'items' and 'summary' from FluxResultInput.
        expectations: {account_name: {"auditor_expectation": str, "auditor_explanation": str}}.
        filename: Source filename.
        client_name: Optional client name for header.
        period_tested: Optional period label.
        prepared_by: Preparer name for sign-off.
        reviewed_by: Reviewer name for sign-off.
        workpaper_date: Date for sign-off.

    Returns:
        PDF bytes.
    """

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        reference = memo.reference
        # ── Pre-compute completion metrics ──
        summary = flux_result.get("summary", {})
        items = flux_result.get("items", [])

        # All flagged items (high + medium risk)
        flagged_items = [item for item in items if item.get("risk_level", "low").lower() in ("high", "medium")]
        flagged_items.sort(key=_risk_sort_key)

        total_flagged = len(flagged_items)
        documented_count = sum(
            1
            for item in flagged_items
            if item.get("account", "") in expectations
            and expectations[item["account"]].get("auditor_expectation", "").strip()
        )
        pending_count = total_flagged - documented_count

        # Highest risk variance (first item after sort = highest risk, largest variance)
        highest_risk_item = flagged_items[0] if flagged_items else None
        highest_risk_label = ""
        if highest_risk_item:
            highest_risk_label = f"{_label(highest_risk_item)}: {_change(highest_risk_item)}"

        # Total unexplained variance (sum of abs(delta) for pending items)
        total_unexplained = sum(
            abs(item.get("delta_amount", 0))
            for item in flagged_items
            if item.get("account", "") not in expectations
            or not expectations.get(item.get("account", ""), {}).get("auditor_expectation", "").strip()
        )

        # ── Header ──
        story.append(Paragraph("ISA 520 Analytical Procedures \u2014 Expectation Documentation", styles["MemoTitle"]))
        if client_name:
            story.append(Paragraph(escape_markup(client_name), styles["MemoSubtitle"]))
        story.append(
            Paragraph(
                f"{user_text(format_classical_date())} &nbsp;&bull;&nbsp; {user_text(reference)}",
                styles["MemoRef"],
            )
        )
        story.append(DoubleRule(doc_width))
        story.append(Spacer(1, 12))

        # ── ISA 520 Disclaimer (MANDATORY, non-removable) ──
        story.append(Paragraph("Practitioner Notice", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        disclaimer_text = (
            "The expectation narratives in this workpaper are authored entirely by the practitioner. "
            "Paciolus does not generate, suggest, or pre-populate expectation text. "
            "The observed variances are computed from uploaded trial balance data. "
            "When analytical procedures are used as substantive procedures, ISA 520 (paragraph 5(c)) "
            "requires the auditor to develop an expectation of recorded amounts or ratios. This memo "
            "documents that expectation. "
            "Items marked \u26a0 PENDING require practitioner input before this workpaper "
            "may be considered complete for engagement file purposes."
        )
        story.append(Paragraph(disclaimer_text, styles["MemoBody"]))
        story.append(Spacer(1, 12))

        # ── I. SCOPE ──
        story.append(Paragraph("I. Scope", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # Source document transparency
        source = source_line(source_document_title, filename, filename_label="Source File", always=True)

        # Documented/pending badges
        exp_badge = f"{documented_count:,}"
        if pending_count > 0:
            exp_badge += f"  \u26a0 ({pending_count} pending)"

        scope_lines = [
            source,
            create_leader_dots("Total Accounts Compared", f"{summary.get('total_items', len(items)):,}"),
            create_leader_dots("High Risk Items", f"{summary.get('high_risk_count', 0):,}"),
            create_leader_dots("Medium Risk Items", f"{summary.get('medium_risk_count', 0):,}"),
            create_leader_dots("Materiality Threshold", f"${summary.get('threshold', 0):,.0f}"),
            create_leader_dots("Expectations Documented", exp_badge),
            create_leader_dots("Conclusions Documented", "0  \u26a0 (all pending)"),
        ]
        if highest_risk_label:
            scope_lines.append(create_leader_dots("Highest Risk Variance", highest_risk_label))
        if total_unexplained > 0:
            scope_lines.append(create_leader_dots("Total Unexplained Variance", f"${total_unexplained:,.0f}"))

        if period_tested:
            scope_lines.insert(1, create_leader_dots("Period Tested", period_tested))

        for line in scope_lines:
            story.append(Paragraph(line, styles["MemoBody"]))
        story.append(Spacer(1, 12))

        build_scope_statement(
            story,
            styles,
            doc_width,
            tool_domain="flux_analysis",
            framework=resolved_framework,
            domain_label="flux analysis expectations documentation",
        )

        # ── II. PRACTITIONER EXPECTATIONS VS. OBSERVED VARIANCES ──
        story.append(Paragraph("II. Practitioner Expectations vs. Observed Variances", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # ── Completion Status Tracker ──
        if total_flagged > 0:
            doc_pct = (documented_count / total_flagged * 100) if total_flagged else 0
            pend_pct = 100 - doc_pct

            # Text-based progress bar
            filled = int(doc_pct / 10)
            bar_doc = "\u2588" * filled + "\u2591" * (10 - filled)
            bar_pend = "\u2591" * 10

            tracker_data = [
                ["Expectation Documentation Status", ""],
                ["Total Flagged Items:", f"{total_flagged}"],
                ["Documented (Complete):", f"{documented_count}   {bar_doc}  {doc_pct:.1f}%"],
                ["Pending Practitioner Input:", f"{pending_count}   {bar_pend}  {pend_pct:.1f}%"],
            ]
            tracker_table = Table(
                tracker_data,
                colWidths=[2.5 * inch, doc_width - 2.5 * inch],
            )
            tracker_style = [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 1), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), ClassicalColors.OBSIDIAN),
                ("SPAN", (0, 0), (1, 0)),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, -1), (-1, -1), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
            tracker_table.setStyle(TableStyle(tracker_style))
            story.append(tracker_table)
            story.append(Spacer(1, 4))

            if pending_count > 0:
                story.append(
                    Paragraph(
                        "<font color='#B8860B'><b>\u26a0 This workpaper is INCOMPLETE.</b> "
                        "All flagged items require expectation documentation before "
                        "the workpaper may be signed off.</font>",
                        styles["MemoBody"],
                    )
                )
            story.append(Spacer(1, 8))

        if not flagged_items:
            story.append(
                Paragraph(
                    "No high or medium risk accounts were identified in this analysis.",
                    styles["MemoBody"],
                )
            )
        else:
            story.append(Paragraph(ECONOMIC_BASIS_NOTE, styles["MemoBodySmall"]))
            for item in flagged_items:
                account = item.get("account", "Unknown")
                account_note = item.get("account_note", "")
                exp_data = expectations.get(account, {})
                has_expectation = account in expectations and exp_data.get("auditor_expectation", "").strip()
                expectation_text = exp_data.get("auditor_expectation", "").strip() if has_expectation else ""
                explanation_text = exp_data.get("auditor_explanation", "").strip() if has_expectation else ""

                risk = item.get("risk_level", "low")
                indicators = item.get("variance_indicators", [])

                # Account header with optional note
                story.append(Spacer(1, 6))
                label = f"<b>{user_text(_label(item))}</b>"
                if account_note:
                    label += f" &nbsp;<i>{user_text(account_note)}</i>"
                label += f" &nbsp;({user_text(item.get('type', 'Unknown'))})"
                story.append(Paragraph(label, styles["MemoBody"]))

                # Status badge
                if not has_expectation:
                    story.append(_render_badge("\u26a0 PENDING \u2014 Practitioner documentation required", styles))

                # Observed variance table
                obs_data = [
                    ["Prior", format_balance(item.get("prior", 0))],
                    ["Current", format_balance(item.get("current", 0))],
                    ["Change", _change(item)],
                    ["Risk Level", risk.upper()],
                    ["Indicators", ", ".join(indicators) if indicators else "None"],
                ]
                obs_table = Table(obs_data, colWidths=[1.5 * inch, doc_width - 1.5 * inch])
                obs_table.setStyle(
                    TableStyle(
                        [
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                            ("FONTNAME", (1, 0), (1, -1), "Courier"),
                            ("TEXTCOLOR", (0, 0), (-1, -1), ClassicalColors.OBSIDIAN),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                            ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ]
                    )
                )
                story.append(obs_table)

                # Practitioner expectation
                story.append(Spacer(1, 4))
                story.append(Paragraph("<b>Practitioner Expectation:</b>", styles["MemoBody"]))
                if has_expectation:
                    story.append(Paragraph(expectation_text, styles["MemoBody"]))
                else:
                    story.append(
                        Paragraph(
                            "<i>[PRACTITIONER TO COMPLETE: Document your expectation of the recorded amount "
                            "(ISA 520, paragraph 5(c)) before comparing it to actual results.]</i>",
                            styles["MemoBody"],
                        )
                    )

                # Practitioner explanation
                story.append(Paragraph("<b>Explanation of Variance:</b>", styles["MemoBody"]))
                if has_expectation and explanation_text:
                    story.append(Paragraph(explanation_text, styles["MemoBody"]))
                else:
                    story.append(
                        Paragraph(
                            "<i>[PRACTITIONER TO COMPLETE: Explain the variance and assess whether it is "
                            "consistent with your expectation or requires further investigation.]</i>",
                            styles["MemoBody"],
                        )
                    )

                # Structured conclusion block
                story.extend(_render_conclusion_block(styles))

                # Conclusion pending badge (always, since conclusions are fill-in)
                story.append(Spacer(1, 2))
                story.append(_render_badge("\u26a0 CONCLUSION PENDING", styles))

                # Optional footnote
                footnote = item.get("footnote", "")
                if footnote:
                    story.append(Spacer(1, 4))
                    story.append(Paragraph(f"<i>{user_text(footnote)}</i>", styles["MemoBody"]))

                story.append(LedgerRule(doc_width))

        story.append(Spacer(1, 12))

        # ── Methodology ──
        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="flux_analysis",
            framework=resolved_framework,
            domain_label="flux analysis expectations documentation",
        )

        # ── Authoritative References (before sign-off) ──
        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="flux_analysis",
            framework=resolved_framework,
            domain_label="flux analysis expectations documentation",
        )

        # ── III. FORMAL SIGN-OFF ──
        story.append(Paragraph("III. Completion Status", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # Completion gating: DRAFT watermark when items pending
        if pending_count > 0:
            story.append(
                Paragraph(
                    "<font size='14' color='#B8860B'><b>DRAFT \u2014 INCOMPLETE WORKPAPER</b></font>",
                    styles["MemoBody"],
                )
            )
            story.append(
                Paragraph(
                    "<i>This workpaper cannot be finalized until all expectation and conclusion fields are completed.</i>",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 6))

        # Sprint 887 (OUT-29): the signature table only when the firm asks for it, with only the
        # names (and the date) it supplied. It printed always, with a Partner row and blank dates.
        if include_signoff and (prepared_by or reviewed_by):
            signoff_data = [["Role", "Name", "Signature", "Date"]]
            if prepared_by:
                signoff_data.append(["Prepared by", prepared_by, "", workpaper_date or ""])
            if reviewed_by:
                signoff_data.append(["Reviewed by", reviewed_by, "", ""])
            signoff_table = Table(
                signoff_data,
                colWidths=[1.2 * inch, 2.0 * inch, 2.0 * inch, 1.5 * inch],
            )
            signoff_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                        ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                        ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                        ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (0, -1), 0),
                    ]
                )
            )
            story.append(signoff_table)
        story.append(Spacer(1, 12))

        # ── Intelligence Stamp ──
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # ── IV. DISCLAIMER ──
        story.append(Paragraph("IV. Disclaimer", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        build_disclaimer(
            story,
            styles,
            sources_tool=None,
            domain="Flux & Variance Intelligence",
            isa_reference="; ".join(standard_citation(code) for code in ("ISA 520", "AU-C 520", "AS 2305")),
        )

    return render_memo(
        "Flux & Expectation Documentation (ref. ISA 520)",
        "WP-FE",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
            "fiscal_year_end": fiscal_year_end or "",
        },
    )
