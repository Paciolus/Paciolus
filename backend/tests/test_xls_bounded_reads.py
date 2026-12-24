"""An oversized .xls is refused from its sheet dimensions, before its rows are built.

Pre-launch order 24, Sprint 1024 (11B). The ledger upload uses the row-limit message
(``row_limits.row_limit_message``, one for every format since pre-launch order 20); the trial
balance uses ``enforce_tb_row_cap``'s message, counted across every selected sheet. Limits are
made small here (``max_rows`` passed in, or the trial-balance limit patched in
``row_limits.MAX_ROWS_BY_TOOL``) so the files stay small, as order 3's tests do.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException

import shared.row_limits as rl
import shared.upload_pipeline as up
from shared import xls_reader
from tests.test_xls_fixtures import load_generator

GEN = load_generator()

TB_HEADER = ["Account Number", "Account Name", "Debit", "Credit"]


def tb_rows(n: int) -> list[list[object]]:
    """``n`` trial-balance rows that balance when ``n`` is even."""
    rows: list[list[object]] = []
    for i in range(n):
        code = f"{1000 + i:04d}"
        rows.append([code, f"Account {i}", 100.0, 0] if i % 2 == 0 else [code, f"Account {i}", 0, 100.0])
    return rows


def tb_xls(sheets: dict[str, int]) -> bytes:
    return GEN.xls_bytes({name: (TB_HEADER, tb_rows(n)) for name, n in sheets.items()})


@pytest.fixture
def rows_never_read(monkeypatch):
    """Fail the test if any .xls rows are turned into a DataFrame."""

    def _fail(*_args, **_kwargs):
        raise AssertionError("rows were read before the row limit was checked")

    from pandas.io.excel._xlrd import XlrdReader

    monkeypatch.setattr(xls_reader, "read_sheet", _fail)
    # The lowest level too: pandas' xlrd reader turning sheet cells into row lists.
    monkeypatch.setattr(XlrdReader, "get_sheet_data", _fail)


# ─────────────────────────────────────────────────────────────────────
# Ledger uploads (parse_uploaded_file; every ledger tool route uses it)
# ─────────────────────────────────────────────────────────────────────


class TestLedgerUpload:
    def test_at_the_limit_is_accepted(self, tmp_path: Path) -> None:
        data = GEN.write_rows_xls(tmp_path / "at.xls", 25).read_bytes()
        columns, rows = up.parse_uploaded_file(data, "at.xls", max_rows=25)
        assert len(rows) == 25
        assert columns[0] == "Entry ID"

    def test_one_row_over_is_refused_before_rows_are_read(self, tmp_path: Path, rows_never_read) -> None:
        data = GEN.write_rows_xls(tmp_path / "over.xls", 26).read_bytes()
        with pytest.raises(HTTPException) as exc:
            up.parse_uploaded_file(data, "over.xls", max_rows=25)
        assert exc.value.status_code == 400
        assert exc.value.detail == (
            "The file has more than 25 rows, the maximum. Please reduce the file size or split into smaller files."
        )

    def test_same_message_as_xlsx(self, tmp_path: Path) -> None:
        sheet = {"Sheet1": GEN.rows_sheet(26)}
        details = []
        for name, data in (("over.xls", GEN.xls_bytes(sheet)), ("over.xlsx", GEN.xlsx_bytes(sheet))):
            with pytest.raises(HTTPException) as exc:
                up.parse_uploaded_file(data, name, max_rows=25)
            details.append((exc.value.status_code, exc.value.detail))
        assert details[0] == details[1]

    def test_read_asks_for_at_most_limit_plus_one_rows(self, tmp_path: Path, monkeypatch) -> None:
        data = GEN.write_rows_xls(tmp_path / "at.xls", 25).read_bytes()
        seen = {}
        real = xls_reader.read_sheet

        def spy(book, sheet=0, *, nrows=None, dtype=None):
            seen["nrows"] = nrows
            return real(book, sheet, nrows=nrows, dtype=dtype)

        monkeypatch.setattr(xls_reader, "read_sheet", spy)
        up.parse_uploaded_file(data, "at.xls", max_rows=25)
        assert seen["nrows"] == 26


# ─────────────────────────────────────────────────────────────────────
# Trial balance (single sheet and multi-sheet)
# ─────────────────────────────────────────────────────────────────────


class TestTrialBalance:
    def test_single_sheet_at_the_limit_is_read(self, monkeypatch) -> None:
        from security_utils import process_tb_chunked

        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 20)
        chunks = list(process_tb_chunked(tb_xls({"TB": 20}), "tb.xls", 8))
        assert sum(len(c) for c, _ in chunks) == 20

    def test_single_sheet_one_over_is_refused_before_rows_are_read(self, monkeypatch, rows_never_read) -> None:
        from security_utils import process_tb_chunked

        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 20)
        with pytest.raises(HTTPException) as exc:
            list(process_tb_chunked(tb_xls({"TB": 21}), "tb.xls", 8))
        assert exc.value.status_code == 400
        assert exc.value.detail.startswith("The file has more than 20 rows, the limit for a trial balance.")

    def test_selected_sheets_over_together_are_refused_before_rows_are_read(self, monkeypatch, rows_never_read) -> None:
        from audit.pipeline import audit_trial_balance_multi_sheet

        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 20)
        data = tb_xls({"Jan": 12, "Feb": 10, "Notes": 50})
        with pytest.raises(HTTPException) as exc:
            audit_trial_balance_multi_sheet(data, "tb.xls", ["Jan", "Feb"])
        assert exc.value.status_code == 400
        assert exc.value.detail.startswith("The file has more than 20 rows, the limit for a trial balance.")

    def test_selected_sheets_within_the_limit_read_only_those_sheets(self, monkeypatch) -> None:
        from audit.pipeline import audit_trial_balance_multi_sheet

        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 20)
        read: list[tuple[str | int, int | None]] = []
        real = xls_reader.read_sheet

        def spy(book, sheet=0, *, nrows=None, dtype=None):
            read.append((sheet, nrows))
            return real(book, sheet, nrows=nrows, dtype=dtype)

        monkeypatch.setattr(xls_reader, "read_sheet", spy)
        # "Notes" alone is over the limit; it is not selected, so it is neither counted nor read.
        result = audit_trial_balance_multi_sheet(tb_xls({"Jan": 10, "Feb": 10, "Notes": 50}), "tb.xls", ["Jan", "Feb"])
        # Pre-launch order 20: each sheet is read with at most the rows the limit has left + 1.
        assert read == [("Jan", 21), ("Feb", 11)]
        assert result["row_count"] == 20

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    @pytest.mark.parametrize(
        ("sheets", "selected", "status"),
        [
            ({"TB": 20}, None, 200),
            ({"TB": 21}, None, 400),
            ({"Jan": 10, "Feb": 10}, ["Jan", "Feb"], 200),
            ({"Jan": 12, "Feb": 10}, ["Jan", "Feb"], 400),
        ],
    )
    async def test_route(self, override_auth_verified, monkeypatch, sheets, selected, status) -> None:
        from main import app

        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 20)
        data = {"force_resubmit": "true"}
        if selected:
            data["selected_sheets"] = json.dumps(selected)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/audit/trial-balance",
                files={"file": ("tb.xls", tb_xls(sheets), "application/vnd.ms-excel")},
                data=data,
            )
        assert response.status_code == status, response.text
        if status == 400:
            assert "The file has more than 20 rows, the limit for a trial balance." in response.text
        else:
            assert response.json()["row_count"] == sum(sheets.values())


# ─────────────────────────────────────────────────────────────────────
# Workbook inspection reads dimensions, not rows
# ─────────────────────────────────────────────────────────────────────


class TestInspection:
    def test_inspection_builds_no_dataframe(self, rows_never_read) -> None:
        from workbook_inspector import inspect_workbook

        info = inspect_workbook(tb_xls({"Jan": 12, "Feb": 10, "Notes": 50}), "tb.xls")
        assert [(s.name, s.row_count) for s in info.sheets] == [("Jan", 12), ("Feb", 10), ("Notes", 50)]
        assert info.total_rows == 72
