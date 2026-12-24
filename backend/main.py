"""
Paciolus Backend API

Application entry point — creates the FastAPI app, registers middleware,
and includes all route modules.
"""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from config import (
    API_HOST,
    API_PORT,
    CORS_ORIGINS,
    DEBUG,
    ENV_MODE,
    SENTRY_DSN,
    SENTRY_TRACES_SAMPLE_RATE,
    STRIPE_ENABLED,
    print_config_summary,
)
from database import init_db
from http_metrics_middleware import HttpMetricsMiddleware
from logging_config import setup_logging
from routes import all_routers
from security_middleware import (
    CSRFMiddleware,
    ImpersonationMiddleware,
    MaxBodySizeMiddleware,
    RateLimitIdentityMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
)
from security_utils import log_secure_operation
from shared.error_responses import error_response, resolve_request_id
from shared.exact_json import ExactNumberMiddleware
from shared.heavy_admission import HeavyAdmissionMiddleware
from shared.json_response_builder import encode_json_content
from shared.metered_delivery import MeteredDeliveryMiddleware
from shared.monetary import AmountTooLargeError
from shared.rate_limits import DefaultLimitMiddleware, get_storage_backend, limiter
from version import __version__

# Initialize logging before anything else
setup_logging()
logger = logging.getLogger(__name__)


# FIX-1B: Decimal-aware JSON serialization — preserves monetary precision
class DecimalJSONResponse(JSONResponse):
    """JSONResponse that serializes Decimal values as strings, not floats.

    Sprint 1009: the encoding lives in ``shared.json_response_builder`` so the large analysis
    responses built in a worker thread write exactly the same bytes.
    """

    def render(self, content: Any) -> bytes:
        return encode_json_content(content)


# Sprint 840: keep multipart uploads in memory. Starlette spools any part over
# 1 MB to a temporary file on disk, so every upload above 1 MB was briefly
# written to /tmp while we told customers files are processed in memory. The
# request body is already capped at MAX_REQUEST_BODY_BYTES and the route reads
# the whole file into memory anyway, so raising the spool threshold to that cap
# changes where the bytes sit during parsing, not how many there are.
from starlette.formparsers import MultiPartParser  # noqa: E402

from security_middleware import MAX_REQUEST_BODY_BYTES  # noqa: E402

MultiPartParser.spool_max_size = MAX_REQUEST_BODY_BYTES


