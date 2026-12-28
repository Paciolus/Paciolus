"""The exchange-rate upload reads at most the rate ceiling plus one row (pre-launch order 25, 27A).

The rate-table route used to read the whole file into a DataFrame and turn every row into a
dictionary before ``parse_rate_table`` refused a table over ``MAX_RATE_TABLE_ROWS``. A file of
several hundred thousand rows was built in memory in full before it was refused.
"""

from __future__ import annotations

import io
from datetime import date, timedelta

import httpx
import pandas as pd
import pytest

from currency_engine import MAX_RATE_TABLE_ROWS

HEADER = "effective_date,from_currency,to_currency,rate\n"


def _rate_csv(rows: int) -> bytes:
    start = date(1990, 1, 1)
    lines = [HEADER]
    lines.extend(f"{(start + timedelta(days=i)).isoformat()},EUR,USD,1.10\n" for i in range(rows))
    return "".join(lines).encode()


def _rate_xlsx(rows: int) -> bytes:
    import openpyxl

    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet("Rates")
    ws.append(["effective_date", "from_currency", "to_currency", "rate"])
    start = date(1990, 1, 1)
    for i in range(rows):
        ws.append([(start + timedelta(days=i)).isoformat(), "EUR", "USD", 1.1])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture
def rows_read(monkeypatch):
    """Records the row count of every DataFrame pandas reads from an upload."""
    seen: list[int] = []
    real_csv, real_excel = pd.read_csv, pd.read_excel

    def spy_csv(*args, **kwargs):
        df = real_csv(*args, **kwargs)
        seen.append(len(df))
        return df

    def spy_excel(*args, **kwargs):
        df = real_excel(*args, **kwargs)
        seen.append(len(df))
        return df

    monkeypatch.setattr(pd, "read_csv", spy_csv)
    monkeypatch.setattr(pd, "read_excel", spy_excel)
    return seen


async def _post(name: str, content: bytes, content_type: str) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(
            "/audit/currency-rates",
            files={"file": (name, io.BytesIO(content), content_type)},
            data={"presentation_currency": "USD"},
        )


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
class TestRateTableCeiling:
    async def test_a_table_at_the_ceiling_is_accepted(self, override_auth_verified) -> None:
        response = await _post("rates.csv", _rate_csv(MAX_RATE_TABLE_ROWS), "text/csv")
        assert response.status_code == 201, response.text[:300]
        assert response.json()["rate_count"] == MAX_RATE_TABLE_ROWS

    async def test_one_row_over_is_refused(self, override_auth_verified) -> None:
        response = await _post("rates.csv", _rate_csv(MAX_RATE_TABLE_ROWS + 1), "text/csv")
        assert response.status_code == 400
        assert f"exceeds maximum of {MAX_RATE_TABLE_ROWS:,} rows" in response.text

    async def test_a_very_large_csv_is_refused_after_ceiling_plus_one_rows(
        self, override_auth_verified, rows_read
    ) -> None:
        response = await _post("rates.csv", _rate_csv(300_000), "text/csv")
        assert response.status_code == 400
        assert f"exceeds maximum of {MAX_RATE_TABLE_ROWS:,} rows" in response.text
        assert rows_read, "the upload was not read through pandas"
        assert max(rows_read) <= MAX_RATE_TABLE_ROWS + 1

    async def test_a_large_workbook_is_refused_after_ceiling_plus_one_rows(
        self, override_auth_verified, rows_read
    ) -> None:
        response = await _post(
            "rates.xlsx",
            _rate_xlsx(MAX_RATE_TABLE_ROWS + 500),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        assert response.status_code == 400
        assert f"exceeds maximum of {MAX_RATE_TABLE_ROWS:,} rows" in response.text
        assert max(rows_read, default=0) <= MAX_RATE_TABLE_ROWS + 1

    async def test_the_read_holds_a_parse_slot(self, override_auth_verified, monkeypatch) -> None:
        from shared import parse_concurrency

        held: list[int] = []
        real_csv = pd.read_csv

        def spy_csv(*args, **kwargs):
            held.append(getattr(parse_concurrency._held, "depth", 0))
            return real_csv(*args, **kwargs)

        monkeypatch.setattr(pd, "read_csv", spy_csv)
        response = await _post("rates.csv", _rate_csv(3), "text/csv")
        assert response.status_code == 201, response.text[:300]
        assert held and all(depth >= 1 for depth in held)
