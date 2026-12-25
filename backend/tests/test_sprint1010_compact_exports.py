"""Sprint 1010 (pre-launch prompt 14): compact export requests.

Each export request now carries only the fields its generator reads, with the evidence
lists sent column by column and each flagged transaction once
(``shared/export_compact.py``). These tests hold the promise that matters: for every
export with a spec, the compact request gives the same CSV, byte for byte, and the same
memo text as the full request did, on real analysis results (including the dense
pair-test files). They also check that every field a generator reads is in its spec, that
the browser's copy of the specs is current, and that a malformed or oversized compact
request is refused.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from shared import export_compact as EC
from shared.export_compact import build_export_specs, compact_request, expand_compact
from tests.test_sprint1009_prebuilt_responses import (
    _ap,
    _bank_rec,
    _csv,
    _d,
    _fixed_assets,
    _inventory,
    _je,
    _payroll,
    _revenue,
    _three_way_match,
)

REPO = Path(__file__).resolve().parents[2]
SPECS = build_export_specs()


# ─────────────────────────── Fixtures: real analysis results ───────────────────────────


def _ar(n: int) -> dict:
    tb = [
        ["Accounts Receivable - Trade", "1200", "500000.00"],
        ["Allowance for Doubtful Accounts", "1290", "-15000.00"],
        ["Sales Revenue", "4000", "-2000000.00"],
    ]
    sl = [
        [
            f"Customer {i % 9}",
            f"INV-{i}",
            f"{(i * 7919) % 900000 / 100 + 1:.2f}",
            (5, 45, 75, 100, 200, 400)[i % 6],
            _d(i),
        ]
        for i in range(n)
    ]
    return {
        "tb_file": ("tb.csv", _csv(["Account Name", "Account Number", "Balance"], tb), "text/csv"),
        "subledger_file": (
            "sl.csv",
            _csv(["Customer Name", "Invoice Number", "Amount", "Aging Days", "Due Date"], sl),
            "text/csv",
        ),
    }


def _je_dense(entries: int = 340) -> dict:
    """The review's file: one amount on one date, every entry balanced (680 lines)."""
    rows = []
    for i in range(entries):
        rows.append([f"JE{i + 1:05d}", "2025-03-14", "2025-03-14", "Cash", "Entry", "1250.50", None, "u1"])
        rows.append([f"JE{i + 1:05d}", "2025-03-14", "2025-03-14", "Revenue", "Entry", None, "1250.50", "u1"])
    header = ["Entry ID", "Entry Date", "Posting Date", "Account", "Description", "Debit", "Credit", "Posted By"]
    return {"file": ("je_dense.csv", _csv(header, rows), "text/csv")}


def _bank_dense(n: int = 300) -> dict:
    """The review's file: rows alternating plus and minus one amount on one date, both sides."""
    rows = [["2026-03-31", f"Transfer {i + 1}", "15000.13" if i % 2 else "-15000.13"] for i in range(n)]
    f = _csv(["Date", "Description", "Amount"], rows)
    return {"bank_file": ("bank.csv", f, "text/csv"), "ledger_file": ("ledger.csv", f, "text/csv")}


# tool -> (analysis path, files, form fields, memo route, csv route)
TOOLS: dict[str, tuple[str, Any, dict, str, str]] = {
    "je": ("/audit/journal-entries", lambda: _je(300), {}, "/export/je-testing-memo", "/export/csv/je-testing"),
    "je_dense": ("/audit/journal-entries", _je_dense, {}, "/export/je-testing-memo", "/export/csv/je-testing"),
    "ap": ("/audit/ap-payments", lambda: _ap(200), {}, "/export/ap-testing-memo", "/export/csv/ap-testing"),
    "payroll": (
        "/audit/payroll-testing",
        lambda: _payroll(200),
        {},
        "/export/payroll-testing-memo",
        "/export/csv/payroll-testing",
    ),
    "revenue": (
        "/audit/revenue-testing",
        lambda: _revenue(200),
        {},
        "/export/revenue-testing-memo",
        "/export/csv/revenue-testing",
    ),
    "fixed_assets": (
        "/audit/fixed-assets",
        lambda: _fixed_assets(200),
        {},
        "/export/fixed-asset-memo",
        "/export/csv/fixed-assets",
    ),
    "inventory": (
        "/audit/inventory-testing",
        lambda: _inventory(200),
        {},
        "/export/inventory-memo",
        "/export/csv/inventory",
    ),
    "ar_aging": (
        "/audit/ar-aging",
        lambda: _ar(200),
        {"as_of_date": "2025-12-31"},
        "/export/ar-aging-memo",
        "/export/csv/ar-aging",
    ),
    "three_way_match": (
        "/audit/three-way-match",
        lambda: _three_way_match(200),
        {},
        "/export/three-way-match-memo",
        "/export/csv/three-way-match",
    ),
    "bank_rec": (
        "/audit/bank-reconciliation",
        lambda: _bank_rec(200),
        {},
        "/export/bank-rec-memo",
        "/export/csv/bank-rec",
    ),
    "bank_dense": ("/audit/bank-reconciliation", _bank_dense, {}, "/export/bank-rec-memo", "/export/csv/bank-rec"),
}


