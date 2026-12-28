"""Sprint 993 (pre-launch prompt 2, review PERF A-07 / B-08): exact row counts for uploads.

CSV, TSV and delimited TXT uploads were refused when a 64 KiB sample predicted more than
120% of the row limit. A ledger whose first rows are short and whose later rows carry long
descriptions was over-estimated and refused although it was inside the limit. The parser now
reads at most ``max_rows + 1`` records with the production rules (encoding, delimiter,
quoting) and refuses on the actual count.

XLSX: the sheet's recorded dimension counts the header row, so a workbook holding exactly
``max_rows`` data rows was refused before parsing. The pre-parse check now compares data rows.
"""

from __future__ import annotations

import io

import pandas as pd
import pytest
from fastapi import HTTPException
from openpyxl import Workbook

import shared.upload_pipeline as upload_pipeline
from shared.row_limits import max_rows_for
from shared.upload_pipeline import (
    _validate_and_convert_df,
    parse_uploaded_file_by_format,
)

# Pre-launch order 20: the slow tests use the largest per-tool limit (AP payment testing).
SLOW_TOOL = "ap_testing"
MAX_ROW_COUNT = max_rows_for(SLOW_TOOL)

LIMIT = 1_000  # small limit for the fast tests; the slow tests use the real constants
HEADER = ["Date", "Account", "Description", "Amount"]


def _row(i: int, long: bool, sep: str = ",") -> str:
    description = (f"Accrual {i} " + "x" * 2_000) if long else f"R{i}"
    return sep.join([f"2026-01-{i % 28 + 1:02d}", f"{1000 + i % 50}", description, f"{i}.25"])


def _short_first(rows: int, short_rows: int, sep: str = ",", long_len: int = 2_000) -> str:
    """Short rows first, long rows after: the 64 KiB sample over-estimates the total."""
    lines = [sep.join(HEADER)]
    for i in range(rows):
        if i < short_rows:
            lines.append(sep.join([f"2026-01-{i % 28 + 1:02d}", f"{1000 + i % 50}", f"R{i}", f"{i}.25"]))
        else:
            description = f"Accrual {i} " + "x" * long_len
            lines.append(sep.join([f"2026-01-{i % 28 + 1:02d}", f"{1000 + i % 50}", description, f"{i}.25"]))
    return "\n".join(lines) + "\n"


def _long_first(rows: int, long_rows: int, sep: str = ",") -> str:
    """Long rows first, short rows after: the sample under-estimates the total."""
    lines = [sep.join(HEADER)]
    for i in range(rows):
        lines.append(_row(i, long=i < long_rows, sep=sep))
    return "\n".join(lines) + "\n"


def _reference(data: bytes, encoding: str, sep: str = ",") -> tuple[list[str], list[dict]]:
    """What the parser produced before this change for an accepted file: a full read."""
    return _validate_and_convert_df(pd.read_csv(io.BytesIO(data), sep=sep, encoding=encoding), LIMIT)


# ---------------------------------------------------------------------------
# The reported failure: a short-first file inside the limit was refused
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rows", [LIMIT - 1, LIMIT])
def test_short_first_csv_inside_the_limit_is_accepted(rows):
    data = _short_first(rows, short_rows=900).encode()
    columns, parsed = parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
    assert columns == HEADER
    assert len(parsed) == rows


def test_short_first_csv_one_over_the_limit_is_refused_on_the_actual_count():
    data = _short_first(LIMIT + 1, short_rows=900).encode()
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
    assert exc.value.status_code == 400
    assert f"more than {LIMIT:,} rows" in exc.value.detail
    assert "estimated" not in exc.value.detail


@pytest.mark.parametrize("rows,accepted", [(LIMIT - 1, True), (LIMIT, True), (LIMIT + 1, False)])
def test_long_first_csv_boundary(rows, accepted):
    data = _long_first(rows, long_rows=50).encode()
    if accepted:
        _, parsed = parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
        assert len(parsed) == rows
    else:
        with pytest.raises(HTTPException) as exc:
            parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
        assert f"more than {LIMIT:,} rows" in exc.value.detail


