"""Sprint 986 (council 2026-11-25 C-04): no blocking database work on the event loop.

Two kinds of check:

1. A static guard over every ``async def`` in the backend (tests excluded). Its own body — not
   the helpers defined inside it, which are the synchronous units handed to ``asyncio.to_thread``
   — must not take a ``Session`` parameter, open a session (``session_scope()``,
   ``SessionLocal()``, ``get_db()``) or call a method on, or pass along, a variable named ``db``.
   Sprint 890's lesson stands: a static check cannot prove a call runs off the loop (a nested
   helper called directly would pass), so it only catches the regression C-04 found — a route
   that takes ``Depends(get_db)`` and uses it inline.
2. Event-loop probes (``tests/helpers/event_loop_probe.py``) for each route C-04 named: the
   route's database unit is held open on a ``threading.Event`` while ``GET /health/live`` must
   complete. Each probe fails when that unit runs on the loop.
"""

from __future__ import annotations

import ast
import io
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.helpers.event_loop_probe import blocking_stand_in, run_probe

BACKEND = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"tests", "venv", ".venv", "alembic", "migrations", "scripts", "__pycache__"}

# (module path, function name) -> why it may do database work on the loop.
ALLOWED = {
    ("main.py", "lifespan"): "startup cleanup runs once, before the app serves requests",
}

SESSION_OPENERS = {"session_scope", "SessionLocal", "get_db"}
SESSION_NAMES = {"db"}


def _own_nodes(fn: ast.AsyncFunctionDef):
    """Nodes of ``fn``'s own body, not descending into nested functions, lambdas or classes."""
    stack = list(fn.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def _violations(fn: ast.AsyncFunctionDef) -> list[str]:
    found: list[str] = []
    for arg in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
        if arg.annotation is not None and "Session" in {
            n.id for n in ast.walk(arg.annotation) if isinstance(n, ast.Name)
        }:
            found.append(f"parameter {arg.arg!r} is a Session")
    for node in _own_nodes(fn):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in SESSION_OPENERS:
            found.append(f"line {node.lineno}: {func.id}() on the loop")
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in SESSION_NAMES:
            found.append(f"line {node.lineno}: {func.value.id}.{func.attr}() on the loop")
        for value in list(node.args) + [kw.value for kw in node.keywords]:
            if isinstance(value, ast.Name) and value.id in SESSION_NAMES:
                found.append(f"line {node.lineno}: {value.id} passed to {ast.unparse(func)}() on the loop")
    return found


def _backend_modules():
    for path in sorted(BACKEND.rglob("*.py")):
        rel = path.relative_to(BACKEND)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        yield rel.as_posix(), ast.parse(path.read_text(encoding="utf-8"))


def test_no_async_function_does_session_work_in_its_own_body():
    offenders: list[str] = []
    for rel, tree in _backend_modules():
        for fn in ast.walk(tree):
            if isinstance(fn, ast.AsyncFunctionDef) and (rel, fn.name) not in ALLOWED:
                offenders.extend(f"{rel}:{fn.lineno} {fn.name}: {v}" for v in _violations(fn))
    assert not offenders, (
        "Blocking database work in an async function (council C-04). Take "
        "`session_scope: SessionScope = Depends(get_session_scope)` and run the work in a "
        "synchronous unit through `asyncio.to_thread` (see shared/testing_route.py):\n" + "\n".join(offenders)
    )


def test_allowlist_entries_still_exist():
    present = {
        (rel, fn.name)
        for rel, tree in _backend_modules()
        for fn in ast.walk(tree)
        if isinstance(fn, ast.AsyncFunctionDef)
    }
    assert set(ALLOWED) <= present, f"stale allowlist entries: {set(ALLOWED) - present}"


def test_guard_flags_the_c04_shape():
    """The guard catches the pattern C-04 found, and passes the Sprint 890 pattern."""
    bad = ast.parse(
        "async def route(file, db: Session = Depends(get_db)):\n"
        "    enforce_tool_access(user, 'x', db)\n"
        "    db.commit()\n"
    ).body[0]
    good = ast.parse(
        "async def route(file, session_scope: SessionScope = Depends(get_session_scope)):\n"
        "    def _gate():\n"
        "        with session_scope() as db:\n"
        "            enforce_tool_access(user, 'x', db)\n"
        "            db.commit()\n"
        "    await asyncio.to_thread(_gate)\n"
    ).body[0]
    inline_scope = ast.parse("async def route(session_scope):\n    with session_scope() as db:\n        pass\n").body[0]
    assert len(_violations(bad)) == 3
    assert _violations(good) == []
    assert _violations(inline_scope) == ["line 2: session_scope() on the loop"]


# ---------------------------------------------------------------------------
# Event-loop probes, one per route named by C-04 (plus the two upload preflight routes).
# ---------------------------------------------------------------------------

TB_CSV = b"Account Name,Debit,Credit\nCash,100.00,0\nCommon Stock,0,100.00\n"
POPULATION_CSV = b"Item ID,Description,Amount\n" + b"".join(
    f"INV-{i},Invoice {i},{100 * i}.00\n".encode() for i in range(1, 21)
)


def _xlsx_bytes() -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["Account Name", "Debit", "Credit"])
    ws.append(["Cash", 100, 0])
    ws.append(["Common Stock", 0, 100])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


