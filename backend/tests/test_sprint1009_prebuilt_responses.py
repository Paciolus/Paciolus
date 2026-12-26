"""Sprint 1009 (review PERF B-01): large analysis responses are built in the worker thread.

The shared testing route (AP, payroll, JE, revenue, fixed assets, inventory), three-way match
and bank reconciliation validate and encode their response in the worker thread
(``shared.json_response_builder.prebuilt_json_response``) instead of handing a dict to FastAPI,
which did it on the event loop. What the browser receives must not change by a byte:

- the builder against the old encoding (FastAPI's JSON-mode dump + ``DecimalJSONResponse`` +
  the exact-number rewrite), including amounts above 2**53 cents and floats Pydantic formats
  differently from ``json.dumps``;
- every changed endpoint against itself with the builder replaced by the old path (the route
  hands its dict to FastAPI again), byte for byte, with the same status and headers;
- the event loop stays free while a response is being built.
"""

from __future__ import annotations

import json
import random
import threading
import weakref
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional
from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi.exceptions import ResponseValidationError
from pydantic import BaseModel, Field, TypeAdapter

from shared.exact_json import ExactMoney, restore_exact_numbers
from shared.json_response_builder import (
    ResponseBuildError,
    encode_json_content,
    prebuilt_json_response,
)

BIG = "90071992547409.93"  # 9,007,199,254,740,993 cents: above 2**53 - 1, a float cannot hold it


def _old_path(model: Any, content: Any) -> bytes:
    """What FastAPI + DecimalJSONResponse + ExactNumberMiddleware wrote for a dict return."""
    adapter = TypeAdapter(model)
    value = adapter.validate_python(content, from_attributes=True)
    return restore_exact_numbers(encode_json_content(adapter.dump_python(value, mode="json", by_alias=True)))


class Line(BaseModel):
    label: str
    amount: ExactMoney
    rate: float
    note: Optional[str] = None
    extra: dict[str, Any] = {}


class Report(BaseModel):
    total: ExactMoney
    flag_rate: float
    lines: list[Line]
    hidden: str = Field(default="x", exclude=True)
    meta: dict[str, Any] = {}


def _report(rate: float = 0.25, label: str = 'Rent é "quoted" \\ \n tab\t', amount: str = BIG) -> dict:
    return {
        "total": Decimal(amount),
        "flag_rate": rate,
        "lines": [
            {"label": label, "amount": Decimal(amount), "rate": rate, "extra": {"d": Decimal("1.10"), "n": None}},
            {"label": "Small", "amount": Decimal("-0.01"), "rate": 1e16, "note": "\u2028"},
        ],
        "hidden": "never sent",
        "meta": {"when": date(2026, 1, 2), "tuple": (1, 2), "big_int": 2**70},
    }


