"""Printing the methodology record in the PDF, the CSV and the workbook (Sprints 1088, 1107).

All read only the record the analysis returned. A request without one (made before Sprint 1088)
prints nothing: today's defaults are never offered as what an earlier run applied.
"""

from __future__ import annotations

from typing import Any, Optional

from openpyxl.styles import Alignment, Font
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Spacer, Table, TableStyle

from pdf import ClassicalColors, LedgerRule, create_leader_dots
from shared.excel_cells import append_row
from shared.filenames import NumberCell, sanitize_csv_value
from shared.methodology_record import STATUS_TEXT, group_name, grouped_value_text, set_by_text, value_text
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text

APPENDIX_TITLE = "Appendix: Methodology Record"

VERSION_NOTE = (
    "The methodology version changes when a default, a fixed rule, a test's logic or the list of tests "
    "changes. It does not change with the settings of one run, which are listed as user-set."
)


def _identity(record: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        ("Tool", str(record["tool_name"])),
        ("Methodology Version", str(record["methodology_version"])),
        ("Application Version", str(record["app_version"])),
        ("Run Time (UTC)", str(record["run_at_utc"])),
    ]


def _user_set_count(record: dict[str, Any]) -> int:
    return sum(1 for p in record["parameters"] if p["source"] == "user_set")


