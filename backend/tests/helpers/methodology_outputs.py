"""Compare a methodology record with what a PDF, CSV or workbook printed (Sprint 1091).

The PDF separates thousands and the CSV does not, so both are compared as values: separators
between digits are removed from the PDF text first.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from shared import methodology_record as mr

IDENTITY = (
    ("Methodology Version", "methodology_version"),
    ("Application Version", "app_version"),
    ("Run Time (UTC)", "run_at_utc"),
)
APPENDIX = "Appendix:MethodologyRecord"

# One small balanced trial balance with something for most steps of the diagnostics to find.
TRIAL_BALANCE_ROWS = [
    ["1000 Cash", 52000, 0],
    ["1100 Accounts Receivable", 40000, 0],
    ["1200 Suspense", 1234, 0],
    ["1300 Loan to Shareholder", 20000, 0],
    ["1500 Equipment", 100000, 0],
    ["2000 Accounts Payable", 0, 30000],
    ["2100 Accrued Wages", 0, 10000],
    ["2500 Bank Loan", 0, 60000],
    ["3000 Common Stock", 0, 50000],
    ["3100 Retained Earnings", 0, 21234],
    ["4000 Sales Revenue", 0, 300000],
    ["5000 Cost of Goods Sold", 180000, 0],
    ["6000 Salaries Expense", 60000, 0],
    ["6100 Rent Expense", 18000, 0],
]
_FURNITURE = (
    r"—\d+—|PreparedusingPaciolus\.Doesnotconstituteanaudit,review,orattestationengagement\."
    r"|SettingorruleValueUnitSetby"
)


def squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def ungroup(text: str) -> str:
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    return squash("".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages))


def csv_sections(content: bytes) -> dict[str, list[list[str]]]:
    sections: dict[str, list[list[str]]] = {}
    title = ""
    for row in csv.reader(io.StringIO(content.decode("utf-8-sig"))):
        if len(row) == 1 and row[0].isupper():
            title = row[0]
        elif row:
            sections.setdefault(title, []).append(row)
    return sections


def assert_pdf_prints(record: dict[str, Any], pdf: bytes, furniture: str = "") -> str:
    text = pdf_text(pdf)
    assert APPENDIX in text
    appendix = text[text.rindex(APPENDIX) :]
    pattern = _FURNITURE + (f"|{furniture}" if furniture else "")
    rows = ungroup(re.sub(pattern, "", appendix))
    for _label, key in IDENTITY:
        assert squash(record[key]) in appendix
    at = rows.index("Settingsandfixedrules")
    for p in record["parameters"]:
        printed = ungroup(squash(p["name"] + mr.value_text(p["value"]) + p["unit"] + mr.set_by_text(p)))
        found = rows.find(printed, at)
        assert found >= 0, (p["key"], printed, rows[at : at + 300])
        at = found + len(printed)
    for t in record["tests"]:
        assert ungroup(squash(t["name"] + mr.STATUS_TEXT[t["status"]] + t["reason"])) in rows, t
    for s in record["standards"]:
        assert ungroup(squash(s["code"] + s["title"])) in rows, s
    return appendix


def workbook_rows(content: bytes) -> dict[str, list[tuple[Any, ...]]]:
    """The Methodology sheet's sections, as cell values."""
    from openpyxl import load_workbook

    sections: dict[str, list[tuple[Any, ...]]] = {}
    title = ""
    for row in load_workbook(io.BytesIO(content))["Methodology"].iter_rows(values_only=True):
        if row[0] and not any(row[1:]) and str(row[0]).startswith("METHODOLOGY"):
            title = str(row[0])
        elif any(v is not None for v in row):
            sections.setdefault(title, []).append(row)
    return sections


def assert_workbook_prints(record: dict[str, Any], content: bytes) -> None:
    sections = workbook_rows(content)
    identity = {row[0]: row[1] for row in sections["METHODOLOGY"]}
    for label, key in IDENTITY:
        assert identity[label] == record[key]
    header, *rows = sections["METHODOLOGY SETTINGS AND FIXED RULES"]
    assert len(rows) == len(record["parameters"])
    for row, p in zip(rows, record["parameters"]):
        cells = dict(zip(header, row))
        assert (cells["Key"], cells["Unit"] or "") == (p["key"], p["unit"])
        assert mr.value_text(cells["Value"]) == mr.value_text(p["value"])
        assert mr.value_text(cells["Default"]) == mr.value_text(p["default"])
        assert isinstance(cells["Value"], str) == isinstance(mr._frozen_value(p["value"]), (str, bool, tuple))
        assert cells["Set By"] == mr.set_by_text(p)
    tests = [tuple(v or "" for v in r[1:4]) for r in sections["METHODOLOGY TESTS"][1:]]
    assert tests == [(t["key"], mr.STATUS_TEXT[t["status"]], t["reason"]) for t in record["tests"]]
    assert [r[0] for r in sections["METHODOLOGY STANDARDS"][1:]] == [s["code"] for s in record["standards"]]


def assert_csv_prints(record: dict[str, Any], content: bytes) -> None:
    sections = csv_sections(content)
    identity = dict(sections["METHODOLOGY"])
    for label, key in IDENTITY:
        assert identity[label] == record[key]
    header, *rows = sections["METHODOLOGY SETTINGS AND FIXED RULES"]
    assert len(rows) == len(record["parameters"])
    for row, p in zip(rows, record["parameters"]):
        cells = dict(zip(header, row))
        assert (cells["Key"], cells["Unit"]) == (p["key"], p["unit"])
        assert cells["Value"] == mr.value_text(p["value"]) and cells["Default"] == mr.value_text(p["default"])
        assert cells["Set By"] == mr.set_by_text(p)
    if record["tests"]:
        tests = [r[1:] for r in sections["METHODOLOGY TESTS"][1:]]
        assert tests == [[t["key"], mr.STATUS_TEXT[t["status"]], t["reason"]] for t in record["tests"]]
    else:
        assert "METHODOLOGY TESTS" not in sections
    assert [r[0] for r in sections["METHODOLOGY STANDARDS"][1:]] == [s["code"] for s in record["standards"]]
