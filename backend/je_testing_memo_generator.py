"""
JE Testing Memo PDF Generator (Sprint 67, refactored Sprint 90, simplified Sprint 157)

Config-driven wrapper around shared memo template.
Domain: PCAOB AS 2401 / ISA 240.

Uses build_extra_sections callback for the JE-specific Benford's Law analysis table.
"""

from collections import Counter
from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import (
    ClassicalColors,
    LedgerRule,
    create_leader_dots,
)
from shared.drill_down import (
    build_drill_down_table,
    cell_text,
    format_currency,
    safe_str_value,
)
from shared.flag_listing import preparer_population_label
from shared.follow_up_procedures import get_follow_up_procedure
from shared.framework_resolution import ResolvedFramework
from shared.high_severity_detail import csv_note, high_detail_tests, high_heading_counts, high_total
from shared.memo_template import (
    TestingMemoConfig,
    _roman,
    generate_testing_memo,
)
from shared.methodology_record import standard_citation, standard_from_registry, standard_label
from shared.safe_paragraph import Paragraph, user_text

TEST_DESCRIPTIONS = {
    "unbalanced_entries": "Identifies journal entries where total debits do not equal total credits.",
    "missing_fields": "Flags entries missing critical fields (account, date, or amount).",
    "duplicate_entries": "Detects entries with identical account, date, and amount combinations.",
    "round_amounts": "Flags entries at round dollar amounts of {round_amount_threshold} or more.",
    "unusual_amounts": "Uses z-score analysis to identify statistically unusual amounts per account.",
    "benford_law": "Tests first-digit distribution against Benford's Law expected frequencies.",
    "weekend_postings": (
        "Flags entries posted on Saturdays or Sundays, weighted by amount. "
        "A Paciolus convention, not a test named by ISA 240."
    ),
    # Sprint 831: month_end_clustering and holiday_postings are deliberately absent.
    # Their descriptions depend on the run (the auditor's holiday calendar, whether
    # the client-baseline comparison ran), so the memo prints the result's own
    # description instead of a fixed one.
}

_JE_CONFIG = TestingMemoConfig(
    title="Journal Entry Testing Memo",
    ref_prefix="JET",
    # Sprint 869: the engine counts GL lines (one per row), not journal entries —
    # a 204-entry file of 408 lines printed "Total Journal Entries Tested 408".
    # Sprint 886: the flagged total counts each line once.
    entry_label="Total GL Lines Tested",
    flagged_label="GL Lines Flagged (distinct lines)",
    flag_unit="GL line",
    log_prefix="je_memo",
    domain="journal entry testing",
    test_descriptions=TEST_DESCRIPTIONS,
    methodology_intro=(
        "The following automated tests were applied to the General Ledger extract "
        "with reference to professional auditing standards "
        # Sprint 1088: standards are named from backend/standards_registry.py only.
        f"({standard_citation('AS 2401')}, {standard_citation('ISA 240')}):"
    ),
    isa_reference=f"{standard_label('AS 2401')} and {standard_label('ISA 240')}",
    standards_note=f"{standard_label('ISA 240')}: {standard_from_registry('ISA 240').applicability}",
    tool_domain="journal_entry_testing",
    tool="journal_entry_testing",  # Sprint 887 (OUT-17): procedure library key
)


