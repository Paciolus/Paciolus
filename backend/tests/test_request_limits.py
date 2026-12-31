"""Each kind of request has its own body limit, checked before the body is parsed.

Files keep 110 MB. A new route is limited to 1 MB unless ``shared.request_limits`` says otherwise.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import UploadFile

from database import get_db
from main import app
from security_middleware import MAX_REQUEST_BODY_BYTES, MaxBodySizeMiddleware
from shared import request_limits as limits
from shared.request_limits import KIB, MIB, body_limit, count_json_values
from tests.helpers.route_inventory import api_routes

# A logo is at most 500 KB, so it fits the default limit.
SMALL_FILE_ROUTES = {"/branding/logo"}


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "7", path)


def _takes_a_file(route) -> bool:
    return any("UploadFile" in str(p.annotation) for p in inspect.signature(route.endpoint).parameters.values())


def test_every_route_that_takes_a_file_has_the_upload_limit():
    uploads = {r.path for r in api_routes(app) if _takes_a_file(r)}
    assert len(uploads) >= 20, "the inventory no longer finds the upload routes"
    assert UploadFile.__name__ == "UploadFile"
    small = {p for p in uploads if body_limit("POST", p).max_bytes < MAX_REQUEST_BODY_BYTES}
    assert small == SMALL_FILE_ROUTES


def test_listed_paths_are_real_routes():
    paths = {r.path for r in api_routes(app)}
    assert limits.ROW_ENTRY_PATHS | limits.UPLOAD_PATHS | {limits.SHARE_CREATE_PATH} <= paths


@pytest.mark.parametrize(
    ("method", "path", "expected"),
    [
        ("POST", "/audit/journal-entries", 110 * MIB),
        ("POST", "/upload/bulk", 110 * MIB),
        ("POST", "/auth/login", 64 * KIB),
        ("POST", "/auth/register", 64 * KIB),
        ("POST", "/auth/refresh", 64 * KIB),
        ("POST", "/contact/submit", 64 * KIB),
        ("POST", "/waitlist", 64 * KIB),
        ("POST", "/export-sharing/abc_-123/download", 64 * KIB),
        ("POST", "/export/csv/je-testing", 64 * MIB),
        ("POST", "/export/pdf", 64 * MIB),
        ("POST", "/audit/compare-three-way", 64 * MIB),
        ("POST", "/audit/form-1099/export.csv", 64 * MIB),
        ("POST", "/audit/intercompany-elimination", 32 * MIB),
        ("POST", "/audit/sod/analyze", 32 * MIB),
        ("POST", "/billing/webhook", 1 * MIB),
        ("POST", "/clients", 1 * MIB),
        ("PUT", "/branding/", 1 * MIB),
        ("GET", "/audit/journal-entries", 1 * MIB),
        ("POST", "/not/a/route", 1 * MIB),
    ],
)
def test_limit_for_each_kind_of_request(method, path, expected):
    assert body_limit(method, path).max_bytes == expected


def test_every_export_route_accepts_a_large_result():
    exports = {
        _concrete(r.path)
        for r in api_routes(app)
        if "POST" in r.methods and ("/export/" in r.path or r.path.endswith((".csv", ".pdf", ".xlsx")))
    }
    assert len(exports) >= 40
    assert {body_limit("POST", p).max_bytes for p in exports} == {limits.RESULTS_BODY_BYTES}


def test_a_shared_report_of_50_mb_fits_as_base64():
    # Base64 carries 3 bytes in 4 characters: 50 MB of file is 50 x 4 / 3 = 66.7 MB of text.
    fifty_mb_as_base64 = 50 * MIB * 4 // 3 + 4
    assert body_limit("POST", "/export-sharing/create").max_bytes > fifty_mb_as_base64 + 64 * KIB


def test_json_values_are_brackets_and_commas():
    # [ { "a" , ... } ] : one list, one object, and one comma for the second member.
    assert count_json_values(b'[{"a":1,"b":2}]') == 3
    assert count_json_values(b"[[],[],[]]") == 6  # four lists and two commas


# --- the middleware ------------------------------------------------------------------------------------


async def _reads_the_body(scope, receive, send) -> None:
    while (await receive()).get("more_body"):
        pass
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


async def _post(path: str, chunks: list[bytes]) -> int:
    """POST ``chunks`` without a Content-Length, so only the streaming count can refuse it."""

    async def body() -> AsyncIterator[bytes]:
        for chunk in chunks:
            yield chunk

    transport = httpx.ASGITransport(app=MaxBodySizeMiddleware(_reads_the_body))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return (await client.post(path, content=body())).status_code


@pytest.mark.asyncio
async def test_a_streamed_body_is_stopped_one_byte_past_the_limit():
    at_limit = [b"x" * (32 * KIB), b"x" * (32 * KIB)]
    assert await _post("/auth/login", at_limit) == 200
    assert await _post("/auth/login", [*at_limit, b"x"]) == 413
    assert await _post("/clients", [b"x" * MIB]) == 200
    assert await _post("/clients", [b"x" * MIB, b"x"]) == 413


@pytest.mark.asyncio
async def test_a_large_file_still_uploads():
    assert await _post("/audit/journal-entries", [b"[" * MIB] * 8) == 200


@pytest.mark.asyncio
async def test_a_large_json_body_is_also_limited_by_its_number_of_values(monkeypatch):
    monkeypatch.setattr(limits, "RESULTS_LIMIT", limits.BodyLimit(limits.RESULTS_BODY_BYTES, max_json_values=1_000))
    # "[]," is one bracket and one comma: 2 values. 500 of them are 1,000 values, the limit.
    assert await _post("/export/csv/je-testing", [b"[]," * 250, b"[]," * 250]) == 200
    assert await _post("/export/csv/je-testing", [b"[]," * 250, b"[]," * 250, b"["]) == 413


@pytest.mark.asyncio
async def test_the_app_refuses_an_oversized_sign_in_and_reads_an_ordinary_one(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            big = await client.post("/auth/login", json={"email": "a@example.com", "password": "x" * (64 * KIB)})
            ordinary = await client.post("/auth/login", json={"email": "a@example.com", "password": "x" * 40})
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert big.status_code == 413
    assert big.json()["code"] == "PAYLOAD_TOO_LARGE"
    assert ordinary.status_code == 401
