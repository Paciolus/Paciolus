"""Sprint 1112 (pre-launch order 44, 44B): an out-of-balance combined sheet counts like a single sheet."""

from __future__ import annotations

import io
from typing import Any

import httpx
import pytest
from openpyxl import Workbook

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming

COLUMNS = ["Account", "Debit", "Credit"]
ROWS = [
    ["Cash", 61234.17, 0],
    ["Accounts Receivable", 19876.43, 0],
    ["Accounts Payable", 0, 30987.11],
    ["Common Stock", 0, 49000.49],
    ["Sales Revenue", 0, 70123.29],
    ["Cost of Goods Sold", 70123.29, 0],
]
DIFFERENCE = 1123.0
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _book(**sheets: list[list[Any]]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in [COLUMNS, *rows]:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _entries(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [ab for ab in result["abnormal_balances"] if ab["anomaly_type"] == "tb_out_of_balance"]


def _combined(**sheets: list[list[Any]]) -> dict[str, Any]:
    return audit_trial_balance_multi_sheet(_book(**sheets), "tb.xlsx", list(sheets), materiality_threshold=500)


def test_the_combined_analysis_matches_the_single_sheet_one():
    """The same accounts on one sheet and combined with an empty-balance sheet: same row, counts and score."""
    single = audit_trial_balance_streaming(_book(One=ROWS), "tb.xlsx", materiality_threshold=500)
    combined = _combined(One=ROWS, Two=[["Petty Cash", 0, 0]])
    assert single["balanced"] is False and combined["balanced"] is False

    assert _entries(combined) == _entries(single)
    entry = combined["abnormal_balances"][0]
    assert (entry["amount"], entry["severity"], entry["materiality"]) == (DIFFERENCE, "high", "material")

    for key in ("material_count", "immaterial_count", "informational_count", "has_risk_alerts"):
        assert combined[key] == single[key], key
    for key in ("total_anomalies", "high_severity", "risk_score", "risk_tier", "risk_factors", "coverage_pct"):
        assert combined["risk_summary"][key] == single["risk_summary"][key], key
    assert combined["risk_summary"]["risk_factors"][0] == ("Trial balance out of balance by $1,123.00", 60)


def test_sheets_that_balance_only_together_add_nothing():
    """The check is on the combined total, not on each sheet."""
    result = _combined(One=[["Cash", 1234.56, 0]], Two=[["Common Stock", 0, 1234.56]])
    assert result["balanced"] is True
    assert _entries(result) == []
    assert all(points != 60 for _, points in result["risk_summary"]["risk_factors"])


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_the_response_carries_the_row():
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/audit/trial-balance",
            files={"file": ("tb.xlsx", _book(One=ROWS[:3], Two=ROWS[3:]), XLSX)},
            data={"force_resubmit": "true", "selected_sheets": '["One", "Two"]'},
        )
    assert response.status_code == 200, response.text[:500]
    assert response.json()["abnormal_balances"][0]["anomaly_type"] == "tb_out_of_balance"
