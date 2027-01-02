"""One heavy operation per worker, admitted once its request body has arrived.

A heavy request (a file analysis, a multi-file or multi-period comparison, or a PDF/CSV export)
holds an admission slot until its response has been sent. The slot covers parsing the body,
running the engine, and validating and encoding the response, which is where the memory goes. A request that can't be admitted is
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

Receiving the body: the slot is for work, so a slow connection must not hold it. A body of up to
``PRE_ADMISSION_BYTES`` is received in full first. A larger one takes the slot when that much has
arrived, and only for a signed-in caller. Bodies waiting here are kept in memory (an upload is never
written to disk), at most ``PENDING_BODY_BYTES`` per process. A body must keep arriving at a minimum
rate, higher once it holds the slot, or the request ends with 408.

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
its own release, which would run while the engine still holds the parsed rows (see
``parse_concurrency.admission_held``).
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import threading
from collections import deque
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
# How much of a body is received before the request asks for a slot, and how much one process keeps
# for all the requests in that state.
PRE_ADMISSION_BYTES = 16 * 1024 * 1024
PENDING_BODY_BYTES = 48 * 1024 * 1024
# Every window of this many seconds must bring at least rate x window bytes, or the rest of the body.
BODY_WINDOW_SECONDS = 30.0
WAITING_BYTES_PER_SECOND = 10 * 1024
ADMITTED_BYTES_PER_SECOND = 100 * 1024
TOO_SLOW_CODE = "UPLOAD_TOO_SLOW"
TOO_SLOW_MESSAGE = "The upload stopped or was too slow to finish. Check your connection and try again."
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
# Receiving the body
# ---------------------------------------------------------------------------

_pending_bytes = 0


class _BodyTooSlow(Exception):
    """The body did not arrive at the minimum rate."""


class _PacedReceive:
    """``receive`` with a minimum rate. Raises ``_BodyTooSlow`` when a window brings too little."""

    def __init__(self, receive: Any) -> None:
        self._receive = receive
        self._rate = WAITING_BYTES_PER_SECOND
        self._start_window()

    def _start_window(self) -> None:
        self._deadline = asyncio.get_running_loop().time() + BODY_WINDOW_SECONDS
        self._in_window = 0

    def admitted(self) -> None:
        """From here on the body holds the slot, so it must arrive faster."""
        self._rate = ADMITTED_BYTES_PER_SECOND
        self._start_window()

    async def next(self) -> MutableMapping[str, Any]:
        remaining = self._deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            if self._in_window < self._rate * BODY_WINDOW_SECONDS:
                raise _BodyTooSlow
            self._start_window()
            remaining = BODY_WINDOW_SECONDS
        while True:
            try:
                message: MutableMapping[str, Any] = await asyncio.wait_for(self._receive(), timeout=remaining)
                break
            except asyncio.TimeoutError:
                if self._in_window < self._rate * BODY_WINDOW_SECONDS:
                    raise _BodyTooSlow from None
                self._start_window()
                remaining = BODY_WINDOW_SECONDS
        self._in_window += len(message.get("body", b""))
        return message


def _is_signed_in(scope: MutableMapping[str, Any]) -> bool:
    """A valid access token is present. The route still does the full account check."""
    from starlette.requests import Request

    from auth import decode_access_token
    from security_middleware import _extract_access_token

    token = _extract_access_token(Request(scope))
    return token is not None and decode_access_token(token) is not None


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------


class HeavyAdmissionMiddleware:
    """Admit at most ``HEAVY_ADMISSION_LIMIT`` heavy requests per process; refuse the rest at once."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: MutableMapping[str, Any], receive: Any, send: Any) -> None:
        global _pending_bytes
        if scope["type"] != "http" or not is_heavy(scope.get("method", ""), scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        declared = _declared_length(scope)
        allowance = declared if declared is not None else MAX_REQUEST_BODY_BYTES
        paced = _PacedReceive(receive)
        early: deque[bytes] = deque()
        held = 0
        complete = False
        try:
            while not complete and held < PRE_ADMISSION_BYTES:
                message = await paced.next()
                if message.get("type") == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                complete = not message.get("more_body", False)
                if _pending_bytes + len(chunk) > PENDING_BODY_BYTES:
                    early.clear()
                    _pending_bytes, held = _pending_bytes - held, 0
                    await self._refuse(scope, receive, send, declared, body_complete=complete)
                    return
                early.append(chunk)
                held += len(chunk)
                _pending_bytes += len(chunk)

            if not complete and not _is_signed_in(scope):
                await _respond(scope, send, 401, "Not authenticated", "UNAUTHORIZED", {"WWW-Authenticate": "Bearer"})
                return
            if not try_acquire(allowance):
                early.clear()
                _pending_bytes, held = _pending_bytes - held, 0
                await self._refuse(scope, receive, send, declared, body_complete=complete)
                return
        except _BodyTooSlow:
            await self._too_slow(scope, send)
            return
        finally:
            _pending_bytes -= held

        paced.admitted()
        token = admission_held.set(True)
        try:
            await self._run(scope, receive, send, early, complete, paced)
        finally:
            admission_held.reset(token)
            release(allowance)

    async def _run(
        self,
        scope: MutableMapping[str, Any],
        receive: Any,
        send: Any,
        early: deque[bytes],
        complete: bool,
        paced: _PacedReceive,
    ) -> None:
        """Run the app on the bytes already received, then on the rest as it arrives."""
        body_done = False
        too_slow = False
        started = False

        async def replay() -> MutableMapping[str, Any]:
            nonlocal body_done, too_slow
            if early:
                chunk = early.popleft()
                body_done = complete and not early
                return {"type": "http.request", "body": chunk, "more_body": not body_done}
            if body_done:
                message: MutableMapping[str, Any] = await receive()
                return message
            try:
                message = await paced.next()
            except _BodyTooSlow:
                too_slow = True
                return {"type": "http.disconnect"}
            body_done = not message.get("more_body", False)
            return message

        async def guarded_send(message: MutableMapping[str, Any]) -> None:
            nonlocal started
            if too_slow and not started:
                return
            started = True
            await send(message)

        try:
            await self.app(scope, replay, guarded_send)
        except Exception:
            if not too_slow:
                raise
        if too_slow and not started:
            await self._too_slow(scope, send)

    async def _too_slow(self, scope: MutableMapping[str, Any], send: Any) -> None:
        logger.warning("upload.too_slow path=%s", scope.get("path", ""))
        await _respond(scope, send, 408, TOO_SLOW_MESSAGE, TOO_SLOW_CODE, {"Connection": "close"})

    async def _refuse(
        self, scope: MutableMapping[str, Any], receive: Any, send: Any, declared: int | None, body_complete: bool
    ) -> None:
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
        if not body_complete and not await _drain_body(receive):
            return  # the client went away; there is no one to answer
        await response(scope, receive, send)


async def _respond(
    scope: MutableMapping[str, Any], send: Any, status: int, message: str, code: str, headers: dict[str, str]
) -> None:
    rid = resolve_request_id(scope)
    response = JSONResponse(
        status_code=status,
        content=error_body(status, message, request_id=rid, code=code),
        headers={**headers, "X-Request-ID": rid},
    )
    await response(scope, _no_more_body, send)


async def _no_more_body() -> MutableMapping[str, Any]:
    return {"type": "http.disconnect"}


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
