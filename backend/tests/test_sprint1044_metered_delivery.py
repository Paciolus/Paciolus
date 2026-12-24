"""Sprint 1044 (pre-launch order 39, item 39A): a failed or cancelled analysis uses no upload.

The 2 GB load test (order 19, item 6.5) found that a cancelled request, a worker killed after the
engine finished, and an error while building the response all advanced the upload counter,
because the routes recorded success before the response was built. The rule
(``shared.entitlement_checks.uploads_used_this_period``) is that a run that fails costs nothing.

A successful run is now queued (``shared.metered_delivery``) and recorded by
``MeteredDeliveryMiddleware`` when its 2xx response starts, if the client is still connected.

For the testing route (AP), three-way match and bank reconciliation, through ``main.app``:
- a run whose response encoding raises records nothing;
- a cancelled request (the client disconnected while the analysis ran) records nothing;
- a delivered run records exactly once (one upload, one ToolActivity row).
And for every route: ``consumes_upload=True`` and ``consume_upload(`` appear only in the shared
path, so a new route can't record early.
"""

from __future__ import annotations

import ast
import asyncio
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest

_BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND))

from tests.test_sprint1009_prebuilt_responses import _ap, _bank_rec, _three_way_match  # noqa: E402
from tests.test_sprint_790_upload_metering import _counter, _override, _subscribe  # noqa: E402

_TOOLS = [
    ("/audit/ap-payments", _ap(40), "ap_testing"),
    ("/audit/three-way-match", _three_way_match(40), "three_way_match"),
    ("/audit/bank-reconciliation", _bank_rec(40), "bank_reconciliation"),
]
_IDS = ["testing-route", "three-way-match", "bank-reconciliation"]


def _activity_rows(db_session, user_id: int, tool_name: str) -> int:
    from sqlalchemy import text

    return db_session.execute(
        text("SELECT COUNT(*) FROM tool_activities WHERE user_id = :u AND tool_name = :t"),
        {"u": user_id, "t": tool_name},
    ).scalar_one()


async def _post(app, path: str, files: dict) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post(path, files=files)


async def _post_then_disconnect(app, path: str, files: dict) -> list[dict[str, Any]]:
    """Send the request over raw ASGI; once the body is read, the client is gone (as uvicorn reports it)."""
    request = httpx.Request("POST", f"http://test{path}", files=files)
    body = request.read()
    headers = [(k.lower().encode(), v.encode()) for k, v in request.headers.items()]
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [*headers, (b"host", b"test")],
        "client": ("127.0.0.1", 50000),
        "server": ("test", 80),
        "state": {},
    }
    delivered = False

    async def receive() -> dict[str, Any]:
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    sent: list[dict[str, Any]] = []

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await app(scope, receive, send)
    return sent


@pytest.mark.usefixtures("bypass_csrf")
class TestDeliveredRunsOnly:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("path,files,tool", _TOOLS, ids=_IDS)
    async def test_a_delivered_run_records_exactly_once(self, path, files, tool, make_user, db_session):
        user = make_user(email=f"m1044-ok-{tool}@example.com")
        _subscribe(db_session, user, used=3)
        app = _override(user, db_session)
        try:
            response = await _post(app, path, files)
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 200, response.text[:300]
        assert _counter(db_session, user.id) == 4
        assert _activity_rows(db_session, user.id, tool) == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path,files,tool", _TOOLS, ids=_IDS)
    async def test_a_run_whose_encoding_raises_records_nothing(self, path, files, tool, make_user, db_session):
        user = make_user(email=f"m1044-enc-{tool}@example.com")
        _subscribe(db_session, user, used=3)
        app = _override(user, db_session)
        try:
            with patch(
                "shared.json_response_builder.restore_exact_numbers", side_effect=RuntimeError("encoding failed")
            ):
                response = await _post(app, path, files)
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 500
        assert _counter(db_session, user.id) == 3
        assert _activity_rows(db_session, user.id, tool) == 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path,files,tool", _TOOLS, ids=_IDS)
    async def test_a_cancelled_request_records_nothing(self, path, files, tool, make_user, db_session):
        user = make_user(email=f"m1044-gone-{tool}@example.com")
        _subscribe(db_session, user, used=3)
        app = _override(user, db_session)
        try:
            sent = await _post_then_disconnect(app, path, files)
        finally:
            app.dependency_overrides.clear()
        # The analysis ran to the end (the response was built); nobody was there to receive it.
        assert any(m["type"] == "http.response.start" and m["status"] == 200 for m in sent)
        assert _counter(db_session, user.id) == 3
        assert _activity_rows(db_session, user.id, tool) == 0

    @pytest.mark.asyncio
    async def test_a_json_tool_counts_once_when_delivered(self, make_user, db_session):
        """A sync route (run in the thread pool) queues into the same request: the context is shared."""
        from tests.test_sprint_790_upload_metering import _book_to_tax_payload

        user = make_user(email="m1044-json@example.com")
        _subscribe(db_session, user, used=1)
        app = _override(user, db_session)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/book-to-tax", json=_book_to_tax_payload())
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 200, response.text[:300]
        assert _counter(db_session, user.id) == 2


class TestQueue:
    def test_queuing_outside_a_request_raises(self):
        from shared.metered_delivery import MeteringOutsideRequestError, record_run_on_delivery

        with pytest.raises(MeteringOutsideRequestError):
            record_run_on_delivery(lambda: None, None, 1, "ap_testing")  # type: ignore[arg-type,return-value]

    def test_middleware_runs_outside_the_exact_number_rewrite(self):
        """It must see ``http.response.start`` only once the whole body is built."""
        from main import app
        from shared.exact_json import ExactNumberMiddleware
        from shared.metered_delivery import MeteredDeliveryMiddleware

        order = [m.cls for m in app.user_middleware]  # outermost first
        assert MeteredDeliveryMiddleware in order
        assert order.index(MeteredDeliveryMiddleware) < order.index(ExactNumberMiddleware)

    @pytest.mark.asyncio
    async def test_non_2xx_responses_discard_the_queue(self):
        from shared.metered_delivery import MeteredDeliveryMiddleware, _queue

        ran: list[int] = []

        async def inner(scope, receive, send):
            _queue(lambda: ran.append(1))
            await send({"type": "http.response.start", "status": 500, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        async def receive():
            await asyncio.sleep(3600)

        async def send(message):
            return None

        await MeteredDeliveryMiddleware(inner)({"type": "http"}, receive, send)
        assert ran == []


# ─────────────────────────── The shared path is the only path ───────────────────────────

_SHARED_PATH = {"shared/metered_delivery.py", "shared/tool_run_recorder.py"}


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def test_only_the_shared_path_consumes_uploads():
    """A route that records ``consumes_upload=True`` itself would record before its response is sent."""
    offenders: list[str] = []
    for sub in ("routes", "shared", "services"):
        for path in sorted((_BACKEND / sub).rglob("*.py")):
            rel = path.relative_to(_BACKEND).as_posix()
            if rel in _SHARED_PATH:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if _call_name(node.func) in ("consume_upload", "increment_upload_count"):
                    offenders.append(f"{rel}:{node.lineno} {_call_name(node.func)}()")
                for kw in node.keywords:
                    if kw.arg == "consumes_upload" and not (
                        isinstance(kw.value, ast.Constant) and kw.value.value is False
                    ):
                        offenders.append(f"{rel}:{node.lineno} consumes_upload=")
    assert not offenders, (
        "Record a successful run with shared.metered_delivery.record_run_on_delivery (or "
        f"consume_upload_on_delivery), which records it when the response is sent: {offenders}"
    )
