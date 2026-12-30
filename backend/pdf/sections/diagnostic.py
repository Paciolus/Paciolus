"""
Diagnostic Intelligence Summary section renderers.

Contains all the section builders for the PaciolusReportGenerator
(generate_audit_report / generate_diagnostic_pdf): table of contents,
data intake summary, executive summary, population composition, risk
assessment, exception details, limitations, and the classical footer.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from reportlab.lib.units import inch
from reportlab.platypus import CondPageBreak, KeepTogether, Spacer, Table, TableStyle

from pdf.components import DoubleRule, LedgerRule, create_leader_dots
from pdf.styles import ClassicalColors
from shared.materiality_resolver import materiality_basis_label
from shared.methodology_record import applicability_note, standard_label
from shared.safe_paragraph import Paragraph, template_markup, user_text

# Sprint 927: printed for an intake value the analysis did not supply.
NOT_REPORTED = "Not reported"
# Printed for a check the trial balance analysis does not run.
NOT_CHECKED = "Not checked"
# Printed for a figure of the classification validator, which a combined-sheet analysis does not run.
NOT_RUN_COMBINED = "Not run when the analysis combines selected sheets"

# ---------------------------------------------------------------------------
# Table of Contents
# ---------------------------------------------------------------------------


# A heading starts a new page unless this much room is left for what follows it.
_HEADING_MIN_SPACE = 1.6 * inch


def render_table_of_contents(story: list, styles: dict, *, methodology: bool = False) -> None:
    """Fix 5: Build a compact Table of Contents on page 2."""
    story.append(Paragraph("Table of Contents", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.GOLD_INSTITUTIONAL, thickness=1))
    story.append(Spacer(1, 8))

    toc_entries = [
        "Data Intake Summary",
        "Executive Summary",
        "Population Composition",
        "Diagnostic Score",
        "Exception Details",
        "Going Concern Indicators",
        *(["Methodology"] if methodology else []),
        "Limitations",
        *(["Appendix: Methodology Record"] if methodology else []),
    ]

    for i, entry in enumerate(toc_entries, 1):
        story.append(
            Paragraph(
                f"{user_text(i)}. &nbsp;&nbsp;{user_text(entry)}",
                styles["BodyText"],
            )
        )

    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<i>Page numbers are sequential from the cover page. "
            "Section ordering reflects the standard diagnostic report structure.</i>",
            styles["BodyText"],
        )
    )
    story.append(Spacer(1, 12))


def _money(value: Any) -> str:
    """-$1,000.00, not $-1,000.00 (evaluation P3)."""
    amount = Decimal(str(value or 0))
    return f"-${-amount:,.2f}" if amount < 0 else f"${amount:,.2f}"


# Evaluation P2-1: the metric each going-concern indicator carries, named and formatted.
# "Net Liability Position: -109,000.00" named the indicator, not the figure, and had no "$".
_GC_METRIC_DISPLAY: dict[str, tuple[str, str]] = {
    "Net Liability Position": ("Total equity", "money"),
    "Working Capital Deficit": ("Working capital", "money"),
    "Negative Operating Cash Flow": ("Operating cash flow", "money"),
    "Net Loss": ("Net income", "money"),
    "Recurring Losses": ("Net income", "money"),
    "Revenue Decline": ("Revenue change", "percent"),
    "High Leverage": ("Debt-to-equity", "ratio"),
    "Debt Covenant Breach": ("Covenants breached", "count"),
}


def _gc_value(kind: str, value: float) -> str:
    if kind == "money":
        return _money(value)
    if kind == "percent":
        return f"{value:+.1f}%"
    if kind == "ratio":
        return f"{value:.2f}x"
    if kind == "count":
        return f"{int(value)}"
    return f"{value:,.2f}"


def _gc_metric_line(indicator_name: str, metric: Any, threshold: Any) -> str:
    """'Total equity: -$109,000.00' — plain text; the caller escapes it."""
    if metric is None:
        return ""
    label, kind = _GC_METRIC_DISPLAY.get(indicator_name, (indicator_name, "number"))
    line = f"{label}: {_gc_value(kind, float(metric))}"
    if threshold is not None:
        line += f" (threshold: {_gc_value(kind, float(threshold))})"
    return line


def _render_balance_sheet_check(story: list, styles: dict, audit_result: dict) -> None:
    """Sprint 927: a failed balance-sheet equation check, as the analysis found it.

    The pipeline counts a failed check under Items Flagged (risk_summary), but no
    surface showed it, so the count had an item no reader could find. Shown only
    when the check ran and failed; an unclassified balance is named because it is
    left out of the category totals and can be the whole difference.
    """
    bsv = audit_result.get("balance_sheet_validation") or {}
    if not bsv or bsv.get("is_balanced", True):
        return
    earnings = Decimal(str(bsv.get("current_period_earnings", 0) or 0))
    rhs_label = "Liabilities + Equity + Current-Period Earnings" if earnings else "Liabilities + Equity"
    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Balance Sheet Equation Check", styles["SubsectionHeader"]))
    for label, value in (
        ("Total Assets", bsv.get("total_assets")),
        (rhs_label, bsv.get("liabilities_plus_equity")),
        ("Difference", bsv.get("abs_difference", bsv.get("difference"))),
    ):
        story.append(Paragraph(create_leader_dots(label, _money(value)), styles["LeaderLine"]))
    note = "Assets do not equal Liabilities + Equity on the classified accounts."
    excluded = ((audit_result.get("analytics") or {}).get("excluded_accounts")) or {}
    count = excluded.get("count") or 0
    if count:
        noun = "account" if count == 1 else "accounts"
        note += (
            f" {count:,} unclassified {noun} totalling {_money(excluded.get('total_abs_balance'))} "
            f"{'is' if count == 1 else 'are'} not in these totals; classifying {'it' if count == 1 else 'them'} "
            "may account for some or all of the difference."
        )
    story.append(Spacer(1, 2))
    story.append(Paragraph(note, styles["BodyText"]))
    story.append(Spacer(1, 10))


# ---------------------------------------------------------------------------
# Data Intake Summary
# ---------------------------------------------------------------------------


def _rows_analyzed(audit_result: dict, row_count: int) -> int:
    """Evaluation P3: ``row_count`` includes an excluded totals row, so the Executive Summary
    said "Rows Analyzed 19" beside the intake table's "Rows Accepted 18"."""
    data_quality = audit_result.get("data_quality") or {}
    if "rows_rejected" in data_quality:
        return row_count
    excluded = _rows_left_out(data_quality)
    return row_count - excluded if isinstance(excluded, int) else row_count


