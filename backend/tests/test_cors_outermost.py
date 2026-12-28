"""Sprint 910 (QE-5): CORS is the outermost middleware.

Responses that a middleware builds on its own — CSRF 403, body-size 413,
default rate-limit 429 — used to leave the app without CORS headers, because
``CORSMiddleware`` sat inside those middlewares. A browser hides a cross-origin
response that has no ``Access-Control-Allow-Origin``, so the frontend saw a
network error and told the user "Unable to connect to server" instead of the
real message. These tests send each of those responses cross-origin and check
that the browser would be allowed to read it.
"""

import httpx
import pytest
from fastapi.middleware.cors import CORSMiddleware

from config import CORS_ORIGINS
from database import get_db
from main import app

ORIGIN = CORS_ORIGINS[0]
UNLISTED_ORIGIN = "https://not-an-allowed-origin.example"


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _assert_readable_cross_origin(response: httpx.Response) -> None:
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_cors_is_the_outermost_user_middleware():
    """``user_middleware[0]`` is the outermost layer (``add_middleware`` inserts at 0).

    Sprint 1044: the metering middleware sits outside CORS. It never builds a response (it only
    records a delivered run as the response starts), so every response a middleware builds still
    passes out through CORS.
    """
    from shared.metered_delivery import MeteredDeliveryMiddleware

    assert app.user_middleware[0].cls is MeteredDeliveryMiddleware
    assert app.user_middleware[1].cls is CORSMiddleware
    assert sum(1 for m in app.user_middleware if m.cls is CORSMiddleware) == 1


@pytest.mark.asyncio
async def test_csrf_403_carries_cors_headers():
    """A state-changing request without a CSRF token is refused by CSRFMiddleware."""
    async with _client() as client:
        response = await client.post(
            "/auth/logout",
            headers={"Origin": ORIGIN, "Authorization": "Bearer not-a-real-token"},
            json={},
        )
    assert response.status_code == 403
    _assert_readable_cross_origin(response)


@pytest.mark.asyncio
async def test_body_size_413_carries_cors_headers():
    """MaxBodySizeMiddleware rejects on Content-Length before reading the body."""
    async with _client() as client:
        response = await client.post(
            "/audit/trial-balance",
            headers={"Origin": ORIGIN, "Content-Length": str(500 * 1024 * 1024)},
            content=b"",
        )
    assert response.status_code == 413
    _assert_readable_cross_origin(response)


@pytest.mark.asyncio
@pytest.mark.usefixtures("limiter_enabled")
async def test_default_rate_limit_429_carries_cors_headers(db_session):
    """DefaultLimitMiddleware answers the 61st call itself; the body must reach the browser."""
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with _client() as client:
            responses = [await client.get("/benchmarks/industries", headers={"Origin": ORIGIN}) for _ in range(61)]
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert responses[0].status_code == 200
    assert responses[-1].status_code == 429
    _assert_readable_cross_origin(responses[-1])


@pytest.mark.asyncio
@pytest.mark.usefixtures("limiter_enabled")
async def test_preflight_is_answered_before_rate_limiting(db_session):
    """Preflights never reach the limiter, so they cannot spend the caller's budget."""
    preflight_headers = {"Origin": ORIGIN, "Access-Control-Request-Method": "GET"}
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with _client() as client:
            preflights = [await client.options("/benchmarks/industries", headers=preflight_headers) for _ in range(70)]
            after = await client.get("/benchmarks/industries", headers={"Origin": ORIGIN})
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert {r.status_code for r in preflights} == {200}
    assert after.status_code == 200


@pytest.mark.asyncio
async def test_unlisted_origin_still_gets_no_allow_origin():
    """Moving CORS outward must not widen it: an unlisted origin is still not allowed."""
    async with _client() as client:
        response = await client.post("/auth/logout", headers={"Origin": UNLISTED_ORIGIN}, json={})
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers
