"""The multi-period endpoints validate every account entry (pre-launch order 25, 27B).

The two-way, three-way and CSV request models declared their account lists as ``list[dict]``,
so ``AccountEntry`` never ran. They now take ``list[AccountEntry]``. Owner decision 2026-12-24
(option A): debit and credit are signed, as the trial-balance tool produces them (a negative
cell or a parenthesised amount), and an empty account name is accepted, as the comparison
engine accepts it; non-finite, non-numeric, null, missing and malformed values are refused.
"""

from __future__ import annotations

import json

import httpx
import pytest

ENDPOINTS = ("/audit/compare-periods", "/audit/compare-three-way", "/export/csv/movements")
LIST_KEYS = {
    "/audit/compare-periods": ("prior_accounts", "current_accounts"),
    "/audit/compare-three-way": ("prior_accounts", "current_accounts", "budget_accounts"),
    "/export/csv/movements": ("prior_accounts", "current_accounts", "budget_accounts"),
}
GOOD = [
    {"account": "Cash", "debit": 1000.0, "credit": 0, "type": "asset", "subtype": "Current Asset"},
    {"account": "Revenue", "debit": 0, "credit": 1000.0, "type": "revenue"},
]
GENERIC_422 = "The request could not be processed. Please check your input."


def _body(endpoint: str, bad_list: list | object | None = None) -> dict:
    keys = LIST_KEYS[endpoint]
    body: dict = {key: list(GOOD) for key in keys}
    if bad_list is not None:
        body["current_accounts"] = bad_list
    return body


async def _post_raw(endpoint: str, text: str) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(endpoint, content=text, headers={"Content-Type": "application/json"})


async def _post(endpoint: str, body: dict) -> httpx.Response:
    return await _post_raw(endpoint, json.dumps(body))


# Bodies the current frontend sends (``useMultiPeriodComparison.extractAccounts``), captured
# from real trial balances through POST /audit/trial-balance on 2026-12-23.
FRONTEND_BODIES = {
    "plain_with_subtypes": [
        {"account": "Cash", "debit": 1000.0, "credit": 0, "type": "asset", "subtype": "Asset"},
        {"account": "Revenue", "debit": 0, "credit": 1000.0, "type": "revenue", "subtype": "Revenue"},
    ],
    "negative_debit_cell": [
        {"account": "Accumulated Depreciation", "debit": -500.0, "credit": 0, "type": "asset"},
        {"account": "Cash", "debit": 1500.0, "credit": 0, "type": "asset"},
        {"account": "Revenue", "debit": 0, "credit": 1000.0, "type": "revenue"},
    ],
    "parenthesised_credit": [
        {"account": "Cash", "debit": 1000.0, "credit": 0, "type": "asset"},
        {"account": "Refunds", "debit": 0, "credit": -200.0, "type": "unknown"},
        {"account": "Revenue", "debit": 0, "credit": 1200.0, "type": "revenue"},
    ],
    "whitespace_only_name": [
        {"account": "", "debit": 50.0, "credit": 0, "type": "unknown"},
        {"account": "Cash", "debit": 1000.0, "credit": 0, "type": "asset"},
        {"account": "Revenue", "debit": 0, "credit": 1050.0, "type": "revenue"},
    ],
    "integer_amounts": [
        {"account": "Cash", "debit": 1000, "credit": 0, "type": "asset"},
    ],
    "empty_list": [],
}