def _build_benford_section(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Build the JE-specific Benford's Law Analysis section.

    Returns the updated section_counter (incremented if section was added).
    """
    benford = result.get("benford_result")
    if not benford or not benford.get("passed_prechecks"):
        return section_counter

    section_label = _roman(section_counter)
    story.append(Paragraph(f"{user_text(section_label)}. Benford's Law Analysis", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    story.append(
        Paragraph(
            create_leader_dots("Eligible Entries", f"{benford.get('eligible_count', 0):,}"),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            create_leader_dots("MAD Score", f"{benford.get('mad', 0):.5f}"),
            styles["MemoLeader"],
        )
    )
    conformity = benford.get("conformity_level", "").replace("_", " ").title()
    story.append(
        Paragraph(
            create_leader_dots("Conformity Level", conformity),
            styles["MemoLeader"],
        )
    )
    story.append(Spacer(1, 6))

    # Positive conformity interpretation (IMPROVEMENT-02)
    mad_val = benford.get("mad", 0)
    if mad_val < 0.006:
        story.append(
            Paragraph(
                f"<i>First-digit distribution closely conforms to Benford's Law "
                f"(MAD = {mad_val:.5f}, below the Close Conformity threshold of 0.006). "
                f"This is one indicator the engagement team may consider alongside other "
                f"procedures when evaluating the population.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 4))

    expected = benford.get("expected_distribution", {})
    actual = benford.get("actual_distribution", {})
    deviation = benford.get("deviation_by_digit", {})

    if expected and actual:
        benford_data = [["Digit", "Expected", "Actual", "Deviation"]]
        for d in range(1, 10):
            key = str(d)
            exp_val = expected.get(key, 0)
            act_val = actual.get(key, 0)
            dev_val = deviation.get(key, 0)
            benford_data.append(
                [
                    str(d),
                    f"{exp_val:.3%}",
                    f"{act_val:.3%}",
                    f"{dev_val:+.3%}",
                ]
            )

        benford_table = Table(benford_data, colWidths=[0.8 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch])
        benford_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                    ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(benford_table)
    story.append(Spacer(1, 8))

    return section_counter + 1


def _build_high_severity_detail(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Build detail tables for high-severity flagged entries (DRILL-01).

    Shows entry-level detail for unbalanced entries, holiday postings, and
    other tests where drill-down aids investigation. Sprint 1018 (10D): each
    entry's own severity decides; a test's table holds its HIGH entries and
    its heading says how many of how many it flagged.
    """
    test_results = result.get("test_results", [])
    high_sev_tests = high_detail_tests(test_results)
    if not high_sev_tests:
        return section_counter

    section_label = _roman(section_counter)
    story.append(Paragraph(f"{user_text(section_label)}. High Severity Entry Detail", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    for finding_idx, (tr, flagged) in enumerate(high_sev_tests):
        test_key = tr.get("test_key", "")
        counts = high_heading_counts(tr, flagged)
        high_n = high_total(tr, flagged)
        note = csv_note(tr)

        if test_key == "unbalanced_entries":
            rows = []
            for fe in flagged:
                entry = fe.get("entry", {})
                details = fe.get("details") or {}
                rows.append(
                    [
                        safe_str_value(entry.get("entry_id")),
                        safe_str_value(entry.get("entry_date")),
                        safe_str_value(entry.get("account")),
                        format_currency(entry.get("debit", 0)),
                        format_currency(entry.get("credit", 0)),
                        format_currency(details.get("difference", entry.get("debit", 0) - entry.get("credit", 0))),
                        cell_text(entry.get("description")),
                    ]
                )
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title=f"Unbalanced Entries ({counts})",
                headers=["JE #", "Date", "Account", "Debit", "Credit", "Difference", "Description"],
                rows=rows,
                total_flagged=high_n,
                total_label="HIGH entries",
                csv_note=note,
                col_widths=[0.7 * inch, 0.85 * inch, 1.15 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch, 1.5 * inch],
                right_align_cols=[3, 4, 5],
            )
            procedure = get_follow_up_procedure("journal_entry_testing", "unbalanced_entries")
            if procedure:
                story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 6))
        elif test_key == "holiday_postings":
            rows = []
            for fe in flagged:
                entry = fe.get("entry", {})
                details = fe.get("details") or {}
                amt = max(entry.get("debit", 0), entry.get("credit", 0))
                rows.append(
                    [
                        safe_str_value(entry.get("entry_id")),
                        safe_str_value(entry.get("entry_date")),
                        safe_str_value(entry.get("account")),
                        format_currency(amt),
                        safe_str_value(details.get("holiday"), ""),
                        cell_text(entry.get("description")),
                        safe_str_value(entry.get("posted_by"), ""),
                    ]
                )
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title=f"Holiday Postings ({counts})",
                headers=["JE #", "Date", "Account", "Amount", "Holiday", "Description", "Posted By"],
                rows=rows,
                total_flagged=high_n,
                total_label="HIGH entries",
                csv_note=note,
                col_widths=[0.65 * inch, 0.85 * inch, 1.0 * inch, 0.85 * inch, 0.95 * inch, 1.15 * inch, 1.15 * inch],
                right_align_cols=[3],
            )
            procedure = get_follow_up_procedure("journal_entry_testing", "holiday_postings")
            if procedure:
                story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 6))
        elif test_key == "reciprocal_entries" and tr.get("pair_groups") is not None:
            _build_reciprocal_detail(story, styles, doc_width, tr, high_rows=flagged)
        else:
            # Generic high-severity detail table
            rows = []
            for fe in flagged:
                entry = fe.get("entry", {})
                amt = max(entry.get("debit", 0), entry.get("credit", 0))
                rows.append(
                    [
                        safe_str_value(entry.get("entry_id")),
                        safe_str_value(entry.get("entry_date")),
                        safe_str_value(entry.get("account")),
                        format_currency(amt),
                        cell_text(fe.get("issue")),
                    ]
                )
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title=f"{tr.get('test_name', test_key)} ({counts})",
                headers=["JE #", "Date", "Account", "Amount", "Issue"],
                rows=rows,
                total_flagged=high_n,
                total_label="HIGH entries",
                csv_note=note,
                col_widths=[0.7 * inch, 0.85 * inch, 1.2 * inch, 0.9 * inch, 2.95 * inch],
                right_align_cols=[3],
            )

    return section_counter + 1


