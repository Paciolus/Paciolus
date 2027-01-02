"""
Paciolus API — Rate Limiting Configuration

Custom key_func that only trusts X-Forwarded-For from
configured proxy IPs, preventing rate-limit bypass via header spoofing.

User-aware rate limiting with tiered policies.
- Authenticated users keyed by user ID (independent buckets per user)
- Anonymous requests keyed by client IP (existing behavior preserved)
- TieredLimit str subclass: backward-compatible with existing == / .split()
  comparisons while also being callable for slowapi dynamic resolution
- Tier policies: anonymous/free/solo/professional/enterprise x 5 categories (an unknown tier gets anonymous)

Maintenance Status:
    slowapi (0.1.10) is maintained at low frequency, not unmaintained: its
    releases can be two years apart. The wheel declares support through
    Python 3.13.

    What carries the risk is structural: slowapi is a thin wrapper around the `limits` library, which IS
    actively maintained (https://github.com/alisaifee/limits, v5.8.0). The
    rate-limiting logic — token bucket, sliding window, storage backends —
    lives in `limits`, not slowapi, which adds ~200 lines of Starlette glue.
    We pin `limits>=3.0.0` explicitly and run canary tests
    (test_rate_limit_slowapi_health.py) in CI.

    Decision: stay on slowapi, now pinned at 0.1.10. A migration to custom
    Starlette middleware wrapping `limits` directly is documented in
    docs/runbooks/rate-limiter-modernization.md but remains deferred until
    slowapi becomes incompatible with a future Starlette version.

Storage Backend:
    When REDIS_URL is configured, rate-limit counters are persisted in Redis
    and shared across all Gunicorn workers and server instances. This prevents
    counter reset on worker restart and ensures consistent enforcement under
    horizontal scaling.  When REDIS_URL is empty (default), in-memory counters
    are used — suitable for single-instance development.

Storage Outage Behavior:
    A Redis outage must never take the API down.  The limiter is built with
    ``in_memory_fallback_enabled=True``, so a storage failure degrades to
    in-process counters (same limit values) and self-heals when Redis
    returns.  Without the fallback a storage error would propagate out of
    the limit check as HTTP 500 on every rate-limited route — i.e. the
    entire API, health probes included.

    ``RATE_LIMIT_STORAGE_FAILURE_POLICY`` (config.py) selects the boot
    posture: ``degrade`` (default) or ``fail_closed``.
    Live state is reported by get_storage_health() and surfaced on
    /health/ready.
"""

import logging
import re
from collections.abc import Callable, Sequence
from contextvars import ContextVar
from typing import Any

from fastapi.routing import iter_route_contexts
from limits import parse as parse_limit
from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware, _should_exempt, sync_check_limits
from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Match
from starlette.types import Scope

from security_middleware import get_client_ip as _canonical_get_client_ip
from shared.error_responses import send_error

_logger = logging.getLogger(__name__)

# ContextVar set by RateLimitIdentityMiddleware before slowapi runs
_current_tier: ContextVar[str] = ContextVar("rate_limit_tier", default="anonymous")

# ---------------------------------------------------------------------------
# Tier policy matrix
# ---------------------------------------------------------------------------
# Pattern: RATE_LIMIT_{TIER}_{CATEGORY} env vars override these defaults.
# All values are slowapi rate-limit strings (e.g. "10/minute").

_DEFAULT_POLICIES: dict[str, dict[str, str]] = {
    "anonymous": {
        "auth": "5/minute",
        "audit": "10/minute",
        "export": "20/minute",
        "write": "30/minute",
        "default": "60/minute",
    },
    "free": {
        "auth": "5/minute",
        "audit": "15/minute",
        "export": "30/minute",
        "write": "45/minute",
        "default": "90/minute",
    },
    "solo": {
        "auth": "8/minute",
        "audit": "20/minute",
        "export": "45/minute",
        "write": "60/minute",
        "default": "120/minute",
    },
    "professional": {
        "auth": "10/minute",
        "audit": "30/minute",
        "export": "60/minute",
        "write": "90/minute",
        "default": "180/minute",
    },
    "enterprise": {
        "auth": "20/minute",
        "audit": "60/minute",
        "export": "120/minute",
        "write": "180/minute",
        "default": "300/minute",
    },
}