def _js(value: Any) -> Any:
    """JSON as the browser parses it: a whole-number float is a number like any other."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 2**53:
        return int(value)
    if isinstance(value, dict):
        return {k: _js(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_js(v) for v in value]
    return value


def _bodies(tool: str, r: dict[str, Any]) -> tuple[dict, dict]:
    """The (memo, csv) bodies the tool pages build from a result."""
    stem = {"filename": "fixture"}
    if tool in ("three_way_match",):
        return r, r
    if tool in ("bank_rec", "bank_dense"):
        totals = {k: v for k, v in r["summary"].items() if k != "matches"}
        base = {
            k: r.get(k)
            for k in (
                "bank_column_detection",
                "ledger_column_detection",
                "split_search",
                "rec_tests",
                "outstanding_aging",
                "composite_score",
                "active_thresholds",
            )
        }
        memo = {"summary": totals, **base, **stem}
        csv = {"summary": r["summary"], **base, **stem, "matches": r["summary"]["matches"]}
        return memo, csv
    keys = [k for k in r if k not in ("sampling_result",)]
    body = {k: r[k] for k in keys} | stem
    return body, body


_RESULTS: dict[str, dict] = {}


async def _analysis(tool: str) -> dict[str, Any]:
    if tool not in _RESULTS:
        from main import app

        path, files, data, _m, _c = TOOLS[tool]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(path, files=files(), data=data)
        assert response.status_code == 200, response.text[:400]
        _RESULTS[tool] = _js(response.json())
    return _RESULTS[tool]


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages)
    # The workpaper reference and the generated-at time differ between any two runs.
    text = re.sub(r"Reference ([A-Z]+)-\d{4}-\d{4}-\d+", r"Reference \1", text)
    return re.sub(r"Generated \d{1,2} \w{3} \d{4} \d\d:\d\d UTC", "Generated", text)


async def _export(route: str, body: dict) -> bytes:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(route, json=body)
    assert response.status_code == 200, response.text[:400]
    return response.content


_CASES = [
    (tool, kind, route)
    for tool, (_p, _f, _d2, memo, csv) in TOOLS.items()
    for kind, route in (("memo", memo), ("csv", csv))
    if route in SPECS
]


# ─────────────────────────── The same export from less ───────────────────────────


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool,kind,route", _CASES, ids=[f"{t}-{k}" for t, k, _r in _CASES])
async def test_compact_request_gives_the_same_export(tool, kind, route):
    result = await _analysis(tool)
    memo_body, csv_body = _bodies(tool, result)
    body = memo_body if kind == "memo" else csv_body
    compact = json.loads(json.dumps(compact_request(body, SPECS[route])))

    full_out = await _export(route, body)
    compact_out = await _export(route, compact)
    if kind == "csv":
        assert compact_out == full_out
    else:
        assert _pdf_text(compact_out) == _pdf_text(full_out)
    assert len(json.dumps(compact)) < len(json.dumps(body))


# ─────────────────────────── Every field a generator reads is in its spec ───────────────────────────

_READS: set[str] = set()


def _wrap(v: Any, path: str) -> Any:
    if isinstance(v, dict) and not isinstance(v, _TD):
        return _TD(v, path)
    if isinstance(v, list) and not isinstance(v, _TL):
        return _TL(v, path)
    return v


class _TD(dict):
    """A dict that records each key read (``.*`` when all of it is read)."""

    def __init__(self, d: dict, path: str) -> None:
        super().__init__(d)
        self._p = path

    def __getitem__(self, k: Any) -> Any:
        _READS.add(f"{self._p}.{k}")
        return _wrap(super().__getitem__(k), f"{self._p}.{k}")

    def get(self, k: Any, default: Any = None) -> Any:
        _READS.add(f"{self._p}.{k}")
        return _wrap(super().__getitem__(k), f"{self._p}.{k}") if super().__contains__(k) else default

    def __contains__(self, k: Any) -> bool:
        _READS.add(f"{self._p}.{k}")
        return super().__contains__(k)

    def __iter__(self) -> Any:
        _READS.add(f"{self._p}.*")
        return super().__iter__()

    def keys(self) -> Any:
        _READS.add(f"{self._p}.*")
        return super().keys()

    def items(self) -> Any:
        _READS.add(f"{self._p}.*")
        return [(k, _wrap(v, f"{self._p}.{k}")) for k, v in super().items()]

    def values(self) -> Any:
        _READS.add(f"{self._p}.*")
        return [_wrap(v, f"{self._p}.{k}") for k, v in super().items()]

    def copy(self) -> Any:
        _READS.add(f"{self._p}.*")
        return _TD(dict(super().items()), self._p)


class _TL(list):
    def __init__(self, items: list, path: str) -> None:
        super().__init__(items)
        self._p = path

    def __iter__(self) -> Any:
        for v in super().__iter__():
            yield _wrap(v, f"{self._p}[]")

    def __getitem__(self, i: Any) -> Any:
        if isinstance(i, slice):
            return _TL(super().__getitem__(i), self._p)
        return _wrap(super().__getitem__(i), f"{self._p}[]")

    def __add__(self, other: Any) -> Any:
        return _TL(list(super().__iter__()) + list(other), self._p)


def _covered(path: str, spec: Any) -> bool:
    """Whether the spec sends the value at ``path`` (``R.a[].b.c``; ``.*`` = every key)."""
    parts = [p for p in re.split(r"\.|(\[\])", path.split("#")[0]) if p]
    node = spec
    for part in parts[1:]:
        if node is True:
            return True
        if part == "[]":
            if "list" in node:
                node = node["list"]
            elif "rows" in node:
                node = {"fields": node["rows"], "other": node.get("other", False)}
            continue
        fields = node.get("fields", node.get("rows"))
        if fields is None:
            return False
        if part == "*":
            return bool(node.get("other"))
        if part in fields:
            node = fields[part]
            if isinstance(node, dict) and "pool" in node:
                node = {"fields": node["fields"], "other": False}
        elif node.get("other") and part not in node.get("drop", ()):
            return True
        else:
            return False
    return True


def _memo_generator(route: str) -> tuple[Any, str, Any]:
    import routes.export_memos as EM

    for entry, model in EM._STANDARD_REGISTRY:
        if entry.route_path == route:
            return entry.generator, entry.result_kwarg, model
    raise KeyError(route)


def _csv_route(route: str) -> Any:
    from starlette.requests import Request

    from main import app
    from tests.helpers.route_inventory import api_routes

    for r in api_routes(app):
        if r.path == route and "POST" in r.methods:
            fn = r.endpoint
            model = next(
                p.annotation
                for n, p in __import__("inspect").signature(fn).parameters.items()
                if n not in ("request", "current_user")
            )
            request = Request(
                {
                    "type": "http",
                    "method": "POST",
                    "path": route,
                    "headers": [],
                    "query_string": b"",
                    "client": ("1.2.3.4", 1),
                }
            )
            return fn, model, request
    raise KeyError(route)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool,kind,route", _CASES, ids=[f"{t}-{k}" for t, k, _r in _CASES])
async def test_every_field_the_generator_reads_is_sent(tool, kind, route):
    result = await _analysis(tool)
    memo_body, csv_body = _bodies(tool, result)
    _READS.clear()
    if kind == "memo":
        generator, kwarg, model = _memo_generator(route)
        generator(**{kwarg: _TD(model.model_validate(memo_body).model_dump(), "R")})
    else:
        fn, model, request = _csv_route(route)
        inp = model.model_validate(csv_body)
        for k, v in list(inp.__dict__.items()):
            if isinstance(v, (dict, list)):
                inp.__dict__[k] = _wrap(v, f"R.{k}")
        arg = next(n for n in __import__("inspect").signature(fn).parameters if n not in ("request", "current_user"))
        fn(request=request, **{arg: inp}, current_user=None)
    assert _READS, "nothing was traced"
    missing = sorted(p for p in _READS if not _covered(p, SPECS[route]))
    assert not missing, f"{route} reads fields its spec does not send: {missing}"


# ─────────────────────────── The browser's copy ───────────────────────────


def test_browser_specs_and_golden_cases_are_current():
    out = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "generate_export_specs_ts.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stdout + out.stderr


def test_golden_cases_decode_to_their_bodies_projected():
    golden = json.loads((REPO / "frontend/src/__tests__/fixtures/exportCompaction.golden.json").read_text("utf-8"))
    assert golden
    for case in golden:
        decoded = expand_compact(case["compact"], EC.decode_spec((case["route"],)))
        again = compact_request(decoded, SPECS[case["route"]])
        assert again == case["compact"], case["route"]


# ─────────────────────────── The decoder ───────────────────────────

_SPEC = {
    "fields": {
        "items": {"rows": {"a": True, "e": {"pool": "p", "fields": {"x": True}}}, "other": False},
        "counted": {"rows": {}, "other": False},
    },
    "other": True,
}


def test_full_request_is_left_as_it_is():
    body = {"items": [{"a": 1}], "n": 3}
    assert expand_compact(body, _SPEC) is body


def test_round_trip_keeps_absent_keys_absent_and_user_keys_named_like_table_parts():
    body = {
        "items": [{"a": 1, "e": {"x": 5, "y": 9}}, {"e": {"x": 5}}, {"a": None, "e": None}],
        "counted": [{"q": 1}, {"q": 2}],
        "data_quality": {"n": 1, "c": [2], "k": {}, "a": [], "p": "x"},
    }
    compact = json.loads(json.dumps(compact_request(body, _SPEC)))
    assert compact["$pools"]["p"] == {"n": 1, "k": {"x": 5}}
    out = expand_compact(compact, _SPEC)
    assert out["items"] == [{"a": 1, "e": {"x": 5}}, {"e": {"x": 5}}, {"a": None, "e": None}]
    assert out["counted"] == [{}, {}]
    assert out["data_quality"] == body["data_quality"]


def test_limit_sends_the_first_rows_and_counts_the_rest():
    spec = {"fields": {"items": {"rows": {"a": True}, "other": False, "limit": 2}}, "other": False}
    compact = compact_request({"items": [{"a": i} for i in range(5)]}, spec)
    assert compact["items"] == {"n": 5, "m": 2, "c": {"a": [0, 1]}}
    assert expand_compact(compact, spec)["items"] == [{"a": 0}, {"a": 1}, {}, {}, {}]


def test_constants_keep_bool_and_number_apart():
    spec = {"fields": {"items": {"rows": {"a": True}, "other": False}}, "other": False}
    compact = compact_request({"items": [{"a": True}, {"a": 1}]}, spec)
    assert compact["items"]["c"] == {"a": [True, 1]}


@pytest.mark.parametrize(
    "bad",
    [
        {"$compact": 2, "items": {"n": 0}},
        {"$compact": 1, "items": {"n": -1}},
        {"$compact": 1, "items": {"n": True}},
        {"$compact": 1, "items": {"n": 2, "c": {"a": [1]}}},
        {"$compact": 1, "items": {"n": 1, "c": {"e": [3]}, "p": {"e": "p"}}, "$pools": {"p": {"n": 1, "k": {"x": 1}}}},
        {"$compact": 1, "items": {"n": 1, "c": {"e": [0]}, "p": {"e": "nope"}}},
        {"$compact": 1, "items": {"n": 1, "c": {"a": [1]}, "a": {"a": [4]}}},
        {"$compact": 1, "items": {"n": 1, "m": 2, "c": {"a": [1]}}},
        {"$compact": 1, "items": "rows"},
        {"$compact": 1, "$pools": []},
    ],
)
def test_malformed_compact_requests_are_refused(bad):
    with pytest.raises(EC.CompactExportError):
        expand_compact(bad, _SPEC)


def test_a_request_that_expands_past_the_row_cap_is_refused(monkeypatch):
    monkeypatch.setattr(EC, "MAX_COMPACT_ROWS", 10)
    with pytest.raises(EC.CompactExportError, match="more than 10 rows"):
        expand_compact({"$compact": 1, "counted": {"n": 11}}, _SPEC)
    expand_compact({"$compact": 1, "counted": {"n": 10}}, _SPEC)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_route_answers_a_malformed_compact_request_with_422():
    from main import app

    route = next(r for _t, _k, r in _CASES)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(route, json={"$compact": 99, "filename": "x"})
    # The app's validation handler does not echo the reason; the status is the contract.
    assert response.status_code == 422
