"""Sprint 925 (launch review QP-12): a cross-origin request carrying ``Idempotency-Key`` passes CORS.

The frontend adds ``Idempotency-Key`` to retried mutations (``frontend/src/utils/authMiddleware.ts``),
but the header was not in ``allow_headers``, so the browser's preflight would be refused and the
request never sent. Latent until a caller used it; this pins it.
"""

import httpx
import pytest

from config import CORS_ORIGINS
from main import app

ORIGIN = CORS_ORIGINS[0]


@pytest.mark.asyncio
async def test_preflight_allows_idempotency_key():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.options(
            "/clients",
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type, x-csrf-token, idempotency-key",
            },
        )
    assert response.status_code == 200, response.text
    allowed = {h.strip().lower() for h in response.headers["access-control-allow-headers"].split(",")}
    assert {"idempotency-key", "content-type", "x-csrf-token"} <= allowed
    assert response.headers.get("access-control-allow-origin") == ORIGIN


@pytest.mark.asyncio
async def test_unknown_request_header_is_still_refused():
    """Adding one header must not open the list: an unlisted header still fails the preflight."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.options(
            "/clients",
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "x-not-allowed",
            },
        )
    assert response.status_code == 400