def _load_tier_policies() -> dict[str, dict[str, str]]:
    """Build tier policies, merging env var overrides on top of defaults."""
    from config import _load_optional

    policies: dict[str, dict[str, str]] = {}
    for tier, categories in _DEFAULT_POLICIES.items():
        policies[tier] = {}
        for category, default_val in categories.items():
            env_key = f"RATE_LIMIT_{tier.upper()}_{category.upper()}"
            policies[tier][category] = _load_optional(env_key, default_val)
    return policies


# Lazy-loaded on first access to avoid circular import at module level
_tier_policies: dict[str, dict[str, str]] | None = None


def get_tier_policies() -> dict[str, dict[str, str]]:
    """Return the resolved tier policies (lazy-loaded, cached)."""
    global _tier_policies
    if _tier_policies is None:
        _tier_policies = _load_tier_policies()
    return _tier_policies


# ---------------------------------------------------------------------------
# TieredLimit — str subclass that doubles as a callable for slowapi
# ---------------------------------------------------------------------------


class TieredLimit(str):
    """A rate-limit string that resolves dynamically based on user tier.

    Inherits from str so existing code that does ``==``, ``.split()``,
    ``str()`` comparisons against the anonymous-tier default value keeps
    working unchanged.

    Also implements ``__call__`` so slowapi treats it as a dynamic limit
    (resolved per-request via the _current_tier ContextVar).
    """

    _category: str

    def __new__(cls, category: str, default: str) -> "TieredLimit":
        # The str value is the anonymous-tier default (backward compat)
        instance = super().__new__(cls, default)
        instance._category = category
        return instance

    def __call__(self) -> str:
        """Called by slowapi's LimitGroup.__iter__ to resolve the limit."""
        tier = _current_tier.get()
        policies = get_tier_policies()
        tier_limits = policies.get(tier, policies["anonymous"])
        return tier_limits.get(self._category, str(self))


class AnonymousTierLimit(TieredLimit):
    """The anonymous tier's limit, whoever is signed in.

    For routes keyed by IP address: the amount is part of the counter's key, so a limit that changed
    with the caller's plan would give one address a separate counter per plan.
    """

    def __call__(self) -> str:
        return get_tier_policies()["anonymous"].get(self._category, str(self))


# ---------------------------------------------------------------------------
# Key function — user-aware
# ---------------------------------------------------------------------------


def _get_rate_limit_key(request: Request) -> str:
    """Extract the rate-limit key: 'user:{id}' for authenticated, IP for anonymous.

    The RateLimitIdentityMiddleware sets request.state.rate_limit_user_id
    when a valid JWT is present. This gives each authenticated user their
    own rate-limit bucket, solving shared-IP / corporate-NAT collisions.
    """
    user_id = getattr(request.state, "rate_limit_user_id", None)
    if user_id is not None:
        return f"user:{user_id}"

    # Fall back to client IP (proxy-aware)
    key = _get_client_ip(request)
    _probe_key_derivation(request, key)
    return key


def get_ip_rate_limit_key(request: Request) -> str:
    """The client's IP address, signed in or not.

    For the routes a person uses before signing in: they are limited per address, so holding a
    session does not give the caller another counter.
    """
    key = _get_client_ip(request)
    _probe_key_derivation(request, key)
    return key


def _get_client_ip(request: Request) -> str:
    """Delegate to canonical get_client_ip() in security_middleware."""
    return _canonical_get_client_ip(request)


# ---------------------------------------------------------------------------
# Key-derivation probe
# ---------------------------------------------------------------------------
# If the anonymous key changes per request, no bucket ever fills and no limit
# fires. Nothing else in the logs records the key, so this probe does — for the
# first _KEY_PROBE_LIMIT anonymous derivations per worker process, then it goes
# quiet.
#
# Privacy: addresses that are not globally routable (RFC 1918, CGNAT
# 100.64/10, loopback, link-local) are infrastructure — Render's proxies — and
# are logged raw: that is the range TRUSTED_PROXY_IPS needs. Globally routable
# addresses are customer addresses and are logged only as hash_ip_address()
# digests, the same form the security-event log uses.

_KEY_PROBE_LIMIT = 100
_KEY_PROBE_HEADERS = ("x-forwarded-for", "cf-connecting-ip", "true-client-ip", "x-real-ip")
_key_probe_count = 0