class TestBuilder:
    def test_bytes_equal_the_old_encoding(self):
        content = _report()
        response = prebuilt_json_response(Report, lambda: _report())
        assert response.body == _old_path(Report, content)
        assert f'"total":{BIG}'.encode() in response.body  # exact digits, bare number
        assert b"hidden" not in response.body  # an excluded field stays omitted
        assert response.media_type == "application/json"
        assert response.headers["content-type"] == "application/json"
        assert response.headers["content-length"] == str(len(response.body))

    @pytest.mark.parametrize("rate", [2e-05, 1e-07, 0.00001, 2.5e-08, -3e-05])
    def test_floats_pydantic_writes_differently_keep_the_old_text(self, rate):
        # Pydantic's dump_json writes 0.00002 / 1e-7; json.dumps writes 2e-05 / 1e-07.
        assert TypeAdapter(float).dump_json(rate) != json.dumps(rate).encode()
        response = prebuilt_json_response(Report, lambda: _report(rate=rate))
        assert response.body == _old_path(Report, _report(rate=rate))
        assert f'"flag_rate":{json.dumps(rate)}'.encode() in response.body

    def test_a_string_that_looks_like_such_a_float_is_unchanged(self):
        label = "ratio 0.00001 and 3e-5"
        response = prebuilt_json_response(Report, lambda: _report(label=label))
        assert response.body == _old_path(Report, _report(label=label))

    def test_random_documents_match_the_old_encoding(self):
        rng = random.Random(1009)
        for _ in range(300):
            rate = rng.choice([rng.random(), rng.random() * 1e-6, rng.uniform(-1e18, 1e18), 0.0, -0.0])
            cents = rng.randrange(-(10**17) + 1, 10**17)
            amount = str(Decimal(cents).scaleb(-2))
            label = "".join(chr(rng.choice([rng.randrange(0, 0x80), rng.randrange(0x80, 0xD800)])) for _ in range(8))
            content = _report(rate=rate, label=label, amount=amount)
            assert prebuilt_json_response(Report, lambda c=content: c).body == _old_path(Report, content)

    def test_validation_failure_is_a_response_validation_error(self):
        with pytest.raises(ResponseValidationError) as exc:
            prebuilt_json_response(Report, lambda: {"total": "x", "flag_rate": 0.1, "lines": []})
        assert exc.value.errors()[0]["loc"][0] == "response"

    def test_encoding_failure_is_not_a_value_error(self):
        # A route's `except ValueError` turns errors into 400s; an encoding failure was a 500.
        too_big = "9007199254740993.01"
        with pytest.raises(ResponseBuildError) as exc:
            prebuilt_json_response(Report, lambda: _report(amount=too_big))
        assert not isinstance(exc.value, ValueError)
        assert "AmountTooLargeError" in str(exc.value.__cause__)

    def test_the_content_dict_is_released_before_the_body_is_written(self):
        class Content(dict):
            pass

        seen: dict[str, Any] = {}

        def produce() -> Content:
            content = Content(_report())
            seen["ref"] = weakref.ref(content)
            return content

        import shared.json_response_builder as builder

        real = builder._adapter(Report)

        class Spy:
            def validate_python(self, *a: Any, **k: Any) -> Any:
                return real.validate_python(*a, **k)

            def dump_json(self, *a: Any, **k: Any) -> bytes:
                seen["alive_at_dump"] = seen["ref"]() is not None
                return real.dump_json(*a, **k)

        with patch.object(builder, "_adapter", lambda model: Spy()):
            prebuilt_json_response(Report, produce)
        assert seen["alive_at_dump"] is False


# ─────────────────────────── Endpoints: byte for byte ───────────────────────────

_D0 = date(2025, 1, 1)


def _d(n: int) -> str:
    return (_D0 + timedelta(days=n % 365)).isoformat()


def _csv(header: list[str], rows: list[list[Any]]) -> bytes:
    lines = [",".join(header)] + [",".join("" if v is None else str(v) for v in r) for r in rows]
    return ("\n".join(lines) + "\n").encode()


def _amount(rng: random.Random, i: int) -> str:
    if i % 37 == 3:
        return BIG
    if i % 13 == 0:
        return "1234.005"
    return f"{rng.randrange(1, 5_000_000) / 100:.2f}"


def _ap(n: int) -> dict:
    rng = random.Random(1)
    rows = []
    for i in range(n):
        vendor = f"Vendor {rng.randrange(6)}"
        amount = rows[-1][5] if i % 9 == 4 else _amount(rng, i)
        rows.append(
            [
                f"INV-{i}",
                _d(i),
                _d(i + rng.randrange(40)),
                "V-1",
                vendor,
                amount,
                f"{10000 + i}",
                "PO-1",
                "6200",
                "Supplies é",
                "ACH",
            ]
        )
    header = [
        "Invoice Number",
        "Invoice Date",
        "Payment Date",
        "Vendor ID",
        "Vendor Name",
        "Payment Amount",
        "Check Number",
        "PO Number",
        "GL Account",
        "Description",
        "Payment Method",
    ]
    return {"file": ("ap.csv", _csv(header, rows), "text/csv")}


