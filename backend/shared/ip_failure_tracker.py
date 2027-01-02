"""Per-IP failure tracker with Redis backend + in-memory fallback.

Records failed authentication attempts per source IP and exposes a
sliding-window block check.

Why the count is shared:
    With a per-worker count, an attacker could distribute attempts across
    workers to evade the threshold, and every deploy would reset the counters.

Storage strategy:
    - REDIS_URL set + reachable → Redis sorted-set per IP, score = epoch
      seconds, ZREMRANGEBYSCORE prunes per call. Cross-worker, survives
      deploys.
    - Else → in-memory dict fallback.
      Acceptable for local dev / single-worker.

Which failures a success clears:
    Each failure can carry the account it was for. A successful sign-in clears only that account's
    failures from that address (``forgive``), so somebody's typo leaves nothing behind while failures
    against other accounts keep counting. Only an administrator's unlock clears a whole address.

The pattern mirrors ``shared/impersonation_revocation.py`` for consistency.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Final

_logger = logging.getLogger(__name__)

_KEY_PREFIX: Final[str] = "ipfail:"
_MAX_IPS_IN_MEMORY: Final[int] = 10_000

# Lazy-init Redis client + memory fallback.
_redis_client: object | None = None
_redis_checked = False
_redis_lock = threading.Lock()
# A failed probe is retried after this many seconds, as in the impersonation store, instead of pinning the
# worker to its private in-memory store for the life of the process after one Redis blip.
_REDIS_RETRY_SECONDS = 30.0
_redis_retry_at = 0.0


class _Failure(float):
    """The time of one failure, with the account it was for (None when not known)."""

    account: str | None

    def __new__(cls, at: float, account: str | None = None) -> _Failure:
        entry = super().__new__(cls, at)
        entry.account = account
        return entry


_memory_store: dict[str, list[float]] = {}
_memory_lock = threading.Lock()


def _get_redis():
    """Lazily initialize a Redis client. Returns the client or None.

    Without ``REDIS_URL`` the answer is settled once (None). With it, a failed
    probe is retried every ``_REDIS_RETRY_SECONDS``; until then callers use
    the in-memory fallback.
    """
    global _redis_client, _redis_checked, _redis_retry_at
    if _redis_client is not None:
        return _redis_client
    if _redis_checked and time.time() < _redis_retry_at:
        return None
    with _redis_lock:
        if _redis_client is not None:
            return _redis_client
        if _redis_checked and time.time() < _redis_retry_at:
            return None
        _redis_checked = True
        try:
            from config import REDIS_URL
        except Exception:
            _redis_retry_at = float("inf")
            return None
        if not REDIS_URL:
            _redis_retry_at = float("inf")
            return None
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=1.0)
            client.ping()
            _redis_client = client
            _logger.info("IP failure tracker: Redis backend")
        except Exception as exc:  # noqa: BLE001
            _logger.warning(
                "IP failure tracker: Redis unreachable (%s) — in-memory fallback, retrying in %.0fs",
                exc,
                _REDIS_RETRY_SECONDS,
            )
            _redis_client = None
            _redis_retry_at = time.time() + _REDIS_RETRY_SECONDS
        return _redis_client


def _reset_redis_probe_for_tests() -> None:
    """Forget the cached Redis client and probe result (test helper)."""
    global _redis_client, _redis_checked, _redis_retry_at
    _redis_client = None
    _redis_checked = False
    _redis_retry_at = 0.0


def _evict_stale_in_memory(cutoff: float) -> None:
    """Remove IPs whose recorded failures are all older than ``cutoff``."""
    stale = [ip for ip, ts in _memory_store.items() if not any(t > cutoff for t in ts)]
    for ip in stale:
        _memory_store.pop(ip, None)


def _memory_recent_count(ip: str, cutoff: float) -> int:
    """Failures recorded in memory (while Redis was down) still inside the window."""
    with _memory_lock:
        entries = _memory_store.get(ip)
        if not entries:
            return 0
        recent = [t for t in entries if t > cutoff]
        if recent:
            _memory_store[ip] = recent
        else:
            _memory_store.pop(ip, None)
        return len(recent)


def record_failure(ip: str, *, window_seconds: int, account: str | None = None) -> None:
    """Record one failed attempt from ``ip``, against ``account`` when it is known.

    Window is enforced by the storage layer (Redis ZREMRANGEBYSCORE or
    in-memory list pruning). Caller passes window so the module stays
    config-free.
    """
    if not ip:
        return
    now = time.time()
    cutoff = now - window_seconds

    client = _get_redis()
    if client is not None:
        try:
            key = f"{_KEY_PREFIX}{ip}"
            pipe = client.pipeline()
            pipe.zremrangebyscore(key, "-inf", cutoff)
            pipe.zadd(key, {f"{now}:{uuid.uuid4().hex}:{account or ''}": now})
            pipe.expire(key, window_seconds + 60)  # small grace
            pipe.execute()
            return
        except Exception as exc:  # noqa: BLE001
            _logger.warning("IP failure tracker: Redis record_failure failed (%s)", exc)
            # fall through to memory

    with _memory_lock:
        if ip not in _memory_store:
            if len(_memory_store) >= _MAX_IPS_IN_MEMORY:
                _evict_stale_in_memory(cutoff)
            _memory_store[ip] = []
        entries = [t for t in _memory_store[ip] if t > cutoff]
        entries.append(_Failure(now, account))
        _memory_store[ip] = entries


def is_blocked(ip: str, *, window_seconds: int, threshold: int) -> bool:
    """Return True if ``ip`` has at least ``threshold`` failures in the last ``window_seconds``."""
    if not ip:
        return False
    now = time.time()
    cutoff = now - window_seconds

    client = _get_redis()
    if client is not None:
        try:
            key = f"{_KEY_PREFIX}{ip}"
            client.zremrangebyscore(key, "-inf", cutoff)
            count = int(client.zcard(key))
            # Failures recorded in memory while Redis was down never reach
            # Redis, so they are added until they leave the window: a
            # reconnect must not lift an active block.
            return count + _memory_recent_count(ip, cutoff) >= threshold
        except Exception as exc:  # noqa: BLE001
            _logger.warning("IP failure tracker: Redis is_blocked failed (%s)", exc)
            # fall through to memory

    return _memory_recent_count(ip, cutoff) >= threshold


def forgive(ip: str, account: str) -> None:
    """Clear the failures ``ip`` recorded against ``account``; every other failure stays."""
    if not ip or not account:
        return
    client = _get_redis()
    if client is not None:
        try:
            key = f"{_KEY_PREFIX}{ip}"
            suffix = f":{account}"
            members = [m.decode() if isinstance(m, bytes) else str(m) for m in client.zrange(key, 0, -1)]
            own = [m for m in members if m.endswith(suffix)]
            if own:
                client.zrem(key, *own)
        except Exception as exc:  # noqa: BLE001
            _logger.warning("IP failure tracker: Redis forgive failed (%s)", exc)
    with _memory_lock:
        kept = [t for t in _memory_store.get(ip, []) if getattr(t, "account", None) != account]
        if kept:
            _memory_store[ip] = kept
        else:
            _memory_store.pop(ip, None)


def reset(ip: str) -> None:
    """Clear all recorded failures for ``ip`` (admin unlock)."""
    if not ip:
        return
    client = _get_redis()
    if client is not None:
        try:
            client.delete(f"{_KEY_PREFIX}{ip}")
        except Exception as exc:  # noqa: BLE001
            _logger.warning("IP failure tracker: Redis reset failed (%s)", exc)
    with _memory_lock:
        _memory_store.pop(ip, None)


def reset_all_for_admin_unlock() -> int:
    """Clear every IP's failure history.

    Used by the admin lockout-recovery endpoint. Returns the
    number of IP entries cleared (Redis returns the count of deleted keys;
    memory returns the number of dict entries removed).
    """
    cleared = 0
    client = _get_redis()
    if client is not None:
        try:
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor=cursor, match=f"{_KEY_PREFIX}*", count=500)
                if keys:
                    client.delete(*keys)
                    cleared += len(keys)
                if cursor == 0:
                    break
        except Exception as exc:  # noqa: BLE001
            _logger.warning("IP failure tracker: Redis reset_all failed (%s)", exc)
    with _memory_lock:
        cleared += len(_memory_store)
        _memory_store.clear()
    return cleared