def pair_flag_count(fe: dict) -> int:
    """Flags a flagged entry stands for: its pair flags (Sprint 1003), else 1.

    Before Sprint 1003 the reciprocal test carried two flags per pair, one on
    each row. It now reports each row once with ``pair_flags_by_severity``;
    figures that counted flags read this so they keep the same value.
    """
    pair_flags = (fe.get("details") or {}).get("pair_flags_by_severity")
    if isinstance(pair_flags, dict):
        return sum(int(v) for v in pair_flags.values())
    return 1


def compress_rows(rows: list[int], limit_chars: int = 240) -> str:
    """Row numbers as ranges ("2-6, 9, 12-20"); cut at ``limit_chars`` with a count."""
    parts: list[str] = []
    ordered = sorted(rows)
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] == ordered[j] + 1:
            j += 1
        parts.append(str(ordered[i]) if i == j else f"{ordered[i]}-{ordered[j]}")
        i = j + 1
    text = ", ".join(parts)
    if len(text) > limit_chars:
        text = text[:limit_chars].rsplit(", ", 1)[0] + f", ... ({len(ordered):,} rows; the CSV export lists every row)"
    return text


def _build_reciprocal_detail(
    story: list, styles: dict, doc_width: float, tr: dict[str, Any], *, high_rows: list[dict]
) -> None:
    """Reciprocal entries (Sprint 1003): each HIGH row once, then the pair groups it belongs to.

    Partners are not listed pair by pair: each row names its group and partner
    count, and each group lists its rows once with the rule that pairs them.
    Sprint 1018 (10D): a row is listed when its own severity (its most severe
    pair) is HIGH; the groups shown are the ones those rows are in.
    """
    flagged = high_rows
    shown_groups = {safe_str_value((fe.get("details") or {}).get("pair_group"), "") for fe in flagged}
    groups = [g for g in (tr.get("pair_groups") or []) if safe_str_value(g.get("group_id"), "") in shown_groups]
    pair_total = sum(int(g.get("pair_count", 0)) for g in groups)
    rows = []
    for fe in flagged:
        entry = fe.get("entry", {})
        details = fe.get("details") or {}
        amt = max(entry.get("debit", 0), entry.get("credit", 0))
        rows.append(
            [
                safe_str_value(entry.get("entry_id")),
                str(entry.get("row_number", "")),
                safe_str_value(entry.get("posting_date") or entry.get("entry_date")),
                safe_str_value(entry.get("account")),
                format_currency(amt),
                f"{int(details.get('partner_count', 0)):,}",
                safe_str_value(details.get("pair_group"), ""),
                safe_str_value(details.get("reversal_category"), "").replace("_", "-"),
            ]
        )
    build_drill_down_table(
        story,
        styles,
        doc_width,
        title=(
            f"{tr.get('test_name', 'Reciprocal Entries')} ({high_heading_counts(tr, flagged)}; "
            f"{pair_total:,} pairs in {len(groups):,} group{'' if len(groups) == 1 else 's'})"
        ),
        headers=["JE #", "Row", "Date", "Account", "Amount", "Partners", "Group", "Most severe pair"],
        rows=rows,
        total_flagged=high_total(tr, flagged),
        total_label="HIGH entries",
        csv_note=csv_note(tr),
        col_widths=[
            0.7 * inch,
            0.45 * inch,
            0.85 * inch,
            1.05 * inch,
            0.85 * inch,
            0.65 * inch,
            0.5 * inch,
            1.55 * inch,
        ],
        right_align_cols=[1, 4, 5],
    )
    group_rows = []
    for g in groups:
        members = g.get("members") or []
        debit_rows = [m.get("row_number", 0) for m in members if m.get("side") in ("debit", "both")]
        credit_rows = [m.get("row_number", 0) for m in members if m.get("side") in ("credit", "both")]
        dates = g.get("dates") or []
        group_rows.append(
            [
                safe_str_value(g.get("group_id")),
                format_currency(g.get("amount", 0)),
                (f"{dates[0]} to {dates[-1]}" if len(dates) > 1 else (dates[0] if dates else "")),
                compress_rows(debit_rows),
                compress_rows(credit_rows),
                f"{int(g.get('pair_count', 0)):,}",
            ]
        )
    if group_rows:
        story.append(
            Paragraph(
                f"<i>{user_text(groups[0].get('rule', ''))} Each group's pairs follow from its rows and this rule.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 4))
        build_drill_down_table(
            story,
            styles,
            doc_width,
            title="Reciprocal pair groups",
            headers=["Group", "Amount", "Dates", "Debit rows", "Credit rows", "Pairs"],
            rows=group_rows,
            total_flagged=len(group_rows),
            col_widths=[0.5 * inch, 0.9 * inch, 1.2 * inch, 1.9 * inch, 1.9 * inch, 0.6 * inch],
            right_align_cols=[1, 5],
        )
    procedure = get_follow_up_procedure("journal_entry_testing", "reciprocal_entries")
    if procedure:
        story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))
        story.append(Spacer(1, 6))