# Codex #437: the disclosure sits in one table cell that cannot split across pages, so
# every list in it is capped — an uncapped one raised LayoutError and the PDF failed.
_MAX_NAMES_PER_CODE = 3
_MAX_SHEETS_PER_NAME = 3
_MAX_NAME_CHARS = 60


def _capped(items: list[str], limit: int) -> str:
    shown = ", ".join(items[:limit])
    return f"{shown} and {len(items) - limit} more" if len(items) > limit else shown


def _code_with_sheets(code: str, count: Any, entries: Any) -> str:
    """Sprint 944: '1000 (2 names: "Cash" [sheets A, B], "Rent Expense" [sheet B])'."""
    if not isinstance(entries, list) or not entries:
        return f"{code} ({count} names)"
    parts = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        on = [str(s) for s in entry.get("sheets") or []]
        where = f" [{'sheet' if len(on) == 1 else 'sheets'} {_capped(on, _MAX_SHEETS_PER_NAME)}]" if on else ""
        name = str(entry.get("name", ""))
        if len(name) > _MAX_NAME_CHARS:
            name = name[: _MAX_NAME_CHARS - 3] + "..."
        parts.append(f'"{name}"{where}')
    return f"{code} ({count} names: " + _capped(parts, _MAX_NAMES_PER_CODE) + ")"


def _rows_left_out(data_quality: dict) -> int | None:
    """Totals row plus subtotal rows (Sprint 943) left out of the analysis; None if not reported."""
    excluded = data_quality.get("totals_rows_excluded")
    if not isinstance(excluded, int):
        return None
    subtotals = data_quality.get("subtotal_rows_excluded")
    return excluded + (subtotals if isinstance(subtotals, int) else 0)


def _subtotal_amount(entry: dict) -> str:
    """A subtotal row's figure: the column it was shown in, or both columns."""
    debit = Decimal(str(entry.get("debit") or 0))
    credit = Decimal(str(entry.get("credit") or 0))
    if credit == 0:
        return f"{_money(debit)} debit"
    if debit == 0:
        return f"{_money(credit)} credit"
    return f"{_money(debit)} debit, {_money(credit)} credit"


def _subtotal_rows_text(data_quality: dict) -> str | None:
    """Sprint 943 (evaluation c21): name the subtotal rows left out of the totals."""
    count = data_quality.get("subtotal_rows_excluded")
    if not isinstance(count, int) or count <= 0:
        return None
    entries = [e for e in (data_quality.get("subtotal_rows") or []) if isinstance(e, dict)]
    shown = entries[:10]
    listed = "; ".join(
        f'"{e.get("label", "")}"' + (f' (sheet "{e["sheet"]}")' if e.get("sheet") else "") + f" {_subtotal_amount(e)}"
        for e in shown
    )
    more = count - len(shown)
    rows = "1 subtotal row was" if count == 1 else f"{count:,} subtotal rows were"
    each = "it restates" if count == 1 else "each restates"
    text = f"{rows} left out of the totals because {each} the sum of the detail rows above it"
    if listed:
        text += f": {listed}"
        if more > 0:
            text += f"; and {more:,} more"
    return user_text(text + ".")


def _duplicate_codes_text(duplicates_detected: Any, data_quality: dict) -> str:
    """Sprint 937 (evaluation P2-12): name the reused numbers and say what was done with them."""
    if duplicates_detected is None:
        return NOT_CHECKED
    if not duplicates_detected:
        return "No"
    codes = data_quality.get("duplicate_account_codes") or {}
    if not isinstance(codes, dict) or not codes:
        return "Yes"
    sheets = data_quality.get("duplicate_account_sheets")
    if isinstance(sheets, dict) and sheets:
        # Sprint 944: a multi-sheet file says which sheet each name came from.
        listed = "; ".join(_code_with_sheets(code, count, sheets.get(code)) for code, count in list(codes.items())[:5])
    else:
        listed = ", ".join(f"{code} ({count} names)" for code, count in list(codes.items())[:5])
    more = f" and {len(codes) - 5} more" if len(codes) > 5 else ""
    return user_text(
        f'Yes: {listed}{more}. Each name is analysed as a separate account (e.g. "{next(iter(codes))} (2)").'
    )


def render_data_intake_summary(story: list, styles: dict, audit_result: dict, filename: str) -> None:
    """Fix 12: Data Intake Summary section."""
    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Data Intake Summary", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 4))

    row_count = audit_result.get("row_count", 0)
    col_detection = audit_result.get("column_detection") or {}
    data_quality = audit_result.get("data_quality") or {}

    # Sprint 927: a value the analysis did not report prints as such, never as a
    # default. The export used to drop ``data_quality`` entirely, so every PDF
    # said 0 rejected, 0 blank codes, no duplicates, 0 unrecognized, 100% complete.
    # ``row_count`` counts every data row read, an excluded totals row included.
    if "rows_rejected" in data_quality:
        rows_skipped = data_quality["rows_rejected"]
        rows_submitted = row_count + rows_skipped
    else:
        rows_skipped = _rows_left_out(data_quality)
        rows_submitted = row_count
    null_accounts = data_quality.get("null_account_codes")
    duplicates_detected = data_quality.get("duplicate_accounts")
    unrecognized_types = data_quality.get("unrecognized_types")
    completeness = data_quality.get("completeness_score")

    def _count(value: Any) -> str:
        return f"{value:,}" if isinstance(value, int) else NOT_REPORTED

    combined = bool(audit_result.get("is_consolidated"))
    unrecognized_text = NOT_RUN_COMBINED if combined and unrecognized_types is None else _count(unrecognized_types)
    rows_accepted = rows_submitted - rows_skipped if isinstance(rows_skipped, int) else None

    cell_style = styles["TableCell"]
    header_style = styles["TableHeader"]

    intake_data = [
        [Paragraph("Field", header_style), Paragraph("Value", header_style)],
        [Paragraph("File Received", cell_style), Paragraph(user_text(filename or "\u2014"), cell_style)],
        [Paragraph("Rows Submitted", cell_style), Paragraph(f"{rows_submitted:,}", cell_style)],
        [Paragraph("Rows Accepted", cell_style), Paragraph(_count(rows_accepted), cell_style)],
        [Paragraph("Rows Rejected / Skipped", cell_style), Paragraph(_count(rows_skipped), cell_style)],
        [Paragraph("Null / Blank Account Codes", cell_style), Paragraph(_count(null_accounts), cell_style)],
        [
            Paragraph("Duplicate Account Codes", cell_style),
            Paragraph(_duplicate_codes_text(duplicates_detected, data_quality), cell_style),
        ],
        [Paragraph("Unrecognized Account Types", cell_style), Paragraph(unrecognized_text, cell_style)],
        [
            Paragraph("Data Completeness", cell_style),
            Paragraph(f"{completeness:.0f}%" if isinstance(completeness, (int, float)) else NOT_REPORTED, cell_style),
        ],
    ]

    if col_detection:
        confidence = col_detection.get("overall_confidence", 0)
        if isinstance(confidence, (int, float)):
            intake_data.append(
                [
                    Paragraph("Column Detection Confidence", cell_style),
                    Paragraph(f"{confidence:.0%}", cell_style),
                ]
            )

    intake_table = Table(intake_data, colWidths=[3.0 * inch, 3.5 * inch], repeatRows=1)
    intake_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [ClassicalColors.WHITE, ClassicalColors.OATMEAL_PAPER]),
            ]
        )
    )
    story.append(intake_table)

    subtotal_text = _subtotal_rows_text(data_quality)
    if subtotal_text:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<i>{subtotal_text}</i>", styles["BodyText"]))

    # Sprint 927: "no issues" only when every count was reported and is clean.
    # Duplicate codes are not checked by the TB analysis, so it is not a condition.
    if rows_skipped == 0 and null_accounts == 0 and unrecognized_types == 0 and not duplicates_detected:
        story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                "<i>No data quality issues were identified during intake processing.</i>",
                styles["BodyText"],
            )
        )
    elif isinstance(unrecognized_types, int) and unrecognized_types > 0:
        story.append(Spacer(1, 4))
        accounts = (
            "1 account could not be classified and is"
            if unrecognized_types == 1
            else (f"{unrecognized_types:,} accounts could not be classified and are")
        )
        story.append(
            Paragraph(
                f"<i>{accounts} left out of the category totals, ratios and balance-sheet check.</i>",
                styles["BodyText"],
            )
        )

    story.append(Spacer(1, 12))


