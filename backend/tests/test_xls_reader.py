"""Legacy Excel (.xls) uploads have an installed, pinned reader, named explicitly everywhere.

Pre-launch order 24. Sprint 1023 (11A): before it, no .xls reader was listed in
requirements.txt, so every .xls upload answered 500 on every route. The fixtures are
genuine BIFF8 workbooks from ``scripts/generate_xls_fixtures.py``.
"""

from __future__ import annotations

import ast
import datetime as dt
import io
import re
import subprocess
from pathlib import Path

import httpx
import pytest

from tests.test_xls_fixtures import FIXTURES, load_generator

BACKEND = Path(__file__).resolve().parents[1]
GEN = load_generator()


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


# ─────────────────────────────────────────────────────────────────────
# The reader is a pinned runtime requirement
# ─────────────────────────────────────────────────────────────────────


class TestRequirement:
    def test_reader_is_pinned_exactly_in_requirements(self) -> None:
        text = (BACKEND / "requirements.txt").read_text(encoding="utf-8")
        lines = [ln.strip() for ln in text.splitlines() if re.match(r"^\s*xlrd\b", ln, re.IGNORECASE)]
        assert len(lines) == 1, lines
        assert re.fullmatch(r"xlrd==\d+\.\d+\.\d+", lines[0]), lines[0]

    def test_installed_reader_matches_the_pin(self) -> None:
        import xlrd

        text = (BACKEND / "requirements.txt").read_text(encoding="utf-8")
        pin = re.search(r"^xlrd==(\S+)", text, re.MULTILINE)
        assert pin and xlrd.__version__ == pin.group(1)

    def test_engine_constant(self) -> None:
        from shared.xls_reader import XLS_ENGINE

        assert XLS_ENGINE == "xlrd"


# ─────────────────────────────────────────────────────────────────────
# No application read relies on pandas' automatic engine choice
# ─────────────────────────────────────────────────────────────────────


def _application_modules() -> list[str]:
    tracked = subprocess.run(
        ["git", "ls-files", "*.py"], cwd=BACKEND, capture_output=True, text=True, check=True
    ).stdout.split()
    return [rel for rel in tracked if not rel.startswith(("tests/", "migrations/"))]


def _excel_calls(tree: ast.AST) -> list[ast.Call]:
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in ("read_excel", "ExcelFile") and isinstance(node.func.value, ast.Name):
                if node.func.value.id in ("pd", "pandas"):
                    calls.append(node)
    return calls


