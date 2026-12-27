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