def _je(n: int) -> dict:
    rng = random.Random(2)
    accounts = ["Cash", "Revenue", "Rent Expense", "Accounts Payable", "Suspense"]
    rows = []
    for e in range(n // 2):
        amount = _amount(rng, e)
        a1, a2 = rng.sample(accounts, 2)
        rows.append(
            [
                f"JE-{e}",
                _d(e // 3),
                _d(e // 3 + 1),
                a1,
                "Manual adj" if e % 7 == 0 else "Entry",
                amount,
                None,
                f"R{e}",
                rng.choice(["j.doe", "admin"]),
                "Manual",
            ]
        )
        rows.append([f"JE-{e}", _d(e // 3), _d(e // 3 + 1), a2, "Entry", None, amount, f"R{e}", "j.doe", "Manual"])
    header = [
        "Entry ID",
        "Entry Date",
        "Posting Date",
        "Account",
        "Description",
        "Debit",
        "Credit",
        "Reference",
        "Posted By",
        "Source",
    ]
    return {"file": ("je.csv", _csv(header, rows), "text/csv")}


def _payroll(n: int) -> dict:
    rng = random.Random(3)
    rows = []
    for i in range(n):
        emp = i % 12
        gross = _amount(rng, i)
        rows.append(
            [
                f"E-{emp}",
                f"Employee {emp}",
                "Ops",
                _d(14 * (i // 12)),
                gross,
                f"{rng.randrange(100, 400000) / 100:.2f}",
                "100.00",
                f"{20000 + i}",
                "Salary",
                "80",
                "30.00",
                "2022-05-01",
                None,
                f"0001{emp:05d}",
                f"{emp % 5} Sample St",
                f"000-00-{emp:04d}",
            ]
        )
    header = [
        "Employee ID",
        "Employee Name",
        "Department",
        "Pay Date",
        "Gross Pay",
        "Net Pay",
        "Deductions",
        "Check Number",
        "Pay Type",
        "Hours",
        "Pay Rate",
        "Hire Date",
        "Termination Date",
        "Bank Account",
        "Address",
        "Tax ID",
    ]
    return {"file": ("payroll.csv", _csv(header, rows), "text/csv")}


def _revenue(n: int) -> dict:
    rng = random.Random(4)
    rows = [
        [
            _d(i * 3),
            "4000",
            "Product Sales",
            f"Invoice {i}",
            _amount(rng, i),
            "Manual" if i % 4 else "Automated",
            f"SI-{i}",
            "j.doe",
        ]
        for i in range(n)
    ]
    header = [
        "Entry Date",
        "Account Number",
        "Account Name",
        "Description",
        "Amount",
        "Entry Type",
        "Reference",
        "Posted By",
    ]
    return {"file": ("revenue.csv", _csv(header, rows), "text/csv")}


def _fixed_assets(n: int) -> dict:
    rng = random.Random(5)
    rows = []
    for i in range(n):
        cost = _amount(rng, i)
        rows.append(
            [
                f"FA-{i}",
                "Asset",
                rng.choice(["Vehicles", "Buildings"]),
                "HQ",
                _d(i),
                cost,
                rng.choice([3, 5, 0]),
                "Straight-Line",
                "0.00",
                f"{rng.randrange(0, 100000) / 100:.2f}",
                cost if i % 7 else "-5.00",
            ]
        )
    header = [
        "Asset ID",
        "Description",
        "Asset Category",
        "Location",
        "Acquisition Date",
        "Original Cost",
        "Useful Life",
        "Depreciation Method",
        "Residual Value",
        "Accumulated Depreciation",
        "Net Book Value",
    ]
    return {"file": ("fa.csv", _csv(header, rows), "text/csv")}


def _inventory(n: int) -> dict:
    rng = random.Random(6)
    rows = []
    for i in range(n):
        qty = rng.randrange(-2, 500)
        cost = f"{rng.randrange(1, 100000) / 100:.2f}"
        value = BIG if i % 37 == 3 else f"{qty * float(cost):.2f}"
        rows.append(
            [f"SKU-{i}", "Item", "Components", "WH", qty, cost, value, f"{rng.randrange(1, 100000) / 100:.2f}", _d(i)]
        )
    header = [
        "Item ID",
        "Description",
        "Item Category",
        "Location",
        "Quantity",
        "Unit Cost",
        "Extended Value",
        "Selling Price",
        "Last Movement Date",
    ]
    return {"file": ("inventory.csv", _csv(header, rows), "text/csv")}


def _three_way_match(n: int) -> dict:
    rng = random.Random(7)
    po, inv, rec = [], [], []
    for i in range(n):
        vendor = f"Vendor {rng.randrange(5)} Ltd"
        qty = rng.randrange(1, 50)
        price = rng.randrange(100, 100000) / 100
        total = BIG if i % 37 == 3 else f"{qty * price:.2f}"
        po.append([f"PO-{i}", vendor, "Goods", qty, f"{price:.2f}", total, _d(i), _d(i + 10), "mgr", "Ops"])
        kind = i % 10
        if kind < 7:
            inv.append(
                [
                    f"INV-{i}",
                    f"PO-{i}",
                    vendor,
                    "Goods",
                    qty,
                    f"{price:.2f}",
                    total if kind else f"{qty * price * 1.08:.2f}",
                    _d(i + 12),
                    _d(i + 42),
                ]
            )
            rec.append(
                [
                    f"GRN-{i}",
                    f"PO-{i}",
                    f"INV-{i}",
                    vendor,
                    "Goods",
                    qty if kind != 3 else qty - 1,
                    _d(i + 11),
                    "rcv",
                    "Good",
                ]
            )
        elif kind == 7:
            inv.append([f"INV-{i}", "", vendor, "Goods", qty, f"{price:.2f}", total, _d(i + 12), _d(i + 42)])
        elif kind == 8:
            rec.append([f"GRN-{i}", "", "", vendor, "Goods", qty, _d(i + 11), "rcv", "Good"])
    return {
        "po_file": (
            "po.csv",
            _csv(
                [
                    "PO Number",
                    "Vendor",
                    "Description",
                    "Quantity",
                    "Unit Price",
                    "Total Amount",
                    "Order Date",
                    "Expected Delivery",
                    "Approved By",
                    "Department",
                ],
                po,
            ),
            "text/csv",
        ),
        "invoice_file": (
            "inv.csv",
            _csv(
                [
                    "Invoice Number",
                    "PO Reference",
                    "Vendor",
                    "Description",
                    "Quantity",
                    "Unit Price",
                    "Total Amount",
                    "Invoice Date",
                    "Due Date",
                ],
                inv,
            ),
            "text/csv",
        ),
        "receipt_file": (
            "rec.csv",
            _csv(
                [
                    "Receipt Number",
                    "PO Reference",
                    "Invoice Number",
                    "Vendor",
                    "Description",
                    "Quantity Received",
                    "Receipt Date",
                    "Received By",
                    "Condition",
                ],
                rec,
            ),
            "text/csv",
        ),
    }


def _bank_rec(n: int) -> dict:
    rng = random.Random(8)
    bank, ledger = [], []
    for i in range(n):
        amount = _amount(rng, i)
        amount = amount if i % 3 else "-" + amount
        day = _d(i // 20)
        bank.append([day, f"Txn {i}", f"REF{i}", amount, "0.00"])
        kind = i % 10
        if kind < 7:
            ledger.append([day, f"Ledger {i}", f"REF{i}", amount])
        elif kind == 7:
            ledger.append([_d(i // 20 + 2), f"Ledger {i}", f"REF{i}", amount])
        elif kind == 8:
            ledger.append([day, f"Ledger only {i}", f"L{i}", f"{rng.randrange(1, 500000) / 100:.2f}"])
    return {
        "bank_file": ("bank.csv", _csv(["Date", "Description", "Reference", "Amount", "Balance"], bank), "text/csv"),
        "ledger_file": ("ledger.csv", _csv(["Date", "Description", "Reference", "Amount"], ledger), "text/csv"),
    }


# endpoint, the module whose `prebuilt_json_response` the route calls, files, form fields
_ENDPOINTS = [
    ("/audit/ap-payments", "shared.testing_route", _ap(150), {}),
    ("/audit/payroll-testing", "shared.testing_route", _payroll(150), {}),
    ("/audit/journal-entries", "shared.testing_route", _je(300), {}),
    ("/audit/revenue-testing", "shared.testing_route", _revenue(150), {}),
    ("/audit/fixed-assets", "shared.testing_route", _fixed_assets(150), {}),
    ("/audit/inventory-testing", "shared.testing_route", _inventory(150), {}),
    ("/audit/three-way-match", "routes.three_way_match", _three_way_match(150), {}),
    (
        "/audit/three-way-match",
        "routes.three_way_match",
        _three_way_match(150),
        {"amount_tolerance": "0.05", "enable_fuzzy_matching": "false"},
    ),
    ("/audit/bank-reconciliation", "routes.bank_reconciliation", _bank_rec(150), {}),
    (
        "/audit/bank-reconciliation",
        "routes.bank_reconciliation",
        _bank_rec(150),
        {"materiality": "5000", "performance_materiality": "2500"},
    ),
]


def _old_route_path(model: Any, produce: Any) -> Any:
    """The route as it was: hand the dict to FastAPI, which validates and encodes it on the loop."""
    return produce()


async def _post(path: str, files: dict, data: dict, encoding: str) -> tuple[int, dict[str, str], bytes]:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(path, files=files, data=data, headers={"accept-encoding": encoding})
    headers = {k: v for k, v in response.headers.items() if k not in ("x-request-id", "date")}
    return response.status_code, headers, response.content


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize(
    "path,module,files,data", _ENDPOINTS, ids=[f"{e[0]}{'+form' if e[3] else ''}" for e in _ENDPOINTS]
)
async def test_endpoint_bytes_match_the_old_path(path, module, files, data, monkeypatch):
    import importlib

    from shared import methodology_record

    # The methodology record carries the run time; the two runs may straddle a second (Sprint 1088).
    monkeypatch.setattr(methodology_record, "datetime", Mock(now=lambda _tz: datetime(2026, 6, 30, tzinfo=UTC)))

    target = importlib.import_module(module)
    for encoding in ("gzip", "identity"):
        new = await _post(path, files, data, encoding)
        with patch.object(target, "prebuilt_json_response", _old_route_path):
            old = await _post(path, files, data, encoding)
        assert new[0] == old[0] == 200, new[2][:300]
        assert new[1] == old[1]  # content-type, content-length, content-encoding, vary, security headers
        assert new[2] == old[2]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_endpoint_amounts_above_2_53_cents_keep_their_digits():
    """The fixtures reach ExactMoney fields with an amount a float cannot hold."""
    status, _, body = await _post("/audit/three-way-match", _three_way_match(150), {}, "identity")
    assert status == 200
    assert b"\\u0000exact:" not in body  # every marker rewritten
    summary = json.loads(body, parse_float=Decimal)["summary"]
    assert Decimal(BIG) <= summary["total_po_amount"]
    assert Decimal(repr(float(summary["total_po_amount"]))) != summary["total_po_amount"]  # beyond a float


# ─────────────────────────── Event loop ───────────────────────────


class _HoldingRestore:
    """Stand-in for ``restore_exact_numbers``: signals, waits to be released, returns the body."""

    def __init__(self) -> None:
        from tests.helpers.event_loop_probe import BlockingStandIn

        self.inner = BlockingStandIn()
        self.entered: threading.Event = self.inner.entered
        self.release: threading.Event = self.inner.release

    @property
    def timed_out(self) -> bool:
        return self.inner.timed_out

    def __call__(self, body: bytes) -> bytes:
        self.inner()
        return restore_exact_numbers(body)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize(
    "path,files",
    [
        ("/audit/ap-payments", _ap(40)),
        ("/audit/three-way-match", _three_way_match(40)),
        ("/audit/bank-reconciliation", _bank_rec(40)),
    ],
    ids=["testing-route", "three-way-match", "bank-reconciliation"],
)
async def test_building_the_response_leaves_the_loop_free(path, files):
    from tests.helpers.event_loop_probe import run_probe

    stand_in = _HoldingRestore()
    with patch("shared.json_response_builder.restore_exact_numbers", side_effect=stand_in):
        response = await run_probe(stand_in, lambda c: c.post(path, files=files))  # type: ignore[arg-type]
    assert response.status_code == 200, response.text[:300]