GATE_PROBES = [
    pytest.param(
        "routes.audit_pipeline.enforce_format_access",
        "/audit/trial-balance",
        {"file": ("tb.csv", TB_CSV, "text/csv")},
        {"force_resubmit": "true"},
        id="trial-balance",
    ),
    pytest.param(
        "shared.entitlement_checks.check_upload_limit",
        "/audit/ar-aging",
        {"tb_file": ("tb.csv", TB_CSV, "text/csv")},
        {},
        id="ar-aging",
    ),
    pytest.param(
        "routes.audit_flux.check_upload_limit",
        "/audit/flux",
        {"current_file": ("cur.csv", TB_CSV, "text/csv"), "prior_file": ("pri.csv", TB_CSV, "text/csv")},
        {},
        id="flux",
    ),
    pytest.param(
        "shared.entitlement_checks.check_upload_limit",
        "/audit/bank-reconciliation",
        {"bank_file": ("bank.csv", TB_CSV, "text/csv"), "ledger_file": ("gl.csv", TB_CSV, "text/csv")},
        {},
        id="bank-reconciliation",
    ),
    pytest.param(
        "shared.entitlement_checks.check_upload_limit",
        "/audit/three-way-match",
        {
            "po_file": ("po.csv", TB_CSV, "text/csv"),
            "invoice_file": ("inv.csv", TB_CSV, "text/csv"),
            "receipt_file": ("rec.csv", TB_CSV, "text/csv"),
        },
        {},
        id="three-way-match",
    ),
    pytest.param(
        "shared.entitlement_checks.check_upload_limit",
        "/audit/sampling/design",
        {"file": ("pop.csv", POPULATION_CSV, "text/csv")},
        {},
        id="sampling-design",
    ),
    pytest.param(
        "routes.currency.enforce_tool_access",
        "/audit/currency-rates",
        {"file": ("rates.csv", b"effective_date,from_currency,to_currency,rate\n", "text/csv")},
        {},
        id="currency-rates",
    ),
    pytest.param(
        "routes.audit_upload.enforce_format_access",
        "/audit/inspect-workbook",
        {"file": ("tb.csv", TB_CSV, "text/csv")},
        {},
        id="inspect-workbook",
    ),
    pytest.param(
        "routes.audit_preview.enforce_format_access",
        "/audit/preview-pdf",
        {"file": ("tb.pdf", b"%PDF-1.4 not really a pdf", "application/pdf")},
        {},
        id="preview-pdf",
    ),
]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
@pytest.mark.parametrize(("target", "url", "files", "data"), GATE_PROBES)
async def test_route_entitlement_gate_leaves_the_loop_free(override_auth_verified, target, url, files, data):
    """The tier / quota / format check (a database read) runs in the thread pool."""
    stand_in = blocking_stand_in(result=None)
    with patch(target, side_effect=stand_in):
        response = await run_probe(stand_in, lambda c: c.post(url, files=files, data=data))
    # The probe is about where the gate ran; what the route then makes of the input is not.
    assert response.status_code < 500, response.text[:300]


RECORDING_PROBES = [
    # Sprint 1044: the trial balance's run is recorded as its response starts, by the metering
    # middleware, still in the thread pool (shared/metered_delivery.py).
    pytest.param(
        "shared.metered_delivery.maybe_record_tool_run",
        "/audit/trial-balance",
        lambda: {"file": ("tb.csv", TB_CSV, "text/csv")},
        {"force_resubmit": "true"},
        id="trial-balance",
    ),
    pytest.param(
        "shared.metered_delivery.maybe_record_tool_run",
        "/audit/trial-balance",
        lambda: {
            "file": ("tb.xlsx", _xlsx_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        },
        {"force_resubmit": "true"},
        id="trial-balance-xlsx",
    ),
    pytest.param(
        "routes.audit_flux.maybe_record_tool_run",
        "/audit/flux",
        lambda: {"current_file": ("cur.csv", TB_CSV, "text/csv"), "prior_file": ("pri.csv", TB_CSV, "text/csv")},
        {},
        id="flux",
    ),
]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
@pytest.mark.parametrize(("target", "url", "make_files", "data"), RECORDING_PROBES)
async def test_route_run_recording_leaves_the_loop_free(override_auth_verified, target, url, make_files, data):
    """The run recording (a database write) runs in the thread pool."""
    stand_in = blocking_stand_in(result=None)
    files = make_files()
    with patch(target, side_effect=stand_in):
        response = await run_probe(stand_in, lambda c: c.post(url, files=files, data=data))
    assert response.status_code == 200, response.text[:300]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_trial_balance_materiality_lookup_leaves_the_loop_free(override_auth_verified):
    from shared.materiality_resolver import resolve_materiality_basis

    stand_in = blocking_stand_in(result=None)

    def held_then_real(*args, **kwargs):
        stand_in()
        return resolve_materiality_basis(*args, **kwargs)

    with patch("routes.audit_pipeline.resolve_materiality_basis", side_effect=held_then_real):
        response = await run_probe(
            stand_in,
            lambda c: c.post(
                "/audit/trial-balance",
                files={"file": ("tb.csv", TB_CSV, "text/csv")},
                data={"force_resubmit": "true"},
            ),
        )
    assert response.status_code == 200, response.text[:300]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_rate_table_save_leaves_the_loop_free(override_auth_verified):
    csv = b"effective_date,from_currency,to_currency,rate\n2026-01-01,EUR,USD,1.10\n"
    stand_in = blocking_stand_in(result=None)
    with (
        patch("routes.currency.enforce_tool_access", return_value=None),
        patch("routes.currency.set_user_rate_table", side_effect=stand_in),
    ):
        response = await run_probe(
            stand_in,
            lambda c: c.post("/audit/currency-rates", files={"file": ("rates.csv", csv, "text/csv")}),
        )
    assert response.status_code == 201, response.text[:300]
