"""Compact export requests (Sprint 1010, pre-launch prompt 14, PERF A-02 / B-02).

The browser holds the analysis result and posts it back for every export. It used to
post the whole result, so a large analysis could not be exported at all: a 100,000-row
AP request was within 84 KB of ``MAX_REQUEST_BODY_BYTES``. The browser now sends only
what each export reads, in a compact form, and the export route expands it back to the
shape the generator has always received. The generators, the CSV writers and their
output are unchanged.

What changes on the wire
------------------------
Each export has a *spec* (``EXPORT_SPECS``): the fields its generator reads. The
browser (``frontend/src/utils/exportCompaction.ts``, which reads the generated
``exportSpecs.generated.ts``) applies it:

* Fields a generator never reads are left out. Everything not listed under a ``rows``
  node is sent as it is (``"other": True``), so only the per-row evidence is trimmed.
* A list of records under a ``rows`` node is sent as a table: one array per field
  (``c``), a field with one value in every row once (``k``), the rows that lack a field
  (``a``) and the row count (``n``).
* A ``pool`` field (the transaction of a flagged entry) is sent once per distinct
  transaction in ``$pools`` and each flag carries its index, so a transaction flagged
  by several tests travels once.
* A ``limit`` sends the first rows in full and only the count of the rest, where the
  generator prints the first rows and counts the others (three-way match unmatched
  documents: ``_MAX_UNMATCHED_ROWS``).

A request that is not marked ``"$compact"`` is read as before, so the full form stays
accepted.

Grammar of a spec node::

    True                                    the value as it is
    {"fields": {name: node}, "other": bool} a dict; listed fields by their node, the rest
                                            kept when "other" is true, dropped otherwise
    {"rows": {name: node}, "other": bool,   a list of dicts, sent as a table
     "limit": int}                          (only the first ``limit`` rows carry fields)
    {"pool": name, "fields": {...}}         inside "rows": the projected dict is pooled

The decoder is driven by the export model's spec, never by markers inside the data, so a
user's column called ``n`` or ``c`` cannot be mistaken for a table.

Limits
------
A table expands into one dict per row, so a few bytes per row on the wire can become a
few hundred in memory. ``MAX_COMPACT_ROWS`` caps the rows one request may expand to and
every array is checked against its table's row count; a request over the cap is refused
with a clear message.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, ClassVar

from pydantic import BaseModel, model_validator

COMPACT_MARKER = "$compact"
POOLS_KEY = "$pools"
COMPACT_VERSION = 1

# Rows one request may expand to, over every table and pool. Far above any export the
# product produces within the request size limit today (see the order 17 report), and
# low enough that a crafted request cannot exhaust the worker.
MAX_COMPACT_ROWS = 2_000_000

Spec = Any  # True | dict (see the module docstring)


class CompactExportError(ValueError):
    """The compact request is malformed or too large (a ValueError, so Pydantic reports a 422)."""


# ---------------------------------------------------------------------------
# Field lists (pre-launch prompt 14A for memos, 14B for CSVs)
# ---------------------------------------------------------------------------
# Every flagged-entry tool's flags carry these envelope fields; each spec lists the ones
# its generator reads. ``test_name`` / ``test_key`` / ``test_tier`` / ``severity`` are the
# same for every flag of a test, so they cost one value per test on the wire.

_ENVELOPE = ("test_name", "test_key", "test_tier", "severity")


def _fields(*names: str) -> dict[str, Any]:
    return dict.fromkeys(names, True)


def _flag_rows(entry_fields: tuple[str, ...], *, pool: str, extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "rows": {
            **_fields(*_ENVELOPE),
            **extra,
            "entry": {"pool": pool, "fields": _fields(*entry_fields)},
        },
        "other": False,
    }


def _testing_spec(
    entry_fields: tuple[str, ...], *, pool: str, result_drop: tuple[str, ...] = (), **extra: Any
) -> dict[str, Any]:
    """A flagged-entry tool: every field kept except the flags, which are trimmed and pooled.

    ``result_drop`` names test-result fields the generator never reads, left out of the request.
    """
    result: dict[str, Any] = {
        "fields": {"flagged_entries": _flag_rows(entry_fields, pool=pool, extra=extra)},
        "other": True,
    }
    if result_drop:
        result["drop"] = list(result_drop)
    return {"fields": {"test_results": {"list": result}}, "other": True}


# Sprint 1037 (35B): PR-T10's shared-account groups; neither payroll export reads them.
_PAYROLL_RESULT_DROP = ("shared_account_groups",)


# Memo field lists (14A). The entry fields are the tool's entry fields its memo module
# names, and the detail keys the keys it reads from ``details`` (every memo reads them as
# ``(fe.get("details") or {}).get(key)``). ``issue`` only where the memo prints it.
_JE_MEMO_ENTRY = (
    "entry_id",
    "entry_date",
    "posting_date",
    "account",
    "description",
    "debit",
    "credit",
    "posted_by",
    "row_number",
)
_JE_MEMO_DETAILS = (
    "difference",
    "holiday",
    "partner_count",
    "pair_group",
    "reversal_category",
    "pair_flags_by_severity",
    "is_aggregate",
)
_AP_MEMO_ENTRY = ("vendor_name", "invoice_number", "invoice_date", "payment_date", "amount", "check_number")
_AP_MEMO_DETAILS = (
    "payment_1_date",
    "payment_2_date",
    "days_early",
    "vendor_1_name",
    "vendor_1_amount",
    "vendor_1_date",
    "vendor_2_name",
    "vendor_2_amount",
    "vendor_2_date",
    "threshold_amount",
    "amount_below_threshold",
    "name_a",
    "name_b",
    "similarity",
    "total_paid_a",
    "total_paid_b",
    "is_aggregate",
)
_PAYROLL_MEMO_ENTRY = ("employee_id", "employee_name", "department", "pay_date", "gross_pay", "net_pay", "term_date")
_PAYROLL_MEMO_DETAILS = ("indicators", "account_masked", "names", "entry_count", "is_aggregate")
_REVENUE_MEMO_ENTRY = ("account_name", "date", "amount", "description", "reference", "posted_by", "row_number")
_REVENUE_MEMO_DETAILS = (
    "concentration_pct",
    "contra_total",
    "gross_revenue",
    "days_from_boundary",
    "entry_date",
    "period_end",
    "account",
    "account_total",
    "is_aggregate",
)
_FA_MEMO_ENTRY = ("asset_id", "description", "category", "cost", "accumulated_depreciation", "acquisition_date")
_FA_MEMO_DETAILS = ("excess", "description", "cost", "acquisition_date", "amount", "is_aggregate")
_INVENTORY_MEMO_ENTRY = ("item_id", "description")
_INVENTORY_MEMO_DETAILS = ("days_since_movement", "value")
_AR_MEMO_ENTRY = ("amount", "aging_days")
_AR_MEMO_DETAILS = ("customer", "credit_limit", "total_ar", "aging_days")


def _details(*names: str) -> dict[str, Any]:
    return {"fields": _fields(*names), "other": False}


# CSV field lists (14B): exactly the columns routes/export_testing.py writes.
_JE_CSV_ENTRY = ("entry_id", "posting_date", "entry_date", "account", "description", "debit", "credit", "row_number")
_AP_CSV_ENTRY = ("vendor_name", "invoice_number", "payment_date", "amount", "check_number", "description")
_PAYROLL_CSV_ENTRY = ("employee_name", "employee_id", "department", "pay_date", "gross_pay")
_REVENUE_CSV_ENTRY = ("account_name", "account_number", "date", "amount", "description", "entry_type", "reference")
_AR_CSV_ENTRY = ("account_name", "customer_name", "invoice_number", "date", "amount", "aging_days")
_FA_CSV_ENTRY = (
    "asset_id",
    "description",
    "category",
    "cost",
    "accumulated_depreciation",
    "useful_life",
    "acquisition_date",
)
_INVENTORY_CSV_ENTRY = (
    "item_id",
    "description",
    "category",
    "quantity",
    "unit_cost",
    "extended_value",
    "location",
    "last_movement_date",
)
_CSV_FLAG = _fields("issue", "confidence")


def _twm_document_fields() -> dict[str, Any]:
    # The memo reads ``row.get("document", row)``: the same names at both levels.
    names = (
        "po_number",
        "invoice_number",
        "receipt_number",
        "grn_number",
        "vendor",
        "order_date",
        "po_date",
        "invoice_date",
        "receipt_date",
        "amount",
        "total_amount",
        "po_amount",
    )
    return {**_fields(*names), "document": {"fields": _fields(*names), "other": False}}


def _twm_memo_spec() -> dict[str, Any]:
    from three_way_match_memo_generator import _MAX_UNMATCHED_ROWS

    unmatched = {"rows": _twm_document_fields(), "other": False, "limit": _MAX_UNMATCHED_ROWS}
    return {
        "fields": {
            # The memo counts these and reads nothing else from them.
            "full_matches": {"rows": {}, "other": False},
            "partial_matches": {"rows": {}, "other": False},
            "unmatched_pos": unmatched,
            "unmatched_invoices": unmatched,
            "unmatched_receipts": unmatched,
            # Material variances: filtered by severity, sorted by amount, top 15 printed.
            "variances": {
                "rows": _fields(
                    "severity",
                    "variance_amount",
                    "field",
                    "po_value",
                    "invoice_value",
                    "receipt_value",
                    "vendor",
                    "po_number",
                    "invoice_number",
                ),
                "other": False,
            },
        },
        "other": True,
    }


def _twm_csv_spec() -> dict[str, Any]:
    match = {
        "rows": {
            "match_type": True,
            "match_confidence": True,
            "po": {"fields": _fields("po_number", "vendor", "total_amount"), "other": False},
            "invoice": {"fields": _fields("invoice_number", "vendor", "total_amount"), "other": False},
            "receipt": {"fields": _fields("receipt_number", "total_amount"), "other": False},
            "variances": {"list": {"fields": _fields("variance_amount", "variance_pct"), "other": False}},
        },
        "other": False,
    }
    # The CSV lists the matches and the summary; the unmatched lists and the variance
    # list are not part of it, and the model defaults them to empty.
    return {
        "fields": {"full_matches": match, "partial_matches": match},
        "other": True,
        "drop": ["unmatched_pos", "unmatched_invoices", "unmatched_receipts", "variances"],
    }


def _bank_memo_spec() -> dict[str, Any]:
    # The memo counts each test's flagged items (the transfer test's sentence) and reads
    # nothing else from them; the summary totals travel without the match list.
    return {
        "fields": {
            "rec_tests": {"list": {"fields": {"flagged_items": {"rows": {}, "other": False}}, "other": True}},
            "summary": {"fields": {}, "other": True, "drop": ["matches"]},
        },
        "other": True,
    }


def _bank_csv_spec() -> dict[str, Any]:
    txn = {"fields": _fields("date", "description", "amount", "reference", "row_number"), "other": False}
    return {
        "fields": {
            # The match list travels once: the CSV reads only the totals from ``summary``.
            "summary": {"fields": {}, "other": True, "drop": ["matches"]},
            "matches": {
                "rows": {
                    "match_type": True,
                    "match_confidence": True,
                    "split_search_limited": True,
                    "bank_txn": txn,
                    "ledger_txn": txn,
                    "ledger_txns": {"list": txn},
                },
                "other": False,
            },
            # The pair-group section reads each flagged item's source, row and partner count.
            "rec_tests": {
                "list": {
                    "fields": {
                        "flagged_items": {
                            "rows": {"details": _details("source", "row_number", "partner_count")},
                            "other": False,
                        }
                    },
                    "other": True,
                }
            },
        },
        "other": True,
    }


def build_export_specs() -> dict[str, dict[str, Any]]:
    """Every export's spec, keyed by its route path."""
    return {
        "/export/je-testing-memo": _testing_spec(
            _JE_MEMO_ENTRY, pool="entries", issue=True, details=_details(*_JE_MEMO_DETAILS)
        ),
        "/export/ap-testing-memo": _testing_spec(_AP_MEMO_ENTRY, pool="entries", details=_details(*_AP_MEMO_DETAILS)),
        "/export/payroll-testing-memo": _testing_spec(
            _PAYROLL_MEMO_ENTRY,
            pool="entries",
            result_drop=_PAYROLL_RESULT_DROP,
            issue=True,
            details=_details(*_PAYROLL_MEMO_DETAILS),
        ),
        "/export/revenue-testing-memo": _testing_spec(
            _REVENUE_MEMO_ENTRY, pool="entries", issue=True, details=_details(*_REVENUE_MEMO_DETAILS)
        ),
        "/export/fixed-asset-memo": _testing_spec(
            _FA_MEMO_ENTRY, pool="entries", issue=True, details=_details(*_FA_MEMO_DETAILS)
        ),
        "/export/inventory-memo": _testing_spec(
            _INVENTORY_MEMO_ENTRY, pool="entries", details=_details(*_INVENTORY_MEMO_DETAILS)
        ),
        "/export/ar-aging-memo": _testing_spec(_AR_MEMO_ENTRY, pool="entries", details=_details(*_AR_MEMO_DETAILS)),
        "/export/three-way-match-memo": _twm_memo_spec(),
        "/export/bank-rec-memo": _bank_memo_spec(),
        "/export/csv/je-testing": _testing_spec(
            _JE_CSV_ENTRY,
            pool="entries",
            **_CSV_FLAG,
            details=_details("partner_count", "pair_group"),
        ),
        "/export/csv/ap-testing": _testing_spec(_AP_CSV_ENTRY, pool="entries", **_CSV_FLAG),
        "/export/csv/payroll-testing": _testing_spec(
            _PAYROLL_CSV_ENTRY, pool="entries", result_drop=_PAYROLL_RESULT_DROP, **_CSV_FLAG
        ),
        "/export/csv/revenue-testing": _testing_spec(_REVENUE_CSV_ENTRY, pool="entries", **_CSV_FLAG),
        "/export/csv/ar-aging": _testing_spec(_AR_CSV_ENTRY, pool="entries", **_CSV_FLAG),
        "/export/csv/fixed-assets": _testing_spec(_FA_CSV_ENTRY, pool="entries", **_CSV_FLAG),
        "/export/csv/inventory": _testing_spec(_INVENTORY_CSV_ENTRY, pool="entries", **_CSV_FLAG),
        "/export/csv/three-way-match": _twm_csv_spec(),
        "/export/csv/bank-rec": _bank_csv_spec(),
    }