def _build_preparer_analysis(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Build Preparer Concentration analysis section (DRILL-06).

    Only rendered if >60% of flagged entries have a posted_by value.
    Shows top 5 preparers by flagged entry count.
    """
    test_results = result.get("test_results", [])

    # Collect all flagged entries with preparer info
    preparer_flagged: Counter[str] = Counter()
    total_flagged_with_preparer = 0
    total_flagged_count = 0

    for tr in test_results:
        for fe in tr.get("flagged_entries", []):
            # Sprint 1003: a reciprocal row counts as the pair flags it stands for.
            weight = pair_flag_count(fe)
            total_flagged_count += weight
            posted_by = (fe.get("entry") or {}).get("posted_by")
            if posted_by:
                total_flagged_with_preparer += weight
                preparer_flagged[posted_by] += weight

    # Only render if >60% of flagged entries have preparer info
    if total_flagged_count == 0 or total_flagged_with_preparer / total_flagged_count < 0.6:
        return section_counter

    section_label = _roman(section_counter)
    story.append(Paragraph(f"{user_text(section_label)}. Preparer Concentration Analysis", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    story.append(
        Paragraph(
            f"{user_text(total_flagged_with_preparer)} of {user_text(total_flagged_count)} "
            f"{preparer_population_label(test_results)} "
            f"({total_flagged_with_preparer / total_flagged_count:.0%}) include preparer identification. "
            "The following table shows the top preparers by flagged entry count:",
            styles["MemoBody"],
        )
    )
    story.append(Spacer(1, 4))

    top_preparers = preparer_flagged.most_common(5)
    rows = []
    for name, flagged_count in top_preparers:
        flag_rate = flagged_count / total_flagged_with_preparer if total_flagged_with_preparer > 0 else 0
        rows.append(
            [
                name,
                str(flagged_count),
                f"{flag_rate:.1%}",
            ]
        )

    build_drill_down_table(
        story,
        styles,
        doc_width,
        title="",
        headers=["Preparer", "Flagged Entries", "% of Flagged"],
        rows=rows,
        col_widths=[3.0 * inch, 1.5 * inch, 2.1 * inch],
        right_align_cols=[1, 2],
    )

    return section_counter + 1


def _build_je_extra_sections(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Chain all JE extra sections: high-severity detail, Benford, preparer."""
    section_counter = _build_high_severity_detail(story, styles, doc_width, result, section_counter)
    section_counter = _build_benford_section(story, styles, doc_width, result, section_counter)
    section_counter = _build_preparer_analysis(story, styles, doc_width, result, section_counter)
    return section_counter


def generate_je_testing_memo(
    je_result: dict[str, Any],
    filename: str = "je_testing",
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
    """Generate a PDF testing memo for JE testing results."""
    return generate_testing_memo(
        je_result,
        _JE_CONFIG,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        build_extra_sections=_build_je_extra_sections,
        resolved_framework=resolved_framework,  # Sprint 886 (OUT-18)
        include_signoff=include_signoff,
    )