# ---------------------------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------------------------


def render_executive_summary(story: list, styles: dict, audit_result: dict) -> None:
    """Build the executive summary with leader dots and status badge."""
    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Executive Summary", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))

    # Fix 8: Formal Trial Balance Status indicator
    is_balanced = audit_result.get("balanced", False)
    difference = audit_result.get("difference", 0)

    if is_balanced:
        status_label = "BALANCED"
        status_detail = f"Debits equal Credits (${abs(difference):,.2f} variance)"
        badge_border = ClassicalColors.SAGE
        status_style = "BalancedStatus"
    else:
        status_label = "OUT OF BALANCE"
        status_detail = f"Variance of ${abs(difference):,.2f} identified"
        badge_border = ClassicalColors.CLAY
        status_style = "UnbalancedStatus"

    check_mark = "\u2713  " if is_balanced else ""
    badge_data = [
        # Sprint 927: the check mark only on a balanced TB ("✓ OUT OF BALANCE" before).
        [Paragraph(f"{check_mark}{user_text(status_label)}", styles[status_style])],
        [Paragraph(status_detail, styles["BodyText"])],
    ]
    badge_table = Table(badge_data, colWidths=[5 * inch])
    badge_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, badge_border),
                ("TOPPADDING", (0, 0), (0, 0), 8),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
                ("TOPPADDING", (0, 1), (0, 1), 2),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BACKGROUND", (0, 0), (-1, -1), ClassicalColors.OATMEAL_PAPER),
            ]
        )
    )
    badge_table.hAlign = "CENTER"

    story.append(Spacer(1, 8))
    story.append(badge_table)
    story.append(Spacer(1, 10))

    # Financial summary with leader dots
    total_debits = audit_result.get("total_debits", 0)
    total_credits = audit_result.get("total_credits", 0)
    difference = audit_result.get("difference", 0)
    row_count = audit_result.get("row_count", 0)
    threshold = audit_result.get("materiality_threshold", 0)

    leader_lines = [
        create_leader_dots("Total Debits", f"${total_debits:,.2f}"),
        create_leader_dots("Total Credits", f"${total_credits:,.2f}"),
        create_leader_dots("Variance", _money(difference)),
        create_leader_dots("Rows Analyzed", f"{_rows_analyzed(audit_result, row_count):,}"),
        create_leader_dots("Materiality Threshold", f"${threshold:,.2f}"),
        # Sprint 886 (OUT-09): where the threshold came from, as the screen had it.
        create_leader_dots(
            "Materiality Source",
            materiality_basis_label(audit_result.get("materiality_basis"), audit_result.get("materiality_source")),
        ),
    ]

    if audit_result.get("is_consolidated"):
        sheet_count = audit_result.get("sheet_count", 0)
        leader_lines.append(create_leader_dots("Sheets Consolidated", str(sheet_count)))

    for line in leader_lines:
        story.append(Paragraph(line, styles["LeaderLine"]))

    story.append(Spacer(1, 12))

    _render_balance_sheet_check(story, styles, audit_result)

    # Change 2: Risk-Weighted Coverage metric
    if total_debits > 0:
        # Sprint 927: the pipeline's definition — material structural exceptions
        # only. Summing the coverage rows too printed a flagged value larger than
        # the whole TB and "100.0%" for a TB with one $50,000 exception.
        from audit.risk_summary import material_exception_coverage

        flagged_value, coverage_pct = material_exception_coverage(
            audit_result.get("abnormal_balances", []), total_debits
        )

        coverage_lines = [
            create_leader_dots("Flagged Value (Material)", f"${flagged_value:,.2f}"),
            create_leader_dots("Total TB Population", f"${total_debits:,.2f}"),
            create_leader_dots("Risk-Weighted Coverage", f"{coverage_pct:.1f}%"),
        ]
        for line in coverage_lines:
            story.append(Paragraph(line, styles["LeaderLine"]))

        if flagged_value > 0:
            note = (
                f"Material exceptions affect {coverage_pct:.1f}% of total trial balance value "
                f"by amount. Accounts above materiality threshold warrant corroborating "
                f"procedures before conclusions can be drawn."
            )
        else:
            note = "Risk-Weighted Coverage: 0.0% \u2014 No material exceptions identified."
        story.append(Spacer(1, 2))
        story.append(Paragraph(note, styles["BodyText"]))
        story.append(Spacer(1, 6))


# ---------------------------------------------------------------------------
# Population Composition
# ---------------------------------------------------------------------------


