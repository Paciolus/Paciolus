"""Sprint 1074 (pre-launch order 40A): a large response is validated and encoded in pieces.

``prebuilt_json_response`` validated a whole result with one Pydantic call and wrote it with
another, each holding the GIL for over a second on a 100,000-row analysis; with two of those at
once, nothing on the worker's event loop ran. The work is now done a few thousand values at a
time (``shared/json_pieces.py``). What must not change: every byte of the body, and the error a
malformed result raises.
"""

from __future__ import annotations

import asyncio
import copy
import random
import time
from datetime import date
from decimal import Decimal
from typing import Any, Literal, Optional
from unittest.mock import patch

import pytest
from fastapi.exceptions import ResponseValidationError
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator

from shared.exact_json import ExactMoney, restore_exact_numbers
from shared.json_response_builder import ResponseBuildError, encode_json_content, prebuilt_json_response
from shared.testing_response_schemas import JETestingResponse, ThreeWayMatchResponse

BIG = "90071992547409.93"  # a float cannot hold it: it travels as an exact-number marker


def _whole(model: Any, content: Any) -> bytes:
    """The body written the way FastAPI wrote it: one validation, one JSON-mode dump."""
    adapter = TypeAdapter(model)
    value = adapter.validate_python(content, from_attributes=True)
    return restore_exact_numbers(encode_json_content(adapter.dump_python(value, mode="json", by_alias=True)))


def _pieces_of(limit: int):
    """Cut pieces at ``limit`` values, so small documents exercise every split."""
    return patch("shared.json_pieces.MAX_PIECE_VALUES", limit)


# ─────────────────────────── A large three-way match result ───────────────────────────


def _match(i: int) -> dict[str, Any]:
    amount = Decimal(BIG) if i % 1000 == 3 else Decimal(i * 7 + 1).scaleb(-2)
    line = {"vendor": f"Vendor {i % 900} é", "description": f'Item "{i}"', "row_number": i}
    return {
        "po": {
            **line,
            "po_number": f"PO-{i}",
            "quantity": float(i % 50),
            "unit_price": amount,
            "total_amount": amount,
            "order_date": "2026-01-02",
            "expected_delivery": None,
            "approver": "user01",
            "department": "Ops",
        },
        "invoice": {
            **line,
            "invoice_number": f"INV-{i}",
            "po_reference": f"PO-{i}",
            "quantity": float(i % 50),
            "unit_price": amount,
            "total_amount": amount,
            "invoice_date": "2026-01-12",
            "due_date": "2026-02-12",
        },
        "receipt": {
            **line,
            "receipt_number": f"RC-{i}",
            "po_reference": f"PO-{i}",
            "invoice_reference": f"INV-{i}",
            "quantity_received": float(i % 50),
            "receipt_date": "2026-01-10",
            "received_by": "user02",
            "condition": "Good",
        },
        "match_type": "exact_po",
        "match_confidence": 1.0,
        "variances": [
            {"field": "amount", "po_value": 1.5, "variance_amount": 2e-05, "variance_pct": 1e-07, "severity": "low"}
        ]
        if i % 25 == 0
        else [],
    }


async def _small_twm_result() -> dict[str, Any]:
    """A real three-way match result, small, as the endpoint sent it."""
    import json

    from tests.test_sprint1009_prebuilt_responses import _post, _three_way_match

    status, _, body = await _post("/audit/three-way-match", _three_way_match(30), {}, "identity")
    assert status == 200, body[:300]
    return json.loads(body)


# ─────────────────────────── The event loop ───────────────────────────


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_two_large_responses_at_once_leave_the_loop_running():
    """The loop's longest stall while two 90,000-match results are built is under a second.

    Before Sprint 1074 each build made one ``validate_python`` call and one ``dump_json`` call over
    the whole result, and each held the GIL throughout.
    """
    base = await _small_twm_result()
    content = {**base, "full_matches": [_match(i) for i in range(90_000)]}  # read-only: both builds share it
    gaps: list[float] = []
    done = asyncio.Event()

    async def ticker() -> None:
        last = time.perf_counter()
        while not done.is_set():
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now

    tick = asyncio.create_task(ticker())
    try:
        responses = await asyncio.gather(
            *(asyncio.to_thread(prebuilt_json_response, ThreeWayMatchResponse, lambda: content) for _ in range(2))
        )
    finally:
        done.set()
        await tick
    assert all(len(r.body) > 60_000_000 for r in responses)  # large responses really were built
    assert max(gaps) < 1.0, f"the event loop stalled {max(gaps):.2f} s"


