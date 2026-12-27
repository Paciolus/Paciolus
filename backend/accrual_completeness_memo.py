"""
Paciolus — Accrual Completeness Estimator PDF Memo Generator
Sprint 290 / Sprint 513

Custom memo using memo_base.py primitives. Pattern B (custom sections).
Sections: Cover → Header → I. Scope → II. Accrual Accounts & Reasonableness →
          III. Expected Accrual Checklist → IV. Run-Rate Analysis →
          IV-A. Missing Accruals → IV-B. Deferred Revenue →
          V. Findings → VI. Suggested Procedures →
          Methodology → References → Sign-Off → Stamp → Disclaimer

ISA 520 documentation structure. Guardrail: descriptive metrics only.
"""

from typing import Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import (
    ClassicalColors,
    DoubleRule,
    LedgerRule,
    create_leader_dots,
    format_classical_date,
)
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    RISK_TIER_DISPLAY,
    MemoContext,
    build_disclaimer,
    build_intelligence_stamp,
    build_workpaper_signoff,
    render_memo,
    source_line,
    standard_table_style,
    wrap_table_strings,
)
from shared.methodology_record import standard_citation
from shared.methodology_render import build_methodology_appendix, build_methodology_identity
from shared.monetary import quantize_monetary
from shared.safe_paragraph import Paragraph, escape_markup, user_text
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)

# _standard_table_style consolidated into shared.memo_base.standard_table_style (Sprint 527)
_standard_table_style = standard_table_style


def _money(value: object) -> str:
    """Half-up to the cent (shared/monetary.py), as every amount in this memo is shown."""
    amount = quantize_monetary(value)  # type: ignore[arg-type]
    return f"${amount:,.2f}"


# Sprint 887 (OUT-08): the threshold's origin as the memo states it.
_THRESHOLD_SOURCE_TEXT = {
    "default": "Paciolus default (a software setting, not a professional standard)",
    "entered": "entered for this run",
}