# ---------------------------------------------------------------------------
# Decoding (server side)
# ---------------------------------------------------------------------------


def merge_specs(a: Spec, b: Spec) -> Spec:
    """One spec that decodes what either spec encodes (an export model shared by a memo and a CSV)."""
    if a is True:
        return b
    if b is True:
        return a

    def fields(x: dict[str, Any], y: dict[str, Any]) -> dict[str, Any]:
        return {k: merge_specs(x.get(k, True), y.get(k, True)) for k in {**x, **y}}

    if "pool" in a or "pool" in b:
        return {"pool": a.get("pool") or b.get("pool"), "fields": fields(a.get("fields", {}), b.get("fields", {}))}
    if "rows" in a or "rows" in b:
        return {"rows": fields(a.get("rows", {}), b.get("rows", {}))}
    if "list" in a or "list" in b:
        return {"list": merge_specs(a.get("list", True), b.get("list", True))}
    return {"fields": fields(a.get("fields", {}), b.get("fields", {}))}


class _Budget:
    def __init__(self) -> None:
        self.rows = 0

    def take(self, n: int) -> None:
        self.rows += n
        if self.rows > MAX_COMPACT_ROWS:
            raise CompactExportError(
                f"This export expands to more than {MAX_COMPACT_ROWS:,} rows, which is more than one export request may carry."
            )