def _status_counts(record: dict[str, Any]) -> str:
    counts = {status: sum(1 for t in record["tests"] if t["status"] == status) for status in STATUS_TEXT}
    return ", ".join(f"{n} {STATUS_TEXT[status].lower()}" for status, n in counts.items())


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def build_methodology_identity(
    story: list, styles: dict, record: Optional[dict[str, Any]], *, step: str = "", document: str = "memo"
) -> None:
    """In the Methodology section: which methodology ran, and where the full record is.

    ``step`` names the record when a memo reports more than one run. ``document`` is what the output calls itself.
    """
    if not record:
        return
    if step:
        story.append(Paragraph(f"<b>{user_text(step)}</b>", styles["MemoBody"]))
    changed = _user_set_count(record)
    lines = [
        *_identity(record)[1:],
        *([("Tests", _status_counts(record))] if record["tests"] else []),
        ("Settings Changed from the Default", f"{changed:,}" if changed else "None"),
    ]
    for label, text in lines:
        story.append(Paragraph(create_leader_dots(label, text), styles["MemoLeader"]))
    story.append(
        Paragraph(
            "Every setting, fixed rule, test and standard this run applied is listed in the appendix at the end of "
            f"this {document}.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 6))


def build_methodology_appendix(
    story: list, styles: dict, doc_width: float, record: Optional[dict[str, Any]], *, step: str = ""
) -> None:
    """The full record: identity, tests, parameters grouped by test, standards."""
    if not record:
        return
    cell = styles["MemoTableCell"]

    def text(value: Any) -> Any:
        return Paragraph(user_text(value), cell)

    def heading(value: str) -> None:
        story.append(Spacer(1, 8))
        story.append(Paragraph(f"<b>{user_text(value)}</b>", styles["MemoBody"]))

    story.append(PageBreak())
    story.append(Paragraph(f"{APPENDIX_TITLE}: {user_text(step)}" if step else APPENDIX_TITLE, styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    for label, value in _identity(record):
        story.append(Paragraph(create_leader_dots(label, value), styles["MemoLeader"]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(VERSION_NOTE, styles["MemoBodySmall"]))

    rows: list[list[Any]]
    if record["tests"]:
        heading("Tests")
        rows = [["Test", "Status", "Reason"]]
        rows += [[text(t["name"]), text(STATUS_TEXT[t["status"]]), text(t["reason"])] for t in record["tests"]]
        table = Table(rows, colWidths=[2.0 * inch, 0.9 * inch, 3.7 * inch], repeatRows=1)
        table.setStyle(TableStyle(ledger_table_style()))
        story.append(table)

    heading("Settings and fixed rules")
    story.append(
        Paragraph(
            "Default: a setting at the Paciolus default. User-set: changed for this run or in saved settings; the "
            "default is shown beside it. Fixed rule: not adjustable. Amounts are in the currency of the file.",
            styles["MemoBodySmall"],
        )
    )
    rows = [["Setting or rule", "Value", "Unit", "Set by"]]
    group_rows: list[int] = []
    wide_rows: list[int] = []  # a rule stated in words has no unit: its text takes both columns
    current = None
    for p in record["parameters"]:
        if p["test_key"] != current:
            current = p["test_key"]
            group_rows.append(len(rows))
            rows.append([Paragraph(f"<b>{user_text(group_name(record, current))}</b>", cell), "", "", ""])
        set_by = set_by_text(p)
        if p["source"] == "user_set":
            set_by = f"{set_by} (default {grouped_value_text(p, 'default')})"
        if isinstance(p["value"], str) and not p["unit"]:
            wide_rows.append(len(rows))
        rows.append([text(p["name"]), text(grouped_value_text(p)), text(p["unit"]), text(set_by)])
    table = Table(rows, colWidths=[2.4 * inch, 1.3 * inch, 1.6 * inch, 1.3 * inch], repeatRows=1)
    extra: list[Any] = [("SPAN", (1, i), (2, i)) for i in wide_rows]
    for i in group_rows:
        extra += [
            ("SPAN", (0, i), (-1, i)),
            ("LINEBELOW", (0, i), (-1, i), 0.5, ClassicalColors.OBSIDIAN_DEEP),
            ("NOSPLIT", (0, i), (-1, min(i + 1, len(rows) - 1))),
        ]
    table.setStyle(TableStyle(ledger_table_style(extra=extra)))
    story.append(table)

    heading("Standards cited")
    rows = [["Standard", "Title", "Edition", "Applicability"]]
    rows += [
        [
            text(s["code"]),
            text(s["title"]),
            text(s["edition"] or "Not stated"),
            text(s["applicability"] or "Not stated"),
        ]
        for s in record["standards"]
    ]
    table = Table(rows, colWidths=[1.1 * inch, 2.2 * inch, 1.2 * inch, 2.1 * inch], repeatRows=1)
    table.setStyle(TableStyle(ledger_table_style()))
    story.append(table)


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


def _value_cell(value: Any) -> Any:
    text = value_text(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return NumberCell(text)
    return sanitize_csv_value(text)


def write_methodology_csv(writer: Any, record: Optional[dict[str, Any]]) -> None:
    """The record as titled sections after the summary, in the exports' section layout."""
    if not record:
        return
    writer.writerow([])
    writer.writerow(["METHODOLOGY"])
    for label, value in _identity(record):
        writer.writerow([label, sanitize_csv_value(value)])

    if record["tests"]:
        writer.writerow([])
        writer.writerow(["METHODOLOGY TESTS"])
        writer.writerow(["Test", "Test Key", "Status", "Reason"])
    for t in record["tests"]:
        writer.writerow(
            [sanitize_csv_value(t["name"]), t["key"], STATUS_TEXT[t["status"]], sanitize_csv_value(t["reason"])]
        )

    writer.writerow([])
    writer.writerow(["METHODOLOGY SETTINGS AND FIXED RULES"])
    writer.writerow(["Test", "Setting or Rule", "Key", "Value", "Unit", "Set By", "Default"])
    for p in record["parameters"]:
        writer.writerow(
            [
                sanitize_csv_value(group_name(record, p["test_key"])),
                sanitize_csv_value(p["name"]),
                sanitize_csv_value(p["key"]),
                _value_cell(p["value"]),
                sanitize_csv_value(p["unit"]),
                set_by_text(p),
                _value_cell(p["default"]),
            ]
        )

    writer.writerow([])
    writer.writerow(["METHODOLOGY STANDARDS"])
    writer.writerow(["Standard", "Title", "Edition", "Applicability"])
    for s in record["standards"]:
        writer.writerow([sanitize_csv_value(s[k]) for k in ("code", "title", "edition", "applicability")])


# ---------------------------------------------------------------------------
# Workbook
# ---------------------------------------------------------------------------

SHEET_TITLE = "Methodology"


def _sheet_value(value: Any) -> Any:
    """A number stays a number; everything else is the text the CSV prints."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else value_text(value)


def add_methodology_sheet(workbook: Any, record: Optional[dict[str, Any]]) -> None:
    """The record as the workbook's last sheet, with the CSV's sections, columns and values."""
    if not record:
        return
    ws = workbook.create_sheet(SHEET_TITLE)
    bold, wrap = Font(bold=True), Alignment(wrap_text=True, vertical="top")

    def section(title: str, columns: list[str], rows: list[list[Any]]) -> None:
        if ws.max_row > 1:
            ws._current_row += 1  # a blank row between sections
        ws.cell(append_row(ws, [title]), 1).font = Font(bold=True, size=12)
        if columns:
            header = append_row(ws, columns)
            for column in range(1, len(columns) + 1):
                ws.cell(header, column).font = bold
        for values in rows:
            row = append_row(ws, values)
            for column, value in enumerate(values, 1):
                cell = ws.cell(row, column)
                cell.alignment = wrap
                if isinstance(value, (int, float)) and float(value).is_integer():
                    cell.number_format = "#,##0"

    section("METHODOLOGY", [], [list(item) for item in _identity(record)])
    section(
        "METHODOLOGY TESTS",
        ["Test", "Test Key", "Status", "Reason"],
        [[t["name"], t["key"], STATUS_TEXT[t["status"]], t["reason"]] for t in record["tests"]],
    )
    section(
        "METHODOLOGY SETTINGS AND FIXED RULES",
        ["Test", "Setting or Rule", "Key", "Value", "Unit", "Set By", "Default"],
        [
            [
                group_name(record, p["test_key"]),
                p["name"],
                p["key"],
                _sheet_value(p["value"]),
                p["unit"],
                set_by_text(p),
                _sheet_value(p["default"]),
            ]
            for p in record["parameters"]
        ],
    )
    section(
        "METHODOLOGY STANDARDS",
        ["Standard", "Title", "Edition", "Applicability"],
        [[s[k] for k in ("code", "title", "edition", "applicability")] for s in record["standards"]],
    )
    for column, width in zip("ABCDEFG", (34, 46, 26, 34, 26, 14, 34)):
        ws.column_dimensions[column].width = width