def _describe_ip(value: str) -> str:
    """Render one address for the probe: raw if infrastructure, hashed if public."""
    import ipaddress

    from security_middleware import hash_ip_address

    candidate = value.strip()
    try:
        addr = ipaddress.ip_address(candidate)
    except ValueError:
        return "invalid"
    if not addr.is_global:
        return f"private:{candidate}"
    return f"public:{hash_ip_address(candidate)}"


def _probe_key_derivation(request: Request, key: str) -> None:
    """Log how the anonymous rate-limit key was derived (bounded, never raises)."""
    global _key_probe_count
    if _key_probe_count >= _KEY_PROBE_LIMIT:
        return
    _key_probe_count += 1
    try:
        from config import TRUSTED_PROXY_IPS
        from security_middleware import is_trusted_proxy

        peer = request.client.host if request.client else "unknown"
        headers = []
        for name in _KEY_PROBE_HEADERS:
            raw = request.headers.get(name)
            if raw is None:
                continue
            entries = ",".join(_describe_ip(part) for part in raw.split(","))
            headers.append(f"{name}=[{entries}]")
        _logger.info(
            "rate_limit_key_probe n=%d peer=%s peer_trusted=%s trusted_proxies=%d key=%s %s",
            _key_probe_count,
            _describe_ip(peer),
            is_trusted_proxy(peer, TRUSTED_PROXY_IPS),
            len(TRUSTED_PROXY_IPS),
            _describe_ip(key),
            " ".join(headers) or "no-forwarding-headers",
        )
    except Exception:  # noqa: BLE001 — a diagnostic must never fail a request
        _logger.debug("rate_limit_key_probe failed", exc_info=True)


# ---------------------------------------------------------------------------
# Storage backend resolution
# ---------------------------------------------------------------------------


# Records whether the configured backend answered at boot.  Informational
# only — live degradation is read off the limiter itself (see
# get_storage_health), because slowapi recovers without a restart.
_storage_reachable_at_boot: bool = True


def _resolve_storage_uri() -> str:
    """Return the storage URI for the rate limiter.

    When REDIS_URL is configured, returns a ``redis://`` URI so that
    counters are shared across all workers and survive restarts.

    Two failure classes are handled differently, because only one of them
    can ever self-heal:

    - **Unreachable backend** (DNS failure, refused connection, timeout):
      the URI is kept.  slowapi is configured with
      ``in_memory_fallback_enabled=True``, so the first failed request flips
      it to in-process counters and its periodic re-probe restores shared
      Redis counters automatically — no redeploy needed.  Returning
      ``memory://`` here instead would strand the process on per-process
      counters until an operator intervened.
    - **Unusable URI** (malformed, unsupported scheme): slowapi would raise
      the same error while constructing its own storage, crashing the
      process at import.  Degrade to ``memory://`` so the app still serves;
      a bad URI cannot recover on its own anyway.

    Under ``RATE_LIMIT_STORAGE_FAILURE_POLICY=fail_closed`` an unreachable
    backend raises RuntimeError instead.
    """
    global _storage_reachable_at_boot

    from config import RATE_LIMIT_STORAGE_FAILURE_POLICY, RATE_LIMIT_STRICT_MODE, REDIS_URL

    if not REDIS_URL:
        # config.py already hard-fails if strict + no URL, so this is dev/test only
        return "memory://"

    from limits.storage import RedisStorage

    # Construct first.  Only a successfully-constructed storage proves that
    # slowapi can build its own from the same URI without crashing.
    try:
        storage = RedisStorage(REDIS_URL)
    except Exception as exc:  # noqa: BLE001
        _storage_reachable_at_boot = False
        if RATE_LIMIT_STORAGE_FAILURE_POLICY == "fail_closed":
            _logger.critical(
                "FAIL-CLOSED: rate-limit storage could not be constructed (%s). "
                "Refusing to start — RATE_LIMIT_STORAGE_FAILURE_POLICY=fail_closed.",
                exc,
            )
            raise RuntimeError(f"Rate-limit storage backend unavailable (fail_closed): {exc}") from exc
        _logger.critical(
            "Rate-limit storage URI could not be used (%s) — falling back to "
            "in-memory counters for this process. This will NOT self-heal; "
            "fix REDIS_URL. strict_mode=%s",
            exc,
            RATE_LIMIT_STRICT_MODE,
        )
        return "memory://"

    # Probe reachability so a dead backend is visible at startup rather than
    # on the first user request.
    #
    # IMPORTANT: limits' Storage.check() signals failure by RETURNING False, not by raising — its body is
    # `try: return ping() except: return False`. Code that only catches exceptions therefore treats a dead
    # backend as healthy. The app would then boot against a dead Redis and raise on the first incr(),
    # surfacing as HTTP 500 on every rate-limited route. A test must mock check() to return False: real
    # RedisStorage never raises from it.
    try:
        reachable = bool(storage.check())
        probe_error: str = "" if reachable else "storage.check() returned False (ping failed)"
    except Exception as exc:  # noqa: BLE001 — defensive: check() is not supposed to raise
        reachable = False
        probe_error = str(exc)

    if not reachable:
        _storage_reachable_at_boot = False
        if RATE_LIMIT_STORAGE_FAILURE_POLICY == "fail_closed":
            _logger.critical(
                "FAIL-CLOSED: Redis configured but unreachable (%s). "
                "Refusing to start — RATE_LIMIT_STORAGE_FAILURE_POLICY=fail_closed. "
                "Rate limits would not be shared across workers.",
                probe_error,
            )
            raise RuntimeError(f"Rate-limit storage backend unavailable (fail_closed): {probe_error}")
        _logger.critical(
            "DEGRADED: Redis configured but unreachable at boot (%s). Serving with "
            "in-process rate-limit counters; limit VALUES are unchanged but are no "
            "longer shared across workers. slowapi will restore shared counters "
            "automatically once Redis answers. Watch /health/ready "
            "rate_limit_storage. strict_mode=%s",
            probe_error,
            RATE_LIMIT_STRICT_MODE,
        )
        return REDIS_URL

    _logger.info("Rate-limit storage: Redis (%s)", REDIS_URL.split("@")[-1])
    return REDIS_URL