def render_population_composition(story: list, styles: dict, audit_result: dict) -> None:
    """Build the Population Composition section (Change 5)."""
    # Evaluation P2-2: the export model keeps the totals under ``analytics`` only, so the
    # top-level key was always missing and the section (listed in the contents) never rendered.
    analytics = audit_result.get("analytics") or {}
    category_totals = audit_result.get("category_totals") or analytics.get("category_totals") or {}
    if not category_totals:
        return
    category_totals = {k: float(v or 0) for k, v in category_totals.items()}
    excluded = analytics.get("excluded_accounts") or {}

    row_count = audit_result.get("row_count", 0)

    type_mapping = [
        ("Asset", category_totals.get("total_assets", 0)),
        ("Liability", category_totals.get("total_liabilities", 0)),
        ("Equity", category_totals.get("total_equity", 0)),
        ("Revenue", category_totals.get("total_revenue", 0)),
        ("Expense", category_totals.get("total_expenses", 0)),
    ]

    grand_balance = sum(abs(v) for _, v in type_mapping)
    if grand_balance <= 0:
        return

    pop_profile = audit_result.get("population_profile", {})
    section_density = pop_profile.get("section_density", [])

    density_counts: dict[str, int] = {}
    for sd in section_density:
        label = sd.get("section_label", "")
        count = sd.get("account_count", 0)
        if "Asset" in label:
            density_counts["Asset"] = density_counts.get("Asset", 0) + count
        elif "Liabilit" in label:
            density_counts["Liability"] = density_counts.get("Liability", 0) + count
        elif "Equity" in label:
            density_counts["Equity"] = density_counts.get("Equity", 0) + count
        elif "Revenue" in label:
            density_counts["Revenue"] = density_counts.get("Revenue", 0) + count
        elif "Cost" in label or "Expense" in label or "Other" in label:
            density_counts["Expense"] = density_counts.get("Expense", 0) + count

    # The export payload has no population profile, so the counts above were always empty;
    # every account's type is in ``all_accounts`` (Sprint 884).
    all_accounts = audit_result.get("all_accounts") or []
    if not density_counts and all_accounts:
        type_names = {
            "asset": "Asset",
            "liability": "Liability",
            "equity": "Equity",
            "revenue": "Revenue",
            "expense": "Expense",
        }
        for acct in all_accounts:
            name = type_names.get(str(acct.get("type") or "").lower())
            if name:
                density_counts[name] = density_counts.get(name, 0) + 1
        if not excluded:
            row_count = len(all_accounts)

    type_rows: list[tuple[str, int, float, float]] = []
    classified_count = sum(density_counts.values())
    unclassified_count = max(0, row_count - classified_count) if density_counts else 0

    for type_name, balance in type_mapping:
        count = density_counts.get(type_name, 0)
        abs_balance = abs(balance)
        pct = abs_balance / grand_balance * 100
        type_rows.append((type_name, count, abs_balance, pct))

    if excluded.get("count"):
        # The balance of unclassified accounts is known (Sprint 829); show it rather than $0.
        unclassified_count = int(excluded["count"])
        unclassified_balance = abs(float(excluded.get("total_abs_balance") or 0))
        grand_balance += unclassified_balance
        type_rows = [(t, c, b, b / grand_balance * 100) for t, c, b, _p in type_rows]
        type_rows.append(
            (
                "Other / Unclassified",
                unclassified_count,
                unclassified_balance,
                unclassified_balance / grand_balance * 100,
            )
        )
    elif unclassified_count > 0:
        type_rows.append(("Other / Unclassified", unclassified_count, 0.0, 0.0))

    if not any(r[2] > 0 for r in type_rows):
        return

    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Population Composition", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 4))

    cell_style = styles["TableCell"]
    header_style = styles["TableHeader"]

    table_data = [
        [
            Paragraph("Account Type", header_style),
            Paragraph("Count", header_style),
            Paragraph("Balance", header_style),
            Paragraph("% of Total", header_style),
        ]
    ]

    total_count = 0
    for type_name, count, balance, pct in type_rows:
        total_count += count
        table_data.append(
            [
                Paragraph(user_text(type_name), cell_style),
                Paragraph(str(count) if count > 0 else "\u2014", cell_style),
                Paragraph(f"${balance:,.2f}", cell_style),
                Paragraph(f"{pct:.1f}%", cell_style),
            ]
        )

    table_data.append(
        [
            Paragraph("Total", styles["TableHeader"]),
            Paragraph(str(total_count) if total_count > 0 else str(row_count), styles["TableHeader"]),
            Paragraph(f"${grand_balance:,.2f}", styles["TableHeader"]),
            Paragraph("100.0%", styles["TableHeader"]),
        ]
    )

    comp_table = Table(
        table_data,
        colWidths=[1.8 * inch, 0.8 * inch, 2.2 * inch, 1.2 * inch],
        repeatRows=1,
    )
    comp_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -2), 0.25, ClassicalColors.LEDGER_RULE),
                ("LINEABOVE", (0, -1), (-1, -1), 1, ClassicalColors.OBSIDIAN_600),
                ("FONTNAME", (0, -1), (-1, -1), "Times-Bold"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [ClassicalColors.WHITE, ClassicalColors.OATMEAL_PAPER]),
            ]
        )
    )

    story.append(comp_table)

    gross_footnote = (
        "Each type's balance is its net total as used by the analysis (contra accounts "
        "reduce it); unclassified accounts are shown as "
        "the sum of their absolute balances. Percentages are of the sum of the rows, which mixes "
        "debit- and credit-natured types and is not a trial balance total."
    )
    story.append(Spacer(1, 2))
    story.append(Paragraph(f"<i>{user_text(gross_footnote)}</i>", styles["BodyText"]))

    col_detection = audit_result.get("column_detection") or {}
    if col_detection:
        acct_confidence = col_detection.get("account_confidence", 1.0)
        if acct_confidence < 0.9:
            footnote = (
                f"Account type classification based on {acct_confidence:.0%} column confidence. "
                f"Unclassified accounts are excluded from type-specific tests."
            )
            story.append(Spacer(1, 2))
            story.append(Paragraph(f"<i>{user_text(footnote)}</i>", styles["BodyText"]))

    story.append(Spacer(1, 6))


# ---------------------------------------------------------------------------
# Risk Assessment
# ---------------------------------------------------------------------------