def generate_accrual_completeness_memo(
    report_result: dict,
    filename: str = "accrual_completeness",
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
    """Generate an Accrual Completeness Estimator PDF memo.

    Args:
        report_result: Dict from AccrualCompletenessReport.to_dict()
        filename: Source filename
        client_name: Optional client name for header
        period_tested: Optional period label
        prepared_by: Preparer name for sign-off
        reviewed_by: Reviewer name for sign-off
        workpaper_date: Date for sign-off

    Returns:
        PDF bytes
    """

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        reference = memo.reference
        # ── Header ──
        story.append(Paragraph("Accrual Completeness Estimator", styles["MemoTitle"]))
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

        # ── Extract report data ──
        accrual_accounts = report_result.get("accrual_accounts", [])
        total_accrued = report_result.get("total_accrued_balance", 0)
        accrual_count = report_result.get("accrual_account_count", 0)
        monthly_run_rate = report_result.get("monthly_run_rate")
        ratio = report_result.get("accrual_to_run_rate_pct")
        threshold = report_result.get("threshold_pct", 50)
        meets_threshold = report_result.get("meets_threshold", False)
        # Sprint 887 (OUT-08): where the threshold came from, said wherever it is shown.
        threshold_source = _THRESHOLD_SOURCE_TEXT.get(report_result.get("threshold_source") or "", "Not available")
        at_or_above_label = f"At or Above Threshold (\u2265{threshold:.0f}%)"
        prior_available = report_result.get("prior_available", False)
        prior_opex = report_result.get("prior_operating_expenses")
        deferred_revenue_accounts = report_result.get("deferred_revenue_accounts", [])
        total_deferred = report_result.get("total_deferred_revenue", 0)
        reasonableness_results = report_result.get("reasonableness_results", [])
        expected_checklist = report_result.get("expected_accrual_checklist", [])
        deferred_analysis = report_result.get("deferred_revenue_analysis")
        findings = report_result.get("findings", [])
        procedures = report_result.get("suggested_procedures", [])

        # Sprint 884 (OUT-05): every amount is shown half-up to the cent, and
        # the total is the sum of the account rows as shown — not a separately
        # rounded figure from the payload, which a client can send unaligned.
        account_rows = [a for a in accrual_accounts if isinstance(a, dict)]
        if account_rows:
            total_accrued = sum((quantize_monetary(a.get("balance")) for a in account_rows), quantize_monetary(0))
        deferred_rows = [a for a in deferred_revenue_accounts if isinstance(a, dict)]
        if deferred_rows:
            total_deferred = sum((quantize_monetary(a.get("balance")) for a in deferred_rows), quantize_monetary(0))

        # ── I. SCOPE ──
        story.append(Paragraph("I. Scope", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # Source document transparency
        source = source_line(source_document_title, filename, filename_label="Source File", always=True)

        scope_lines = [
            source,
            create_leader_dots("Accrual Accounts Identified", str(accrual_count)),
            create_leader_dots("Total Accrued Balance", _money(total_accrued)),
        ]

        if deferred_revenue_accounts:
            scope_lines.append(create_leader_dots("Deferred Revenue (Excluded)", _money(total_deferred)))

        scope_lines.extend(
            [
                create_leader_dots("Prior Period Data", "Included" if prior_available else "Not provided"),
                create_leader_dots("Threshold", f"{threshold:.0f}%"),
                create_leader_dots("Threshold Source", threshold_source),
            ]
        )

        if period_tested:
            scope_lines.insert(0, create_leader_dots("Period Tested", period_tested))
        if prior_available and monthly_run_rate is not None:
            scope_lines.append(create_leader_dots("Monthly Run-Rate", f"${monthly_run_rate:,.2f}"))
        if ratio is not None:
            scope_lines.append(create_leader_dots("Accrual-to-Run-Rate", f"{ratio:.1f}%"))
            scope_lines.append(
                create_leader_dots(
                    at_or_above_label,
                    "Yes" if meets_threshold else "No",
                )
            )

        for line in scope_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))
        story.append(Spacer(1, 8))

        build_scope_statement(
            story,
            styles,
            doc_width,
            tool_domain="accrual_completeness",
            framework=resolved_framework,
            domain_label="accrual completeness estimation",
        )

        # ── II. ACCRUAL ACCOUNTS & REASONABLENESS ──
        if accrual_accounts:
            story.append(Paragraph("II. Accrual Accounts &amp; Reasonableness", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            # Build enriched table with classification column
            cell_style = styles["MemoTableCell"]
            acct_headers = ["Account", "Classification", "Balance", "Matched Keyword"]
            acct_data = [acct_headers]
            for a in accrual_accounts:
                if isinstance(a, dict):
                    acct_data.append(
                        [
                            Paragraph(user_text(str(a.get("account_name", ""))), cell_style),
                            Paragraph(user_text(str(a.get("classification", "Accrued Liability"))), cell_style),
                            Paragraph(_money(a.get("balance")), cell_style),
                            Paragraph(user_text(str(a.get("matched_keyword", ""))), cell_style),
                        ]
                    )

            # Total row
            acct_data.append(
                [
                    Paragraph("TOTAL", cell_style),
                    Paragraph("", cell_style),
                    Paragraph(_money(total_accrued), cell_style),
                    Paragraph("", cell_style),
                ]
            )

            acct_table = Table(
                acct_data,
                colWidths=[2.3 * inch, 1.4 * inch, 1.5 * inch, 1.3 * inch],
                repeatRows=1,
            )
            acct_style_cmds: list = [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -2), "Times-Roman"),
                ("FONTNAME", (0, -1), (-1, -1), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, -2), (-1, -2), 0.5, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -2), 0.25, ClassicalColors.LEDGER_RULE),
                ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                ("FONTNAME", (2, 1), (2, -1), "Courier"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
            acct_table.setStyle(TableStyle(acct_style_cmds))
            story.append(acct_table)
            story.append(Spacer(1, 8))

            # Per-account reasonableness sub-table
            if reasonableness_results:
                story.append(Paragraph("<b>Per-Account Reasonableness Testing</b>", styles["MemoBody"]))
                story.append(Spacer(1, 4))

                reason_headers = ["Account", "Annual Driver", "Expected (1 mo)", "Recorded", "Variance", "Status"]
                reason_data = [reason_headers]

                for r in reasonableness_results:
                    if isinstance(r, dict):
                        annual = (
                            f"${r.get('annual_driver', 0):,.0f}" if r.get("annual_driver") is not None else "\u2014"
                        )
                        expected = (
                            f"${r.get('expected_balance', 0):,.0f}"
                            if r.get("expected_balance") is not None
                            else "\u2014"
                        )
                        recorded = f"${r.get('recorded_balance', 0):,.0f}"
                        var_val = r.get("variance")
                        variance_str = f"${var_val:+,.0f}" if var_val is not None else "\u2014"
                        status = r.get("status", "")

                        reason_data.append(
                            [
                                Paragraph(user_text(str(r.get("account_name", ""))), styles["MemoTableCell"]),
                                annual,
                                expected,
                                recorded,
                                variance_str,
                                Paragraph(status, styles["MemoTableCell"]),
                            ]
                        )

                reason_table = Table(
                    reason_data,
                    colWidths=[1.7 * inch, 1.1 * inch, 1.0 * inch, 1.0 * inch, 0.9 * inch, 1.2 * inch],
                    repeatRows=1,
                )
                reason_table.setStyle(_standard_table_style(courier_cols=[1, 2, 3, 4]))
                story.append(reason_table)
                story.append(Spacer(1, 6))

                story.append(
                    Paragraph(
                        "<i>Expected balances are analytical estimates based on run-rate logic and "
                        "may not reflect actual accrual timing, cutoff adjustments, or management's "
                        "specific accrual methodology. Auditor should obtain supporting schedules "
                        "for all material accruals.</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 8))

        # ── III. EXPECTED ACCRUAL CHECKLIST ──
        if expected_checklist:
            story.append(Paragraph("III. Expected Accrual Checklist", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            checklist_data = [["Expected Accrual", "Detected?", "Balance", "Risk if Absent"]]
            for item in expected_checklist:
                if isinstance(item, dict):
                    detected = item.get("detected", False)
                    balance = item.get("balance")
                    checklist_data.append(
                        [
                            Paragraph(user_text(str(item.get("expected_name", ""))), styles["MemoTableCell"]),
                            "Yes" if detected else "No",
                            _money(balance) if balance is not None else "\u2014",
                            Paragraph(user_text(str(item.get("risk_if_absent", ""))), styles["MemoTableCell"]),
                        ]
                    )

            checklist_data = wrap_table_strings(checklist_data, styles)
            checklist_table = Table(
                checklist_data,
                colWidths=[1.8 * inch, 0.9 * inch, 1.3 * inch, 2.5 * inch],
                repeatRows=1,
            )
            checklist_table.setStyle(_standard_table_style(courier_cols=[2]))
            story.append(checklist_table)
            story.append(Spacer(1, 8))

        # ── IV. RUN-RATE ANALYSIS ──
        if prior_available and monthly_run_rate is not None:
            story.append(Paragraph("IV. Run-Rate Analysis", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            analysis_data = [["Metric", "Value"]]
            analysis_data.append(["Prior Operating Expenses (Annual)", f"${prior_opex:,.2f}" if prior_opex else "N/A"])
            analysis_data.append(["Monthly Run-Rate", f"${monthly_run_rate:,.2f}"])
            analysis_data.append(["Total Accrued Balance (excl. Deferred Revenue)", _money(total_accrued)])
            analysis_data.append(["Accrual-to-Run-Rate Ratio", f"{ratio:.1f}%" if ratio is not None else "N/A"])
            analysis_data.append(["Threshold", f"{threshold:.0f}%"])
            analysis_data.append(
                [
                    at_or_above_label,
                    "Yes" if meets_threshold else "No",
                ]
            )

            analysis_data = wrap_table_strings(analysis_data, styles)
            analysis_table = Table(analysis_data, colWidths=[3.5 * inch, 3.0 * inch])
            analysis_table.setStyle(_standard_table_style(courier_cols=[1]))
            story.append(analysis_table)
            story.append(Spacer(1, 8))

            # Sprint 887 (OUT-08): the comparison and the threshold's origin only. The ratio
            # compares the accrued balance with one month of prior-period operating expenses;
            # whether balances are reasonable or complete is for the auditor to evaluate.
            if ratio is not None:
                position = "at or above" if meets_threshold else "below"
                conclusion = (
                    f"The accrual-to-run-rate ratio is {ratio:.1f}%, {position} the {threshold:.0f}% threshold. "
                    f"Threshold source: {threshold_source}."
                )
                if not meets_threshold:
                    missing_count = sum(
                        1 for c in expected_checklist if isinstance(c, dict) and not c.get("detected", True)
                    )
                    if missing_count > 0:
                        conclusion += (
                            f" {missing_count} expected accrual "
                            f"categor{'y' if missing_count == 1 else 'ies'} not detected in the trial balance "
                            f"{'is' if missing_count == 1 else 'are'} listed in Section IV-A."
                        )
                conclusion += " The auditor evaluates these results."

                story.append(Paragraph(conclusion, styles["MemoBody"]))
                story.append(Spacer(1, 8))

        # ── IV-A. MISSING ACCRUAL ESTIMATION ──
        missing_items = [c for c in expected_checklist if isinstance(c, dict) and not c.get("detected", True)]
        if missing_items:
            story.append(Paragraph("IV-A. Potential Missing Accruals", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            story.append(
                Paragraph(
                    "The following expected accrual types were not identified in the trial balance. "
                    "The absence of these accruals does not necessarily indicate an error — some may "
                    "not be applicable to the entity's operations or tax structure.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 6))

            missing_headers = ["Expected Accrual", "Basis", "Status", "Recommended Action"]
            missing_data = [missing_headers]
            for item in missing_items:
                missing_data.append(
                    [
                        Paragraph(user_text(str(item.get("expected_name", ""))), styles["MemoTableCell"]),
                        Paragraph(user_text(str(item.get("basis", ""))), styles["MemoTableCell"]),
                        Paragraph("Not Found", styles["MemoTableCell"]),
                        Paragraph(user_text(str(item.get("recommended_action", ""))), styles["MemoTableCell"]),
                    ]
                )

            missing_table = Table(
                missing_data,
                colWidths=[1.5 * inch, 1.8 * inch, 0.8 * inch, 2.4 * inch],
                repeatRows=1,
            )
            missing_table.setStyle(_standard_table_style(right_align_from=99))
            story.append(missing_table)
            story.append(Spacer(1, 6))

            # Tax status footnote
            has_tax_missing = any("Tax" in str(item.get("expected_name", "")) for item in missing_items)
            if has_tax_missing:
                story.append(
                    Paragraph(
                        "<i>Note: LLC pass-through status may explain the absence of Income Taxes Payable "
                        "at the entity level. Verify entity tax classification.</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 8))

        # ── IV-B. DEFERRED REVENUE ANALYSIS ──
        if deferred_revenue_accounts and deferred_analysis:
            story.append(Paragraph("IV-B. Deferred Revenue", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            dr_data = [["Metric", "Value"]]
            dr_balance = deferred_analysis.get("deferred_balance", 0) if isinstance(deferred_analysis, dict) else 0
            dr_revenue = deferred_analysis.get("total_revenue") if isinstance(deferred_analysis, dict) else None
            dr_pct = deferred_analysis.get("deferred_pct_of_revenue") if isinstance(deferred_analysis, dict) else None

            if deferred_rows:
                dr_balance = total_deferred  # the accounts listed beneath it, as shown
            dr_data.append(["Deferred Revenue Balance", _money(dr_balance)])
            if dr_revenue is not None:
                dr_data.append(["Total Revenue", f"${dr_revenue:,.2f}"])
            if dr_pct is not None:
                dr_data.append(["Deferred as % of Revenue", f"{dr_pct:.2f}%"])

            # List individual deferred revenue accounts
            for acct in deferred_revenue_accounts:
                if isinstance(acct, dict):
                    dr_data.append(
                        [
                            f"  {acct.get('account_name', '')}",
                            _money(acct.get("balance")),
                        ]
                    )

            dr_data = wrap_table_strings(dr_data, styles)
            dr_table = Table(dr_data, colWidths=[3.5 * inch, 3.0 * inch])
            dr_table.setStyle(_standard_table_style(courier_cols=[1]))
            story.append(dr_table)
            story.append(Spacer(1, 6))

            # ASC 606 narrative
            dr_narrative = f"Deferred Revenue of ${dr_balance:,.2f}"
            if dr_pct is not None and dr_revenue is not None:
                dr_narrative += f" represents {dr_pct:.2f}% of total revenue (${dr_revenue:,.0f})"
            dr_narrative += (
                ". Auditor should verify that all deferred amounts relate to unfulfilled "
                "performance obligations as of the balance sheet date, and that revenue "
                "recognition timing is consistent with ASC 606 requirements. "
                "Obtain the deferred revenue rollforward schedule."
            )
            story.append(Paragraph(dr_narrative, styles["MemoBody"]))
            story.append(Spacer(1, 8))

        # ── Narrative ──
        narrative = report_result.get("narrative", "")
        if narrative:
            story.append(Paragraph("Narrative", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))
            story.append(Paragraph(user_text(narrative), styles["MemoBody"]))
            story.append(Spacer(1, 8))

        # ── V. FINDINGS ──
        if findings:
            story.append(Paragraph("V. Items Flagged", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            story.append(
                Paragraph(
                    "The following items were flagged from the accrual completeness analysis, "
                    "reasonableness testing, and missing accrual estimation performed in the "
                    "preceding sections. Each item requires evaluation by the engagement team.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 6))

            # Sort by priority: high → elevated → moderate → low (shared tier constants)
            _tier_severity = {"high": 0, "elevated": 1, "moderate": 2, "low": 3}
            sorted_findings = sorted(
                findings if isinstance(findings, list) else [],
                key=lambda f: _tier_severity.get((f.get("risk", "low") if isinstance(f, dict) else "low").lower(), 3),
            )

            finding_headers = ["#", "Area", "Item", "Risk", "Suggested Procedure"]
            finding_widths = [0.3 * inch, 1.2 * inch, 2.5 * inch, 0.7 * inch, 1.8 * inch]
            finding_data = [finding_headers]

            for i, f in enumerate(sorted_findings, 1):
                if isinstance(f, dict):
                    risk_key = str(f.get("risk", "low")).lower()
                    risk_display = RISK_TIER_DISPLAY.get(risk_key, (risk_key.upper(),))[0]
                    finding_data.append(
                        [
                            str(i),
                            Paragraph(user_text(f.get("area", "")), styles["MemoTableCell"]),
                            Paragraph(user_text(f.get("finding", "")), styles["MemoTableCell"]),
                            risk_display,
                            Paragraph(user_text(f.get("action_required", "")), styles["MemoTableCell"]),
                        ]
                    )

            finding_table = Table(finding_data, colWidths=finding_widths, repeatRows=1)
            finding_table.setStyle(_standard_table_style(right_align_from=99))
            story.append(finding_table)
            story.append(Spacer(1, 10))

        # ── VI. SUGGESTED AUDIT PROCEDURES ──
        if procedures:
            story.append(Paragraph("VI. Suggested Audit Procedures", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            story.append(
                Paragraph(
                    "The following procedures are suggested based on the items flagged in "
                    "the preceding analysis. Procedures are prioritized by risk level.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 6))

            proc_headers = ["Priority", "Area", "Procedure"]
            proc_widths = [0.7 * inch, 1.5 * inch, 4.3 * inch]
            proc_data = [proc_headers]

            for p in procedures:
                if isinstance(p, dict):
                    prio_key = str(p.get("priority", "low")).lower()
                    prio_display = RISK_TIER_DISPLAY.get(prio_key, (prio_key.upper(),))[0]
                    proc_data.append(
                        [
                            prio_display,
                            p.get("area", ""),
                            Paragraph(user_text(p.get("procedure", "")), styles["MemoTableCell"]),
                        ]
                    )

            proc_table = Table(proc_data, colWidths=proc_widths, repeatRows=1)
            proc_table.setStyle(_standard_table_style(right_align_from=99))
            story.append(proc_table)
            story.append(Spacer(1, 12))

        story.append(Spacer(1, 12))

        # ── Methodology & Authoritative References ──
        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="accrual_completeness",
            framework=resolved_framework,
            domain_label="accrual completeness estimation",
        )
        build_methodology_identity(story, styles, report_result.get("methodology"))
        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="accrual_completeness",
            framework=resolved_framework,
            domain_label="accrual completeness estimation",
        )

        # ── Workpaper Sign-Off ──
        build_workpaper_signoff(
            story, styles, doc_width, prepared_by, reviewed_by, workpaper_date, include_signoff=include_signoff
        )

        # ── Intelligence Stamp ──
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # ── Disclaimer ──
        build_disclaimer(
            story,
            styles,
            sources_tool=None,
            domain="accrual completeness estimation",
            isa_reference=standard_citation("ISA 520"),
        )
        build_methodology_appendix(story, styles, doc_width, report_result.get("methodology"))

    return render_memo(
        "Accrual Completeness Estimator",
        "ACE",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
            "fiscal_year_end": fiscal_year_end or "",
            # Sprint 983: printed on the cover, as the testing memos do.
            "prepared_by": prepared_by or "",
            "reviewed_by": reviewed_by or "",
        },
        running_header="Accrual Completeness Estimator",
    )
