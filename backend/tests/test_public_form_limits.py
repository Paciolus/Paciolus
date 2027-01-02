"""The routes used before signing in are limited per address, whoever the caller is.

Two limits apply: a coarse one counted before the body is read, and each route's own.
"""

from __future__ import annotations

import httpx
import pytest

from auth import create_access_token
from database import get_db
from main import app
from shared import rate_limits
from shared.rate_limits import PublicFormLimitMiddleware, _public_form_scope, limiter

pytestmark = pytest.mark.usefixtures("limiter_enabled")


@pytest.fixture
def api(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    app.dependency_overrides.pop(get_db, None)


def _bearer(user) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.email, user.password_changed_at, tier=user.tier.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "body", "allowed"),
    [
        ("/auth/login", {"email": "nobody@example.com", "password": "wrong"}, 5),
        ("/auth/verify-email", {"token": "x"}, 5),
        ("/auth/forgot-password", {"email": "nobody@example.com"}, 5),
        ("/auth/reset-password", {"token": "x", "new_password": "NewSecure9!"}, 5),
        ("/auth/cancel-email-change", {"token": "x"}, 5),
        ("/waitlist", {"email": "nobody@example.com"}, 3),
    ],
)
async def test_holding_a_session_gives_no_further_attempts(api, make_user, path, body, allowed):
    first = make_user(email="first@example.com")
    second = make_user(email="second@example.com")
    # The address uses its whole minute as one signed-in user ...
    used = [(await api.post(path, json=body, headers=_bearer(first))).status_code for _ in range(allowed)]
    assert 429 not in used
    # ... and has nothing left as another user, or signed out.
    assert (await api.post(path, json=body, headers=_bearer(second))).status_code == 429
    assert (await api.post(path, json=body)).status_code == 429


def test_which_requests_count_as_public_forms():
    assert _public_form_scope("POST", "/auth/login") == "/auth/login"
    # Every link shares one counter: a new token is not a new allowance.
    assert _public_form_scope("POST", "/export-sharing/aaa/download") == _public_form_scope(
        "POST", "/export-sharing/bbb/download"
    )
    for method, path in [
        ("POST", "/billing/webhook"),
        ("POST", "/auth/refresh"),
        ("GET", "/export-sharing/aaa/download"),
        ("POST", "/audit/journal-entries"),
    ]:
        assert _public_form_scope(method, path) is None, path


class _Recorder:
    """An app that notes whether it was reached and reads the body."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, scope, receive, send) -> None:
        self.calls += 1
        await receive()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})


async def _call(middleware, path: str, client_ip: str) -> tuple[int, bool]:
    """One POST; returns (status, was the body read)."""
    read = False
    status = 0

    async def receive():
        nonlocal read
        read = True
        return {"type": "http.request", "body": b"{}", "more_body": False}

    async def send(message):
        nonlocal status
        if message["type"] == "http.response.start":
            status = message["status"]

    scope = {"type": "http", "method": "POST", "path": path, "headers": [], "client": (client_ip, 1), "state": {}}
    await middleware(scope, receive, send)
    return status, read


@pytest.mark.asyncio
async def test_an_address_over_the_limit_is_refused_without_reading_the_body(monkeypatch):
    monkeypatch.setattr(rate_limits, "RATE_LIMIT_PUBLIC_FORM", "2/minute")
    inner = _Recorder()
    middleware = PublicFormLimitMiddleware(inner)
    results = [await _call(middleware, "/contact/submit", "198.51.100.1") for _ in range(3)]
    assert results == [(200, True), (200, True), (429, False)]
    assert inner.calls == 2
    # Another address, another form, and the Stripe webhook are unaffected.
    assert await _call(middleware, "/contact/submit", "198.51.100.2") == (200, True)
    assert await _call(middleware, "/waitlist", "198.51.100.1") == (200, True)
    assert {(await _call(middleware, "/billing/webhook", "198.51.100.1"))[0] for _ in range(5)} == {200}


@pytest.mark.asyncio
async def test_a_counter_outage_does_not_close_the_sign_in_page(monkeypatch):
    def broken(*_args, **_kwargs):
        raise ConnectionError("storage down")

    monkeypatch.setattr(limiter.limiter, "hit", broken)
    assert await _call(PublicFormLimitMiddleware(_Recorder()), "/auth/login", "198.51.100.3") == (200, True)


def test_the_first_limit_is_above_every_limit_those_routes_already_have():
    allowed = int(rate_limits.RATE_LIMIT_PUBLIC_FORM.split("/")[0])
    policies = rate_limits.get_tier_policies()
    # A share download uses the export limit of the caller's plan; the others use 5 or 3 a minute.
    assert allowed >= max(int(tier["export"].split("/")[0]) for tier in policies.values())