def render_risk_summary(story: list, styles: dict, audit_result: dict) -> None:
    """Build the risk summary section with composite diagnostic score."""
    from shared.memo_base import RISK_SCALE_LEGEND, RISK_TIER_DISPLAY
    from shared.tb_diagnostic_constants import compute_tb_diagnostic_score, get_diagnostic_tier

    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Diagnostic Score", styles["SectionHeader"]))  # Sprint 843: not a risk assessment
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 6))

    risk_summary = audit_result.get("risk_summary") or {}
    material_count = audit_result.get("material_count", 0)
    immaterial_count = audit_result.get("immaterial_count", 0)
    informational_count = audit_result.get("informational_count", 0)
    total_anomalies = risk_summary.get("total_anomalies", material_count + immaterial_count + informational_count)
    informational_severity = risk_summary.get("informational_count", informational_count)

    # Change 3: Composite Diagnostic Score
    abnormal_balances = audit_result.get("abnormal_balances", [])
    anomaly_types = risk_summary.get("anomaly_types", {})
    has_suspense = anomaly_types.get("suspense_account", 0) > 0
    has_credit_balance = any(
        ab.get("anomaly_type") in ("abnormal_balance", "natural_balance_violation")
        and ab.get("type", "").lower() == "asset"
        for ab in abnormal_balances
    )

    total_debits = audit_result.get("total_debits", 0)
    material_items = [ab for ab in abnormal_balances if ab.get("materiality") == "material"]
    flagged_value = sum(abs(ab.get("amount", 0)) for ab in material_items)
    coverage_pct = flagged_value / total_debits * 100 if total_debits > 0 else 0

    # Sprint 526 Fix 5: Use pre-computed score from API response when available
    pre_computed_score = risk_summary.get("risk_score")
    pre_computed_factors = risk_summary.get("risk_factors")
    if pre_computed_score is not None and pre_computed_factors is not None:
        risk_score = pre_computed_score
        risk_factors = [(name, pts) for name, pts in pre_computed_factors]
    else:
        risk_score, risk_factors = compute_tb_diagnostic_score(
            material_count,
            immaterial_count,
            coverage_pct,
            has_suspense,
            has_credit_balance,
            abnormal_balances=abnormal_balances,
            informational_count=informational_count,
        )
    risk_tier = get_diagnostic_tier(risk_score)
    base_tier_label, _ = RISK_TIER_DISPLAY.get(str(risk_tier).lower(), ("UNKNOWN", ClassicalColors.OBSIDIAN_500))
    tier_label = f"{base_tier_label} ({risk_score:.1f}/100)"

    score_lines = [
        create_leader_dots("Composite Diagnostic Score", f"{risk_score:.1f} / 100"),  # Sprint 886: one decimal
        create_leader_dots("Diagnostic Tier", tier_label),
    ]
    for line in score_lines:
        story.append(Paragraph(line, styles["LeaderLine"]))
    story.append(Paragraph(RISK_SCALE_LEGEND, styles["BodyText"]))

    if risk_factors:
        story.append(Spacer(1, 4))
        story.append(CondPageBreak(_HEADING_MIN_SPACE))
        story.append(Paragraph("<b>Score Decomposition</b>", styles["BodyText"]))
        for factor_name, contribution in risk_factors:
            story.append(
                Paragraph(
                    create_leader_dots(f"  {user_text(factor_name)}", f"+{user_text(contribution)}"),
                    styles["LeaderLine"],
                )
            )
        story.append(LedgerRule(color=ClassicalColors.LEDGER_RULE, thickness=0.5))
        story.append(
            Paragraph(
                create_leader_dots(
                    "  <b>Total (capped at 100)</b>", template_markup(f"<b>{user_text(risk_score)}</b>")
                ),
                styles["LeaderLine"],
            )
        )

    story.append(Spacer(1, 6))

    # Severity counts (Sprint 886): high, medium and low are severity counts, not
    # "above / below materiality" — labelled as severity, all three shown. Counts the
    # analysis did not carry print "Not available", never a guess from materiality.
    severity_keys = ("high_severity", "medium_severity", "low_severity")
    if not all(isinstance(risk_summary.get(k), int) for k in severity_keys):
        story.append(Paragraph(create_leader_dots("Severity counts", "Not available"), styles["LeaderLine"]))
        story.append(Spacer(1, 6))
        return

    risk_data = [
        ["Items Flagged", "High Severity", "Medium Severity", "Low Severity", "Informational Notes"],
        [str(total_anomalies), *(str(risk_summary[k]) for k in severity_keys), str(informational_severity)],
    ]

    risk_table = Table(risk_data, colWidths=[1.2 * inch] * 5)
    risk_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_500),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("FONTNAME", (0, 1), (-1, 1), "Times-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 22),
                ("TEXTCOLOR", (0, 1), (0, 1), ClassicalColors.OBSIDIAN_DEEP),
                ("TEXTCOLOR", (1, 1), (1, 1), ClassicalColors.CLAY),
                ("TEXTCOLOR", (2, 1), (3, 1), ClassicalColors.OBSIDIAN_500),
                ("TEXTCOLOR", (4, 1), (4, 1), ClassicalColors.LEDGER_RULE),
                ("ALIGN", (0, 1), (-1, 1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story.append(risk_table)
    story.append(Spacer(1, 6))


# ---------------------------------------------------------------------------
# Exception Details (Anomalies)
# ---------------------------------------------------------------------------


def render_anomaly_details(story: list, styles: dict, audit_result: dict) -> None:
    """Build the anomaly details with ledger-style tables.

    Sprint 668 Issue 1: Concentration findings carry ``coverage_analysis=True``
    and render in a dedicated "Materiality Coverage Analysis" section instead
    of being mixed into Material Exceptions. A trial balance with no
    structural anomalies but legitimate large account balances should not
    say "Material Exceptions: 4" — that contradicts Issue 1's principle.
    The split is based on the ``coverage_analysis`` flag, NOT on
    ``anomaly_type``, because future coverage analyses may use different
    type labels.
    """
    abnormal_balances = audit_result.get("abnormal_balances", [])

    if not abnormal_balances:
        story.append(Paragraph("No items exceeded the configured thresholds.", styles["BodyText"]))
        return

    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    # The section heading travels with the first table below it (each table is kept
    # together, so a heading appended alone was left at the foot of the page).
    pending: list = [
        Paragraph("Exception Details", styles["SectionHeader"]),
        LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1),
        Spacer(1, 4),
    ]

    def _block(*flowables: Any) -> None:
        # One level of KeepTogether: a nested one let the table jump a page without its heading.
        items = [*pending]
        for f in flowables:
            items.extend(f if isinstance(f, list) else [f])
        story.append(KeepTogether(items))
        pending.clear()

    # Sprint 668: split coverage-analysis entries out of the structural
    # anomaly buckets. Structural buckets follow the historic three-tier
    # split (material / immaterial / informational).
    coverage_findings = [ab for ab in abnormal_balances if ab.get("coverage_analysis")]
    structural = [ab for ab in abnormal_balances if not ab.get("coverage_analysis")]

    material = [ab for ab in structural if ab.get("materiality") == "material"]
    informational = [ab for ab in structural if ab.get("severity") == "informational"]
    immaterial = [
        ab for ab in structural if ab.get("materiality") == "immaterial" and ab.get("severity") != "informational"
    ]

    # Sprint 667 Issue 3: Trial-balance-out-of-balance is a structural
    # exception that must render as P1 regardless of per-account amount.
    # The sort key is a tuple — tb_out_of_balance sorts first (False < True),
    # then by absolute amount descending within each group.
    material.sort(
        key=lambda ab: (
            ab.get("anomaly_type") != "tb_out_of_balance",
            -abs(ab.get("amount", 0)),
        )
    )
    immaterial.sort(key=lambda ab: abs(ab.get("amount", 0)), reverse=True)
    informational.sort(key=lambda ab: abs(ab.get("amount", 0)), reverse=True)
    coverage_findings.sort(key=lambda ab: abs(ab.get("amount", 0)), reverse=True)

    if material:
        _block(
            Paragraph(f"Items Above Materiality ({len(material)})", styles["SubsectionHeader"]),
            _create_ledger_table(styles, material, is_material=True),
        )
        story.append(Spacer(1, 10))

    if immaterial:
        _block(
            Paragraph(f"Items Below Materiality ({len(immaterial)})", styles["SubsectionHeader"]),
            _create_ledger_table(styles, immaterial, is_material=False),
        )
        story.append(Spacer(1, 10))

    if informational:
        _block(
            Paragraph(f"Informational Notes ({len(informational)})", styles["SubsectionHeader"]),
            Paragraph(
                "<i>Informational Notes are surfaced for practitioner awareness and require no "
                "immediate procedure. They may be relevant in the context of expanded procedures "
                "or other flagged items.</i>",
                styles["BodyText"],
            ),
            Spacer(1, 4),
            _create_informational_table(styles, informational),
        )
        story.append(Spacer(1, 10))

    # Sprint 668 Issue 1: When no structural exceptions remain, state that
    # explicitly so the reader is not left wondering whether the section
    # was suppressed or empty by accident. Coverage findings on the same
    # file render below, in their own clearly-labelled section.
    if not material and not immaterial and not informational:
        _block(
            Paragraph(
                "<b>No structural anomalies identified.</b> The trial balance "
                "reconciles, account types are recognised, no duplicate codes "
                "or natural-balance violations were detected, and there are no "
                "blank account names. Any items in the Materiality Coverage "
                "Analysis section below are documented for context only.",
                styles["BodyText"],
            )
        )
        story.append(Spacer(1, 10))

    if coverage_findings:
        _block(
            Paragraph(
                f"Materiality Coverage Analysis ({len(coverage_findings)})",
                styles["SubsectionHeader"],
            ),
            Paragraph(
                "<i>Coverage analysis identifies the largest balances within "
                "each account category. These accounts are documented for "
                "materiality coverage; concentration is not by itself a "
                "structural anomaly. They are excluded from risk scoring and "
                "do not appear in Items Above Materiality.</i>",
                styles["BodyText"],
            ),
            Spacer(1, 4),
            _create_ledger_table(styles, coverage_findings, is_material=False, ref_prefix="TB-C"),
        )


def _balance_side(ab: dict) -> str:
    """' Dr' / ' Cr' for the account's net balance, '' when the row does not say."""
    if ab.get("debit") is None and ab.get("credit") is None:
        # An amount above zero is an unsigned figure: the side is unknown.
        return " Cr" if Decimal(str(ab.get("amount") or 0)) < 0 else ""
    # Compared, not subtracted, as exact decimals: near-equal large amounts are equal as floats.
    debit, credit = (Decimal(str(ab.get(side) or 0)) for side in ("debit", "credit"))
    if debit == credit:
        return ""
    return " Dr" if debit > credit else " Cr"


def _create_ledger_table(styles: dict, anomalies: list, is_material: bool, ref_prefix: str | None = None) -> list:
    """Create a ledger-style table with horizontal rules only."""
    from shared.tb_diagnostic_constants import get_concentration_benchmark, get_tb_suggested_procedure

    cell_style = styles["TableCell"]
    header_style = styles["TableHeader"]

    data = [
        [
            Paragraph("Rank", header_style),
            Paragraph("Ref", header_style),
            Paragraph("Account", header_style),
            Paragraph("Nature of Exception", header_style),
            Paragraph("Amount", header_style),
        ]
    ]

    # Sprint 927: coverage rows get their own prefix (TB-C) — they shared TB-I with
    # the items below materiality, so one report could have two "TB-I001" rows.
    ref_prefix = ref_prefix or ("TB-M" if is_material else "TB-I")

    total_amount = 0
    has_pattern_based = False
    for idx, ab in enumerate(anomalies, start=1):
        ref_num = f"{ref_prefix}{idx:03d}"

        account = ab.get("account", "Unknown")
        if ab.get("sheet_name"):
            account = f"{account} ({ab['sheet_name']})"

        acc_type = ab.get("type", "Unknown")

        issue_text = ab.get("issue", "")
        issue_parts = [f"<b>{user_text(issue_text)}</b>"]
        issue_parts.append(f'<br/><font size="7" color="#616161"><i>{user_text(acc_type)}</i></font>')

        benchmark = get_concentration_benchmark(ab)
        if benchmark:
            issue_parts.append(f'<br/><font size="7" color="#616161"><i>{user_text(benchmark)}</i></font>')

        cross_ref = ab.get("cross_reference_note")
        if cross_ref:
            issue_parts.append(f'<br/><font size="7" color="#4A7C59"><i>{user_text(cross_ref)}</i></font>')

        procedure = get_tb_suggested_procedure(ab, is_material=is_material, rotation_index=idx)
        issue_parts.append(f'<br/><font size="7"><i>Suggested Procedure: {user_text(procedure)}</i></font>')

        issue_cell = Paragraph("".join(issue_parts), cell_style)

        amount = ab.get("amount", 0)
        total_amount += abs(amount)

        anomaly_type = ab.get("anomaly_type", "")
        # Evaluation P2-3: the analysis reports amounts unsigned; mark the side instead
        # of claiming a sign the figure does not carry.
        amount_display = f"${abs(amount):,.2f}{_balance_side(ab)}"
        if anomaly_type == "rounding_anomaly":
            txn_count = ab.get("transaction_count")
            if txn_count and txn_count > 1:
                per_txn = ab.get("per_transaction_amount")
                if per_txn is None and amount != 0:
                    per_txn = abs(amount) / txn_count
                if per_txn is not None:
                    amount_display += f'<br/><font size="6"><i>({user_text(txn_count)} transactions \u00d7 ${per_txn:,.2f})</i></font>'
                else:
                    amount_display += (
                        f'<br/><font size="6"><i>(sum of {user_text(txn_count)} flagged transactions)</i></font>'
                    )
                has_pattern_based = True

        rank_label = f"P{idx}"

        data.append(
            [
                Paragraph(f"<b>{user_text(rank_label)}</b>", cell_style),
                Paragraph(ref_num, cell_style),
                Paragraph(user_text(account), cell_style),
                issue_cell,
                Paragraph(amount_display, cell_style),
            ]
        )

    data.append(
        [
            Paragraph("", cell_style),
            Paragraph("", cell_style),
            Paragraph("", cell_style),
            Paragraph("SUM", styles["TableHeader"]),
            Paragraph(f"${total_amount:,.2f}", styles["TableHeader"]),
        ]
    )

    table = Table(data, colWidths=[0.5 * inch, 0.75 * inch, 1.2 * inch, 2.55 * inch, 1.0 * inch], repeatRows=1)

    table_elements = []

    accent_color = ClassicalColors.CLAY if is_material else ClassicalColors.OBSIDIAN_500

    style_commands = [
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
        ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
        ("LINEBELOW", (0, 1), (-1, -2), 0.25, ClassicalColors.LEDGER_RULE),
        ("LINEABOVE", (0, -1), (-1, -1), 1, ClassicalColors.OBSIDIAN_600),
        ("FONTNAME", (-2, -1), (-1, -1), "Times-Bold"),
        ("LINEBEFORE", (0, 1), (0, -1), 2, accent_color),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (0, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [ClassicalColors.WHITE, ClassicalColors.OATMEAL_PAPER]),
    ]

    table.setStyle(TableStyle(style_commands))
    table_elements.append(table)

    table_elements.append(Spacer(1, 2))
    table_elements.append(
        Paragraph(
            '<i><font size="7">Amounts are account balances unless otherwise noted, marked Dr (debit) '
            "or Cr (credit). The sum adds the amounts shown without netting debits against credits: "
            "it measures the dollars flagged and is not a trial balance figure.</font></i>",
            styles["BodyText"],
        )
    )

    if has_pattern_based:
        table_elements.append(
            Paragraph(
                '<i><font size="7">For pattern-based flags (e.g., round-number anomalies), '
                "the amount shown may represent the sum of flagged transactions rather than "
                "the account balance.</font></i>",
                styles["BodyText"],
            )
        )

    return table_elements  # the caller keeps it with its heading


def _create_informational_table(styles: dict, anomalies: list) -> list:
    """Sprint 537: Compact table for informational notes."""
    cell_style = styles["TableCell"]
    header_style = styles["TableHeader"]

    data = [
        [
            Paragraph("Ref", header_style),
            Paragraph("Account", header_style),
            Paragraph("Nature of Note", header_style),
            Paragraph("Amount", header_style),
        ]
    ]

    for idx, ab in enumerate(anomalies, start=1):
        ref_num = f"TB-N{idx:03d}"
        account = ab.get("account", "Unknown")
        issue_text = ab.get("issue", "")
        acc_type = ab.get("type", "Unknown")
        issue_cell = Paragraph(
            f'{user_text(issue_text)}<br/><font size="7" color="#616161"><i>{user_text(acc_type)}</i></font>',
            cell_style,
        )
        amount = ab.get("amount", 0)
        data.append(
            [
                Paragraph(ref_num, cell_style),
                Paragraph(user_text(account), cell_style),
                issue_cell,
                Paragraph(f"${abs(amount):,.2f}{_balance_side(ab)}", cell_style),
            ]
        )

    table = Table(data, colWidths=[0.6 * inch, 1.5 * inch, 3.0 * inch, 0.9 * inch], repeatRows=1)
    style_commands = [
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, ClassicalColors.OBSIDIAN_500),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
        ("LINEBEFORE", (0, 1), (0, -1), 1, ClassicalColors.LEDGER_RULE),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [ClassicalColors.WHITE, ClassicalColors.OATMEAL_PAPER]),
    ]
    table.setStyle(TableStyle(style_commands))
    return [table]  # the caller keeps it with its heading


# ---------------------------------------------------------------------------
# Going Concern Indicators (ISA 570)
# ---------------------------------------------------------------------------


def render_going_concern_indicators(story: list, styles: dict, audit_result: dict) -> None:
    """Render the Going Concern Indicators section.

    Data source: audit_result["going_concern"] — produced by going_concern_engine.py.
    ISA 570 (Revised 2024) (Going Concern), IAS 1.25–26 (IAS 8 from 2027).

    Each triggered indicator is rendered as a bullet point showing the indicator
    name, current value, and assessment.  When no indicators are triggered the
    section still appears with an explicit "no indicators identified" message.
    """
    gc_data = audit_result.get("going_concern")

    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Going Concern Indicators", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 4))

    # ── Not supplied: never read as "nothing triggered" (Sprint 886, OUT-09) ──
    if not gc_data:
        story.append(
            Paragraph(
                "Going concern indicators were not evaluated for this report: the analysis "
                "results it was produced from did not include them.",
                styles["BodyText"],
            )
        )
        _render_gc_disclaimer(story, styles, {})
        story.append(Spacer(1, 12))
        return

    indicators = gc_data.get("indicators", [])
    unclassified_note = gc_data.get("unclassified_note", "")

    # ── Not evaluated: unclassified balances above materiality (Sprint 931, P1-1) ──
    if gc_data.get("evaluated") is False:
        story.append(
            Paragraph(
                user_text(unclassified_note or "Going concern indicators were not evaluated for this report."),
                styles["BodyText"],
            )
        )
        _render_gc_disclaimer(story, styles, gc_data)
        story.append(Spacer(1, 12))
        return

    # ── Evaluated, none triggered ─────────────────────────────────
    triggered_indicators = [ind for ind in indicators if ind.get("triggered", False)]

    if not triggered_indicators:
        story.append(
            Paragraph(
                "No going concern indicators identified in the trial balance data.",
                styles["BodyText"],
            )
        )
        if unclassified_note:
            story.append(Paragraph(f"<i>{user_text(unclassified_note)}</i>", styles["BodyText"]))
        story.append(Spacer(1, 6))
        # Still show the disclaimer even when nothing is triggered
        _render_gc_disclaimer(story, styles, gc_data)
        story.append(Spacer(1, 12))
        return

    # ── Summary leader-dot lines ──────────────────────────────────
    checked = gc_data.get("indicators_checked", 0)
    triggered_count = gc_data.get("indicators_triggered", 0)
    prior_available = gc_data.get("prior_period_available", False)

    summary_lines = [
        create_leader_dots("Indicators Evaluated", str(checked)),
        create_leader_dots("Indicators Triggered", str(triggered_count)),
        create_leader_dots("Prior Period Data", "Available" if prior_available else "Not Available"),
    ]
    for line in summary_lines:
        story.append(Paragraph(line, styles["LeaderLine"]))
    story.append(Spacer(1, 6))

    # ── Triggered indicator bullet points ─────────────────────────
    for ind in triggered_indicators:
        indicator_name = ind.get("indicator_name", "Unknown Indicator")
        description = ind.get("description", "")
        metric = ind.get("metric_value")
        threshold = ind.get("threshold")

        # The value line (e.g. "Working capital: -$150,000.00 (threshold: $0.00)")
        value_text = _gc_metric_line(indicator_name, metric, threshold)

        # Compose bullet: name (bold), value, assessment
        bullet_parts = [f"<b>{user_text(indicator_name)}</b>"]
        if value_text:
            bullet_parts.append(f'<br/><font size="8">{user_text(value_text)}</font>')
        if description:
            bullet_parts.append(f'<br/><font size="8" color="#616161"><i>{user_text(description)}</i></font>')

        story.append(
            Paragraph(
                # Each part is escaped above; escaping the assembled markup printed the tags (P2-1).
                f"\u2022 &nbsp;{''.join(bullet_parts)}",
                styles["BodyText"],
            )
        )
        story.append(Spacer(1, 4))

    # ── Narrative ─────────────────────────────────────────────────
    narrative = gc_data.get("narrative", "")
    if narrative:
        story.append(Spacer(1, 2))
        story.append(Paragraph(f"<i>{user_text(narrative)}</i>", styles["BodyText"]))

    # ── ISA 570 disclaimer ────────────────────────────────────────
    _render_gc_disclaimer(story, styles, gc_data)
    story.append(Spacer(1, 12))