_storage_uri = _resolve_storage_uri()


def _installed_slowapi_version() -> str:
    """The slowapi version actually installed, or "unknown".

    Read from package metadata rather than hardcoded, so a version bump cannot falsify the banner.
    """
    try:
        from importlib.metadata import version as _pkg_version

        return _pkg_version("slowapi")
    except Exception:  # noqa: BLE001 — a missing dist must never break startup
        return "unknown"


def _emit_slowapi_dependency_notice() -> None:
    """Emit a startup banner about the accepted slowapi dependency risk.

    Surfaced at module import so the risk is visible in operator logs even
    when no canary test fails. Severity differs by environment:
    - Production: WARNING (operational visibility — investigate during planned
      maintenance, not an incident).
    - Non-production: INFO (developer awareness).

    The notice states an accepted risk. Low-frequency maintenance is not
    abandonment, and the load-bearing mitigation is structural: the
    rate-limiting logic lives in `limits`, not in slowapi's thin Starlette
    wrapper.

    Migration plan: docs/runbooks/rate-limiter-modernization.md.
    """
    try:
        from config import ENV_MODE as _env_mode
    except Exception:  # noqa: BLE001 — config import must never break startup
        _env_mode = "development"

    # The version is live; the release cadence is a dated historical claim.
    # Keep them separable — "slowapi 0.1.11 (0.1.10 released 2026-06-13)"
    # would read as a live value glued to a stale one the moment upstream
    # ships again.
    message = (
        f"rate-limiter dependency notice: slowapi {_installed_slowapi_version()} is maintained at "
        "low frequency — upstream went two years between releases as of 2026-06-13. The "
        "rate-limiting logic lives in the actively-maintained `limits` library, pinned at "
        ">=3.0.0; slowapi is a thin Starlette wrapper. Accepted risk, with the full release "
        "history, in docs/compliance/DEPENDENCY_DECISIONS.md. Migration plan: "
        "docs/runbooks/rate-limiter-modernization.md."
    )
    if _env_mode == "production":
        _logger.warning("PRODUCTION %s", message)
    else:
        _logger.info(message)


_emit_slowapi_dependency_notice()

# ---------------------------------------------------------------------------
# Limiter instance + category constants
# ---------------------------------------------------------------------------

