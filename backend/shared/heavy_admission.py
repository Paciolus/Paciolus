"""One heavy operation per worker, admitted before the request body is read (Sprint 1013).

A heavy request (a file analysis, a multi-file or multi-period comparison, or a PDF/CSV export)
holds an admission slot from before its body is read until its response has been sent. The
slot covers reading the multipart body, parsing it, running the engine, and validating and
encoding the response, which is where the memory goes. A request that can't be admitted is
refused at once with 503, ``Retry-After`` and a plain message. It never reaches the route, so
it consumes no upload allowance and records no tool run.

The parse slot in ``shared.parse_concurrency`` only covered the parse. It was released before
the engine created its flags and before the response was built, so two large analyses could
overlap at full size.

Settings (read once at import):
    HEAVY_ADMISSION_LIMIT                 heavy requests one worker runs at once, default 1
    HEAVY_ADMISSION_RETRY_AFTER_SECONDS   the delay a refused request is told to wait, default 10

The limit is per worker process. Two Gunicorn workers admit two heavy requests between them.

Size: the declared ``Content-Length`` is recorded with each slot, or ``MAX_REQUEST_BODY_BYTES``
when the request doesn't declare one (chunked upload). The limit counts operations, not bytes.
Requests over the body-size limit never get here: ``MaxBodySizeMiddleware`` sits outside this
middleware and refuses them first.

Light endpoints (sign-in, health checks, settings, reads) never touch the slot: only the
methods and paths in ``is_heavy`` do.

Refusal: the refused request's body is read and discarded chunk by chunk, without waiting for a
slot, and the 503 is sent when the body ends. Nothing is kept, so a refused upload costs no
memory and no worker thread. The 503 is not sent before the body is read because uvicorn stops
delivering the body once a response is complete and can close the connection while the browser
is still uploading, which the browser reports as a network error instead of the 503.

Memory return: when the last slot in a process is released, ``release_memory`` (garbage
collection and ``malloc_trim``) runs in a worker thread. By then the response has been sent
and the request's large objects are unreachable. While a slot is held, the parse slot skips
its own release, which used to run while the engine still held the parsed rows (see
``parse_concurrency.admission_held``).
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import threading
from collections.abc import MutableMapping
from typing import Any

from starlette.responses import JSONResponse

from security_middleware import MAX_REQUEST_BODY_BYTES
from shared.error_responses import error_body, resolve_request_id
from shared.parse_concurrency import admission_held, release_memory

logger = logging.getLogger(__name__)

DEFAULT_HEAVY_ADMISSION_LIMIT = 1
DEFAULT_RETRY_AFTER_SECONDS = 10
SERVER_BUSY_CODE = "SERVER_BUSY"
# A refused request's body is read and discarded for at most this long before the 503 is sent.
REFUSED_BODY_DRAIN_SECONDS = 300.0


def _read_positive_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("%s=%r is not an integer — using %d", name, raw, default)
        return default
    return value if value >= 1 else default


HEAVY_ADMISSION_LIMIT = _read_positive_int("HEAVY_ADMISSION_LIMIT", DEFAULT_HEAVY_ADMISSION_LIMIT)
RETRY_AFTER_SECONDS = _read_positive_int("HEAVY_ADMISSION_RETRY_AFTER_SECONDS", DEFAULT_RETRY_AFTER_SECONDS)


def busy_message(retry_after: int) -> str:
    return f"The server is finishing another large analysis. Please try again in {retry_after} seconds."


# ---------------------------------------------------------------------------
# Which requests are heavy
# ---------------------------------------------------------------------------

# File analyses (multipart uploads). Every one reads the whole file into memory and parses it.
HEAVY_UPLOAD_PATHS: frozenset[str] = frozenset(
    {
        "/audit/trial-balance",
        "/audit/inspect-workbook",
        "/audit/preflight",
        "/audit/preview-pdf",
        "/audit/population-profile",
        "/audit/expense-category-analytics",
        "/audit/accrual-completeness",
        "/audit/journal-entries",
        "/audit/journal-entries/sample",
        "/audit/journal-entries/sample/preview",
        "/audit/ap-payments",
        "/audit/payroll-testing",
        "/audit/revenue-testing",
        "/audit/fixed-assets",
        "/audit/inventory-testing",
        "/audit/sampling/design",
        "/audit/sampling/evaluate",
        "/audit/currency-rates",
        # Multi-file analyses.
        "/audit/ar-aging",
        "/audit/bank-reconciliation",
        "/audit/three-way-match",
        "/audit/flux",
    }
)

# Multi-period comparisons (two or three trial balances posted as JSON).
HEAVY_COMPARISON_PATHS: frozenset[str] = frozenset(
    {
        "/audit/compare",
        "/audit/compare-periods",
        "/audit/compare-three-way",
    }
)

# PDF, CSV and workbook export generation.
_HEAVY_EXPORT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^/export/"),  # memos, reports, CSVs, workbooks (not /export-sharing/)
    re.compile(r"^/audit/[a-z0-9-]+/export\.(csv|pdf|xlsx)$"),
    re.compile(r"^/audit/sod/analyze\.csv$"),
    re.compile(r"^/engagements/\d+/export/"),
)


def is_heavy(method: str, path: str) -> bool:
    """True when the request takes a heavy admission slot. Every heavy endpoint is a POST."""
    if method != "POST":
        return False
    if path in HEAVY_UPLOAD_PATHS or path in HEAVY_COMPARISON_PATHS:
        return True
    return any(p.match(path) for p in _HEAVY_EXPORT_PATTERNS)


# ---------------------------------------------------------------------------
# The slot
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_active = 0
_active_bytes = 0


def configure(limit: int, retry_after: int | None = None) -> None:
    """Replace the limit. For tests only — production reads the environment at import."""
    global HEAVY_ADMISSION_LIMIT, RETRY_AFTER_SECONDS
    HEAVY_ADMISSION_LIMIT = max(1, limit)
    if retry_after is not None:
        RETRY_AFTER_SECONDS = max(1, retry_after)


def active_count() -> int:
    """Heavy requests this process is running now."""
    return _active


def try_acquire(declared_bytes: int) -> bool:
    """Take a slot without waiting. False when the process is at its limit."""
    global _active, _active_bytes
    with _lock:
        if _active >= HEAVY_ADMISSION_LIMIT:
            return False
        _active += 1
        _active_bytes += declared_bytes
        return True


def release(declared_bytes: int) -> None:
    """Give the slot back. The last one out returns freed memory to the OS, off the event loop."""
    global _active, _active_bytes
    with _lock:
        _active -= 1
        _active_bytes -= declared_bytes
        last_out = _active == 0
    if not last_out:
        return
    try:
        asyncio.get_running_loop().run_in_executor(None, release_memory)
    except RuntimeError:
        release_memory()


def _declared_length(scope: MutableMapping[str, Any]) -> int | None:
    for key, value in scope.get("headers", []):
        if key.lower() == b"content-length":
            try:
                length = int(value.decode("latin-1"))
            except ValueError:
                return None
            return length if length >= 0 else None
    return None


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------


class HeavyAdmissionMiddleware:
    """Admit at most ``HEAVY_ADMISSION_LIMIT`` heavy requests per process; refuse the rest at once."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not is_heavy(scope.get("method", ""), scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        declared = _declared_length(scope)
        allowance = declared if declared is not None else MAX_REQUEST_BODY_BYTES

        if not try_acquire(allowance):
            await self._refuse(scope, receive, send, declared)
            return

        token = admission_held.set(True)
        try:
            await self.app(scope, receive, send)
        finally:
            admission_held.reset(token)
            release(allowance)

    async def _refuse(self, scope: MutableMapping[str, Any], receive: Any, send: Any, declared: int | None) -> None:
        retry_after = RETRY_AFTER_SECONDS
        message = busy_message(retry_after)
        logger.warning(
            "upload.admission.refused path=%s active=%d limit=%d declared_bytes=%s",
            scope.get("path", ""),
            _active,
            HEAVY_ADMISSION_LIMIT,
            declared if declared is not None else "unknown",
        )
        rid = resolve_request_id(scope)
        body = error_body(503, message, request_id=rid, code=SERVER_BUSY_CODE)
        body["retry_after"] = retry_after
        response = JSONResponse(
            status_code=503,
            content=body,
            headers={"Retry-After": str(retry_after), "X-Request-ID": rid},
        )
        if not await _drain_body(receive):
            return  # the client went away; there is no one to answer
        await response(scope, receive, send)


async def _drain_body(receive: Any) -> bool:
    """Read and discard a refused request's body. False when the client disconnected."""

    async def _drain() -> bool:
        while True:
            message = await receive()
            if message.get("type") == "http.disconnect":
                return False
            if message.get("type") == "http.request" and not message.get("more_body", False):
                return True

    try:
        return await asyncio.wait_for(_drain(), timeout=REFUSED_BODY_DRAIN_SECONDS)
    except asyncio.TimeoutError:
        return True  # answer anyway; the body-size limit bounds what was read
