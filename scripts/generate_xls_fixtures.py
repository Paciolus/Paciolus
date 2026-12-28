#!/usr/bin/env python3
"""Write genuine BIFF8 (.xls) test workbooks to backend/tests/fixtures/xls/.

Paciolus accepts legacy Excel uploads, and the tests need real .xls files, not an
OLE signature followed by zeros. This script builds them with xlwt, a dev-only
writer (backend/requirements-dev.txt). xlwt is unmaintained, so application code
never imports it; only this script and the tests do.

    python scripts/generate_xls_fixtures.py          # write the committed fixtures
    python scripts/generate_xls_fixtures.py --check  # exit 1 if a committed file differs

Small files are committed. Files over a row limit are written at test time into
tmp_path by calling ``write_rows_xls`` / ``write_sheets_xls`` from the tests.

Each case's content is defined once in ``CASES`` (sheet name -> header + rows), so a
test can write the same data as .xlsx (``write_sheets_xlsx``) and compare results.
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURE_DIR = REPO / "backend" / "tests" / "fixtures" / "xls"


class Formula:
    """A real formula cell written with a cached result (``value``)."""

    def __init__(self, expression: str, value: float) -> None:
        self.expression = expression
        self.value = value


Sheet = tuple[list[str], list[list[object]]]  # header, rows

# ---------------------------------------------------------------------------
# Case content
# ---------------------------------------------------------------------------

_TB_HEADER = ["Account Number", "Account Name", "Debit", "Credit", "Period End"]
_TB_DATE = dt.date(2025, 12, 31)
_TB_ROWS: list[list[object]] = [
    ["0100", "Cash - Operating", 125000.00, 0, _TB_DATE],
    ["0110", "Accounts Receivable", 48250.50, 0, _TB_DATE],
    ["0150", "Inventory", 30500.00, 0, _TB_DATE],
    ["0200", "Equipment", 90000.00, 0, _TB_DATE],
    ["0210", "Accumulated Depreciation", 0, 18000.00, _TB_DATE],
    ["0300", "Accounts Payable", 0, 22750.50, _TB_DATE],
    ["0400", "Common Stock", 0, 100000.00, _TB_DATE],
    ["0450", "Retained Earnings", 0, 103000.00, _TB_DATE],
    ["0500", "Revenue", 0, 250000.00, _TB_DATE],
    ["0600", "Cost of Goods Sold", 120000.00, 0, _TB_DATE],
    ["0700", "Rent Expense", 36000.00, 0, _TB_DATE],
    ["0710", "Salaries Expense", 44000.00, 0, _TB_DATE],
]

_JE_HEADER = ["Entry ID", "Posting Date", "Account", "Description", "Debit", "Credit", "Posted By"]


def _je_rows() -> list[list[object]]:
    rows: list[list[object]] = []
    base = dt.date(2025, 3, 3)
    for i in range(12):
        entry = f"JE-{1001 + i}"
        day = base + dt.timedelta(days=i * 7)
        amount = round(1500.25 + i * 317.4, 2)
        rows.append([entry, day, "0100", f"Customer receipt {i + 1}", amount, 0, "akim"])
        rows.append([entry, day, "0500", f"Customer receipt {i + 1}", 0, amount, "akim"])
    return rows


_MULTI_FEB_ROWS: list[list[object]] = [
    ["0100", "Cash - Operating", 98000.00, 0, dt.date(2026, 2, 28)],
    ["0300", "Accounts Payable", 0, 18000.00, dt.date(2026, 2, 28)],
    ["0500", "Revenue", 0, 80000.00, dt.date(2026, 2, 28)],
]
_MULTI_JAN_ROWS: list[list[object]] = [
    ["0100", "Cash - Operating", 100000.00, 0, dt.date(2026, 1, 31)],
    ["0300", "Accounts Payable", 0, 20000.00, dt.date(2026, 1, 31)],
    ["0500", "Revenue", 0, 80000.00, dt.date(2026, 1, 31)],
    ["0700", "Rent Expense", 0.00, 0, dt.date(2026, 1, 31)],
]

_INJECTION_HEADER = ["Account Number", "Account Name", "Debit", "Credit", "Memo"]
_INJECTION_ROWS: list[list[object]] = [
    ["1000", '=HYPERLINK("http://example.invalid","x")', 100.00, 0, "=1+1"],
    ["1010", "+Plus lead", 0, 50.00, "+SUM(A1:A2)"],
    ["1020", "-Minus lead", 0, 50.00, "-2+3"],
    ["1030", "@At lead", 0, 0, "@cmd"],
    ["1040", "Formula total", Formula("C2+C3", 1234.5), 0, "cached value"],
]

#: name -> {sheet name: (header, rows)}. Insertion order is the workbook's sheet order.
CASES: dict[str, dict[str, Sheet]] = {
    "trial_balance": {"Trial Balance": (_TB_HEADER, _TB_ROWS)},
    "journal_entries": {"Journal": (_JE_HEADER, _je_rows())},
    "multi_sheet": {
        "January": (_TB_HEADER, _MULTI_JAN_ROWS),
        "February": (_TB_HEADER, _MULTI_FEB_ROWS),
        "Summary": (["Month", "Total Debits"], [["January", 100000.00], ["February", 98000.00]]),
    },
    "header_only": {"Sheet1": (_TB_HEADER, [])},
    "formula_injection": {"Sheet1": (_INJECTION_HEADER, _INJECTION_ROWS)},
}

#: Written without CASES content (no header at all).
EMPTY_CASE = "empty"

#: Corrupt cases, derived from a valid file.
CORRUPT_CASES = ("corrupt_truncated", "corrupt_no_workbook_stream", "corrupt_xlsx_renamed")

# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------


def _patch_formula_results(biff: bytes, cached: list[float]) -> bytes:
    """Give each FORMULA record (0x0006) its cached numeric result, in order.

    xlwt writes every formula's result as "empty" with recalculation flags set; Excel
    files carry the last computed value. The patch makes the file look like one Excel
    saved: an 8-byte IEEE double at offset 6 of the record data, flags cleared.
    """
    out = bytearray(biff)
    pos = 0
    index = 0
    while pos + 4 <= len(out):
        rec_id, length = struct.unpack_from("<HH", out, pos)
        if rec_id == 0x0006:
            if index >= len(cached):
                raise ValueError("more FORMULA records than cached values")
            struct.pack_into("<dH", out, pos + 4 + 6, cached[index], 0)
            index += 1
        pos += 4 + length
    if index != len(cached):
        raise ValueError(f"expected {len(cached)} FORMULA records, found {index}")
    return bytes(out)


def xls_bytes(sheets: dict[str, Sheet] | None) -> bytes:
    """A BIFF8 workbook holding ``sheets``; ``None`` writes one sheet with no cells."""
    import xlwt
    from xlwt import CompoundDoc

    book = xlwt.Workbook(encoding="utf-8")
    date_style = xlwt.easyxf(num_format_str="YYYY-MM-DD")
    cached: list[float] = []
    if not sheets:
        book.add_sheet("Sheet1")
    else:
        for sheet_name, (header, rows) in sheets.items():
            ws = book.add_sheet(sheet_name)
            for c, name in enumerate(header):
                ws.write(0, c, name)
            for r, row in enumerate(rows, start=1):
                for c, value in enumerate(row):
                    if isinstance(value, Formula):
                        ws.write(r, c, xlwt.Formula(value.expression))
                        cached.append(value.value)
                    elif isinstance(value, dt.date):
                        ws.write(r, c, value, date_style)
                    elif value is None:
                        continue
                    else:
                        ws.write(r, c, value)
    biff = book.get_biff_data()
    if cached:
        biff = _patch_formula_results(biff, cached)
    stream = io.BytesIO()
    CompoundDoc.XlsDoc().save(stream, biff)
    return stream.getvalue()


def xlsx_bytes(sheets: dict[str, Sheet] | None) -> bytes:
    """The same content as an .xlsx (openpyxl), for .xls/.xlsx comparisons."""
    import openpyxl

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    if not sheets:
        wb.create_sheet("Sheet1")
    else:
        for sheet_name, (header, rows) in sheets.items():
            ws = wb.create_sheet(sheet_name)
            if header:
                ws.append(header)
            for r, row in enumerate(rows, start=2):
                for c, value in enumerate(row, start=1):
                    if isinstance(value, Formula):
                        # openpyxl cannot store a cached result; write the value Excel would show.
                        ws.cell(row=r, column=c, value=value.value)
                    elif isinstance(value, dt.date):
                        cell = ws.cell(row=r, column=c, value=dt.datetime.combine(value, dt.time()))
                        cell.number_format = "YYYY-MM-DD"
                    elif value is not None:
                        cell = ws.cell(row=r, column=c, value=value)
                        if isinstance(value, str) and value.startswith("="):
                            # openpyxl stores "=..." text as a formula; keep it text, as in the .xls.
                            cell.data_type = "s"
    fixed = dt.datetime(2025, 1, 1)
    wb.properties.created = fixed
    wb.properties.modified = fixed
    stream = io.BytesIO()
    wb.save(stream)
    return _fixed_zip_times(stream.getvalue())


def _fixed_zip_times(data: bytes) -> bytes:
    """Rewrite a ZIP so its bytes are the same on every machine.

    Every entry gets a fixed timestamp, a fixed "made by" system (ZipInfo defaults to 0 on
    Windows and 3 elsewhere) and no compression (zlib builds can compress the same bytes
    differently). A fixture generated on Windows then matches one generated on Linux CI.
    """
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as dst:
        for info in src.infolist():
            entry = zipfile.ZipInfo(info.filename, date_time=(2025, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_STORED
            entry.create_system = 3
            content = src.read(info.filename)
            if info.filename == "docProps/core.xml":
                # openpyxl stamps "modified" with the time of saving.
                import re

                content = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2025-01-01T00:00:00Z", content)
            dst.writestr(entry, content)
    return out.getvalue()


def rows_sheet(n_rows: int, n_cols: int = 5, start: int = 0) -> Sheet:
    """A ledger-shaped sheet of ``n_rows`` data rows (plus header) and ``n_cols`` columns."""
    base = ["Entry ID", "Posting Date", "Account", "Description", "Debit", "Credit", "Posted By"]
    header = (base + [f"Extra {i}" for i in range(max(0, n_cols - len(base)))])[:n_cols]
    rows: list[list[object]] = []
    for i in range(start, start + n_rows):
        full: list[object] = [
            f"E{i:06d}",
            45000 + (i % 365),
            f"{1000 + i % 50:04d}",
            f"Line {i}",
            i % 997 + 0.5,
            0,
            "u1",
        ]
        full += [i % 101 for _ in range(max(0, n_cols - len(base)))]
        rows.append(full[:n_cols])
    return header, rows


def write_rows_xls(path: Path, n_rows: int, n_cols: int = 5) -> Path:
    """One sheet with ``n_rows`` data rows. Used at test time for over-limit files."""
    path.write_bytes(xls_bytes({"Sheet1": rows_sheet(n_rows, n_cols)}))
    return path


def write_sheets_xls(path: Path, rows_per_sheet: list[int], n_cols: int = 5) -> Path:
    """One sheet per entry of ``rows_per_sheet``, named ``Sheet1``..``SheetN``."""
    sheets = {f"Sheet{i + 1}": rows_sheet(n, n_cols, start=i * 10_000) for i, n in enumerate(rows_per_sheet)}
    path.write_bytes(xls_bytes(sheets))
    return path


def corrupt_bytes(case: str) -> bytes:
    good = xls_bytes(CASES["trial_balance"])
    if case == "corrupt_truncated":
        return good[: len(good) // 2]
    if case == "corrupt_no_workbook_stream":
        name = "Workbook".encode("utf-16-le")
        if good.count(name) != 1:
            raise ValueError("expected one Workbook directory entry")
        # Same length, so the OLE directory stays valid; only the stream name changes.
        return good.replace(name, "Wxrkbook".encode("utf-16-le"))
    if case == "corrupt_xlsx_renamed":
        return xlsx_bytes(CASES["trial_balance"])
    raise KeyError(case)


def committed_files() -> dict[str, bytes]:
    files = {f"{name}.xls": xls_bytes(sheets) for name, sheets in CASES.items()}
    files[f"{EMPTY_CASE}.xls"] = xls_bytes(None)
    for case in CORRUPT_CASES:
        files[f"{case}.xls"] = corrupt_bytes(case)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if a committed fixture is out of date")
    args = parser.parse_args(argv)
    stale = []
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in committed_files().items():
        path = FIXTURE_DIR / name
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                stale.append(name)
        else:
            path.write_bytes(data)
            print(f"wrote {path.relative_to(REPO)} ({len(data):,} bytes)")
    if stale:
        print("out of date: " + ", ".join(stale) + " — run python scripts/generate_xls_fixtures.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