def _render_gc_disclaimer(story: list, styles: dict, gc_data: dict) -> None:
    """Render the ISA 570 / AU-C 570 going concern disclaimer.

    Factored out so both the triggered and empty paths share the same text.
    """
    disclaimer = gc_data.get("disclaimer", "") if gc_data else ""
    if not disclaimer:
        # Fallback disclaimer when the engine did not supply one
        disclaimer = (
            "These indicators are analytical observations only. The assessment of "
            "an entity\u2019s ability to continue as a going concern is the responsibility "
            f"of the auditor under {standard_label('ISA 570')} / {standard_label('AU-C 570')}. "
            f"{applicability_note('ISA 570', 'AU-C 570')}"
        )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f'<font size="7"><i>{user_text(disclaimer)}</i></font>',
            styles["BodyText"],
        )
    )


# ---------------------------------------------------------------------------
# Limitations
# ---------------------------------------------------------------------------


def render_methodology(story: list, styles: dict, record: dict[str, Any] | None) -> None:
    """Which methodology ran (Sprint 1107). The full record is the report's appendix."""
    if not record:
        return
    from shared.memo_base import create_memo_styles  # both import pdf
    from shared.methodology_render import build_methodology_identity

    story.append(Spacer(1, 16))
    story.append(CondPageBreak(_HEADING_MIN_SPACE))
    story.append(Paragraph("Methodology", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 4))
    build_methodology_identity(story, create_memo_styles(), record, document="report")


