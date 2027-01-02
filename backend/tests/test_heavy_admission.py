"""One heavy request per worker, held through the response.

The admission slot is taken once the body has arrived (or its first 16 MB) and released after the
response is sent. A second heavy request on the same worker is refused at once with 503 + Retry-After,
consumes no upload allowance and records nothing. Light endpoints never wait on it.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any
from unittest.mock import patch

import httpx
import pytest

from shared import heavy_admission as ha
from shared import parse_concurrency as pc

AP_CSV = b"Vendor Name,Amount,Payment Date,Invoice Number\nAcme,100.00,2026-01-05,1\nBeta,250.00,2026-01-06,2\n"
HOLD_SECONDS = 20.0


@pytest.fixture(autouse=True)
def _one_slot():
    previous = (ha.HEAVY_ADMISSION_LIMIT, ha.RETRY_AFTER_SECONDS)
    ha.configure(1, 10)
    yield
    ha.configure(*previous)
    assert ha.active_count() == 0, "a test left an admission slot held"
    assert ha._pending_bytes == 0, "a test left received bytes counted"


def _ap_upload(client: httpx.AsyncClient) -> Any:
    return client.post("/audit/ap-payments", files={"file": ("ap.csv", AP_CSV, "text/csv")})


class _Gate:
    """Blocks the first call until released; later calls pass straight through."""

    def __init__(self, real: Any = None) -> None:
        self.real = real
        self.calls = 0
        self.entered = threading.Event()
        self.release = threading.Event()

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        if self.calls == 1:
            self.entered.set()
            self.release.wait(HOLD_SECONDS)
        return self.real(*args, **kwargs) if self.real else None


async def _client():
    from main import app

    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


# ---------------------------------------------------------------------------
# Which endpoints are covered
# ---------------------------------------------------------------------------

# Multipart routes that are not heavy, and why.
LIGHT_UPLOADS = {"/branding/logo"}  # a logo image, capped far below the file limit


def _routes():
    from main import app
    from tests.helpers.route_inventory import api_routes

    return api_routes(app)


def test_every_file_upload_route_is_covered():
    def takes_file(route) -> bool:
        return any("UploadFile" in repr(p.field_info.annotation) for p in route.dependant.body_params)

    uploads = {r.path for r in _routes() if takes_file(r) and "POST" in r.methods}
    assert "/audit/ap-payments" in uploads and "/audit/three-way-match" in uploads, uploads
    uncovered = {p for p in uploads if not ha.is_heavy("POST", p)} - LIGHT_UPLOADS
    assert not uncovered, f"file-upload routes outside the heavy limit: {sorted(uncovered)}"


def test_every_export_generation_route_is_covered():
    exports = {
        r.path
        for r in _routes()
        if "POST" in r.methods
        and ("/export" in r.path or r.path.endswith(".csv"))
        and not r.path.startswith("/export-sharing/")
    }
    assert "/export/je-testing-memo" in exports and "/export/csv/bank-rec" in exports
    assert {p for p in exports if not ha.is_heavy("POST", p.replace("{engagement_id}", "7"))} == set()


@pytest.mark.parametrize(
    ("method", "path", "heavy"),
    [
        ("POST", "/audit/bank-reconciliation", True),
        ("POST", "/audit/three-way-match", True),
        ("POST", "/audit/compare-periods", True),
        ("POST", "/audit/compare-three-way", True),
        ("POST", "/export/pdf", True),
        ("POST", "/export/csv/je-testing", True),
        ("POST", "/audit/loan-amortization/export.pdf", True),
        ("POST", "/engagements/12/export/package", True),
        ("POST", "/auth/login", False),
        ("POST", "/auth/refresh", False),
        ("GET", "/health", False),
        ("GET", "/health/live", False),
        ("PUT", "/settings/practice", False),
        ("GET", "/upload/capabilities", False),
        ("POST", "/export-sharing/create", False),
        ("POST", "/export-sharing/abc/download", False),
        ("POST", "/branding/logo", False),
        ("GET", "/export/pdf", False),
    ],
)
def test_light_endpoints_never_take_the_slot(method, path, heavy):
    assert ha.is_heavy(method, path) is heavy


def test_limit_defaults_to_one_and_is_a_setting(monkeypatch):
    assert ha.DEFAULT_HEAVY_ADMISSION_LIMIT == 1
    monkeypatch.setenv("HEAVY_ADMISSION_LIMIT", "3")
    assert ha._read_positive_int("HEAVY_ADMISSION_LIMIT", 1) == 3
    for bad in ("0", "-2", "two", ""):
        monkeypatch.setenv("HEAVY_ADMISSION_LIMIT", bad)
        assert ha._read_positive_int("HEAVY_ADMISSION_LIMIT", 1) == 1


# ---------------------------------------------------------------------------
# Behaviour through the real app
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_second_heavy_request_is_refused_at_once_then_succeeds(override_auth_verified, db_session):
    """Held through response construction; the refusal consumes no upload allowance and records nothing."""
    from models import ToolActivity
    from shared import testing_route
    from shared.entitlement_checks import uploads_used_this_period

    user_id = override_auth_verified.id

    def used() -> int:
        db_session.expire_all()
        return uploads_used_this_period(db_session, user_id)

    def activity() -> int:
        db_session.expire_all()
        return db_session.query(ToolActivity).filter(ToolActivity.user_id == user_id).count()

    gate = _Gate(real=testing_route.prebuilt_json_response)
    allowance_checks: list[int] = []
    real_check = testing_route.check_upload_limit

    def counting_check(*args: Any, **kwargs: Any) -> Any:
        allowance_checks.append(1)
        return real_check(*args, **kwargs)

    used_before = used()
    with (
        patch("shared.testing_route.prebuilt_json_response", side_effect=gate),
        patch("shared.testing_route.check_upload_limit", side_effect=counting_check),
    ):
        async with await _client() as client:
            first = asyncio.create_task(_ap_upload(client))
            assert await asyncio.to_thread(gate.entered.wait, 30), "first request never reached its response"
            # The engine has run and the response is being built: the slot is still held.
            assert ha.active_count() == 1
            checks_while_held = len(allowance_checks)
            used_while_held = used()
            activity_while_held = activity()

            started = time.monotonic()
            refused = await _ap_upload(client)
            elapsed = time.monotonic() - started

            assert refused.status_code == 503, refused.text[:300]
            assert refused.headers["Retry-After"] == "10"
            body = refused.json()
            assert body["code"] == "SERVER_BUSY"
            assert body["retry_after"] == 10
            assert body["message"] == "The server is finishing another large analysis. Please try again in 10 seconds."
            assert elapsed < 2.0, f"the refusal waited {elapsed:.1f}s"
            # No upload allowance checked or consumed, no run recorded.
            assert len(allowance_checks) == checks_while_held
            assert used() == used_while_held
            assert activity() == activity_while_held

            gate.release.set()
            done = await first
            assert done.status_code == 200, done.text[:300]
            assert ha.active_count() == 0

            again = await _ap_upload(client)
            assert again.status_code == 200, again.text[:300]
    assert used() == used_before + 2


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_health_answers_quickly_while_a_heavy_request_runs(override_auth_verified):
    from shared import testing_route

    gate = _Gate(real=testing_route.prebuilt_json_response)
    with patch("shared.testing_route.prebuilt_json_response", side_effect=gate):
        async with await _client() as client:
            first = asyncio.create_task(_ap_upload(client))
            assert await asyncio.to_thread(gate.entered.wait, 30)
            started = time.monotonic()
            live = await client.get("/health/live")
            health = await client.get("/health")
            elapsed = time.monotonic() - started
            held = ha.active_count()
            gate.release.set()
            assert (await first).status_code == 200
    assert live.status_code == 200 and health.status_code == 200
    assert held == 1
    assert elapsed < 2.0, f"health checks took {elapsed:.1f}s while a heavy request ran"


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_slot_released_after_engine_exception(override_auth_verified):
    with patch("routes.ap_testing.run_ap_testing", side_effect=ValueError("engine failed")):
        async with await _client() as client:
            failed = await _ap_upload(client)
    assert failed.status_code == 400, failed.text[:300]
    assert ha.active_count() == 0
    async with await _client() as client:
        assert (await _ap_upload(client)).status_code == 200


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_export_generation_takes_the_slot(override_auth_verified):
    """A PDF/CSV export is refused while an analysis holds the slot."""
    from shared import testing_route

    gate = _Gate(real=testing_route.prebuilt_json_response)
    with patch("shared.testing_route.prebuilt_json_response", side_effect=gate):
        async with await _client() as client:
            first = asyncio.create_task(_ap_upload(client))
            assert await asyncio.to_thread(gate.entered.wait, 30)
            export = await client.post("/export/csv/ap-testing", json={"composite_score": {}, "test_results": []})
            gate.release.set()
            assert (await first).status_code == 200
    assert export.status_code == 503
    assert export.json()["code"] == "SERVER_BUSY"


# ---------------------------------------------------------------------------
# Raw ASGI: disconnect and cancellation
# ---------------------------------------------------------------------------


def _scope(path: str = "/audit/ap-payments", length: int | None = 100) -> dict:
    headers = [(b"content-type", b"multipart/form-data; boundary=x")]
    if length is not None:
        headers.append((b"content-length", str(length).encode()))
    return {"type": "http", "method": "POST", "path": path, "headers": headers, "state": {}}


async def _noop_send(message: dict) -> None:
    return None


def _receive_of(chunks: list[bytes], stall: bool = False):
    """A client that sends these chunks; with ``stall`` it never finishes the body."""
    left = list(chunks)

    async def receive():
        if not left:
            if stall:
                await asyncio.sleep(60)
            return {"type": "http.disconnect"}
        chunk = left.pop(0)
        return {"type": "http.request", "body": chunk, "more_body": bool(left) or stall}

    return receive


def _recorder():
    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    return sent, send


async def _echo(scope, receive, send):
    """Read the whole body and answer 200 with it."""
    from starlette.requests import Request
    from starlette.responses import Response

    await Response(await Request(scope, receive).body())(scope, receive, send)


# ---------------------------------------------------------------------------
# Receiving the body
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_body_still_arriving_does_not_hold_the_slot():
    """While one upload crawls in, another request runs."""
    mw = ha.HeavyAdmissionMiddleware(_echo)
    slow = asyncio.create_task(mw(_scope(), _receive_of([b"a"], stall=True), _noop_send))
    await asyncio.sleep(0.05)
    assert ha.active_count() == 0
    sent, send = _recorder()
    await mw(_scope(), _receive_of([b"one", b"two"]), send)
    assert sent[0]["status"] == 200
    assert sent[1]["body"] == b"onetwo"
    slow.cancel()
    with pytest.raises(asyncio.CancelledError):
        await slow


@pytest.mark.asyncio
@pytest.mark.parametrize("holds_slot", [False, True])
async def test_body_that_stalls_ends_with_408(monkeypatch, holds_slot):
    monkeypatch.setattr(ha, "BODY_WINDOW_SECONDS", 0.05)
    monkeypatch.setattr(ha, "_is_signed_in", lambda scope: True)
    if holds_slot:
        monkeypatch.setattr(ha, "PRE_ADMISSION_BYTES", 2)
    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(_scope(), _receive_of([b"abc"], stall=True), send)
    assert [m["status"] for m in sent if "status" in m] == [408]
    assert b"UPLOAD_TOO_SLOW" in sent[1]["body"]
    assert ha.active_count() == 0


@pytest.mark.asyncio
async def test_a_trickle_is_too_slow_but_a_steady_upload_is_not(monkeypatch):
    monkeypatch.setattr(ha, "BODY_WINDOW_SECONDS", 0.05)
    monkeypatch.setattr(ha, "WAITING_BYTES_PER_SECOND", 1000)

    def client(size: int, count: int):
        left = [b"x" * size] * count

        async def receive():
            await asyncio.sleep(0.02)
            left.pop()
            return {"type": "http.request", "body": b"x" * size, "more_body": bool(left)}

        return receive

    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(_scope(), client(1, 50), send)
    assert sent[0]["status"] == 408
    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(_scope(), client(5000, 20), send)
    assert sent[0]["status"] == 200
    assert len(sent[1]["body"]) == 100_000


@pytest.mark.asyncio
async def test_large_body_needs_a_signed_in_caller_before_it_takes_the_slot(monkeypatch):
    monkeypatch.setattr(ha, "PRE_ADMISSION_BYTES", 2)
    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(_scope(), _receive_of([b"abc", b"def"]), send)
    assert sent[0]["status"] == 401

    from auth import create_access_token

    token, _expires = create_access_token(1, "signed-in@example.com")
    scope = _scope()
    scope["headers"].append((b"authorization", f"Bearer {token}".encode()))
    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(scope, _receive_of([b"abc", b"def"]), send)
    assert sent[0]["status"] == 200
    assert sent[1]["body"] == b"abcdef"


@pytest.mark.asyncio
async def test_bytes_waiting_for_a_slot_are_capped(monkeypatch):
    monkeypatch.setattr(ha, "PENDING_BODY_BYTES", 4)
    sent, send = _recorder()
    await ha.HeavyAdmissionMiddleware(_echo)(_scope(), _receive_of([b"abc", b"def"]), send)
    assert sent[0]["status"] == 503


@pytest.mark.asyncio
async def test_slot_released_after_client_disconnect_mid_upload(monkeypatch):
    monkeypatch.setattr(ha, "PRE_ADMISSION_BYTES", 4)
    monkeypatch.setattr(ha, "_is_signed_in", lambda scope: True)
    from starlette.requests import ClientDisconnect, Request

    seen: list[int] = []

    async def app(scope, receive, send):
        seen.append(ha.active_count())
        await Request(scope, receive).body()  # raises ClientDisconnect

    messages = iter(
        [
            {"type": "http.request", "body": b"part", "more_body": True},
            {"type": "http.disconnect"},
        ]
    )

    async def receive():
        return next(messages)

    with pytest.raises(ClientDisconnect):
        await ha.HeavyAdmissionMiddleware(app)(_scope(), receive, _noop_send)
    assert seen == [1]
    assert ha.active_count() == 0


@pytest.mark.asyncio
async def test_slot_released_after_cancelled_request():
    entered = asyncio.Event()

    async def app(scope, receive, send):
        entered.set()
        await asyncio.sleep(60)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    task = asyncio.create_task(ha.HeavyAdmissionMiddleware(app)(_scope(length=None), receive, _noop_send))
    await asyncio.wait_for(entered.wait(), 5)
    assert ha.active_count() == 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert ha.active_count() == 0


@pytest.mark.asyncio
async def test_refused_request_reads_and_discards_its_body_then_answers():
    """The refusal never reaches the app, keeps none of the body, and answers once it ends."""
    assert ha.try_acquire(10)
    try:
        app_called = False

        async def app(scope, receive, send):
            nonlocal app_called
            app_called = True

        chunks = [
            {"type": "http.request", "body": b"a" * 1000, "more_body": True},
            {"type": "http.request", "body": b"b" * 1000, "more_body": False},
        ]
        received: list[dict] = []

        async def receive():
            msg = chunks.pop(0)
            received.append(msg)
            return msg

        sent: list[dict] = []

        async def send(message):
            sent.append(message)

        await ha.HeavyAdmissionMiddleware(app)(_scope(length=2000), receive, send)
        assert not app_called
        assert len(received) == 2
        assert sent[0]["status"] == 503
        assert (b"retry-after", b"10") in sent[0]["headers"]
    finally:
        ha.release(10)


@pytest.mark.asyncio
async def test_refused_request_whose_client_leaves_gets_no_answer():
    assert ha.try_acquire(10)
    try:

        async def app(scope, receive, send):
            raise AssertionError("refused request reached the app")

        async def receive():
            return {"type": "http.disconnect"}

        sent: list[dict] = []

        async def send(message):
            sent.append(message)

        await ha.HeavyAdmissionMiddleware(app)(_scope(), receive, send)
        assert sent == []
    finally:
        ha.release(10)


@pytest.mark.asyncio
async def test_light_request_passes_while_slot_is_held():
    assert ha.try_acquire(10)
    try:
        called = []

        async def app(scope, receive, send):
            called.append(scope["path"])

        await ha.HeavyAdmissionMiddleware(app)(
            {"type": "http", "method": "GET", "path": "/health", "headers": []}, None, _noop_send
        )
        assert called == ["/health"]
    finally:
        ha.release(10)


# ---------------------------------------------------------------------------
# Memory return
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_memory_released_after_the_response_not_after_the_parse(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(pc, "release_memory", lambda: calls.append("parse") or True)
    monkeypatch.setattr(ha, "release_memory", lambda: calls.append("admission") or True)

    def parse_in_thread():
        with pc.parse_slot():
            pass

    async def app(scope, receive, send):
        # The parse runs in a worker thread, as the routes do.
        await asyncio.to_thread(parse_in_thread)
        calls.append("response")

    await ha.HeavyAdmissionMiddleware(app)(_scope(), _receive_of([b"x"]), _noop_send)
    await asyncio.sleep(0.2)  # the release runs in the default executor
    assert calls == ["response", "admission"]


def test_parse_slot_still_releases_memory_outside_an_admitted_request(monkeypatch):
    calls: list[int] = []
    monkeypatch.setattr(pc, "release_memory", lambda: calls.append(1) or True)
    with pc.parse_slot():
        pass
    assert calls == [1]
