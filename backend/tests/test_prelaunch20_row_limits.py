"""Row limits per tool, enforced before the expensive work (pre-launch order 20, 13A-13C).

One source (``shared/row_limits.py``), served by ``GET /upload/capabilities``. A file over
its tool's limit is refused from a bounded row count, before its rows become dictionaries
(ledger tools) or reach the streaming auditor (trial balance), with one message that states
the limit. The preflight uses the trial-balance limit and refuses the same file with the
same message as the trial-balance analysis.

Most tests make the limit small (``monkeypatch.setitem`` on ``MAX_ROWS_BY_TOOL``) so the
files stay small; the CSV tests at the real limits read 25,000 to 50,001 rows.
"""

from __future__ import annotations

import io

import httpx
import pandas as pd
import pytest
from fastapi import HTTPException
from openpyxl import Workbook

import shared.row_limits as rl
from shared.upload_pipeline import parse_uploaded_file

LEDGER_TOOL = "revenue_testing"  # a ledger tool at the default limit
LEDGER_HEADER = ["Date", "Account", "Description", "Amount"]
TB_HEADER = ["Account Number", "Account Name", "Debit", "Credit"]


def ledger_rows(n: int) -> list[list[object]]:
    return [[f"2026-01-{i % 28 + 1:02d}", f"{4000 + i % 20}", f"Sale {i}", f"{100 + i}.25"] for i in range(n)]


def tb_rows(n: int) -> list[list[object]]:
    """``n`` trial-balance rows that balance when ``n`` is even."""
    return [
        [f"{10000 + i}", f"Account {i}", "100.00", "0.00"]
        if i % 2 == 0
        else [f"{10000 + i}", f"Account {i}", "0.00", "100.00"]
        for i in range(n)
    ]


def as_csv(header: list[str], rows: list[list[object]]) -> bytes:
    return ("\n".join([",".join(header), *(",".join(str(c) for c in r) for r in rows)]) + "\n").encode()


def as_xlsx(header: list[str], rows: list[list[object]], *, sized: bool = True) -> bytes:
    """A workbook; ``sized=False`` drops the recorded dimension, so only the bounded read can count."""
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    if sized:
        return data
    import re
    import zipfile

    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            body = src.read(item.filename)
            if item.filename.startswith("xl/worksheets/sheet"):
                body = re.sub(rb"<dimension [^>]*/>", b"", body)
            dst.writestr(item, body)
    return out.getvalue()


def make(fmt: str, header: list[str], rows: list[list[object]]) -> tuple[bytes, str]:
    if fmt == "csv":
        return as_csv(header, rows), "upload.csv"
    if fmt == "xlsx":
        return as_xlsx(header, rows), "upload.xlsx"
    return as_xlsx(header, rows, sized=False), "upload.xlsx"


@pytest.fixture
def no_row_dicts(monkeypatch):
    """Fail if a parsed DataFrame's rows are turned into dictionaries."""

    def _fail(*_args, **_kwargs):
        raise AssertionError("rows became dictionaries before the row limit was checked")

    monkeypatch.setattr(pd.DataFrame, "to_dict", _fail)


@pytest.fixture
def auditor_never_runs(monkeypatch):
    """Fail if any trial-balance row reaches the streaming auditor."""
    from audit_engine import StreamingAuditor

    def _fail(*_args, **_kwargs):
        raise AssertionError("rows were processed before the row limit was checked")

    monkeypatch.setattr(StreamingAuditor, "process_chunk", _fail)


# ─────────────────────────────────────────────────────────────────────
# 13A: one source
# ─────────────────────────────────────────────────────────────────────


