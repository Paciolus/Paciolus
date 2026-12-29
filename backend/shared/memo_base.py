"""
Shared Testing Memo Base — Sprint 90

Extracted from JE/AP/Payroll testing memo generators.
All three had identical style definitions, risk tier display, and
common section builders (header, scope, results, workpaper, disclaimer).

Each memo generator imports these functions and provides only
domain-specific content (title, test descriptions, conclusion text).
"""

import functools
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

import standards_registry
from pdf import (
    ClassicalColors,
    DoubleRule,
    LedgerRule,
    _add_or_replace_style,
    create_leader_dots,
    format_classical_date,
)
from shared.document_properties import pdf_document_properties
from shared.flag_listing import cut_listings, memo_listing_line, memo_representative_line, representative_tests
from shared.pdf_fonts import build_pdf
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text
from shared.testing_enums import risk_tier_scale_text

# =============================================================================
# Standard table style (Sprint 527 — consolidated from 3 diagnostic memos)
# =============================================================================


def standard_table_style(
    *,
    right_align_from: int = 1,
    courier_cols: list[int] | None = None,
) -> TableStyle:
    """Build a standard TableStyle for report tables.

    Consolidates the identical ``_standard_table_style()`` helpers that existed
    in ``accrual_completeness_memo``, ``expense_category_memo``, and
    ``population_profile_memo``.

    Args:
        right_align_from: Column index from which all columns are right-aligned.
            Use 99 (or any value beyond the table width) to disable right-alignment.
        courier_cols: Column indices rendered in Courier (monospace) for financial data.
    """
    commands: list = list(ledger_table_style())
    # Right-align columns from specified index onward
    if right_align_from < 99:
        commands.append(("ALIGN", (right_align_from, 0), (-1, -1), "RIGHT"))
    # Courier for financial columns
    for col in courier_cols or []:
        commands.append(("FONTNAME", (col, 1), (col, -1), "Courier"))
        commands.append(("ALIGN", (col, 0), (col, -1), "RIGHT"))
    return TableStyle(commands)


def wrap_table_strings(data: list[list], styles: dict, *, skip_header: bool = True) -> list[list]:
    """Wrap raw string cells in Paragraph objects to enable word-wrapping in PDF tables.

    BUG-003 fix: ReportLab Table cells with raw strings do not word-wrap,
    causing text to overflow column boundaries. Wrapping in Paragraph enables
    proper line breaking within the allocated column width.

    Args:
        data: Table data (list of rows, each a list of cell values).
        styles: Memo styles dict (needs 'MemoTableCell' key).
        skip_header: If True (default), leave the first row (headers) unwrapped.

    Returns:
        New table data with raw strings replaced by Paragraph objects.
    """
    cell_style = styles.get("MemoTableCell") or styles.get("Normal")
    wrapped = []
    for row_idx, row in enumerate(data):
        if skip_header and row_idx == 0:
            wrapped.append(row)
            continue
        wrapped_row = []
        for cell in row:
            if isinstance(cell, str):
                # Sprint 846: table cells carry account names and descriptions from
                # uploaded files — escape fully so they render as text, never markup.
                wrapped_row.append(Paragraph(xml_escape(cell), cell_style))
            else:
                wrapped_row.append(cell)
        wrapped.append(wrapped_row)
    return wrapped


# =============================================================================
# Risk tier display mapping (identical across all 3 memo generators)
# =============================================================================

RISK_TIER_DISPLAY = {
    "low": ("LOW", ClassicalColors.SAGE),
    "moderate": ("MODERATE", ClassicalColors.GOLD_INSTITUTIONAL),
    "elevated": ("ELEVATED", ClassicalColors.GOLD_INSTITUTIONAL),
    "high": ("HIGH", ClassicalColors.CLAY),
}

# Sprint 779: the diagnostic tier label is prominent enough that a practitioner could
# read it as an ISA 315 risk-assessment conclusion. It is not one — it is a function of
# automated flag density. The qualifier is composed into the scale legend so that every
# surface rendering a tier also renders its basis, including surfaces added later.
RISK_TIER_BASIS_NOTE = (
    "Basis: automated flag density, raised where HIGH-severity flags warrant it \u2014 "
    "auditor judgment is required. The score, its tiers and those floors are Paciolus conventions, "
    f"not measures prescribed by any standard. The diagnostic tier is an indicator, not a risk assessment "
    f"under {standards_registry.get('ISA 315').edition} or a conclusion on internal control."
)

# Sprint 999 (CHG-37): built from the one band definition, worded without gaps.
# Scores print to one decimal, so "11-25" left 10.5 in no published band.
_RISK_SCORE_SCALE = f"Diagnostic Score Scale: {risk_tier_scale_text('  |  ')}"

