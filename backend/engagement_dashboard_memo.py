"""
Parked, not offered at launch: no route or screen uses this (owner decision, 2026-12-23). Kept on purpose; don't delete as unused.

Engagement Risk Dashboard PDF Memo Generator (DASH-01)

Cross-report aggregation dashboard that summarizes risk findings across
multiple tool reports. Zero-storage compliant — results are passed in
per request, not retrieved from database.

Sections:
I. Engagement Summary (client, period, report count, HIGH findings, overall tier)
II. Report-by-Report Summary Table (sorted by diagnostic score desc)
III. Cross-Report Risk Threads (configurable rules engine)
IV. Recommended Audit Response Priority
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
from shared.memo_base import (
    RISK_SCALE_LEGEND,
    RISK_TIER_DISPLAY,
    TESTING_MEMO_MARGINS,
    MemoContext,
    build_disclaimer,
    build_intelligence_stamp,
    build_workpaper_signoff,
    render_memo,
)
from shared.methodology_record import standard_citation
from shared.plurals import counted, pick
from shared.report_chrome import draw_page_footer
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text


def generate_engagement_dashboard_memo(
    dashboard_result: dict[str, Any],
    *,
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    include_signoff: bool = False,
) -> bytes:
    """Generate the Engagement Risk Dashboard PDF.

    Args:
        dashboard_result: DashboardResult.to_dict() output
        client_name: Client/entity name
        period_tested: Engagement period
        prepared_by: Preparer name
        reviewed_by: Reviewer name
        workpaper_date: Date string

    Returns:
        PDF bytes
    """
    log_secure_operation("erd_memo_generate", "Generating engagement risk dashboard")

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        # ═══════════════════════════════════════════════════════════
        # I. ENGAGEMENT SUMMARY
        # ═══════════════════════════════════════════════════════════
        story.append(Paragraph("I. Engagement Summary", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        report_count = dashboard_result.get("report_count", 0)
        total_high = dashboard_result.get("total_high_findings", 0)
        overall_score = dashboard_result.get("overall_risk_score", 0)
        overall_tier = dashboard_result.get("overall_risk_tier", "low")

        base_tier_label, _ = RISK_TIER_DISPLAY.get(str(overall_tier).lower(), ("UNKNOWN", ClassicalColors.OBSIDIAN_500))
        tier_label = f"{base_tier_label} ({overall_score:.1f}/100)"

        summary_lines = [
            create_leader_dots("Reports Analyzed", str(report_count)),
            create_leader_dots("Overall Diagnostic Score", f"{overall_score:.1f} / 100"),
            create_leader_dots("Overall Diagnostic Tier", tier_label),
            create_leader_dots("Total High-Severity Flags", str(total_high)),
        ]
        if client_name:
            summary_lines.insert(0, create_leader_dots("Client", client_name))
        if period_tested:
            summary_lines.insert(1 if client_name else 0, create_leader_dots("Engagement Period", period_tested))

        for line in summary_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))

        story.append(Paragraph(RISK_SCALE_LEGEND, styles["MemoBodySmall"]))
        story.append(Spacer(1, 8))

        # ═══════════════════════════════════════════════════════════
        # II. REPORT-BY-REPORT SUMMARY
        # ═══════════════════════════════════════════════════════════
        story.append(Paragraph("II. Report-by-Report Summary", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        summaries = dashboard_result.get("report_summaries", [])
        if summaries:
            cell_style = styles["MemoTableCell"]
            rpt_data = [["Report", "Diagnostic Score", "Tier", "Flagged", "High", "Tests"]]
            for s in summaries:
                t_base, _ = RISK_TIER_DISPLAY.get(str(s.get("risk_tier", "low")).lower(), ("—", None))
                t_label = f"{t_base} ({s.get('risk_score', 0):.0f})" if t_base != "—" else "—"
                rpt_data.append(
                    [
                        Paragraph(user_text(s.get("report_title", "")), cell_style),
                        Paragraph(f"{s.get('risk_score', 0):.1f}", cell_style),
                        Paragraph(t_label, cell_style),
                        Paragraph(user_text(str(s.get("total_flagged", 0))), cell_style),
                        Paragraph(user_text(str(s.get("high_severity_count", 0))), cell_style),
                        Paragraph(user_text(str(s.get("tests_run", 0))), cell_style),
                    ]
                )

            rpt_table = Table(
                rpt_data,
                colWidths=[2.4 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch, 0.6 * inch, 0.6 * inch],
                repeatRows=1,
            )
            rpt_table.setStyle(TableStyle(ledger_table_style(extra=[("ALIGN", (1, 0), (-1, -1), "RIGHT")])))
            story.append(rpt_table)
        else:
            story.append(Paragraph("No report results provided.", styles["MemoBody"]))

        story.append(Spacer(1, 8))

        # ═══════════════════════════════════════════════════════════
        # III. CROSS-REPORT RISK THREADS
        # ═══════════════════════════════════════════════════════════
        story.append(Paragraph("III. Cross-Report Risk Threads", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        threads = dashboard_result.get("risk_threads", [])
        if threads:
            story.append(
                Paragraph(
                    f"{counted(len(threads), 'cross-report risk thread')} {pick(len(threads), 'was', 'were')} identified based on "
                    "correlated flags across multiple reports:",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 4))

            for i, thread in enumerate(threads, 1):
                story.append(
                    Paragraph(
                        f"<b>{user_text(i)}. {user_text(thread.get('name', ''))} ({user_text(thread.get('severity', 'medium').upper())})</b>",
                        styles["MemoBody"],
                    )
                )
                story.append(Paragraph(user_text(thread.get("narrative", "")), styles["MemoBodySmall"]))
                indicators = thread.get("matched_conditions", [])
                if indicators:
                    story.append(
                        Paragraph(
                            f"Evidence: {user_text(', '.join(indicators))}",
                            styles["MemoBodySmall"],
                        )
                    )
                story.append(Spacer(1, 4))
        else:
            story.append(
                Paragraph(
                    "No cross-report risk threads were identified. "
                    "Flags in individual reports do not exhibit correlated patterns."
                    if dashboard_result.get("report_summaries")
                    else "Not assessed: no report results were provided.",
                    styles["MemoBody"],
                )
            )

        story.append(Spacer(1, 8))

        # ═══════════════════════════════════════════════════════════
        # IV. RECOMMENDED AUDIT RESPONSE PRIORITY
        # ═══════════════════════════════════════════════════════════
        story.append(Paragraph("IV. Recommended Audit Response Priority", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        actions = dashboard_result.get("priority_actions", [])
        if actions:
            story.append(
                Paragraph(
                    "Based on the aggregated flags, the following audit response actions "
                    "are recommended in order of priority:",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 4))

            for i, action in enumerate(actions, 1):
                story.append(Paragraph(f"{user_text(i)}. {user_text(action)}", styles["MemoBody"]))
            story.append(Spacer(1, 4))

            story.append(
                Paragraph(
                    "The auditor should evaluate each recommendation in the context of the "
                    "engagement risk assessment and allocate audit resources accordingly.",
                    styles["MemoBodySmall"],
                )
            )
        else:
            story.append(
                Paragraph(
                    "No priority actions were identified from the report results listed above."
                    if dashboard_result.get("report_summaries")
                    else "Not assessed: no report results were provided.",
                    styles["MemoBody"],
                )
            )

        story.append(Spacer(1, 12))

        # WORKPAPER SIGN-OFF
        build_workpaper_signoff(
            story,
            styles,
            doc_width,
            prepared_by,
            reviewed_by,
            workpaper_date,
            include_signoff=include_signoff,
        )

        # INTELLIGENCE STAMP
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # DISCLAIMER
        build_disclaimer(
            story,
            styles,
            sources_tool=None,
            domain="engagement risk assessment",
            isa_reference="; ".join(standard_citation(code) for code in ("ISA 315", "ISA 330")),
        )

    pdf_bytes = render_memo(
        "Engagement Risk Dashboard",
        "ERD",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": "",
            "source_document_title": "",
            "source_context_note": "",
        },
        margins=TESTING_MEMO_MARGINS,
        page_footer=draw_page_footer,
    )

    log_secure_operation("erd_memo_complete", f"Engagement dashboard generated: {len(pdf_bytes)} bytes")
    return pdf_bytes
