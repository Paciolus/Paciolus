"""Sprint 944: multi-sheet files report duplicate account numbers (Sprint 937 follow-up).

Sprint 937 (evaluation P2-12) analyses one account number used for different names as separate
accounts ("1000 (2)") and reports it in ``data_quality`` — for single-sheet files only. A
multi-sheet audit consolidates its sheets on the account key, so:

- one number with one name on several sheets is the same account, aggregated — not reported;
- one number with different names, on one sheet or across sheets, is reported with the sheets
  each name came from, and each name stays its own account (before, "1000 Cash" on one sheet and
  "1000 Rent Expense" on another were summed into one account named after the last sheet).
"""

from __future__ import annotations

import io
import json
import logging

import httpx
import pypdf
import pytest
from openpyxl import Workbook

from audit.pipeline import audit_trial_balance_multi_sheet
from export.serializers.pdf import serialize_audit_pdf
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.schemas import AuditResultInput

_HEADER = ["Account Number", "Account Name", "Debit", "Credit"]


def _xlsx(sheets: dict[str, list[list]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        for row in rows:
            ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _api(sheets: dict[str, list[list]]) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_multi_sheet(_xlsx(sheets), "tb.xlsx", list(sheets), materiality_threshold=1000.0)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


def _accounts(api: dict, prefix: str) -> dict[str, dict]:
    return {a["account"]: a for a in api["all_accounts"] if a["account"].startswith(prefix)}


def _pdf_text(api: dict) -> str:
    pdf = serialize_audit_pdf(AuditResultInput.model_validate({**api, "filename": "tb.xlsx"}))
    text = " ".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(pdf)).pages)
    return " ".join(text.split())


_SAME_NAME = {
    "Entity A": [_HEADER, [1000, "Cash", 30000, None], [3000, "Common Stock", None, 30000]],
    "Entity B": [_HEADER, [1000, "cash ", 20000, None], [3000, "Common Stock", None, 20000]],
}

_ACROSS = {
    "Entity A": [_HEADER, [1000, "Cash", 30000, None], [3000, "Common Stock", None, 30000]],
    "Entity B": [_HEADER, [1000, "Rent Expense", 12000, None], [3000, "Common Stock", None, 12000]],
}

_WITHIN = {
    "Entity A": [
        _HEADER,
        [1000, "Cash - Operating", 30000, None],
        [1000, "Petty Cash Fund", 20000, None],
        [3000, "Common Stock", None, 50000],
    ],
    "Entity B": [_HEADER, [1000, "Cash - Operating", 5000, None], [3000, "Common Stock", None, 5000]],
}


class TestSameNumberSameNameAcrossSheets:
    @pytest.fixture(scope="class")
    def api(self) -> dict:
        return _api(_SAME_NAME)

    def test_consolidated_into_one_account(self, api):
        cash = _accounts(api, "1000")
        assert len(cash) == 1
        assert next(iter(cash)).lower() == "1000 — cash"
        assert next(iter(cash.values()))["debit"] == 50000.0

    def test_not_reported(self, api):
        dq = api["data_quality"]
        assert dq["duplicate_accounts"] == 0
        assert dq["duplicate_account_codes"] == {}
        assert dq["duplicate_account_sheets"] == {}

    def test_pdf_says_no(self, api):
        assert "Duplicate Account Codes No" in _pdf_text(api)


class TestSameNumberDifferentNamesAcrossSheets:
    @pytest.fixture(scope="class")
    def api(self) -> dict:
        return _api(_ACROSS)

    def test_each_name_is_its_own_account(self, api):
        accounts = _accounts(api, "1000")
        assert set(accounts) == {"1000 — Cash", "1000 (2) — Rent Expense"}
        assert accounts["1000 — Cash"]["debit"] == 30000.0
        assert accounts["1000 — Cash"]["type"] == "asset"
        assert accounts["1000 (2) — Rent Expense"]["debit"] == 12000.0
        assert accounts["1000 (2) — Rent Expense"]["type"] == "expense"

    def test_reported_with_sheet_names(self, api):
        dq = api["data_quality"]
        assert dq["duplicate_accounts"] == 1
        assert dq["duplicate_account_codes"] == {"1000": 2}
        assert dq["duplicate_account_sheets"] == {
            "1000": [
                {"account": "1000", "name": "Cash", "sheets": ["Entity A"]},
                {"account": "1000 (2)", "name": "Rent Expense", "sheets": ["Entity B"]},
            ]
        }

    def test_same_name_on_both_sheets_stays_aggregated(self):
        sheets = {
            "Entity A": [_HEADER, [1000, "Cash", 30000, None], [3000, "Common Stock", None, 30000]],
            "Entity B": [
                _HEADER,
                [1000, "Cash", 10000, None],
                [1000, "Rent Expense", 12000, None],
                [3000, "Common Stock", None, 22000],
            ],
        }
        api = _api(sheets)
        accounts = _accounts(api, "1000")
        assert accounts["1000 — Cash"]["debit"] == 40000.0
        assert api["data_quality"]["duplicate_account_sheets"]["1000"][0]["sheets"] == ["Entity A", "Entity B"]

    def test_pdf_names_the_number_and_sheets(self, api):
        text = _pdf_text(api)
        assert (
            'Duplicate Account Codes Yes: 1000 (2 names: "Cash" [sheet Entity A], "Rent Expense" [sheet Entity B])'
            in text
        )
        assert "analysed as a separate account" in text