limiter = Limiter(
    key_func=_get_rate_limit_key,
    default_limits=["60/minute"],
    storage_uri=_storage_uri,
    # Note: headers_enabled=True requires every rate-limited endpoint to
    # accept a Response parameter. Enabling it would require updating all
    # ~100 endpoint signatures. Left as False.
    #
    # Without this, ANY storage-layer error propagates out of the
    # limit check and surfaces as HTTP 500 — on every rate-limited route,
    # which is effectively the whole API including the health probes. With it
    # enabled, slowapi flips to an in-process MemoryStorage on the first
    # failure (same limit values), then re-probes the primary and restores
    # shared counters on its own. Note this is NOT swallow_errors: limits are
    # still enforced while degraded, just not shared across workers.
    in_memory_fallback_enabled=True,
)


def get_storage_backend() -> str:
    """Return the *configured* storage backend identifier ('redis' or 'memory').

    Reflects configuration, not live health — see get_storage_health() for
    whether the limiter is currently running on its fallback.
    """
    if _storage_uri.startswith("redis"):
        return "redis"
    return "memory"


def get_storage_health() -> dict[str, object]:
    """Report configured vs. live rate-limit storage state.

    ``degraded`` is true only when Redis is the configured backend and the
    limiter has flipped to its in-memory fallback.  It is read live off
    slowapi's ``_storage_dead`` flag so it clears by itself once slowapi's
    re-probe succeeds, rather than staying stuck on a boot-time observation.
    """
    configured = get_storage_backend()
    # Private attribute by necessity: slowapi exposes no public accessor for
    # fallback state. Guarded with getattr so a slowapi upgrade that renames
    # it degrades to "not degraded" rather than breaking the health probe.
    storage_dead = bool(getattr(limiter, "_storage_dead", False))
    degraded = configured == "redis" and storage_dead
    from config import TRUSTED_PROXY_IPS

    return {
        "configured_backend": configured,
        "active_backend": "memory" if (configured == "memory" or storage_dead) else "redis",
        "degraded": degraded,
        "reachable_at_boot": _storage_reachable_at_boot,
        # A count, never the values. Zero behind Render's
        # proxy means every anonymous key is the proxy's address.
        "trusted_proxies_configured": len(TRUSTED_PROXY_IPS),
        # In production the app always sits behind Cloudflare and Render's rotating internal proxies. With
        # no trusted proxies the anonymous key is whichever proxy carried the request, so one client is
        # spread over many buckets and no limit ever fires. Reported so readiness says "degraded" instead of
        # hiding it.
        "client_key_unreliable": _production() and not TRUSTED_PROXY_IPS,
    }


def _production() -> bool:
    from config import ENV_MODE

    return ENV_MODE == "production"


RATE_LIMIT_AUDIT = TieredLimit("audit", "10/minute")
RATE_LIMIT_AUTH = TieredLimit("auth", "5/minute")
# Every full page load refreshes the session once, and an office shares one address. The token is random and
# rotated on use, so this limit does not guard against guessing.
RATE_LIMIT_SESSION_REFRESH = "30/minute"
# Sign-in, registration, verification and password reset. Used with key_func=get_ip_rate_limit_key.
RATE_LIMIT_SIGN_IN = AnonymousTierLimit("auth", "5/minute")
RATE_LIMIT_EXPORT = TieredLimit("export", "20/minute")
RATE_LIMIT_WRITE = TieredLimit("write", "30/minute")
RATE_LIMIT_DEFAULT = TieredLimit("default", "60/minute")

# Fixed-rate limits for infrastructure endpoints (no tiered escalation) Unauthenticated, signature-verified.
# 10/minute was per source address, and Stripe sends from a small shared pool, about six events per checkout
# — two checkouts in a minute would 429 Stripe (retries, late upgrades). Signature checks and
# ProcessedWebhookEvent dedup guard abuse.
RATE_LIMIT_WEBHOOK = "300/minute"
RATE_LIMIT_HEALTH = "60/minute"  # Health probes
RATE_LIMIT_METRICS = "30/minute"  # Prometheus scrape endpoint
# Requests per address to one public form, counted before the body is read. Above every per-route limit
# on those routes, which still apply once the request is parsed.
RATE_LIMIT_PUBLIC_FORM = "120/minute"