# Sprint 275: Sentry APM — init before app creation, only if DSN configured
if SENTRY_DSN:
    import sentry_sdk

    from shared.sentry_scrubber import SENTRY_INIT_OPTIONS, before_send, before_send_span, sentry_integrations

    # Sprint 840 (S2): no frame locals, exception text or breadcrumbs leave the
    # process — see shared/sentry_scrubber.py for what is kept and why.
    # Sprint 989 (sentry-sdk 3.x): data_collection keeps PII off; spans are
    # scrubbed by before_send_span; ERROR logs still become events.
    # Sprint 905 (QP-2): tag events with the deploy's commit (Render sets
    # RENDER_GIT_COMMIT), so an error shows the release that introduced it.
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=ENV_MODE,
        release=os.environ.get("RENDER_GIT_COMMIT") or None,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        before_send=before_send,  # type: ignore[arg-type]
        before_send_span=before_send_span,  # type: ignore[arg-type]
        integrations=sentry_integrations(),
        **SENTRY_INIT_OPTIONS,
    )
    logger.info("Sentry APM initialized (env=%s, traces=%.0f%%)", ENV_MODE, SENTRY_TRACES_SAMPLE_RATE * 100)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan — runs startup/shutdown logic."""
    # --- Startup ---
    init_db()
    logger.info("Database initialized")

    # Sprint 345: Register ORM deletion guard for audit-trail tables
    from admin_audit_model import AdminAuditLog
    from engagement_model import ToolRun
    from follow_up_items_model import FollowUpItem, FollowUpItemComment
    from models import ActivityLog, DiagnosticSummary
    from shared.soft_delete import register_deletion_guard

    # Sprint 845: the admin audit log is append-only too — it records every
    # superadmin action on a customer, including impersonation and erasure.
    register_deletion_guard([ActivityLog, DiagnosticSummary, ToolRun, FollowUpItem, FollowUpItemComment, AdminAuditLog])
    logger.info("Audit immutability guard registered for 6 protected models")

    # Sprint 201/202: Clean up stale tokens on startup (cold-start catch-up)
    from auth import cleanup_expired_refresh_tokens, cleanup_expired_verification_tokens
    from database import SessionLocal
    from retention_cleanup import run_retention_cleanup
    from tool_session_model import cleanup_expired_tool_sessions

    db = SessionLocal()
    try:
        count = cleanup_expired_refresh_tokens(db)
        if count > 0:
            logger.info("Cleaned %d stale refresh tokens", count)
            log_secure_operation("startup_cleanup", f"Cleaned {count} stale refresh tokens")
        v_count = cleanup_expired_verification_tokens(db)
        if v_count > 0:
            logger.info("Cleaned %d stale verification tokens", v_count)
            log_secure_operation("startup_cleanup", f"Cleaned {v_count} stale verification tokens")
        # Sprint 262: Clean up expired tool sessions
        ts_count = cleanup_expired_tool_sessions(db)
        if ts_count > 0:
            logger.info("Cleaned %d expired tool sessions", ts_count)
            log_secure_operation("startup_cleanup", f"Cleaned {ts_count} expired tool sessions")
        # Packet 8: Retention cleanup for aggregate metadata
        retention = run_retention_cleanup(db)
        retention_total = sum(retention.values())
        if retention_total > 0:
            log_secure_operation(
                "startup_retention_cleanup",
                f"Retention cleanup: {retention}",
            )
    finally:
        db.close()

    # Sprint 307: Start recurring cleanup scheduler
    from cleanup_scheduler import init_scheduler, shutdown_scheduler

    init_scheduler()

    # Billing Launch: Validate Stripe configuration at startup
    if STRIPE_ENABLED:
        from billing.price_config import validate_billing_config

        billing_issues = validate_billing_config()
        if billing_issues:
            _bill_log = logger.warning if ENV_MODE == "production" else logger.debug
            for issue in billing_issues:
                _bill_log("Billing config: %s", issue)

    # Startup verification: confirm rate-limit storage backend.
    # 2026-04-20 hardening: in production, degrading to memory is only
    # permitted when a break-glass RATE_LIMIT_STRICT_OVERRIDE is active
    # (config.py validates the override at import time).  If we somehow
    # reach startup in production with memory backend and no active
    # override, fail the app rather than silently weaken the limiter.
    from config import RATE_LIMIT_STRICT_MODE, RATE_LIMIT_STRICT_OVERRIDE

    _rl_backend = get_storage_backend()
    logger.info("Rate-limit storage backend: %s", _rl_backend)
    if _rl_backend != "redis" and ENV_MODE == "production":
        if RATE_LIMIT_STRICT_MODE and not RATE_LIMIT_STRICT_OVERRIDE:
            log_secure_operation(
                "rate_limit_fail_closed",
                f"Rate-limit storage '{_rl_backend}' in production without override — refusing startup",
            )
            raise RuntimeError(
                "Rate-limit storage is not Redis in production. "
                "Either restore Redis connectivity or set RATE_LIMIT_STRICT_OVERRIDE "
                "(TICKET-ID:YYYY-MM-DD) as a documented break-glass."
            )
        log_secure_operation(
            "rate_limit_degraded",
            f"Rate-limit storage is '{_rl_backend}' in production — counters are NOT shared across workers",
        )
        logger.warning(
            "SECURITY: Rate-limit backend is '%s' in production. "
            "Counters will reset per-worker and are not shared across instances.",
            _rl_backend,
        )
    elif _rl_backend == "redis":
        log_secure_operation("rate_limit_verified", "Redis rate-limit backend confirmed at startup")

    logger.info("Paciolus API v%s started (debug=%s)", __version__, DEBUG)
    log_secure_operation("app_startup", "Paciolus API started")

    yield  # Application runs here

    # --- Shutdown ---
    shutdown_scheduler()


app = FastAPI(
    title="Paciolus API",
    description="Paciolus API: trial balance and ledger testing for audit teams (18 tools).",
    version=__version__,
    lifespan=lifespan,
    default_response_class=DecimalJSONResponse,
    # Disable interactive API docs in production to prevent endpoint/schema enumeration
    docs_url=None if ENV_MODE == "production" else "/docs",
    redoc_url=None if ENV_MODE == "production" else "/redoc",
    openapi_url=None if ENV_MODE == "production" else "/openapi.json",
)

# Sprint 884 (TQ-12): write exact-number markers in JSON bodies back as bare
# numbers. Added first, so it is the innermost middleware and sees the body
# before GZip compresses it. See shared/exact_json.py.
app.add_middleware(ExactNumberMiddleware)

# Sprint 1013: one heavy request (file analysis, comparison, export) per worker, admitted
# before its body is read and held until its response is sent; the rest get 503 +
# Retry-After at once. Inside CSRF, impersonation, rate limiting and the body-size limit,
# so a request those refuse never takes the slot. See shared/heavy_admission.py.
app.add_middleware(HeavyAdmissionMiddleware)

# GZip compression for responses > 500 bytes
app.add_middleware(GZipMiddleware, minimum_size=500)

# Security headers middleware
# 2026-04-20 hardening: gate HSTS/CSP on the explicit ENV_MODE setting, NOT
# on the inverse of DEBUG.  Using ``not DEBUG`` silently disabled HSTS/CSP
# whenever an operator left DEBUG=true on a production deployment — a
# misconfiguration surface we now close by making the gate explicit.
_production_mode = ENV_MODE == "production"
if _production_mode and DEBUG:
    # Loud warning rather than hard fail — production may legitimately run
    # with DEBUG=true during an incident, but HSTS/CSP must still apply.
    logger.warning(
        "CONFIG: ENV_MODE=production with DEBUG=true. Security headers (HSTS, CSP) "
        "remain ENABLED via ENV_MODE gating; DEBUG no longer disables them.",
    )
    log_secure_operation(
        "config_contradiction",
        "ENV_MODE=production + DEBUG=true — headers still enforced",
    )
app.add_middleware(SecurityHeadersMiddleware, production_mode=_production_mode)

# CSRF protection for state-changing requests (Sprint 200)
app.add_middleware(CSRFMiddleware)

# Sprint 590: Block mutations for impersonation sessions (read-only enforcement)
app.add_middleware(ImpersonationMiddleware)

# Global request body size limit (110 MB — above per-file 100 MB to allow multipart overhead)
app.add_middleware(MaxBodySizeMiddleware)

# Request ID for log correlation (Sprint 211)
app.add_middleware(RequestIdMiddleware)

# HTTP RED metrics + per-request access log (Sprint 516: F-008 + F-017)
app.add_middleware(HttpMetricsMiddleware)

# Sprint 840: apply the limiter's default (60/minute, per route) to every route
# without its own @limiter.limit. Without this middleware slowapi only enforces
# decorated routes, so 52 read endpoints had no limit at all while the Trust
# page described a global one. Added before RateLimitIdentityMiddleware so it
# runs inside it — the user-aware key is resolved first. (Not the ASGI variant:
# slowapi 0.1.9's SlowAPIASGIMiddleware re-sends http.response.start on every
# body chunk, which breaks any multi-chunk response.) Sprint 786b: a subclass,
# because stock SlowAPIMiddleware cannot see routes inside included routers on
# FastAPI >= 0.137 and would silently exempt every one of them.
app.add_middleware(DefaultLimitMiddleware)

# Rate limit identity — resolves user tier from JWT before slowapi checks (Sprint 306)
app.add_middleware(RateLimitIdentityMiddleware)

# Rate limiting
app.state.limiter = limiter

# CORS — added after every middleware but metering (Sprint 910, QE-5; Sprint 1044).
# Every response a middleware produces on its own — CSRF 403, impersonation
# 403, body-size 413, rate-limit 429 — passes back out through CORS and carries
# Access-Control-Allow-Origin. Inside them (as before), those responses had no
# CORS headers, so the browser hid them and the frontend showed "Unable to
# connect to server" instead of the real message (the PR #313 spinner). Being
# outermost also answers preflight OPTIONS before rate limiting, so a preflight
# never spends the caller's request budget. Unhandled exceptions still answer
# from Starlette's ServerErrorMiddleware, which always sits outside every user
# middleware, so a bare 500 has no CORS headers either way.
# Explicit methods/headers (Sprint 200).
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    # Sprint 925 (QP-12): the frontend sends Idempotency-Key on retried mutations
    # (utils/authMiddleware.ts); without it here every such preflight would fail.
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Requested-With", "Accept", "Idempotency-Key"],
    # Sprint 880 (OUT-03): the browser must be able to read the export token to share an export.
    # Council 2026-11-25 D-6: the share page reads whether a download consumed a single-use link,
    # and the filename (Content-Disposition is not CORS-safelisted).
    # Sprint 1013: the browser reads Retry-After on a busy-server 503 (it is not CORS-safelisted).
    expose_headers=["X-Paciolus-Export-Token", "X-Paciolus-Share-Single-Use", "Content-Disposition", "Retry-After"],
)


# Sprint 1044 (pre-launch order 39A): a successful analysis is recorded, and its upload counted,
# when its 2xx response starts and only if the client is still connected. Added after CORS, so
# it is the outermost user middleware: it reads the server's own receive channel, where a client
# disconnect is visible (a BaseHTTPMiddleware layer in between loses the disconnect message when
# the check is cancelled). It is outside the exact-number rewrite, which starts the response only
# once the whole body is built. See shared/metered_delivery.py.
app.add_middleware(MeteredDeliveryMiddleware)


# Sprint 872 (AZ-14): every error below is built by shared.error_responses, so
# handler, middleware and rate-limit errors share one shape and a request ID.
#
# Sync on purpose: slowapi's DefaultLimitMiddleware path calls this handler
# synchronously (a coroutine handler is silently swapped for slowapi's own,
# which returns {"error": ...}). Starlette runs sync handlers in a thread.
def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    response = error_response(429, "Too many requests. Please try again later.", scope=request.scope)
    view_rate_limit = getattr(request.state, "view_rate_limit", None)
    if view_rate_limit is not None:
        response = request.app.state.limiter._inject_headers(response, view_rate_limit)
    return response


app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)  # type: ignore[arg-type]


# Global catch-all for unhandled exceptions — prevents stack trace leakage
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    rid = resolve_request_id(request.scope)
    logger.exception("Unhandled exception on %s %s [request_id=%s]", request.method, request.url.path, rid)
    response = error_response(500, "Internal server error", scope=request.scope)
    # Sprint 920: this handler runs in Starlette's ServerErrorMiddleware, outside
    # CORSMiddleware, so a 500 had no CORS headers and the browser reported a
    # network failure ("Load failed" / "Failed to fetch") instead of the error.
    # Same rule as CORSMiddleware: only an allowed origin is echoed.
    origin = request.headers.get("origin")
    if origin and origin in CORS_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers.add_vary_header("Origin")
    return response


# Sprint 884 (TQ-12): an amount above MAX_SUPPORTED_AMOUNT is a clear 400,
# wherever it is found — on upload or when a result is serialized.
@app.exception_handler(AmountTooLargeError)
async def amount_too_large_handler(request: Request, exc: AmountTooLargeError) -> JSONResponse:
    return error_response(400, str(exc), scope=request.scope, code="AMOUNT_TOO_LARGE", detail=str(exc))


# HTTPException handler — the unified error envelope, keeping `detail` (str or
# dict, e.g. {"code": "EMAIL_NOT_VERIFIED", ...}) that callers and tests rely on.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    # Extract a string message from detail (detail can be str or dict)
    if isinstance(exc.detail, str):
        message = exc.detail
    elif isinstance(exc.detail, dict):
        message = exc.detail.get("message", str(exc.detail))
    else:
        message = str(exc.detail)
    return error_response(
        exc.status_code,
        message,
        scope=request.scope,
        detail=exc.detail,
        headers=getattr(exc, "headers", None),
    )


# Custom 422 handler — prevents Pydantic loc paths and field names from leaking
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Sprint 879 (DH-03): the errors carry the submitted values — count only.
    logger.debug("Validation error on %s %s (%d errors)", request.method, request.url.path, len(exc.errors()))
    # Sprint 872: the legacy `error_code` alias is gone — `code` carries the
    # same value and the frontend reads `code` first.
    return error_response(
        422,
        "The request could not be processed. Please check your input.",
        scope=request.scope,
        detail=None,
    )


# Register all route modules
for router in all_routers:
    app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    print_config_summary()
    uvicorn.run(app, host=API_HOST, port=API_PORT)