class TestWithinOneSheetOfAMultiSheetFile:
    @pytest.fixture(scope="class")
    def api(self) -> dict:
        return _api(_WITHIN)

    def test_accounts(self, api):
        accounts = _accounts(api, "1000")
        assert accounts["1000 — Cash - Operating"]["debit"] == 35000.0  # both sheets
        assert accounts["1000 (2) — Petty Cash Fund"]["debit"] == 20000.0
        assert float(api["analytics"]["category_totals"]["total_assets"]) == 55000.0

    def test_reported(self, api):
        dq = api["data_quality"]
        assert dq["duplicate_account_codes"] == {"1000": 2}
        assert dq["duplicate_account_sheets"]["1000"] == [
            {"account": "1000", "name": "Cash - Operating", "sheets": ["Entity A", "Entity B"]},
            {"account": "1000 (2)", "name": "Petty Cash Fund", "sheets": ["Entity A"]},
        ]


class TestWithoutAnAccountNameColumn:
    def test_nothing_is_claimed(self):
        """Without names one number is one account; the check is not performed (PDF: "Not checked")."""
        sheets = {
            "Entity A": [["Account", "Debit", "Credit"], ["Cash", 1000, None], ["Common Stock", None, 1000]],
            "Entity B": [["Account", "Debit", "Credit"], ["Cash", 500, None], ["Common Stock", None, 500]],
        }
        api = _api(sheets)
        for key in ("duplicate_accounts", "duplicate_account_codes", "duplicate_account_sheets"):
            assert key not in api["data_quality"]
        assert "Duplicate Account Codes Not checked" in _pdf_text(api)

    def test_a_sheet_without_names_joins_the_first_named_account(self):
        """A sheet with numbers only: its 1000 belongs to the number's first account, as a row with
        no name does on a single sheet. The named sheet is still checked."""
        sheets = {
            "Entity A": [
                _HEADER,
                [1000, "Cash", 30000, None],
                [1000, "Rent Expense", 12000, None],
                [3000, "Common Stock", None, 42000],
            ],
            "Entity B": [["Account Number", "Debit", "Credit"], [1000, 500, None], [3000, None, 500]],
        }
        api = _api(sheets)
        accounts = _accounts(api, "1000")
        assert accounts["1000 — Cash"]["debit"] == 30500.0
        assert accounts["1000 (2) — Rent Expense"]["debit"] == 12000.0
        assert api["data_quality"]["duplicate_account_codes"] == {"1000": 2}
        assert api["data_quality"]["duplicate_account_sheets"]["1000"][0]["sheets"] == ["Entity A", "Entity B"]


class TestKeyStateIsNotLeakedBetweenAudits:
    def test_two_audits_in_a_row_are_independent(self):
        _api(_ACROSS)
        api = _api(_SAME_NAME)
        assert api["data_quality"]["duplicate_accounts"] == 0


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_through_the_multi_sheet_route(override_auth_verified):
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/audit/trial-balance",
            files={
                "file": (
                    "tb.xlsx",
                    _xlsx(_ACROSS),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            data={"force_resubmit": "true", "selected_sheets": '["Entity A", "Entity B"]'},
        )
    assert r.status_code == 200, r.text[:500]
    body = r.json()
    assert body["is_consolidated"] is True
    assert body["data_quality"]["duplicate_account_codes"] == {"1000": 2}
    sheets = body["data_quality"]["duplicate_account_sheets"]["1000"]
    assert [(e["name"], e["sheets"]) for e in sheets] == [("Cash", ["Entity A"]), ("Rent Expense", ["Entity B"])]


class TestLargeDuplicateGroupStillExports:
    def test_pdf_caps_names_and_sheets(self):
        """Codex #437: 40 names under one number across 16 sheets once overflowed the intake cell."""
        first = "Account name number 00 " + "x" * 80
        sheets = {
            f"Entity {s:02d}": [_HEADER]
            + [[1000, f"Account name number {n:02d} " + "x" * 80, 10, None] for n in range(s * 4, s * 4 + 4)]
            + [[3000, "Common Stock", None, 40]]
            for s in range(10)
        }
        for s in range(10, 16):  # the first name is on 7 sheets: 3 shown
            sheets[f"Entity {s:02d}"] = [_HEADER, [1000, first, 10, None], [3000, "Common Stock", None, 10]]
        api = _api(sheets)
        assert api["data_quality"]["duplicate_account_codes"]["1000"] == 40
        text = _pdf_text(api)  # raised LayoutError before the cap
        assert "1000 (40 names:" in text
        assert "and 37 more" in text
        assert "and 4 more]" in text