class TestOneSource:
    def test_the_approved_limits(self):
        assert rl.DEFAULT_MAX_ROWS == 25_000
        assert {t: rl.max_rows_for(t) for t in rl.UPLOAD_TOOLS} == {
            "trial_balance": 50_000,
            "journal_entry_testing": 50_000,
            "ap_testing": 150_000,
            "payroll_testing": 150_000,
            "revenue_testing": 25_000,
            "ar_aging": 25_000,
            "fixed_asset_testing": 25_000,
            "inventory_testing": 25_000,
            "bank_reconciliation": 75_000,
            "three_way_match": 25_000,
            "statistical_sampling": 25_000,
        }

    def test_every_limit_is_under_the_order_17_rebuild_threshold(self):
        # Order 17's deferred 14D server rebuild is needed only above 250,000 rows.
        assert max(rl.max_rows_for(t) for t in rl.UPLOAD_TOOLS) < 250_000

    def test_an_unknown_tool_has_no_limit_rather_than_the_default(self):
        with pytest.raises(ValueError):
            rl.max_rows_for("journal_entries")  # a typo must not silently get 25,000

    def test_upload_tools_are_registered_tools(self):
        from tools_registry import TOOLS_BY_SLUG

        assert set(rl.UPLOAD_TOOLS) <= set(TOOLS_BY_SLUG)

    def test_the_old_constants_are_gone(self):
        import security_utils
        import shared.upload_pipeline as up

        for name in ("MAX_ROW_COUNT", "TB_MAX_ROW_COUNT"):
            assert not hasattr(up, name), name
            assert not hasattr(security_utils, name), name

    def test_every_route_parse_names_its_tool(self):
        """Every production call of the ledger parser passes ``tool=``, so no route falls back
        to the default limit or the tool-less message."""
        import ast
        from pathlib import Path

        backend = Path(__file__).resolve().parents[1]
        names = {"parse_uploaded_file", "parse_uploaded_file_by_format"}
        calls, missing = 0, []
        import subprocess

        tracked = subprocess.run(
            ["git", "ls-files", "*.py"], cwd=backend, capture_output=True, text=True, check=True
        ).stdout.split()
        for rel in tracked:
            if rel.startswith(("tests/", "scripts/", "migrations/")) or rel == "shared/upload_pipeline.py":
                continue
            for node in ast.walk(ast.parse((backend / rel).read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
                if name in names:
                    calls += 1
                    if not any(k.arg == "tool" for k in node.keywords):
                        missing.append(f"{rel}:{node.lineno}")
        assert calls >= 15  # the walk found the routes' calls
        assert not missing, missing


# ─────────────────────────────────────────────────────────────────────
# 13C: a ledger tool, CSV and XLSX — at the limit accepted, one over refused
# ─────────────────────────────────────────────────────────────────────


class TestLedgerTool:
    LIMIT = 40

    @pytest.fixture(autouse=True)
    def _small_limit(self, monkeypatch):
        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, LEDGER_TOOL, self.LIMIT)

    @pytest.mark.parametrize("fmt", ["csv", "xlsx", "xlsx-unsized"])
    def test_at_the_limit_is_accepted(self, fmt):
        data, name = make(fmt, LEDGER_HEADER, ledger_rows(self.LIMIT))
        columns, rows = parse_uploaded_file(data, name, tool=LEDGER_TOOL)
        assert columns == LEDGER_HEADER
        assert len(rows) == self.LIMIT

    @pytest.mark.parametrize("fmt", ["csv", "xlsx", "xlsx-unsized"])
    def test_one_row_over_is_refused_before_rows_become_dictionaries(self, fmt, no_row_dicts):
        data, name = make(fmt, LEDGER_HEADER, ledger_rows(self.LIMIT + 1))
        with pytest.raises(HTTPException) as exc:
            parse_uploaded_file(data, name, tool=LEDGER_TOOL)
        assert exc.value.status_code == 400
        assert exc.value.detail == (
            "The file has more than 40 rows, the limit for Revenue Testing. "
            "Please split the file into smaller files or export a shorter period."
        )

    @pytest.mark.parametrize("fmt", ["csv", "xlsx-unsized"])
    def test_the_read_stops_one_row_past_the_limit(self, fmt, monkeypatch):
        """A file far over the limit is never read in full."""
        import shared.upload_pipeline as up

        seen: list[int] = []
        real = up._refuse_rows_past_limit

        def spy(df, max_rows, tool=None):
            seen.append(len(df))
            return real(df, max_rows, tool)

        monkeypatch.setattr(up, "_refuse_rows_past_limit", spy)
        data, name = make(fmt, LEDGER_HEADER, ledger_rows(self.LIMIT * 10))
        with pytest.raises(HTTPException):
            parse_uploaded_file(data, name, tool=LEDGER_TOOL)
        assert seen == [self.LIMIT + 1]

    def test_every_format_gives_the_same_message(self):
        details = set()
        for fmt in ("csv", "xlsx", "xlsx-unsized"):
            data, name = make(fmt, LEDGER_HEADER, ledger_rows(self.LIMIT + 1))
            with pytest.raises(HTTPException) as exc:
                parse_uploaded_file(data, name, tool=LEDGER_TOOL)
            details.add(exc.value.detail)
        assert len(details) == 1

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    @pytest.mark.parametrize(("rows", "status"), [(40, 200), (41, 400)])
    async def test_route(self, override_auth_verified, monkeypatch, rows, status):
        from main import app

        engine_calls: list[int] = []
        import routes.revenue_testing as route

        real = route.run_revenue_testing

        def spy(*args, **kwargs):
            engine_calls.append(1)
            return real(*args, **kwargs)

        monkeypatch.setattr(route, "run_revenue_testing", spy)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/audit/revenue-testing",
                files={"file": ("rev.csv", as_csv(LEDGER_HEADER, ledger_rows(rows)), "text/csv")},
            )
        if status == 400:
            assert response.status_code == 400, response.text
            assert "more than 40 rows, the limit for Revenue Testing" in response.text
            assert engine_calls == []
        else:
            assert "rows, the limit" not in response.text, response.text
            assert engine_calls == [1]  # the file at the limit reached the engine