# Rendered through ReportLab Paragraph markup, so <br/> is the line break.
RISK_SCALE_LEGEND = f"{_RISK_SCORE_SCALE}<br/>{RISK_TIER_BASIS_NOTE}"


_BENFORD_MAD = re.compile(r"MAD\s*=\s*([\d.]+)", re.IGNORECASE)
_CONFORMITY_WORDS = {
    "conforming": "close conformity",
    "acceptable": "acceptable conformity",
    "marginally_acceptable": "marginally acceptable conformity",
    "nonconforming": "nonconformity",
}


def benford_indicator_note(test_result: dict) -> str | None:
    """One factual line for a first-digit Benford test that ran (Sprint 904, A4).

    Replaces "close conformity ... analytical support for the completeness and
    non-fabrication ... No further procedures required": a first-digit test is an
    indicator, and what follows is the auditor's call. The band is derived from
    the MAD with the engine's own Nigrini 2012 thresholds, not read from text.
    Returns None when the test was skipped or its description carries no MAD —
    the old text printed "close conformity" for a test that never ran.
    """
    from shared.benford import _conformity_level

    if test_result.get("skipped"):
        return None
    m = _BENFORD_MAD.search(test_result.get("description", "") or "")
    if not m:
        return None
    try:
        mad = float(m.group(1))
    except ValueError:
        return None
    band = _CONFORMITY_WORDS[_conformity_level(mad, "first")]
    return f"Benford first-digit test: MAD = {m.group(1)} ({band} under Nigrini 2012 bands). Indicator only."


def validate_risk_tier_coverage(known_tiers: set[str]) -> list[str]:
    """Validate that RISK_TIER_DISPLAY contains a label for every known tier key.

    Args:
        known_tiers: Set of risk tier keys that scoring logic can produce.

    Returns:
        List of tier keys missing from RISK_TIER_DISPLAY.  Empty means complete.
    """
    return [tier for tier in sorted(known_tiers) if tier not in RISK_TIER_DISPLAY]


def format_risk_tier_label(composite: dict) -> tuple[str, Any]:
    """Return (label_with_score, color) from a composite score dict.

    BUG-002 fix: labels now include the numeric score so readers can
    distinguish positions within a tier (e.g. "MODERATE (12/100)" vs
    "MODERATE (24/100)").
    """
    risk_tier = str(composite.get("risk_tier", "low")).lower()
    score = composite.get("score", 0)
    base_label, color = RISK_TIER_DISPLAY.get(risk_tier, ("UNKNOWN", ClassicalColors.OBSIDIAN_500))
    tier_label = f"{base_label} ({score:.1f}/100)"  # Sprint 886: one decimal everywhere
    return tier_label, color


# =============================================================================
# Style creation (identical across all 3 memo generators)
# =============================================================================


def create_memo_styles() -> dict:
    """Return the standard memo style set used by all memos.

    Sprint 813: built once per process and cached — every memo render used
    to rebuild ~25 ``ParagraphStyle`` objects and a sample stylesheet. Each
    call returns a fresh dict, so a caller adding a key cannot leak it into
    the next memo; the styles themselves are shared and must be treated as
    read-only (derive with ``ParagraphStyle(..., parent=styles[name])``).
    """
    return dict(_memo_styles())


