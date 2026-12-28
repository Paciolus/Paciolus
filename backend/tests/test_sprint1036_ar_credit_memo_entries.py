"""Sprint 1036 (pre-launch order 35, 35A): a credit memo in the AR sub-ledger no longer fails the analysis.

AR-01b (``ar_sl_negative_invoice``) passed the raw ``ARSubledgerEntry`` as its flag's
entry. That row serialises without ``entry_source`` and names its date ``invoice_date``,
so ``AREntryResponse`` refused the whole response and ``POST /audit/ar-aging`` answered
500 for any sub-ledger holding one negative invoice (an ordinary credit memo). The flag
now carries the same entry shape as every other sub-ledger flag (``_sl_to_entry``).

These tests hold:

- the route answers 200 with the AR-01b flag (entry_source "subledger", the invoice date);
- every AR test key raises at least one flag on the fixtures below, and every flag's entry
  validates against ``AREntryResponse`` (a key that never flags is a fixture failure);
- every other flagged-entry tool answers 200 and validates on input with negative amounts,
  credits, reversals and blank optional fields.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import httpx
import pytest

from ar_aging_engine import ARAgingConfig, run_ar_aging
from shared.testing_response_schemas import AREntryResponse, ARFlaggedEntryResponse

# ─────────────────────────── helpers ───────────────────────────


def _csv(header: list[str], rows: list[list[Any]]) -> bytes:
    lines = [",".join(header)] + [",".join("" if v is None else str(v) for v in r) for r in rows]
    return ("\n".join(lines) + "\n").encode()


async def _post(path: str, **kwargs: Any) -> httpx.Response:
    from main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post(path, **kwargs)


# ─────────────────────────── route: one credit memo ───────────────────────────

_TB = _csv(
    ["Account Name", "Account Number", "Balance"],
    [
        ["Accounts Receivable - Trade", "1200", "40000.00"],
        ["Allowance for Doubtful Accounts", "1290", "-1500.00"],
        ["Sales Revenue", "4000", "-400000.00"],
    ],
)
_SL = _csv(
    ["Customer Name", "Invoice Number", "Invoice Date", "Due Date", "Amount", "Aging Days"],
    [
        ["Acme Corp", "INV-1", "2025-10-01", "2025-10-31", "15000.00", 61],
        ["Birch LLC", "INV-2", "2025-11-15", "2025-12-15", "14000.00", 16],
        ["Cedar Inc", "INV-3", "2025-12-01", "2025-12-31", "13500.00", 0],
        ["Acme Corp", "CM-7", "2025-11-20", "", "-2500.00", 41],
    ],
)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_credit_memo_in_subledger_returns_200_with_the_flag():
    response = await _post(
        "/audit/ar-aging",
        files={"tb_file": ("tb.csv", _TB, "text/csv"), "subledger_file": ("sl.csv", _SL, "text/csv")},
        data={"as_of_date": "2025-12-31"},
    )
    assert response.status_code == 200, response.text[:2000]
    body = response.json()
    ar01b = next(t for t in body["test_results"] if t["test_key"] == "ar_sl_negative_invoice")
    assert ar01b["entries_flagged"] == 1
    flag = ar01b["flagged_entries"][0]
    assert flag["entry"]["entry_source"] == "subledger"
    assert flag["entry"]["date"] == "2025-11-20"
    assert flag["entry"]["invoice_number"] == "CM-7"
    assert flag["entry"]["customer_name"] == "Acme Corp"
    assert Decimal(str(flag["entry"]["amount"])) == Decimal("-2500.00")
    # Unchanged: severity rule, issue text, details, confidence.
    assert flag["severity"] == "medium"
    assert flag["issue"] == (
        "Sub-ledger invoice has negative amount -2,500.00 — credit memo or data-entry error requiring "
        "auditor confirmation."
    )
    assert Decimal(str(flag["details"]["amount"])) == Decimal("-2500.00")
    assert flag["confidence"] == 1.0


# ─────────────────────────── engine: every AR test key ───────────────────────────

_TB_COLS = ["Account Name", "Account Number", "Balance"]
_SL_COLS = [
    "Customer Name",
    "Customer ID",
    "Invoice Number",
    "Invoice Date",
    "Due Date",
    "Amount",
    "Aging Days",
    "Credit Limit",
]


def _tb(rows: list[tuple[str, str, str]]) -> list[dict]:
    return [dict(zip(_TB_COLS, r)) for r in rows]


def _sl(rows: list[tuple]) -> list[dict]:
    return [dict(zip(_SL_COLS, ("" if v is None else v for v in r))) for r in rows]


# TB with a credit AR balance and no allowance account (AR-01, AR-02).
_TB_CREDIT_AR = _tb(
    [
        ("Accounts Receivable - Trade", "1200", "-25000.00"),
        ("Sales Revenue", "4000", "-300000.00"),
    ]
)
# TB with a tiny allowance and revenue for DSO / roll-forward (AR-07, AR-09, AR-10).
_TB_NORMAL = _tb(
    [
        ("Accounts Receivable - Trade", "1200", "500000.00"),
        ("Allowance for Doubtful Accounts", "1290", "-100.00"),
        ("Sales Revenue", "4000", "-1000000.00"),
    ]
)
# Sub-ledger: credit memos (one above 10,000), blank customer names, missing dates,
# a negative age with no due date, one dominant customer, mostly past due, over its credit limit.
_SL_HARD = _sl(
    [
        ("Acme Corp", "C1", "INV-1", "2025-06-01", "2025-07-01", "120000.00", 183, "50000.00"),
        ("Acme Corp", "C1", "INV-2", "2025-07-01", "2025-07-31", "90000.00", 153, "50000.00"),
        ("Acme Corp", "C1", "CM-1", "2025-08-01", None, "-12000.00", 152, "50000.00"),
        (None, None, "INV-3", None, None, "3000.00", None, None),
        (None, None, "CM-2", None, None, "-450.00", None, None),
        ("Birch LLC", "C2", "INV-4", None, None, "8000.00", -5, "20000.00"),
        ("Cedar Inc", "C3", "INV-5", "2025-12-20", "2026-01-19", "7000.00", -19, "10000.00"),
    ]
)

_FIXTURES = {
    "tb_only_credit_ar": (_TB_CREDIT_AR, None, ARAgingConfig()),
    "tb_only_ratios": (
        _TB_NORMAL,
        None,
        ARAgingConfig(prior_period_dso=40.0, beginning_ar_balance=100000.0, collections_total=10.0),
    ),
    "tb_and_subledger": (
        _TB_NORMAL,
        _SL_HARD,
        ARAgingConfig(
            as_of_date="2025-12-31", prior_period_dso=40.0, beginning_ar_balance=100000.0, collections_total=10.0
        ),
    ),
    "credit_ar_and_subledger": (_TB_CREDIT_AR, _SL_HARD, ARAgingConfig(as_of_date="2025-12-31")),
}

AR_TEST_KEYS = [
    "ar_sign_anomalies",
    "ar_sl_negative_invoice",
    "missing_allowance",
    "negative_aging",
    "unreconciled_detail",
    "bucket_concentration",
    "past_due_concentration",
    "allowance_adequacy",
    "customer_concentration",
    "dso_trend",
    "rollforward_reconciliation",
    "credit_limit_breaches",
]

_RUNS: dict[str, dict] = {}


def _run(name: str) -> dict:
    if name not in _RUNS:
        tb, sl, config = _FIXTURES[name]
        result = run_ar_aging(tb, _TB_COLS, sl, _SL_COLS if sl else None, config=config)
        _RUNS[name] = result.to_dict()
    return _RUNS[name]


def test_the_key_list_is_the_engine_battery():
    keys = {t["test_key"] for t in _run("tb_only_credit_ar")["test_results"]}
    assert keys == set(AR_TEST_KEYS)


@pytest.mark.parametrize("test_key", AR_TEST_KEYS)
def test_every_flag_entry_validates(test_key: str):
    flags = []
    for name in _FIXTURES:
        for result in _run(name)["test_results"]:
            if result["test_key"] == test_key:
                flags.extend((name, f) for f in result["flagged_entries"])
    assert flags, f"no fixture makes {test_key} flag — fix the fixture"
    for name, flag in flags:
        AREntryResponse.model_validate(flag["entry"])
        ARFlaggedEntryResponse.model_validate(flag)


def test_ar01b_flag_carries_the_subledger_entry_shape():
    result = next(t for t in _run("tb_and_subledger")["test_results"] if t["test_key"] == "ar_sl_negative_invoice")
    by_invoice = {f["entry"]["invoice_number"]: f for f in result["flagged_entries"]}
    assert list(by_invoice) == ["CM-1", "CM-2"]
    cm1, cm2 = by_invoice["CM-1"], by_invoice["CM-2"]
    assert cm1["entry"]["entry_source"] == cm2["entry"]["entry_source"] == "subledger"
    assert cm1["entry"]["date"] == "2025-08-01"
    assert cm2["entry"]["date"] is None
    assert not cm2["entry"]["customer_name"]
    assert cm1["severity"] == "high" and cm2["severity"] == "medium"
    assert set(cm1["entry"]) == {
        "account_name",
        "account_number",
        "customer_name",
        "invoice_number",
        "date",
        "amount",
        "aging_days",
        "row_number",
        "entry_source",
    }


# ─────────────────────────── every flagged-entry tool, through its route ───────────────────────────
#
# The same class of bug elsewhere: an entry built without a field its response schema
# requires. Each tool's standard fixture (test_sprint1009) is made hostile: amounts negated
# on some rows (credits, refunds, reversals), every optional field and the name fields the
# schemas require (JE account, AP vendor name, payroll employee name, bank description)
# blanked on others, and journal entries reversed. Each route must answer 200, which means
# its response validated (the routes validate before encoding).

import csv as _csvmod  # noqa: E402
import io as _io  # noqa: E402

from tests.test_sprint1009_prebuilt_responses import (  # noqa: E402
    _ap,
    _bank_rec,
    _fixed_assets,
    _inventory,
    _je,
    _payroll,
    _revenue,
    _three_way_match,
)


def _negate(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return v
    return v[1:] if v.startswith("-") else "-" + v


def _hostile(files: dict, money: dict[str, list[str]], blank: dict[str, list[str]], reverse_je: bool = False) -> dict:
    out = {}
    for field, (name, content, mime) in files.items():
        rows = list(_csvmod.reader(_io.StringIO(content.decode())))
        header, body = rows[0], rows[1:]
        idx = {h: i for i, h in enumerate(header)}
        for i, row in enumerate(body):
            if i % 5 == 2:
                for col in money.get(field, []):
                    row[idx[col]] = _negate(row[idx[col]])
            if i % 7 == 1:
                for col in blank.get(field, []):
                    row[idx[col]] = ""
        if reverse_je:
            d, c = idx["Debit"], idx["Credit"]
            reversals = []
            for row in body[:20]:
                rev = list(row)
                rev[idx["Entry ID"]] = row[idx["Entry ID"]] + "-REV"
                rev[idx["Description"]] = "Reversal"
                rev[d], rev[c] = row[c], row[d]
                reversals.append(rev)
            body += reversals
        buf = _io.StringIO()
        _csvmod.writer(buf, lineterminator="\n").writerows([header] + body)
        out[field] = (name, buf.getvalue().encode(), mime)
    return out


def _ar_hostile() -> dict:
    sl = [[r[c] for c in _SL_COLS] for r in _SL_HARD] * 3
    return {
        "tb_file": ("tb.csv", _csv(_TB_COLS, [[r[c] for c in _TB_COLS] for r in _TB_CREDIT_AR]), "text/csv"),
        "subledger_file": ("sl.csv", _csv(_SL_COLS, sl), "text/csv"),
    }


_TOOL_CASES = {
    "journal_entries": (
        "/audit/journal-entries",
        lambda: _hostile(
            _je(300),
            {"file": ["Debit", "Credit"]},
            {"file": ["Account", "Description", "Posting Date", "Reference", "Posted By", "Source"]},
            reverse_je=True,
        ),
        {},
    ),
    "ap": (
        "/audit/ap-payments",
        lambda: _hostile(
            _ap(200),
            {"file": ["Payment Amount"]},
            {
                "file": [
                    "Vendor Name",
                    "Invoice Number",
                    "Invoice Date",
                    "Vendor ID",
                    "Check Number",
                    "PO Number",
                    "GL Account",
                    "Description",
                    "Payment Method",
                ]
            },
        ),
        {},
    ),
    "payroll": (
        "/audit/payroll-testing",
        lambda: _hostile(
            _payroll(200),
            {"file": ["Gross Pay", "Net Pay", "Deductions"]},
            {
                "file": [
                    "Employee Name",
                    "Department",
                    "Check Number",
                    "Pay Type",
                    "Hours",
                    "Pay Rate",
                    "Hire Date",
                    "Bank Account",
                    "Address",
                    "Tax ID",
                ]
            },
        ),
        {},
    ),
    "revenue": (
        "/audit/revenue-testing",
        lambda: _hostile(
            _revenue(200),
            {"file": ["Amount"]},
            {"file": ["Account Number", "Description", "Entry Type", "Reference", "Posted By"]},
        ),
        {},
    ),
    "ar_aging": ("/audit/ar-aging", _ar_hostile, {"as_of_date": "2025-12-31"}),
    "fixed_assets": (
        "/audit/fixed-assets",
        lambda: _hostile(
            _fixed_assets(200),
            {"file": ["Original Cost", "Accumulated Depreciation", "Net Book Value", "Residual Value"]},
            {
                "file": [
                    "Description",
                    "Asset Category",
                    "Location",
                    "Acquisition Date",
                    "Useful Life",
                    "Depreciation Method",
                    "Residual Value",
                    "Net Book Value",
                ]
            },
        ),
        {},
    ),
    "inventory": (
        "/audit/inventory-testing",
        lambda: _hostile(
            _inventory(200),
            {"file": ["Quantity", "Unit Cost", "Extended Value"]},
            {"file": ["Description", "Item Category", "Location", "Selling Price", "Last Movement Date"]},
        ),
        {},
    ),
    "bank_reconciliation": (
        "/audit/bank-reconciliation",
        lambda: _hostile(
            _bank_rec(200),
            {"bank_file": ["Amount"], "ledger_file": ["Amount"]},
            {"bank_file": ["Description", "Reference", "Balance"], "ledger_file": ["Description", "Reference"]},
        ),
        {},
    ),
    "three_way_match": (
        "/audit/three-way-match",
        lambda: _hostile(
            _three_way_match(200),
            {
                "po_file": ["Total Amount", "Unit Price"],
                "invoice_file": ["Total Amount", "Unit Price"],
            },
            {
                "po_file": ["Vendor", "Description", "Expected Delivery", "Approved By", "Department"],
                "invoice_file": ["Vendor", "Description", "Due Date", "Invoice Date"],
                "receipt_file": ["Vendor", "Description", "Received By", "Condition", "Invoice Number"],
            },
        ),
        {},
    ),
}


def _flag_count(tool: str, body: dict) -> int:
    """How many items the tool raised (a fixture that raises none tests nothing)."""
    if tool == "bank_reconciliation":
        return sum(1 for m in body["summary"]["matches"] if m["match_type"] != "matched")
    if tool == "three_way_match":
        return len(body["variances"]) + len(body["unmatched_pos"]) + len(body["unmatched_invoices"])
    return sum(len(t["flagged_entries"]) for t in body["test_results"])


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool", list(_TOOL_CASES))
async def test_every_tool_answers_200_on_hostile_input(tool: str):
    path, files, data = _TOOL_CASES[tool]
    response = await _post(path, files=files(), data=data)
    assert response.status_code == 200, f"{tool}: {response.status_code} {response.text[:600]}"
    assert _flag_count(tool, response.json()) > 0, f"{tool}: the fixture raised no flag"