def render_limitations(story: list, styles: dict) -> None:
    """Fix 10: Build the formal Limitations section on the final page."""
    story.append(Spacer(1, 16))
    story.append(CondPageBreak(_HEADING_MIN_SPACE))  # evaluation P3: no heading alone at a page foot
    story.append(Paragraph("Limitations", styles["SectionHeader"]))
    story.append(LedgerRule(color=ClassicalColors.OBSIDIAN_DEEP, thickness=1))
    story.append(Spacer(1, 4))

    limitation_text = (
        "This report was prepared using Paciolus and is intended to "
        "support the professional judgment of the engagement practitioner. The procedures "
        "reflected herein are analytical and diagnostic in nature and do not constitute an "
        "audit, review, compilation, or attestation engagement as defined under AICPA "
        "professional standards or PCAOB auditing standards. Items flagged in this report "
        "require independent corroboration before conclusions may be drawn."
    )
    story.append(Paragraph(limitation_text, styles["BodyText"]))
    story.append(Spacer(1, 6))

    practitioner_text = (
        "Practitioner information appearing on the cover of this report is provided by the "
        "user and reflects the engagement team responsible for applying professional judgment "
        "to this output. Paciolus does not review, endorse, certify, or assume responsibility "
        "for conclusions drawn by the engagement practitioner. The presence of practitioner "
        "credentials in this report does not constitute a representation by Paciolus regarding "
        "the quality or completeness of any professional engagement."
    )
    story.append(Paragraph(practitioner_text, styles["BodyText"]))
    story.append(Spacer(1, 6))

    zero_storage = "Data handling: Your uploaded files are processed in memory and not kept after analysis. We save your account, client list, analysis summaries and anything you enter in an engagement. See paciolus.com/data-handling."
    story.append(Paragraph(f"<i>{user_text(zero_storage)}</i>", styles["BodyText"]))
    story.append(Spacer(1, 6))

    # Sprint 975: the register-driven "Sources and dates" line (industry reference values).
    from source_currency import sources_line

    story.append(Paragraph(f"<i>{user_text(sources_line('trial_balance', memo=True))}</i>", styles["BodyText"]))
    story.append(Spacer(1, 8))


# ---------------------------------------------------------------------------
# Classical Footer
# ---------------------------------------------------------------------------


def render_classical_footer(story: list, styles: dict) -> None:
    """Build the classical document footer, kept together to avoid page split."""
    inner = []

    inner.append(Spacer(1, 12))
    inner.append(DoubleRule(width=6.5 * inch, color=ClassicalColors.LEDGER_RULE, thick=0.5, thin=0.25, spaceAfter=8))

    inner.append(Paragraph('"Particularis de Computis et Scripturis"', styles["FooterMotto"]))

    inner.append(Spacer(1, 8))

    timestamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    inner.append(Paragraph(f"Generated by Paciolus  \u00b7  {user_text(timestamp)}", styles["Footer"]))

    inner.append(
        Paragraph(
            "Uploaded files are processed in memory and not kept after analysis. See paciolus.com/data-handling.",
            styles["Footer"],
        )
    )

    story.append(KeepTogether(inner))