@functools.cache
def _memo_styles() -> dict:
    styles = getSampleStyleSheet()

    memo_styles = [
        ParagraphStyle(
            "MemoTitle",
            fontName="Times-Bold",
            fontSize=24,
            # Sprint 813: without an explicit leading ReportLab uses 12pt, so the
            # subtitle overprinted this 24pt title in every memo that uses it.
            leading=29,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        ParagraphStyle(
            "MemoSubtitle",
            fontName="Times-Roman",
            fontSize=11,
            textColor=ClassicalColors.OBSIDIAN_500,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        ParagraphStyle(
            "MemoRef",
            fontName="Times-Italic",
            fontSize=9,
            textColor=ClassicalColors.OBSIDIAN_500,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        ParagraphStyle(
            "MemoSection",
            fontName="Times-Bold",
            fontSize=11,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            spaceAfter=6,
            spaceBefore=16,
        ),
        ParagraphStyle(
            "MemoBody",
            fontName="Times-Roman",
            fontSize=10,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            spaceAfter=4,
            leading=14,
        ),
        ParagraphStyle(
            "MemoBodySmall",
            fontName="Times-Roman",
            fontSize=9,
            textColor=ClassicalColors.OBSIDIAN_500,
            spaceAfter=3,
            leading=12,
        ),
        ParagraphStyle(
            "MemoLeader",
            fontName="Courier",
            fontSize=10,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            spaceAfter=2,
        ),
        ParagraphStyle(
            "MemoTableCell",
            fontName="Times-Roman",
            fontSize=9,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            leading=11,
        ),
        ParagraphStyle(
            "MemoTableHeader",
            fontName="Times-Bold",
            fontSize=9,
            textColor=ClassicalColors.OBSIDIAN_DEEP,
            leading=11,
        ),
        ParagraphStyle(
            "MemoFooter",
            fontName="Times-Roman",
            fontSize=8,
            textColor=ClassicalColors.OBSIDIAN_500,
            alignment=TA_CENTER,
        ),
        ParagraphStyle(
            "MemoDisclaimer",
            fontName="Times-Roman",
            fontSize=7,
            textColor=ClassicalColors.OBSIDIAN_500,
            alignment=TA_CENTER,
            leading=9,
            spaceAfter=4,
        ),
    ]

    style_dict = {}
    for s in memo_styles:
        _add_or_replace_style(styles, s)
        style_dict[s.name] = s

    return style_dict


# =============================================================================
# Shared section builders
# =============================================================================


def build_memo_header(
    story: list,
    styles: dict,
    doc_width: float,
    title: str,
    reference: str,
    client_name: Optional[str] = None,
) -> None:
    """Build the standard memo header (title, client, date, reference)."""
    story.append(Paragraph(title, styles["MemoTitle"]))
    if client_name:
        story.append(Paragraph(xml_escape(client_name), styles["MemoSubtitle"]))
    story.append(
        Paragraph(
            f"{user_text(format_classical_date())} &nbsp;&bull;&nbsp; {user_text(reference)}",
            styles["MemoRef"],
        )
    )
    story.append(DoubleRule(doc_width))
    story.append(Spacer(1, 12))


def source_line(
    source_document_title: Optional[str],
    filename: Optional[str],
    *,
    filename_label: str = "Source",
    always: bool = False,
) -> Optional[str]:
    """Leader-dot "Source" line for a memo's scope block (Sprint 813).

    * title and filename → ``Source ... <title> (<filename>)``
    * title only         → ``Source ... <title>``
    * filename only      → ``<filename_label> ... <filename>``

    With neither, returns ``None`` — unless ``always`` is set, in which case
    the filename line is emitted regardless (the diagnostic memos label it
    "Source File" and always print it).
    """
    if source_document_title and filename:
        return create_leader_dots("Source", f"{source_document_title} ({filename})")
    if source_document_title:
        return create_leader_dots("Source", source_document_title)
    if filename or always:
        return create_leader_dots(filename_label, filename or "")
    return None


def build_scope_section(
    story: list,
    styles: dict,
    doc_width: float,
    composite: dict[str, Any],
    data_quality: dict[str, Any],
    entry_label: str = "Total Entries Tested",
    period_tested: Optional[str] = None,
    source_document: Optional[str] = None,
    source_document_title: Optional[str] = None,
) -> None:
    """Build the Scope section (I. Scope).

    Sprint 6: source_document and source_document_title are optional.
    If title is present, shown as "Source: <title> (<filename>)".
    If title absent but filename present, shown as "Source: <filename>".
    """
    story.append(Paragraph("I. Scope", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    total_entries = composite.get("total_entries", 0)
    tests_run = composite.get("tests_run", 0)

    scope_lines = [
        create_leader_dots(entry_label, f"{total_entries:,}"),
        create_leader_dots("Tests Applied", str(tests_run)),
        # Sprint 886 (OUT-14): not supplied is "Not available", never 0%.
        create_leader_dots(
            "Data Quality Score",
            f"{completeness:.0f}%"
            if _is_number(completeness := (data_quality or {}).get("completeness_score"))
            else NOT_AVAILABLE,
        ),
    ]
    if period_tested:
        scope_lines.insert(0, create_leader_dots("Period Tested", period_tested))

    # Source document transparency (Sprint 6)
    source = source_line(source_document_title, source_document)
    if source:
        scope_lines.insert(0, source)

    for line in scope_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 8))


def build_methodology_section(
    story: list,
    styles: dict,
    doc_width: float,
    test_results: list[dict],
    test_descriptions: dict[str, str],
    intro_text: str,
) -> None:
    """Build the Methodology section (II. Methodology)."""
    story.append(Paragraph("II. Methodology", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    story.append(Paragraph(intro_text, styles["MemoBody"]))

    method_data = [["Test", "Tier", "Description"]]
    for tr in test_results:
        desc = test_descriptions.get(tr["test_key"], tr.get("description", ""))
        if tr.get("skipped"):
            # Sprint 998: the results summary counts this test as not executed and
            # points here, so the row says so and why.
            reason = str(tr.get("skip_reason") or "").strip()
            desc = f"{desc} Not run: {reason}" if reason else f"{desc} Not run."
        method_data.append(
            [
                Paragraph(user_text(tr["test_name"]), styles["MemoTableCell"]),
                Paragraph(user_text(tr["test_tier"].title()), styles["MemoTableCell"]),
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


def _format_setting_value(value: Any) -> str:
    """Render one saved-setting value for the memo (Sprint 836)."""
    if isinstance(value, bool):
        return "Enabled" if value else "Disabled"
    if isinstance(value, (list, tuple)):
        return ", ".join(_format_setting_value(v) for v in value) or "(none)"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if isinstance(value, int):
            return f"{value:,}"
        if abs(value) >= 1000:
            return f"{value:,.2f}"
        return f"{value:g}"
    return str(value)


def _setting_label(key: str) -> str:
    return key.replace("_", " ").strip().capitalize()


def _settings_table(values: dict[str, Any], defaults: dict[str, Any], styles: dict) -> Table:
    """Setting / this-run value / Paciolus default table for the disclosure."""
    rows: list[list[Any]] = [["Setting", "This run", "Paciolus default"]]
    for key in sorted(values):
        default_text = _format_setting_value(defaults[key]) if key in defaults else "—"
        rows.append(
            [
                Paragraph(xml_escape(_setting_label(str(key))), styles["MemoTableCell"]),
                Paragraph(xml_escape(_format_setting_value(values[key])), styles["MemoTableCell"]),
                Paragraph(xml_escape(default_text), styles["MemoTableCell"]),
            ]
        )
    table = Table(rows, colWidths=[2.9 * inch, 1.9 * inch, 1.8 * inch], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
        )
    )
    return table


def build_saved_settings_disclosure(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    defaults: Optional[dict[str, Any]] = None,
) -> None:
    """State which thresholds differed from the Paciolus defaults (Sprint 836).

    ``result["settings_applied"]`` maps engine field -> value for every saved
    practice setting that differed from the engine default on this run;
    ``result["settings_ignored"]`` lists saved keys that were not applied.
    When the result carries neither field (an older client) nothing is drawn;
    when it carries an empty ``settings_applied`` the memo says only that no
    threshold differed from the defaults through these settings — never that
    every threshold was a default (PR #229 review).
    ``result["settings_run_overrides"]`` (Sprint 839) maps engine field ->
    value for thresholds supplied for this run only; they are stated first,
    in their own table.
    """
    applied = result.get("settings_applied")
    ignored = result.get("settings_ignored") or []
    # Sprint 839: values the preparer supplied for this run only.
    run_overrides = result.get("settings_run_overrides") or {}
    if applied is None and not ignored and not run_overrides:
        return
    applied = applied or {}
    defaults = defaults or {}

    heading = (
        "Thresholds set for this run and from saved settings"
        if run_overrides
        else "Thresholds that differed from the Paciolus defaults"
    )
    story.append(Paragraph(f"<b>{user_text(heading)}</b>", styles["MemoBody"]))
    if run_overrides:
        count = len(run_overrides)
        noun = "threshold was" if count == 1 else "thresholds were"
        story.append(
            Paragraph(
                f"{user_text(count)} {user_text(noun)} set by the preparer for this run only; these values replace any saved "
                "setting and the Paciolus default.",
                styles["MemoBodySmall"],
            )
        )
        story.append(_settings_table(run_overrides, defaults, styles))
    if not applied and not run_overrides:
        story.append(
            Paragraph(
                "No saved setting (or per-run tolerance, where the tool accepts one) changed a threshold from the "
                "Paciolus default for this run.",
                styles["MemoBodySmall"],
            )
        )
    elif applied:
        count = len(applied)
        noun = "threshold" if count == 1 else "thresholds"
        story.append(
            Paragraph(
                f"{user_text(count)} {user_text(noun)} differed from the Paciolus defaults on this run through the preparer's saved "
                "settings. Results above and below reflect these values, not the defaults.",
                styles["MemoBodySmall"],
            )
        )
        story.append(_settings_table(applied, defaults, styles))
    if ignored:
        count = len(ignored)
        noun = "setting was" if count == 1 else "settings were"
        story.append(
            Paragraph(
                f"{user_text(count)} saved {user_text(noun)} not applied:",
                styles["MemoBodySmall"],
            )
        )
        for item in ignored:
            key = str(item.get("key", "")) if isinstance(item, dict) else str(item)
            reason = str(item.get("reason", "")) if isinstance(item, dict) else ""
            story.append(
                Paragraph(
                    f"<i>{xml_escape(key)}</i>: {xml_escape(reason)}",
                    styles["MemoBodySmall"],
                )
            )
    story.append(Spacer(1, 8))


def score_coverage_line(test_results: list[dict]) -> Optional[str]:
    """The Section III line naming the tests left out of the score (Sprint 1032).

    The composite score leaves out every test that did not run. None when
    every test ran.
    """
    skipped = [t for t in test_results if t.get("skipped")]
    if not skipped:
        return None
    ran = len(test_results) - len(skipped)
    names = ", ".join(str(t.get("test_name") or t.get("test_key") or "") for t in skipped)
    did_not_run = f"{len(skipped)} {'test' if len(skipped) == 1 else 'tests'} did not run"
    if ran == 0:
        covers = "No test ran, so the score of 0 does not mean no exceptions."
    else:
        covers = f"The score covers the {ran} {'test' if ran == 1 else 'tests'} that ran."
    return f"Not in the score: {did_not_run}: {names}. {covers}"


def build_results_summary_section(
    story: list,
    styles: dict,
    doc_width: float,
    composite: dict[str, Any],
    test_results: list[dict],
    flagged_label: str = "Entries Flagged (distinct entries)",
    flag_unit: str = "entry",
) -> None:
    """Build the Results Summary section (III. Results Summary)."""
    story.append(Paragraph("III. Results Summary", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    tier_label, _ = format_risk_tier_label(composite)

    story.append(
        Paragraph(
            create_leader_dots("Composite Diagnostic Score", f"{composite.get('score', 0):.1f} / 100"),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            create_leader_dots("Diagnostic Tier", tier_label),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            RISK_SCALE_LEGEND,
            styles["MemoBodySmall"],
        )
    )
    # Sprint 831: every floor that raised the score, so the page explains its own number.
    for reason in composite.get("score_basis") or []:
        story.append(Paragraph(f"<i>{xml_escape(str(reason))}</i>", styles["MemoBodySmall"]))
    # Sprint 1032: the score leaves out the tests that did not run; say which.
    not_in_score = score_coverage_line(test_results)
    if not_in_score:
        story.append(Paragraph(f"<i>{xml_escape(not_in_score)}</i>", styles["MemoBodySmall"]))
    story.append(Spacer(1, 2))
    # Sprint 886: name each count's unit. The flagged total counts distinct items; the
    # severity counts and the CSV count flags (an item can be flagged by several tests).
    sev = composite.get("flags_by_severity", {})
    story.append(
        Paragraph(
            create_leader_dots(flagged_label, f"{composite.get('total_flagged', 0):,}"),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            create_leader_dots(f"Flags Raised (one per test per {flag_unit})", f"{sum(sev.values()):,}"),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            # AR aging has no single rate: its tests read accounts and invoices, two populations.
            create_leader_dots(
                "Overall Flag Rate",
                "Not computed; see the rate of each test"
                if composite.get("flag_rate") is None
                else f"{composite['flag_rate']:.1%}",
            ),
            styles["MemoLeader"],
        )
    )

    story.append(
        Paragraph(
            create_leader_dots("High Severity Flags", str(sev.get("high", 0))),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            create_leader_dots("Medium Severity Flags", str(sev.get("medium", 0))),
            styles["MemoLeader"],
        )
    )
    story.append(
        Paragraph(
            create_leader_dots("Low Severity Flags", str(sev.get("low", 0))),
            styles["MemoLeader"],
        )
    )
    article = "An" if flag_unit[:1].lower() in "aeiou" else "A"
    if cut_listings(test_results):
        # Sprint 1015 (10B): the counts above include every flag of a list cut at
        # its cap; the CSV lists only the flags shown (noted under Results by test).
        note = (
            f"{article} {flag_unit} flagged by more than one test is counted once in the flagged total and "
            "once per flag in the severity counts. The CSV export has one row per listed flag; where a "
            "list is cut at its cap (noted below the Results by test table), the counts above include "
            "the flags not listed."
        )
    else:
        note = (
            f"{article} {flag_unit} flagged by more than one test is "
            "counted once in the flagged total and once per "
            "flag in the severity counts and in the CSV export (one row per flag)."
        )
    story.append(Paragraph(note, styles["MemoBodySmall"]))
    story.append(Spacer(1, 6))

    # Results by test table — wrap cells in Paragraph for word-wrapping (BUG-003)
    results_data = [
        [
            Paragraph("Test", styles.get("MemoTableHeader", styles.get("MemoBody"))),
            Paragraph("Flagged", styles.get("MemoTableHeader", styles.get("MemoBody"))),
            Paragraph("Rate", styles.get("MemoTableHeader", styles.get("MemoBody"))),
            Paragraph("Severity", styles.get("MemoTableHeader", styles.get("MemoBody"))),
        ]
    ]
    cell_style = styles.get("MemoTableCell", styles.get("MemoBody"))
    for tr in sorted(test_results, key=lambda t: t.get("flag_rate", 0), reverse=True):
        results_data.append(
            [
                Paragraph(user_text(tr["test_name"]), cell_style),
                Paragraph(user_text(tr["entries_flagged"]), cell_style),
                Paragraph(f"{tr['flag_rate']:.1%}", cell_style),
                Paragraph(user_text(tr["severity"].upper()), cell_style),
            ]
        )

    results_table = Table(results_data, colWidths=[2.8 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch], repeatRows=1)
    results_table.setStyle(TableStyle(ledger_table_style(extra=[("ALIGN", (1, 0), (-1, -1), "RIGHT")])))
    story.append(results_table)
    # Sprint 1015 (10A): a list cut at its cap says how many the CSV and the screen show.
    for test_name, listing in cut_listings(test_results):
        story.append(Paragraph(user_text(memo_listing_line(test_name, listing)), styles["MemoBodySmall"]))
    # Sprint 1019 (10E): a test that flags the largest few of a group says so.
    for test_name, groups in representative_tests(test_results):
        story.append(Paragraph(user_text(memo_representative_line(test_name, groups)), styles["MemoBodySmall"]))
    story.append(Spacer(1, 8))


@dataclass(frozen=True)
class SignoffRequest:
    """The one off-by-default sign-off switch, with what the firm supplied (Sprint 887 / OUT-29)."""

    include: bool = False
    prepared_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    workpaper_date: Optional[str] = None

    def lines(self) -> list[str]:
        """Only the names, and the date, the firm supplied."""
        out: list[str] = []
        if self.prepared_by:
            out.append(
                f"Prepared by: {self.prepared_by}" + (f" \u2014 {self.workpaper_date}" if self.workpaper_date else "")
            )
        if self.reviewed_by:
            out.append(f"Reviewed by: {self.reviewed_by}")
        return out


def build_workpaper_signoff(
    story: list,
    styles: dict,
    doc_width: float,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    *,
    include_signoff: bool = False,
) -> None:
    """Build the workpaper sign-off section.

    Deprecated by default (Sprint 7): signoff is no longer rendered unless
    ``include_signoff=True`` is explicitly passed.  The prepared_by,
    reviewed_by, and workpaper_date parameters are retained for backward
    compatibility but have no effect when include_signoff is False.
    """
    if not include_signoff:
        return
    if not (prepared_by or reviewed_by):
        return

    story.append(LedgerRule(doc_width))
    signoff_data = [["", "Name", "Date"]]
    # Sprint 887 (OUT-29): a date is printed only when the firm supplied one; the reviewer's is left blank.
    wp_date = workpaper_date or ""
    if prepared_by:
        signoff_data.append(["Prepared By:", prepared_by, wp_date])
    if reviewed_by:
        signoff_data.append(["Reviewed By:", reviewed_by, ""])
    signoff_table = Table(signoff_data, colWidths=[1.2 * inch, 3.0 * inch, 2.0 * inch])
    signoff_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(signoff_table)
    story.append(Spacer(1, 8))


# Sprint 886: what every memo prints for a figure its export did not carry.
NOT_AVAILABLE = "Not available"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def mean_confidence(*values: Any) -> Optional[float]:
    """The mean of the column-detection confidences a result carried (Sprint 886, OUT-15).

    One value alone if only one was carried; ``None`` ("Not available") if none
    — never 0. The screen's ``meanConfidence`` (proofAdapters.ts) applies the
    same rule, so a two-file tool shows the same figure on screen and in the PDF.
    """
    present = [float(v) for v in values if _is_number(v)]
    return sum(present) / len(present) if present else None


@dataclass(frozen=True)
class ProofFigures:
    """The figures of a memo's Proof Summary (Sprint 886, OUT-14/15).

    ``None`` means the export did not carry the figure; it prints "Not
    available", never 0. ``completeness`` is on the 0–100 scale every tool
    uses; ``column_confidence`` is 0–1.
    """

    completeness: Optional[float]
    column_confidence: Optional[float]
    tests_executed: Optional[int]
    tests_clear: Optional[int]
    items_for_review: Optional[int]


def standard_proof_figures(result: dict[str, Any]) -> ProofFigures:
    """Proof figures from a standard testing-tool result, with the screen's meaning.

    Only what the result carries: a missing ``data_quality``, ``column_detection``
    or ``composite_score`` gives ``None`` for its figures. "Tests with no
    exceptions" is counted from ``test_results``; without them it is not
    available (the old fallback guessed it from the flag total).
    """
    composite = result.get("composite_score") or {}
    data_quality = result.get("data_quality") or {}
    column_detection = result.get("column_detection") or {}
    test_results = result.get("test_results") or []

    tests_clear: Optional[int] = None
    if test_results:
        tests_clear = sum(
            1 for tr in test_results if tr.get("entries_flagged", 0) == 0 and not tr.get("skipped", False)
        )
    return ProofFigures(
        completeness=data_quality.get("completeness_score"),
        column_confidence=column_detection.get("overall_confidence"),
        tests_executed=composite.get("tests_run"),
        tests_clear=tests_clear,
        items_for_review=composite.get("total_flagged"),
    )


def build_proof_summary_section(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    figures: Optional[ProofFigures] = None,
) -> None:
    """Build the Proof Summary section — compact evidence quality table.

    Inserted between SCOPE and METHODOLOGY in standard memos.
    Extracts data completeness, column confidence, and test coverage
    from the existing tool result dict. No new computation.

    Sprint 392: Phase LIII — Proof Architecture.
    Sprint 886 (OUT-14/15): a tool whose result has another shape passes the
    ``figures`` its screen shows; a figure the export did not carry prints
    "Not available" instead of 0.
    """
    if figures is None:
        figures = standard_proof_figures(result)

    def _shown(value: Any, fmt: str) -> str:
        return format(value, fmt) if _is_number(value) else NOT_AVAILABLE

    story.append(Paragraph("Proof Summary", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    proof_data = [
        ["Metric", "Value"],
        ["Data Completeness", _shown(figures.completeness, ".0f") + ("%" if _is_number(figures.completeness) else "")],
        ["Column Confidence", _shown(figures.column_confidence, ".0%")],
        ["Tests Executed", _shown(figures.tests_executed, "d")],
        ["Tests With No Exceptions Flagged", _shown(figures.tests_clear, "d")],
        ["Items for Review", _shown(figures.items_for_review, "d")],
    ]

    proof_table = Table(proof_data, colWidths=[3.0 * inch, 3.0 * inch])
    proof_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
        )
    )
    story.append(proof_table)
    story.append(Spacer(1, 8))


def build_intelligence_stamp(
    story: list,
    styles: dict,
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
) -> None:
    """Build the 'Paciolus Intelligence' stamp between signoff and disclaimer.

    Format: Paciolus Intelligence  |  Generated <date> UTC  |  [client]  |  Period: [period]
    Sprint 409: Phase LVII — Dynamic Intelligence Watermark.
    """
    from datetime import datetime, timezone

    parts = ["Paciolus Intelligence"]
    timestamp = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    parts.append(f"Generated {timestamp}")
    if client_name:
        parts.append(user_text(client_name))
    if period_tested:
        parts.append(f"Period: {user_text(period_tested)}")

    stamp_text = " &nbsp;&bull;&nbsp; ".join(parts)
    story.append(Spacer(1, 6))
    story.append(Paragraph(stamp_text, styles["MemoFooter"]))
    story.append(Spacer(1, 4))


def build_disclaimer(
    story: list,
    styles: dict,
    domain: str = "testing",
    isa_reference: str = "applicable professional standards",
    *,
    sources_tool: str | None,
) -> None:
    """Build the strengthened disclaimer footer (Sprint 101).

    ``sources_tool`` (Sprint 975): the tools_registry slug whose "Sources and dates" line closes the
    footer, from backend/source_currency.py; None for a memo that applies Paciolus conventions only.
    Required, so a new memo has to say which it is.
    """
    story.append(Spacer(1, 12))
    domain_clause = f"{domain} testing" if not domain.endswith("testing") else domain
    story.append(
        Paragraph(
            # Sprint 843: the claims review's standard memo footer. The old text
            # said the memo was not "audit evidence sufficient to support an
            # opinion" — implying it was audit evidence of some lesser kind.
            f"This memo reports automated {domain_clause} analytics with reference to {isa_reference}. "
            "It is not audit evidence, a risk assessment, or a conclusion on internal control, "
            "fraud or misstatement. The auditor must evaluate each flagged item in the context "
            "of the engagement and perform additional procedures as necessary per professional "
            "standards. "
            # Sprint 835: Paciolus cites authorities; it is not one.
            "Standards are cited for reference. Paciolus is not affiliated with any standard-setter, "
            "and thresholds that no standard sets are Paciolus conventions (see paciolus.com/sources). "
            "Generated by Paciolus.",
            styles["MemoDisclaimer"],
        )
    )
    from source_currency import sources_line

    story.append(Spacer(1, 4))
    story.append(Paragraph(sources_line(sources_tool, memo=True), styles["MemoDisclaimer"]))


def build_limitations_section(
    story: list,
    styles: dict,
    doc_width: float,
) -> None:
    """Build the formal Limitations section on the final page of the report.

    This provides the full institutional-grade limitation statement, replacing
    the abbreviated footer-only disclaimer. The footer retains a short version;
    this section contains the complete statement.

    Fix 10: Upgrade disclaimer language.
    """
    from pdf import LedgerRule

    story.append(Spacer(1, 16))
    story.append(Paragraph("Limitations", styles.get("MemoSection", styles.get("SectionHeader", styles["MemoBody"]))))
    story.append(LedgerRule(doc_width))

    limitation_text = (
        "This report was prepared using Paciolus and is intended to "
        "support the professional judgment of the engagement practitioner. The procedures "
        "reflected herein are analytical and diagnostic in nature and do not constitute an "
        "audit, review, compilation, or attestation engagement as defined under AICPA "
        "professional standards or PCAOB auditing standards. Items flagged in this report "
        "require independent corroboration before conclusions may be drawn."
    )

    story.append(Paragraph(limitation_text, styles.get("MemoBody", styles["MemoBody"])))
    story.append(Spacer(1, 4))

    # Part 3: Practitioner liability boundary
    practitioner_text = (
        "Practitioner information appearing on the cover of this report is provided by the "
        "user and reflects the engagement team responsible for applying professional judgment "
        "to this output. Paciolus does not review, endorse, certify, or assume responsibility "
        "for conclusions drawn by the engagement practitioner. The presence of practitioner "
        "credentials in this report does not constitute a representation by Paciolus regarding "
        "the quality or completeness of any professional engagement."
    )
    story.append(Paragraph(practitioner_text, styles.get("MemoBody", styles["MemoBody"])))
    story.append(Spacer(1, 4))

    zero_storage_text = "Data handling: Your uploaded files are processed in memory and not kept after analysis. We save your account, client list, analysis summaries and anything you enter in an engagement. See paciolus.com/data-handling."
    story.append(Paragraph(zero_storage_text, styles.get("MemoBodySmall", styles.get("MemoBody"))))


# =============================================================================
# Memo skeleton (Sprint 813)
# =============================================================================


@dataclass(frozen=True)
class MemoMargins:
    """Page margins in points. Memos drift between two sets; each keeps its
    own so moving it onto ``render_memo`` does not move its output."""

    left: float = 0.75 * inch
    right: float = 0.75 * inch
    top: float = 0.75 * inch
    bottom: float = 0.75 * inch


#: 0.75in all round — the diagnostic and engagement memos.
MEMO_MARGINS = MemoMargins()
#: 1.0in top / 0.8in bottom — ``generate_testing_memo`` and the reconciliation memos.
TESTING_MEMO_MARGINS = MemoMargins(top=1.0 * inch, bottom=0.8 * inch)


@dataclass
class MemoContext:
    """What ``render_memo`` hands a memo's body builder."""

    story: list
    styles: dict
    doc_width: float
    reference: str
    branding: Any


def render_memo(
    title: str,
    ref_prefix: str,
    body_builder: Callable[[MemoContext], None],
    *,
    cover: Optional[dict[str, Any]] = None,
    running_header: Optional[str] = None,
    margins: MemoMargins = MEMO_MARGINS,
    branding: Any = None,
    page_footer: Any = None,
) -> bytes:
    """Render a memo PDF: page setup, reference number, cover, page chrome.

    The memo supplies only its body. ``render_memo`` owns what every memo
    used to hand-build — and, in 11 of them, got wrong (Sprint 813 items 1-2):

    * the reference number ``<ref_prefix>-YYYY-MMDD-NNN``;
    * the cover page, when ``cover`` is given — the ``ReportMetadata`` fields
      other than ``title``/``reference`` — with the firm's logo when branded;
    * the page callback on **every** page: page number, Paciolus disclaimer
      and the Enterprise header/footer from ``branding`` (default: the
      route-scoped ``PDFBrandingContext``);
    * with ``running_header``, the gold title/reference rule on pages 2+.

    ``page_footer`` overrides the page callback; only the engagement
    dashboard passes it, to keep the unbranded footer it has always had.
    """
    import io

    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate

    from pdf import generate_reference_number
    from shared.report_chrome import (
        ReportMetadata,
        build_cover_page,
        draw_page_header,
        find_logo,
        make_branded_page_footer,
    )

    if branding is None:
        from shared.pdf_branding import current_pdf_branding

        branding = current_pdf_branding()

    def _effective(name: str) -> Any:
        return getattr(branding, name, lambda: None)()

    buffer = io.BytesIO()
    reference = generate_reference_number(ref_prefix)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=margins.left,
        rightMargin=margins.right,
        topMargin=margins.top,
        bottomMargin=margins.bottom,
        **pdf_document_properties(title, author=(cover or {}).get("prepared_by")),
    )
    memo = MemoContext(
        story=[],
        styles=create_memo_styles(),
        doc_width=doc.width,
        reference=reference,
        branding=branding,
    )

    if cover is not None:
        metadata = ReportMetadata(title=title, reference=reference, **cover)
        build_cover_page(
            memo.story,
            memo.styles,
            metadata,
            doc.width,
            find_logo(),
            custom_logo_bytes=_effective("effective_logo_bytes"),
        )

    body_builder(memo)

    first_page = page_footer or make_branded_page_footer(
        header_text=_effective("effective_header_text"),
        footer_text=_effective("effective_footer_text"),
    )
    later_pages = first_page
    if running_header:

        def later_pages(canvas: Any, doc: Any) -> None:
            draw_page_header(canvas, doc, title=running_header, reference=reference)
            first_page(canvas, doc)

    build_pdf(doc, memo.story, onFirstPage=first_page, onLaterPages=later_pages)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