def _pool_specs(spec: Spec, found: dict[str, Spec]) -> dict[str, Spec]:
    if isinstance(spec, dict):
        if "pool" in spec:
            found[spec["pool"]] = {"rows": spec.get("fields", {}), "other": False}
        for kind in ("fields", "rows"):
            for child in spec.get(kind, {}).values():
                _pool_specs(child, found)
        if "list" in spec:
            _pool_specs(spec["list"], found)
    return found


def _check_int(value: Any, what: str, upper: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or (upper is not None and value >= upper):
        raise CompactExportError(f"Compact export: {what} is not a valid index or count.")
    return value


def _decode_table(table: Any, spec: dict[str, Any], pools: dict[str, list], budget: _Budget) -> list:
    if not isinstance(table, dict):
        raise CompactExportError("Compact export: a table is not an object.")
    n = _check_int(table.get("n"), "a row count")
    budget.take(n)
    columns = table.get("c") or {}
    constants = table.get("k") or {}
    absent = table.get("a") or {}
    pooled = table.get("p") or {}
    if not all(isinstance(x, dict) for x in (columns, constants, absent, pooled)):
        raise CompactExportError("Compact export: a table part is not an object.")
    # ``m``: only the first m rows carry fields (a spec ``limit``); the rest are counted.
    width = _check_int(table.get("m", n), "a filled row count")
    if width > n:
        raise CompactExportError("Compact export: more filled rows than rows.")
    fields = spec.get("rows", {})

    if not columns and not constants:
        # Only counted (the generator reads the length): one shared empty dict per row.
        empty: dict[str, Any] = {}
        return [empty] * n

    rows: list[dict[str, Any]] = [{} for _ in range(width)]
    names = list(columns) + [k for k in constants if k not in columns]
    for name in names:
        node = fields.get(name, True)
        missing: set[int] = set()
        if name in absent:
            idx = absent[name]
            if not isinstance(idx, list):
                raise CompactExportError("Compact export: an absent-row list is not a list.")
            missing = {_check_int(i, "an absent row", width) for i in idx}
        if name in columns:
            values = columns[name]
            if not isinstance(values, list) or len(values) != width:
                raise CompactExportError("Compact export: a column does not have one value per row.")
            pool = pools.get(pooled[name]) if name in pooled else None
            if name in pooled and pool is None:
                raise CompactExportError("Compact export: a column names an unknown pool.")
            for i, v in enumerate(values):
                if i in missing:
                    continue
                if pool is not None:
                    rows[i][name] = None if v is None else pool[_check_int(v, "a pool index", len(pool))]
                else:
                    rows[i][name] = _decode(v, node, pools, budget)
        else:
            value = constants[name]
            for i in range(width):
                if i not in missing:
                    rows[i][name] = _decode(value, node, pools, budget) if node is not True else value
    if width < n:
        empty = {}
        rows.extend([empty] * (n - width))
    return rows


def _decode(value: Any, spec: Spec, pools: dict[str, list], budget: _Budget) -> Any:
    if spec is True or value is None:
        return value
    if "rows" in spec:
        if isinstance(value, list):
            return value
        return _decode_table(value, spec, pools, budget)
    if "list" in spec:
        if not isinstance(value, list):
            return value
        return [_decode(v, spec["list"], pools, budget) for v in value]
    if "fields" in spec and isinstance(value, dict):
        fields = spec["fields"]
        return {k: (_decode(v, fields[k], pools, budget) if k in fields else v) for k, v in value.items()}
    return value


def expand_compact(data: dict[str, Any], spec: Spec) -> dict[str, Any]:
    """The full request a compact one stands for (anything not marked compact is returned as it is)."""
    if COMPACT_MARKER not in data:
        return data
    if data.get(COMPACT_MARKER) != COMPACT_VERSION:
        raise CompactExportError("Compact export: unsupported version.")
    budget = _Budget()
    raw_pools = data.get(POOLS_KEY, {})
    if not isinstance(raw_pools, dict):
        raise CompactExportError("Compact export: the pools are not an object.")
    pools: dict[str, list] = {}
    for name, pool_spec in _pool_specs(spec, {}).items():
        if name in raw_pools:
            pools[name] = _decode_table(raw_pools[name], pool_spec, {}, budget)
    body = {k: v for k, v in data.items() if k not in (COMPACT_MARKER, POOLS_KEY)}
    decoded = _decode(body, spec, pools, budget)
    return decoded  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# Encoding (the browser does this; kept here for tests and the size measurements)
# ---------------------------------------------------------------------------


def _key(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _project(value: Any, spec: Spec, pools: dict[str, tuple[list, dict]]) -> Any:
    if spec is True or value is None:
        return value
    if "rows" in spec:
        return _encode_table(value, spec, pools) if isinstance(value, list) else value
    if "list" in spec:
        return [_project(v, spec["list"], pools) for v in value] if isinstance(value, list) else value
    if "fields" in spec and isinstance(value, dict):
        fields, other, drop = spec["fields"], spec.get("other", False), set(spec.get("drop", ()))
        return {
            k: (_project(v, fields[k], pools) if k in fields else v)
            for k, v in value.items()
            if (k in fields or other) and k not in drop
        }
    return value


def _kind(v: Any) -> str | None:
    """A scalar's JSON kind (int and float are one kind, as in JavaScript); None for objects and arrays."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    return None


def _encode_table(rows: list, spec: dict[str, Any], pools: dict[str, tuple[list, dict]]) -> dict[str, Any]:
    n = len(rows)
    limit = spec.get("limit")
    filled = rows if limit is None else rows[:limit]
    fields = spec.get("rows", {})
    other = spec.get("other", False)
    names: list[str] = []
    seen: set[str] = set()
    for r in filled:
        if isinstance(r, dict):
            for k in r:
                if k not in seen and (k in fields or other):
                    seen.add(k)
                    names.append(k)
    table: dict[str, Any] = {"n": n}
    if limit is not None and len(filled) < n:
        table["m"] = len(filled)
    columns: dict[str, list] = {}
    constants: dict[str, Any] = {}
    absent: dict[str, list[int]] = {}
    pooled: dict[str, str] = {}
    for name in names:
        node = fields.get(name, True)
        values: list[Any] = []
        missing: list[int] = []
        for i, r in enumerate(filled):
            if not isinstance(r, dict) or name not in r:
                missing.append(i)
                values.append(None)
                continue
            v = r[name]
            if isinstance(node, dict) and "pool" in node:
                if isinstance(v, dict):
                    projected = _project(v, {"fields": node.get("fields", {}), "other": False}, pools)
                    store, index = pools.setdefault(node["pool"], ([], {}))
                    k = _key(projected)
                    if k not in index:
                        index[k] = len(store)
                        store.append(projected)
                    values.append(index[k])
                else:
                    values.append(None)
                pooled[name] = node["pool"]
            else:
                values.append(_project(v, node, pools))
        if missing:
            absent[name] = missing
        if (
            name not in pooled
            and not missing
            and values
            and _kind(values[0]) is not None
            and all(_kind(v) == _kind(values[0]) and v == values[0] for v in values)
        ):
            constants[name] = values[0]
        else:
            columns[name] = values
    if columns:
        table["c"] = columns
    if constants:
        table["k"] = constants
    if absent:
        table["a"] = absent
    if pooled:
        table["p"] = pooled
    return table


def compact_request(body: dict[str, Any], spec: Spec) -> dict[str, Any]:
    """The compact form of a full export request (what the browser sends)."""
    pools: dict[str, tuple[list, dict]] = {}
    out = _project(body, spec, pools)
    out[COMPACT_MARKER] = COMPACT_VERSION
    if pools:
        out[POOLS_KEY] = {
            name: _encode_table(store, {"rows": {}, "other": True}, {}) for name, (store, _index) in pools.items()
        }
    return out  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# Export input models
# ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def decode_spec(routes: tuple[str, ...]) -> Spec:
    """The spec that decodes a request to any of ``routes`` (their specs merged)."""
    specs = build_export_specs()
    merged: Spec = True
    for route in routes:
        merged = merge_specs(merged, specs[route])
    return merged


class CompactExportInput(BaseModel):
    """An export input model that also accepts the compact form of its request.

    ``compact_routes`` names the export routes that read the model; a request marked
    ``"$compact"`` is expanded with their specs before the model validates it, so the
    route and its generator see the request they always did.
    """

    compact_routes: ClassVar[tuple[str, ...]] = ()

    @model_validator(mode="before")
    @classmethod
    def _expand_compact_request(cls, data: Any) -> Any:
        if isinstance(data, dict) and COMPACT_MARKER in data and cls.compact_routes:
            return expand_compact(data, decode_spec(cls.compact_routes))
        return data