class TestExplicitEngine:
    def test_every_pandas_excel_read_names_its_engine(self) -> None:
        missing = []
        for rel in _application_modules():
            tree = ast.parse((BACKEND / rel).read_text(encoding="utf-8"), filename=rel)
            for call in _excel_calls(tree):
                if not any(kw.arg == "engine" for kw in call.keywords):
                    missing.append(f"{rel}:{call.lineno}")
        assert missing == [], "pandas Excel reads without engine=: " + ", ".join(missing)

    def test_guard_sees_the_known_read_sites(self) -> None:
        # If the scan stopped matching, the test above would pass vacuously.
        sites = set()
        for rel in _application_modules():
            tree = ast.parse((BACKEND / rel).read_text(encoding="utf-8"), filename=rel)
            if _excel_calls(tree):
                sites.add(rel)
        assert {"security_utils.py", "routes/currency.py", "shared/xls_reader.py"} <= sites

    def test_xlrd_is_opened_only_by_the_reader_module(self) -> None:
        offenders = []
        for rel in _application_modules():
            if rel == "shared/xls_reader.py":
                continue
            tree = ast.parse((BACKEND / rel).read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "xlrd" for a in node.names):
                    offenders.append(rel)
                elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "xlrd":
                    offenders.append(rel)
        assert offenders == []

    @pytest.mark.parametrize(
        ("filename", "data", "expected"),
        [
            ("tb.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 8, "xlrd"),
            ("upload", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 8, "xlrd"),
            ("tb.xlsx", b"PK\x03\x04" + b"\x00" * 8, None),
        ],
    )
    def test_engine_for_a_workbook(self, filename: str, data: bytes, expected: str | None) -> None:
        from security_utils import excel_engine_for

        assert excel_engine_for(data, filename) == expected


# ─────────────────────────────────────────────────────────────────────
# A real .xls is read on every path
# ─────────────────────────────────────────────────────────────────────

_TB_CODES = ["0100", "0110", "0150", "0200", "0210", "0300", "0400", "0450", "0500", "0600", "0700", "0710"]


class TestEveryPathReadsARealXls:
    def test_generator_output_parses_to_its_content(self, tmp_path: Path) -> None:
        """Re-run the generator into tmp_path and read every case back (11C)."""
        from shared import xls_reader

        for name, sheets in GEN.CASES.items():
            path = tmp_path / f"{name}.xls"
            path.write_bytes(GEN.xls_bytes(sheets))
            book = xls_reader.open_book(path.read_bytes())
            try:
                assert xls_reader.sheet_names(book) == list(sheets)
                for sheet_name, (header, rows) in sheets.items():
                    df = xls_reader.read_sheet(book, sheet_name, dtype=object)
                    assert list(df.columns) == header
                    assert len(df) == len(rows)
                    for got, want in zip(df.itertuples(index=False), rows, strict=True):
                        for g, w in zip(got, want, strict=True):
                            if isinstance(w, GEN.Formula):
                                assert g == w.value  # the cached value, never re-evaluated
                            elif isinstance(w, dt.date):
                                assert g == dt.datetime.combine(w, dt.time())
                            else:
                                assert g == w
            finally:
                book.release_resources()

    def test_upload_pipeline(self) -> None:
        from shared.upload_pipeline import parse_uploaded_file

        columns, rows = parse_uploaded_file(fixture("trial_balance.xls"), "tb.xls")
        assert columns == ["Account Number", "Account Name", "Debit", "Credit", "Period End"]
        assert len(rows) == 12
        assert rows[0]["Account Name"] == "Cash - Operating"

    def test_workbook_inspector(self) -> None:
        from workbook_inspector import inspect_workbook

        info = inspect_workbook(fixture("multi_sheet.xls"), "multi.xls")
        assert info.format == "xls"
        assert [(s.name, s.row_count, s.column_count) for s in info.sheets] == [
            ("January", 4, 5),
            ("February", 3, 5),
            ("Summary", 2, 2),
        ]

    def test_trial_balance_chunked_read(self) -> None:
        from security_utils import process_tb_chunked

        chunks = list(process_tb_chunked(fixture("trial_balance.xls"), "tb.xls", 5))
        codes = [code for chunk, _ in chunks for code in chunk["Account Number"]]
        assert codes == _TB_CODES

    def test_multi_sheet_chunked_read(self) -> None:
        from security_utils import read_excel_multi_sheet_chunked

        seen = [
            (sheet, len(chunk))
            for chunk, _, sheet in read_excel_multi_sheet_chunked(fixture("multi_sheet.xls"), ["January", "February"])
        ]
        assert seen == [("January", 4), ("February", 3)]

    def test_in_memory_reads(self) -> None:
        from security_utils import process_tb_in_memory, read_excel_secure

        assert list(process_tb_in_memory(fixture("trial_balance.xls"), "tb.xls")["Account Number"]) == _TB_CODES
        assert len(read_excel_secure(fixture("trial_balance.xls"), dtype=str)) == 12

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    async def test_currency_rate_table_route(self, override_auth_verified) -> None:
        from main import app

        content = GEN.xls_bytes(
            {
                "Rates": (
                    ["effective_date", "from_currency", "to_currency", "rate"],
                    [["2025-12-31", "EUR", "USD", 1.1], ["2025-12-31", "GBP", "USD", 1.27]],
                )
            }
        )
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/audit/currency-rates",
                files={"file": ("rates.xls", io.BytesIO(content), "application/vnd.ms-excel")},
                data={"presentation_currency": "USD"},
            )
        assert response.status_code == 201, response.text
        assert response.json()["rate_count"] == 2


class TestNoUnknownExcelBranch:
    """Pre-launch order 24, Sprint 1026 (11E): names ending .xlsx/.xls resolve by extension."""

    @pytest.mark.parametrize("name", ["upload.xls", "UPLOAD.XLS", "upload.xlsx", "Upload.XlsX"])
    @pytest.mark.parametrize("content", [b"", b"not a workbook", b"\x00" * 16, b"%PDF-1.4"])
    def test_excel_names_never_detect_as_unknown(self, name: str, content: bytes) -> None:
        from shared.file_formats import FileFormat, detect_format

        detected = detect_format(filename=name, file_bytes=content)
        assert detected.format in (FileFormat.XLS, FileFormat.XLSX)
        assert detected.source == "extension"

    def test_a_missing_reader_is_logged(self, monkeypatch, caplog) -> None:
        import sys

        from shared import xls_reader

        monkeypatch.setitem(sys.modules, "xlrd", None)
        with pytest.raises(ImportError):
            xls_reader.open_book(fixture("trial_balance.xls"))
        assert "The .xls reader could not be imported" in caplog.text