# ─────────────────────────────────────────────────────────────────────
# 13B/13C: the trial balance, CSV and XLSX
# ─────────────────────────────────────────────────────────────────────


class TestTrialBalance:
    LIMIT = 30

    @pytest.fixture(autouse=True)
    def _small_limit(self, monkeypatch):
        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, self.LIMIT)

    @pytest.mark.parametrize("fmt", ["csv", "xlsx", "xlsx-unsized"])
    def test_at_the_limit_is_accepted(self, fmt):
        from audit.pipeline import audit_trial_balance_streaming

        data, name = make(fmt, TB_HEADER, tb_rows(self.LIMIT))
        result = audit_trial_balance_streaming(file_bytes=data, filename=name, materiality_threshold=100.0)
        assert result.get("analysis_failed") is not True
        assert result["row_count"] == self.LIMIT

    @pytest.mark.parametrize("fmt", ["csv", "xlsx", "xlsx-unsized"])
    def test_one_row_over_is_refused_before_any_row_is_processed(self, fmt, auditor_never_runs):
        from audit.pipeline import audit_trial_balance_streaming

        data, name = make(fmt, TB_HEADER, tb_rows(self.LIMIT + 1))
        with pytest.raises(HTTPException) as exc:
            audit_trial_balance_streaming(file_bytes=data, filename=name, materiality_threshold=100.0)
        assert exc.value.status_code == 400
        assert exc.value.detail == rl.row_limit_message(self.LIMIT, rl.TRIAL_BALANCE)
        assert exc.value.detail.startswith("The file has more than 30 rows, the limit for a trial balance.")

    def test_multi_sheet_over_together_is_refused_before_the_second_sheet_is_processed(self, monkeypatch):
        from audit.pipeline import audit_trial_balance_multi_sheet
        from audit_engine import StreamingAuditor

        wb = Workbook()
        first = wb.active
        first.title = "Jan"
        second = wb.create_sheet("Feb")
        for ws, n in ((first, 20), (second, 12)):
            ws.append(TB_HEADER)
            for r in tb_rows(n):
                ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)

        processed: list[int] = []
        real = StreamingAuditor.process_chunk

        def spy(self, chunk, rows_processed):
            processed.append(len(chunk))
            return real(self, chunk, rows_processed)

        monkeypatch.setattr(StreamingAuditor, "process_chunk", spy)
        with pytest.raises(HTTPException) as exc:
            audit_trial_balance_multi_sheet(buf.getvalue(), "tb.xlsx", ["Jan", "Feb"])
        assert exc.value.detail == rl.row_limit_message(self.LIMIT, rl.TRIAL_BALANCE)
        assert sum(processed) == 20  # Jan only; Feb's rows were counted, never processed

    @pytest.mark.parametrize("fmt", ["csv", "xlsx"])
    def test_the_preflight_parse_and_the_audit_refuse_the_same_file_alike(self, fmt):
        from audit.pipeline import audit_trial_balance_streaming

        data, name = make(fmt, TB_HEADER, tb_rows(self.LIMIT + 1))
        with pytest.raises(HTTPException) as preflight:
            parse_uploaded_file(data, name, tool=rl.TRIAL_BALANCE)
        with pytest.raises(HTTPException) as audit:
            audit_trial_balance_streaming(file_bytes=data, filename=name, materiality_threshold=100.0)
        assert preflight.value.status_code == audit.value.status_code == 400
        assert preflight.value.detail == audit.value.detail

    @pytest.mark.parametrize("fmt", ["csv", "xlsx"])
    def test_the_preflight_accepts_the_file_the_audit_accepts(self, fmt):
        data, name = make(fmt, TB_HEADER, tb_rows(self.LIMIT))
        _, rows = parse_uploaded_file(data, name, tool=rl.TRIAL_BALANCE)
        assert len(rows) == self.LIMIT

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    async def test_preflight_and_trial_balance_routes_refuse_the_same_file_with_the_same_message(
        self, override_auth_verified
    ):
        from main import app

        data = as_csv(TB_HEADER, tb_rows(self.LIMIT + 1))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            preflight = await client.post("/audit/preflight", files={"file": ("tb.csv", data, "text/csv")})
            audit = await client.post(
                "/audit/trial-balance",
                files={"file": ("tb.csv", data, "text/csv")},
                data={"force_resubmit": "true"},
            )
        assert preflight.status_code == audit.status_code == 400, (preflight.text, audit.text)
        expected = rl.row_limit_message(self.LIMIT, rl.TRIAL_BALANCE)
        assert preflight.json()["detail"] == audit.json()["detail"] == expected

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    @pytest.mark.parametrize(
        "path", ["/audit/population-profile", "/audit/expense-category-analytics", "/audit/accrual-completeness"]
    )
    async def test_the_other_trial_balance_analyses_use_the_trial_balance_limit(self, override_auth_verified, path):
        from main import app

        data = as_csv(TB_HEADER, tb_rows(self.LIMIT + 1))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(path, files={"file": ("tb.csv", data, "text/csv")})
        assert response.status_code == 400, response.text
        assert response.json()["detail"] == rl.row_limit_message(self.LIMIT, rl.TRIAL_BALANCE)


