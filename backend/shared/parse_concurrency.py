"""Per-process limit on concurrent upload parses (Sprint 897, O-2).

Render Standard gives the whole container 2 GB and one CPU, shared by every
Gunicorn worker. A 100 MB workbook can take several hundred MB while pandas
and openpyxl materialise it, and parses run in worker threads with no limit,
so a handful of large uploads arriving together could OOM-kill the service
for everyone. This module caps how many heavy parses one process runs at
once; the rest wait for a slot and, if none frees up in time, get a 503 with
``Retry-After`` instead of taking the container down.

Settings (read once at import):
    UPLOAD_PARSE_CONCURRENCY   slots per process, default 2 (minimum 1)
    UPLOAD_PARSE_WAIT_SECONDS  how long a parse waits for a slot, default 60

The slot is re-entrant per thread: a parse that already holds a slot and
calls another guarded function (for example a TB analysis that parses its
file through the shared pipeline) does not take a second slot, so it can
never deadlock against itself.

Memory return (Sprint 978): glibc keeps memory freed by a large parse in its
arenas instead of giving it back to the OS, so a worker that parsed a 100 MB
file stayed near its peak (the 2026-12-18 load test saw 465 MB grow to
1.71 GB and stay there). When the last slot in a process is released we run
``gc.collect()`` and ``malloc_trim(0)`` so the next large upload starts from
a low baseline. The Dockerfile also sets ``MALLOC_ARENA_MAX=2`` so threads
do not each grow their own arena. On systems without glibc the trim is
skipped.

Sprint 1013: a request admitted by ``shared.heavy_admission`` holds its slot through the
engine and the response, so the release here is skipped while ``admission_held`` is set; the
admission slot runs it once the response has been sent and the large objects are unreachable.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import functools
import gc
import logging
import os
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import ParamSpec, TypeVar

from fastapi import HTTPException

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")

DEFAULT_PARSE_CONCURRENCY = 2
DEFAULT_PARSE_WAIT_SECONDS = 60.0


def _read_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("%s=%r is not an integer — using %d", name, raw, default)
        return default
    return value if value >= 1 else default


def _read_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        logger.warning("%s=%r is not a number — using %s", name, raw, default)
        return default
    return value if value > 0 else default


PARSE_CONCURRENCY = _read_int("UPLOAD_PARSE_CONCURRENCY", DEFAULT_PARSE_CONCURRENCY)
PARSE_WAIT_SECONDS = _read_float("UPLOAD_PARSE_WAIT_SECONDS", DEFAULT_PARSE_WAIT_SECONDS)

_semaphore = threading.BoundedSemaphore(PARSE_CONCURRENCY)
_held = threading.local()
_active_lock = threading.Lock()
_active = 0

# Set by shared.heavy_admission while a heavy request holds its admission slot. Worker threads
# started with asyncio.to_thread copy the context, so the parse sees it.
admission_held: ContextVar[bool] = ContextVar("admission_held", default=False)

_UNSET = object()
_malloc_trim: object = _UNSET


def _load_malloc_trim() -> Callable[[int], int] | None:
    """Return glibc's ``malloc_trim`` or ``None`` where it does not exist."""
    global _malloc_trim
    if _malloc_trim is _UNSET:
        fn = None
        try:
            name = ctypes.util.find_library("c")
            if name:
                fn = getattr(ctypes.CDLL(name), "malloc_trim", None)
                if fn is not None:
                    fn.argtypes = [ctypes.c_size_t]
                    fn.restype = ctypes.c_int
        except OSError:
            fn = None
        _malloc_trim = fn
    return _malloc_trim  # type: ignore[return-value]


def release_memory() -> bool:
    """Collect garbage and hand freed heap back to the OS. Never raises.

    Returns True when ``malloc_trim`` ran (glibc only).
    """
    try:
        gc.collect()
        trim = _load_malloc_trim()
        if trim is None:
            return False
        trim(0)
        return True
    except Exception:  # pragma: no cover - defensive; memory return is best effort
        logger.debug("upload.parse.release_memory_failed", exc_info=True)
        return False


class ParseCapacityExceeded(HTTPException):
    """Raised when no parse slot frees up within the wait limit."""

    def __init__(self) -> None:
        super().__init__(
            status_code=503,
            detail="The service is busy processing other large files. Please try again in a minute.",
            headers={"Retry-After": "30"},
        )


def configure(concurrency: int, wait_seconds: float | None = None) -> None:
    """Replace the limit. For tests only — production reads the environment at import."""
    global _semaphore, PARSE_CONCURRENCY, PARSE_WAIT_SECONDS
    PARSE_CONCURRENCY = max(1, concurrency)
    _semaphore = threading.BoundedSemaphore(PARSE_CONCURRENCY)
    if wait_seconds is not None:
        PARSE_WAIT_SECONDS = wait_seconds


@contextmanager
def parse_slot() -> Iterator[None]:
    """Hold one parse slot for the duration of the block (re-entrant per thread)."""
    global _active
    depth = getattr(_held, "depth", 0)
    if depth:
        _held.depth = depth + 1
        try:
            yield
        finally:
            _held.depth -= 1
        return

    sem = _semaphore
    if not sem.acquire(timeout=PARSE_WAIT_SECONDS):
        logger.warning(
            "upload.parse.capacity_exceeded concurrency=%d wait_seconds=%s", PARSE_CONCURRENCY, PARSE_WAIT_SECONDS
        )
        raise ParseCapacityExceeded()
    _held.depth = 1
    with _active_lock:
        _active += 1
    try:
        yield
    finally:
        _held.depth = 0
        sem.release()
        with _active_lock:
            _active -= 1
            last_out = _active == 0
        if last_out and not admission_held.get():
            release_memory()


def limit_parse_concurrency(func: Callable[P, R]) -> Callable[P, R]:
    """Decorator form of :func:`parse_slot`."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        with parse_slot():
            return func(*args, **kwargs)

    return wrapper