BAD_ENTRIES = {
    "null_account": [{"account": None, "debit": 1, "credit": 0, "type": "asset"}],
    "missing_account": [{"debit": 1, "credit": 0, "type": "asset"}],
    "missing_debit": [{"account": "Cash", "credit": 0, "type": "asset"}],
    "missing_credit": [{"account": "Cash", "debit": 1, "type": "asset"}],
    "null_debit": [{"account": "Cash", "debit": None, "credit": 0, "type": "asset"}],
    "numeric_account": [{"account": 1010, "debit": 1, "credit": 0, "type": "asset"}],
    "string_amount": [{"account": "Cash", "debit": "1,234.50", "credit": 0, "type": "asset"}],
    "numeric_string_amount": [{"account": "Cash", "debit": "100", "credit": 0, "type": "asset"}],
    "parenthesised_string": [{"account": "Cash", "debit": "(2,000.00)", "credit": 0, "type": "asset"}],
    "nan_string": [{"account": "Cash", "debit": "NaN", "credit": 0, "type": "asset"}],
    "boolean_amount": [{"account": "Cash", "debit": True, "credit": 0, "type": "asset"}],
    "null_type": [{"account": "Cash", "debit": 1, "credit": 0, "type": None}],
    "numeric_subtype": [{"account": "Cash", "debit": 1, "credit": 0, "type": "asset", "subtype": 5}],
    "subtype_too_long": [{"account": "Cash", "debit": 1, "credit": 0, "type": "asset", "subtype": "x" * 201}],
    "account_too_long": [{"account": "x" * 501, "debit": 1, "credit": 0, "type": "asset"}],
    "entry_is_a_number": [1],
    "entry_is_a_string": ["Cash"],
    "entry_is_null": [None],
    "entry_is_a_list": [["Cash", 1, 0]],
}

# Non-finite numbers can only be written as raw JSON (Python's json reads NaN, Infinity, 1e400).
NON_FINITE_LITERALS = {"nan": "NaN", "infinity": "Infinity", "minus_infinity": "-Infinity", "overflow": "1e400"}


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
class TestAccountEntryEnforced:
    @pytest.mark.parametrize("endpoint", ENDPOINTS)
    @pytest.mark.parametrize("case", sorted(FRONTEND_BODIES))
    async def test_frontend_bodies_are_accepted(self, override_auth_verified, endpoint: str, case: str) -> None:
        response = await _post(endpoint, _body(endpoint, FRONTEND_BODIES[case]))
        assert response.status_code == 200, response.text[:300]

    @pytest.mark.parametrize("endpoint", ENDPOINTS)
    @pytest.mark.parametrize("case", sorted(BAD_ENTRIES))
    async def test_bad_entries_are_refused(self, override_auth_verified, endpoint: str, case: str) -> None:
        response = await _post(endpoint, _body(endpoint, BAD_ENTRIES[case]))
        assert response.status_code == 422, (case, response.status_code, response.text[:300])
        assert response.json()["message"] == GENERIC_422

    @pytest.mark.parametrize("endpoint", ENDPOINTS)
    @pytest.mark.parametrize("literal", sorted(NON_FINITE_LITERALS))
    async def test_non_finite_amounts_are_refused(self, override_auth_verified, endpoint: str, literal: str) -> None:
        body = _body(endpoint)
        text = json.dumps(body).replace('"debit": 1000.0', f'"debit": {NON_FINITE_LITERALS[literal]}', 1)
        assert NON_FINITE_LITERALS[literal] in text
        response = await _post_raw(endpoint, text)
        assert response.status_code == 422, (literal, response.status_code, response.text[:300])

    @pytest.mark.parametrize("endpoint", ENDPOINTS)
    async def test_account_list_must_be_a_list(self, override_auth_verified, endpoint: str) -> None:
        response = await _post(endpoint, _body(endpoint, {"account": "Cash", "debit": 1, "credit": 0}))
        assert response.status_code == 422

    async def test_signed_amounts_reach_the_engine_unchanged(self, override_auth_verified) -> None:
        body = _body("/audit/compare-periods", FRONTEND_BODIES["negative_debit_cell"])
        response = await _post("/audit/compare-periods", body)
        assert response.status_code == 200, response.text[:300]
        assert response.json()["current_total_debits"] == pytest.approx(1000.0)

    async def test_subtype_reaches_the_engine(self) -> None:
        from routes.multi_period import AccountEntry, _engine_accounts

        rows = _engine_accounts([AccountEntry.model_validate(GOOD[0]), AccountEntry.model_validate(GOOD[1])])
        assert rows[0] == {
            "account": "Cash",
            "debit": 1000.0,
            "credit": 0.0,
            "type": "asset",
            "subtype": "Current Asset",
        }
        assert rows[1]["subtype"] is None