# ─────────────────────────────────────────────────────────────────────
# The real limits (CSV; fast enough to run every time)
# ─────────────────────────────────────────────────────────────────────


class TestRealLimits:
    def test_ledger_default_limit(self):
        limit = rl.max_rows_for(LEDGER_TOOL)
        _, rows = parse_uploaded_file(as_csv(LEDGER_HEADER, ledger_rows(limit)), "at.csv", tool=LEDGER_TOOL)
        assert len(rows) == limit
        with pytest.raises(HTTPException) as exc:
            parse_uploaded_file(as_csv(LEDGER_HEADER, ledger_rows(limit + 1)), "over.csv", tool=LEDGER_TOOL)
        assert "more than 25,000 rows, the limit for Revenue Testing" in exc.value.detail

    def test_trial_balance_limit_is_read_bounded(self):
        from security_utils import process_tb_chunked

        limit = rl.max_rows_for(rl.TRIAL_BALANCE)
        total = sum(len(chunk) for chunk, _ in process_tb_chunked(as_csv(TB_HEADER, tb_rows(limit)), "tb.csv"))
        assert total == limit
        with pytest.raises(HTTPException) as exc:
            list(process_tb_chunked(as_csv(TB_HEADER, tb_rows(limit + 1)), "tb.csv"))
        assert exc.value.detail.startswith("The file has more than 50,000 rows, the limit for a trial balance.")


# ─────────────────────────────────────────────────────────────────────
# 13A/13B: the capabilities endpoint serves the limits
# ─────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_capabilities_endpoint_returns_the_new_limits():
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        body = (await client.get("/upload/capabilities")).json()
    assert body["default_max_rows"] == 25_000
    assert body["trial_balance_max_rows"] == 50_000
    assert "max_rows" not in body  # the old single 500,000 limit
    by_tool = {r["tool"]: r for r in body["row_limits"]}
    assert by_tool["trial_balance"] == {
        "tool": "trial_balance",
        "label": "Trial Balance Diagnostics",
        "max_rows": 50_000,
        "scope": "across the selected sheets",
    }
    assert by_tool["journal_entry_testing"]["max_rows"] == 50_000
    assert by_tool["ap_testing"]["max_rows"] == 150_000
    assert by_tool["payroll_testing"]["max_rows"] == 150_000
    assert by_tool["bank_reconciliation"] == {
        "tool": "bank_reconciliation",
        "label": "Bank Reconciliation",
        "max_rows": 75_000,
        "scope": "per file",
    }
    assert by_tool["three_way_match"]["max_rows"] == 25_000
    assert by_tool["revenue_testing"]["max_rows"] == 25_000