# ---------------------------------------------------------------------------
# Default-limit middleware
# ---------------------------------------------------------------------------


def _find_route_handler(routes: Sequence[BaseRoute], scope: Scope) -> Callable[..., Any] | None:
    """Return the endpoint that will serve ``scope``, searching included routers too.

    Replaces ``slowapi.middleware._find_route_handler``, which iterates
    ``app.routes`` flat. Since FastAPI 0.137 ``app.routes`` holds one
    ``_IncludedRouter`` node per ``include_router`` call — a node that matches
    but has no ``endpoint`` — so slowapi resolves *no* handler for any route
    registered through a router (all of ours), treats the request as exempt,
    and the default limit silently stops applying. ``iter_route_contexts`` is
    FastAPI's public replacement for iterating ``router.routes``; each context
    matches against its prefixed path and exposes the original endpoint.

    One deliberate departure: the *first* FULL match wins, as in Starlette's
    own dispatch. slowapi keeps the last, so a static path shadowed by a later
    parameterised one (``/clients/industries`` vs ``/clients/{client_id}``) was
    limited — or exempted — as the wrong endpoint.
    """
    for route in iter_route_contexts(routes):
        match, _ = route.matches(scope)
        if match == Match.FULL and route.endpoint is not None:
            return route.endpoint
    return None


class DefaultLimitMiddleware(SlowAPIMiddleware):
    """``SlowAPIMiddleware`` with a route lookup that sees included routers.

    Identical to slowapi 0.1.10's ``SlowAPIMiddleware.dispatch`` except for the
    handler lookup. Decorated routes are still exempted here and enforced by
    their own ``@limiter.limit``; everything else gets ``default_limits``.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        app = request.app
        app_limiter: Limiter = app.state.limiter

        if not app_limiter.enabled:
            return await call_next(request)

        handler = _find_route_handler(app.routes, request.scope)
        if _should_exempt(app_limiter, handler):
            return await call_next(request)

        error_response, should_inject_headers = sync_check_limits(app_limiter, request, handler, app)
        if error_response is not None:
            return error_response

        response = await call_next(request)
        if should_inject_headers:
            response = app_limiter._inject_headers(response, request.state.view_rate_limit)
        return response


# ---------------------------------------------------------------------------
# Public forms: limited before the body is read
# ---------------------------------------------------------------------------

# POST routes a person can use without a session. A decorator's limit runs after the body has been read and
# parsed; this one runs first. The Stripe webhook is not a form and keeps its own limit
# (RATE_LIMIT_WEBHOOK). /auth/refresh needs a session cookie and reads no body.
_PUBLIC_FORM_ROUTES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"^/auth/(register|login|verify-email|forgot-password|reset-password|cancel-email-change)$"
            r"|^/contact/submit$|^/waitlist$"
        ),
        "",
    ),
    # One counter for every link: the token is the caller's choice.
    (re.compile(r"^/export-sharing/[^/]+/download$"), "/export-sharing/{token}/download"),
)


def _public_form_scope(method: str, path: str) -> str | None:
    """The counter a request belongs to, or None when it is not a public form."""
    if method != "POST":
        return None
    for pattern, scope_name in _PUBLIC_FORM_ROUTES:
        if pattern.match(path):
            return scope_name or path
    return None


class PublicFormLimitMiddleware:
    """Refuse an address over ``RATE_LIMIT_PUBLIC_FORM`` with 429 before reading the request body."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self._limit = parse_limit(RATE_LIMIT_PUBLIC_FORM)

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not limiter.enabled:
            await self.app(scope, receive, send)
            return
        form = _public_form_scope(scope["method"], scope["path"])
        if form is not None and not self._admit(Request(scope), form):
            await send_error(send, scope, 429, "Too many requests. Please try again later.")
            return
        await self.app(scope, receive, send)

    def _admit(self, request: Request, form: str) -> bool:
        try:
            return limiter.limiter.hit(self._limit, "public-form", _get_client_ip(request), form)
        except Exception as exc:  # noqa: BLE001 — a counter outage must not close the sign-in page
            # The route's own limit runs next; it switches the limiter to its in-process counters.
            _logger.warning("public form limit skipped: %s", type(exc).__name__)
            return True