@pytest.mark.parametrize("ext,sep", [(".tsv", "\t"), (".txt", "\t"), (".txt", "|"), (".txt", ";")])
@pytest.mark.parametrize("rows,accepted", [(LIMIT - 1, True), (LIMIT, True), (LIMIT + 1, False)])
def test_short_first_tsv_and_txt_boundary(ext, sep, rows, accepted):
    data = _short_first(rows, short_rows=900, sep=sep).encode()
    if accepted:
        columns, parsed = parse_uploaded_file_by_format(data, f"ledger{ext}", max_rows=LIMIT)
        assert columns == HEADER
        assert len(parsed) == rows
    else:
        with pytest.raises(HTTPException) as exc:
            parse_uploaded_file_by_format(data, f"ledger{ext}", max_rows=LIMIT)
        assert f"more than {LIMIT:,} rows" in exc.value.detail


# ---------------------------------------------------------------------------
# Logical records, not lines
# ---------------------------------------------------------------------------


def _multiline(rows: int) -> str:
    lines = [",".join(HEADER)]
    for i in range(rows):
        lines.append(f'2026-01-01,{1000 + i % 50},"Line one {i}\nline two, with a comma\nline three",{i}.10')
    return "\n".join(lines) + "\n"


def test_quoted_multiline_descriptions_count_as_one_record_each():
    data = _multiline(LIMIT).encode()
    assert data.count(b"\n") > 3 * LIMIT  # a line count would refuse this file
    columns, parsed = parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
    assert len(parsed) == LIMIT
    assert parsed[7]["Description"] == "Line one 7\nline two, with a comma\nline three"
    assert (columns, parsed) == _reference(data, "utf-8")


def test_quoted_multiline_one_over_the_limit_is_refused():
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(_multiline(LIMIT + 1).encode(), "ledger.csv", max_rows=LIMIT)
    assert f"more than {LIMIT:,} rows" in exc.value.detail


def test_blank_lines_are_not_records():
    text = ",".join(HEADER) + "\n" + "\n\n".join(_row(i, long=False) for i in range(LIMIT)) + "\n\n\n"
    _, parsed = parse_uploaded_file_by_format(text.encode(), "ledger.csv", max_rows=LIMIT)
    assert len(parsed) == LIMIT


# ---------------------------------------------------------------------------
# Encodings
# ---------------------------------------------------------------------------


def _accented(rows: int, sep: str = ",") -> str:
    lines = [sep.join(HEADER)]
    for i in range(rows):
        description = "Café Société Ærø" if i < 900 else "Crème brûlée " + "é" * 1_500
        lines.append(sep.join(["2026-02-01", f"{2000 + i % 30}", description, f"{i}.50"]))
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("encoding", ["latin-1", "utf-16"])
@pytest.mark.parametrize("ext,sep", [(".csv", ","), (".tsv", "\t"), (".txt", "\t")])
def test_encoded_files_at_the_limit_parse_identically(encoding, ext, sep):
    data = _accented(LIMIT, sep=sep).encode(encoding)
    columns, parsed = parse_uploaded_file_by_format(data, f"ledger{ext}", max_rows=LIMIT)
    assert len(parsed) == LIMIT
    assert parsed[0]["Description"] == "Café Société Ærø"
    assert (columns, parsed) == _reference(data, encoding, sep=sep)


@pytest.mark.parametrize("encoding", ["latin-1", "utf-16"])
@pytest.mark.parametrize("ext,sep", [(".csv", ","), (".tsv", "\t"), (".txt", "\t")])
def test_encoded_files_one_over_the_limit_are_refused(encoding, ext, sep):
    data = _accented(LIMIT + 1, sep=sep).encode(encoding)
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(data, f"ledger{ext}", max_rows=LIMIT)
    assert f"more than {LIMIT:,} rows" in exc.value.detail


def test_latin1_bytes_after_the_first_rows_still_fall_back_from_utf8():
    """UTF-8 is tried first; a Latin-1 byte late in an accepted file still selects Latin-1."""
    text = ",".join(HEADER) + "\n" + "\n".join(_row(i, long=False) for i in range(LIMIT - 1))
    text += "\n2026-03-01,1001,Déjà vu,1.00\n"
    data = text.encode("latin-1")
    _, parsed = parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT)
    assert parsed[-1]["Description"] == "Déjà vu"