# ─────────────────────────── The same bytes ───────────────────────────


class Line(BaseModel):
    label: str
    amount: ExactMoney
    rate: float
    note: Optional[str] = None
    details: Optional[dict[str, Any]] = None


class Section(BaseModel):
    name: str
    lines: list[Line]
    totals: dict[str, ExactMoney] = {}


class Document(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hidden_first: str = Field(default="x", exclude=True)
    title: str
    sections: list[Section]
    by_name: Optional[dict[str, Section]] = None
    kind: Literal["a", "b"] = "a"
    main: Section
    free: Any = None
    rows: Optional[list[dict]] = None
    hidden_rows: list[int] = Field(default=[], exclude=True)
    tail: list[str] = ["default"]


def _random_document(rng: random.Random) -> dict[str, Any]:
    def text() -> str:
        return "".join(chr(rng.choice([rng.randrange(0, 0x80), rng.randrange(0x80, 0xD800)])) for _ in range(5))

    def number() -> float:
        return rng.choice([rng.random(), rng.random() * 1e-6, rng.uniform(-1e18, 1e18), 0.0, -0.0, 1e-07])

    def money() -> Decimal:
        return Decimal(rng.randrange(-(10**17) + 1, 10**17)).scaleb(-2)

    def free(depth: int) -> Any:
        pick = rng.randrange(9 if depth else 6)
        if pick >= 7:
            return {text(): free(depth - 1) for _ in range(rng.randrange(7))}
        if pick == 6:
            return [free(depth - 1) for _ in range(rng.randrange(7))]
        return [text(), number(), money(), None, date(2026, 1, 2), (1, "0.00001 3e-5")][pick]

    def line() -> dict[str, Any]:
        out: dict[str, Any] = {"label": text(), "amount": money(), "rate": number(), "unknown": 1}
        if rng.random() < 0.5:
            out["details"] = {text(): free(2) for _ in range(rng.randrange(6))}
        return out

    def section() -> dict[str, Any]:
        return {
            "name": text(),
            "lines": [line() for _ in range(rng.randrange(9))],
            "totals": {text(): money() for _ in range(rng.randrange(9))},
        }

    doc: dict[str, Any] = {
        "title": text(),
        "sections": [section() for _ in range(rng.randrange(5))],
        "main": section(),
        "unknown": [1] * rng.randrange(40),
        "hidden_first": "never sent",
        "hidden_rows": list(range(rng.randrange(40))),
        "free": free(3),
    }
    if rng.random() < 0.7:
        doc["by_name"] = {text(): section() for _ in range(rng.randrange(4))}
        doc["rows"] = [{text(): free(1), 7: "a key that is not text"} for _ in range(rng.randrange(6))]
        doc["tail"] = [text() for _ in range(rng.randrange(30))]
    items = list(doc.items())
    rng.shuffle(items)  # the body follows the model's field order, not the dict's
    return dict(items)


@pytest.mark.parametrize("limit", [1, 3, 10, 40])
def test_random_documents_cut_anywhere_match_the_whole_encoding(limit):
    rng = random.Random(1074 + limit)
    for _ in range(120):
        content = _random_document(rng)
        expected = _whole(Document, content)
        with _pieces_of(limit):
            assert b"".join(_pieces(Document, content)) == expected
            assert prebuilt_json_response(Document, lambda c=content: c).body == expected


def _pieces(model: Any, content: Any) -> list[bytes]:
    """The parts themselves: a failure is raised, not hidden by the whole-result path."""
    from shared.json_pieces import encoded_pieces
    from shared.json_response_builder import _finished

    return list(encoded_pieces(model, content, _finished))


def _cases() -> list[Any]:
    """Every tool route that builds its response here, with its Sprint 1009, 1010 and 1045 fixtures."""
    from tests.test_sprint1009_prebuilt_responses import _ENDPOINTS
    from tests.test_sprint1010_compact_exports import _bank_dense, _je_dense
    from tests.test_sprint1045_tb_prebuilt_response import _tb_file

    cases = list(_ENDPOINTS)
    cases.append(("/audit/journal-entries", "shared.testing_route", _je_dense(), {}))
    cases.append(("/audit/bank-reconciliation", "routes.bank_reconciliation", _bank_dense(), {}))
    tb = {"file": ("tb.csv", _tb_file(2_000), "text/csv")}
    cases.append(("/audit/trial-balance", "routes.audit_pipeline", tb, {"force_resubmit": "true"}))
    return [pytest.param(*c, id=f"{i}-{c[0].rsplit('/', 1)[-1]}") for i, c in enumerate(cases)]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("path,module,files,data", _cases())
async def test_every_tool_result_in_pieces_matches_the_whole_encoding(path, module, files, data):
    import importlib

    from shared.json_pieces import is_large
    from tests.test_sprint1009_prebuilt_responses import _post

    seen: list[int] = []

    def compare(model: Any, produce: Any) -> Any:
        content = produce()
        expected = _whole(model, content)
        for limit in (7, 60, 900):
            with _pieces_of(limit):
                assert is_large(content)
                parts = _pieces(model, content)
                assert b"".join(parts) == expected
                seen.append(len(parts))
        return prebuilt_json_response(model, lambda: content)

    with patch.object(importlib.import_module(module), "prebuilt_json_response", compare):
        status, _, body = await _post(path, files, data, "identity")
    assert status == 200, body[:300]
    assert len(seen) == 3 and seen[0] > seen[2] > 1


# ─────────────────────────── No call over the whole result ───────────────────────────


def _je_result(flagged: int) -> dict[str, Any]:
    entry = {"account": "Cash", "debit": Decimal(BIG), "credit": Decimal("0"), "row_number": 1}
    flag = {
        "entry": entry,
        "test_name": "Round Dollar Amounts",
        "test_key": "round_amounts",
        "test_tier": "structural",
        "severity": "high",
        "issue": "Round amount",
        "confidence": 0.5,
        "details": {"amount": Decimal("5000.00"), "partners": list(range(20))},
    }
    result = {
        "test_name": "Round Dollar Amounts",
        "test_key": "round_amounts",
        "test_tier": "structural",
        "entries_flagged": flagged,
        "total_entries": flagged,
        "flag_rate": 1e-05,
        "severity": "high",
        "description": "d",
    }
    score = {
        "score": 1.0,
        "risk_tier": "low",
        "tests_run": 2,
        "total_entries": flagged,
        "total_flagged": flagged,
        "flag_rate": 1.0,
        "flags_by_severity": {"high": flagged},
        "top_findings": [],
    }
    return {
        "composite_score": score,
        "test_results": [
            {**result, "flagged_entries": []},
            {**result, "flagged_entries": [copy.deepcopy(flag) for _ in range(flagged)]},
        ],
        "sampling_result": {"rows": list(range(12_000)), "by_account": {f"A{i}": i for i in range(12_000)}},
    }


def test_no_single_call_is_given_more_than_a_piece():
    import shared.json_pieces as pieces

    sizes: list[int] = []
    real = pieces._whole

    def spy(annotation: Any, value: Any, finish: Any) -> bytes:
        sizes.append(pieces._count(value, 10**9))
        return real(annotation, value, finish)

    content = _je_result(flagged=4_000)
    with patch.object(pieces, "_whole", spy):
        body = b"".join(_pieces(JETestingResponse, content))
    assert body == _whole(JETestingResponse, content)
    assert len(sizes) > 10
    assert max(sizes) <= pieces.MAX_PIECE_VALUES + 1  # + 1: the list or dict that carries the group


def test_the_response_models_can_be_cut():
    """A validator or an alias added to one of these would quietly bring the single call back."""
    from shared import json_pieces, testing_response_schemas
    from shared.diagnostic_response_schemas import TrialBalanceResponse

    names = ("JE", "AP", "Payroll", "Revenue", "FA", "Inv")
    models = [getattr(testing_response_schemas, f"{n}TestingResponse") for n in names]
    models += [ThreeWayMatchResponse, testing_response_schemas.BankRecResponse, TrialBalanceResponse]
    for model in models:
        assert json_pieces._shape(model).kind == "model", model.__name__


class Checked(BaseModel):
    """Two fields checked together: validating them apart would lose the check."""

    rows: list[int]
    label: str

    @field_validator("label")
    @classmethod
    def _shout(cls, value: str) -> str:
        return value.upper()


class Bounded(BaseModel):
    rows: list[int] = Field(max_length=50)


def test_a_model_with_a_validator_is_not_cut():
    content = {"rows": list(range(200)), "label": "x"}
    with _pieces_of(10):
        assert len(_pieces(Checked, content)) == 1
        assert prebuilt_json_response(Checked, lambda: content).body == _whole(Checked, content)


def test_a_field_constraint_still_applies_to_the_whole_list():
    with _pieces_of(10):
        assert prebuilt_json_response(Bounded, lambda: {"rows": list(range(50))}).body == _whole(
            Bounded, {"rows": list(range(50))}
        )
        with pytest.raises(ResponseValidationError):
            prebuilt_json_response(Bounded, lambda: {"rows": list(range(51))})


# ─────────────────────────── The same errors ───────────────────────────


def _broken(change: Any) -> dict[str, Any]:
    content = _je_result(flagged=1_000)
    change(content)
    return content


def _flag(content: dict[str, Any], i: int) -> dict[str, Any]:
    return content["test_results"][1]["flagged_entries"][i]


_BREAKS = {
    "wrong type deep in the list": lambda c: _flag(c, 777)["entry"].update(debit="not a number"),
    "missing field deep in the list": lambda c: _flag(c, 998).pop("issue"),
    "value outside a Literal": lambda c: _flag(c, 0).update(severity="critical"),
    "two errors far apart": lambda c: (_flag(c, 3).pop("issue"), _flag(c, 900)["entry"].pop("account")),
    "missing small field": lambda c: c.pop("composite_score"),
    "missing large field": lambda c: c.pop("test_results"),
    "large field of the wrong type": lambda c: c.update(test_results={str(i): i for i in range(9_000)}),
    "item of the wrong type": lambda c: c["test_results"][1]["flagged_entries"].insert(500, "text"),
}


@pytest.mark.parametrize("change", _BREAKS.values(), ids=_BREAKS.keys())
def test_a_malformed_result_raises_the_error_it_always_raised(change):
    from shared.json_pieces import is_large

    content = _broken(change)
    assert is_large(content)
    with pytest.raises(ValidationError) as whole:
        TypeAdapter(JETestingResponse).validate_python(content, from_attributes=True)
    with pytest.raises(ResponseValidationError) as raised:
        prebuilt_json_response(JETestingResponse, lambda: content)
    expected = [{**e, "loc": ("response", *e["loc"])} for e in whole.value.errors(include_url=False)]
    assert raised.value.errors() == expected
    assert raised.value.body is content


def test_an_amount_that_cannot_be_encoded_is_still_a_build_error():
    content = _broken(lambda c: _flag(c, 777)["entry"].update(debit=Decimal("9007199254740993.01")))
    with pytest.raises(ResponseBuildError) as raised:
        prebuilt_json_response(JETestingResponse, lambda: content)
    assert "AmountTooLargeError" in str(raised.value.__cause__)


def test_running_out_of_memory_is_not_retried_whole():
    with (
        patch("shared.json_response_builder.encoded_pieces", side_effect=MemoryError),
        patch("shared.json_response_builder._validated") as whole,
        pytest.raises(MemoryError),
    ):
        prebuilt_json_response(JETestingResponse, lambda: _je_result(flagged=1_000))
    whole.assert_not_called()