# ---------------------------------------------------------------------------
# Row identities and a bounded read
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("builder", [_short_first, _long_first])
def test_accepted_rows_match_a_full_read(builder):
    data = (builder(LIMIT, 900) if builder is _short_first else builder(LIMIT, 50)).encode()
    assert parse_uploaded_file_by_format(data, "ledger.csv", max_rows=LIMIT) == _reference(data, "utf-8")


@pytest.mark.parametrize("ext,sep", [(".csv", ","), (".tsv", "\t"), (".txt", "\t")])
def test_an_oversized_file_is_never_read_past_limit_plus_one(monkeypatch, ext, sep):
    seen: list[int] = []
    real_read_csv = pd.read_csv

    def spy(*args, **kwargs):
        df = real_read_csv(*args, **kwargs)
        seen.append(len(df))
        return df

    monkeypatch.setattr(upload_pipeline.pd, "read_csv", spy)
    data = _long_first(LIMIT * 5, long_rows=10, sep=sep).encode()
    with pytest.raises(HTTPException):
        parse_uploaded_file_by_format(data, f"ledger{ext}", max_rows=LIMIT)
    assert seen and max(seen) <= LIMIT + 1


def test_header_only_file_still_reports_no_data_rows():
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(b"Date,Account,Description,Amount\n", "ledger.csv", max_rows=LIMIT)
    assert "no data rows" in exc.value.detail


# ---------------------------------------------------------------------------
# XLSX: data rows, not the recorded dimension
# ---------------------------------------------------------------------------


def _workbook(data_rows: int) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(["Account Name", "Debit", "Credit"])
    for i in range(data_rows):
        ws.append([f"Account {i}", 100, 0])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_xlsx_with_exactly_the_limit_of_data_rows_is_accepted():
    _, parsed = parse_uploaded_file_by_format(_workbook(LIMIT), "ledger.xlsx", max_rows=LIMIT)
    assert len(parsed) == LIMIT


def test_xlsx_one_data_row_over_is_refused_before_parsing():
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(_workbook(LIMIT + 1), "ledger.xlsx", max_rows=LIMIT)
    assert f"more than {LIMIT:,} rows" in exc.value.detail


# ---------------------------------------------------------------------------
# The review's measured files, at the real limits (slow)
# ---------------------------------------------------------------------------


def _review_file(path, rows: int) -> bytes:
    """Four columns: ~4,000 short rows, then rows with 150-character descriptions."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(HEADER) + "\n")
        for i in range(rows):
            if i < 4_000:
                fh.write(f"2026-01-{i % 28 + 1:02d},{1000 + i % 500},R,{i % 10}\n")
            else:
                description = (f"Vendor invoice {i} " + "d" * 150)[:150]
                fh.write(f"2026-01-{i % 28 + 1:02d},{1000 + i % 500},{description},{i % 9973}.{i % 100:02d}\n")
    return path.read_bytes()


@pytest.mark.slow
def test_review_file_100k_rows_is_accepted(tmp_path):
    data = _review_file(tmp_path / "ledger_100k.csv", 100_000)
    _, parsed = parse_uploaded_file_by_format(data, "ledger.csv", tool=SLOW_TOOL)
    assert len(parsed) == 100_000


@pytest.mark.slow
def test_review_file_at_the_row_limit_is_accepted(tmp_path):
    data = _review_file(tmp_path / "ledger_limit.csv", MAX_ROW_COUNT)
    assert len(data) <= upload_pipeline.MAX_FILE_SIZE_BYTES
    _, parsed = parse_uploaded_file_by_format(data, "ledger.csv", tool=SLOW_TOOL)
    assert len(parsed) == MAX_ROW_COUNT


@pytest.mark.slow
def test_review_file_one_over_the_row_limit_is_refused(tmp_path):
    data = _review_file(tmp_path / "ledger_over.csv", MAX_ROW_COUNT + 1)
    with pytest.raises(HTTPException) as exc:
        parse_uploaded_file_by_format(data, "ledger.csv", tool=SLOW_TOOL)
    assert f"more than {MAX_ROW_COUNT:,} rows" in exc.value.detail
