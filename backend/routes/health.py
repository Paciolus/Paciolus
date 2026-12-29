"""
Paciolus API — Health & Waitlist Routes

Endpoints:
  GET /health         — Legacy shallow/deep probe (backward compat)
  GET /health/live    — Liveness probe: static, zero I/O (restart decisions)
  GET /health/ready   — Readiness probe: DB + pool stats (traffic routing)
  GET /health/redis   — Redis availability probe (Sprint 730; only meaningful
                        when REDIS_URL is set — slowapi rate-limit storage)
  GET /health/r2      — R2 export-share-storage probe (Sprint 730; only
                        meaningful when R2 env vars are configured)
  GET /health/deletion-job — Whether the account deletion job is still running
                        (freshness only; 503 when stale or failing)
  POST /waitlist      — Email waitlist signup
"""

import logging
import time
from datetime import UTC, datetime
from typing import Literal, Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import WaitlistSignup
from security_utils import log_secure_operation
from shared.log_sanitizer import mask_email
from shared.rate_limits import RATE_LIMIT_HEALTH, limiter
from version import __version__

router = APIRouter(tags=["health"])


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------


class WaitlistRequest(BaseModel):
    email: EmailStr


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    database: Optional[str] = None


class WaitlistResponse(BaseModel):
    success: bool
    message: str


class LivenessResponse(BaseModel):
    status: Literal["healthy"]
    timestamp: str
    # Exact version intentionally omitted from the public liveness response.
    # External fingerprinting via /health/live let scanners pin exploit
    # attempts to a known build; the orchestrator only needs status to
    # decide whether to restart. /health/ready (operationally scoped)
    # continues to expose version for internal readiness reporting.


class DependencyStatus(BaseModel):
    status: Literal["healthy", "unhealthy"]
    latency_ms: float
    details: dict | None = None


class ReadinessResponse(BaseModel):
    status: Literal["healthy", "degraded", "unhealthy"]
    timestamp: str
    version: str
    dependencies: dict[str, DependencyStatus]


class DeletionJobHealthResponse(BaseModel):
    """Freshness of the account deletion job. Carries no counts and no account data."""

    status: Literal["ok", "waiting", "off", "stale", "error", "unknown"]
    mode: Literal["off", "dry_run", "on"]
    age_minutes: int | None  # since the last successful run
    window_minutes: int
    timestamp: str


# ---------------------------------------------------------------------------
# GET /health — legacy (kept for backward compat)
# ---------------------------------------------------------------------------


@router.get("/health", response_model=HealthResponse)
@limiter.limit(RATE_LIMIT_HEALTH)
def health_check(
    request: Request, response: Response, deep: bool = Query(False, description="Include database connectivity check")
) -> HealthResponse:
    """Legacy health probe. Prefer /health/live (liveness) and /health/ready (readiness)."""
    if not deep:
        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(UTC).isoformat(),
        )

    # Signal deprecation — clients should migrate to /health/ready
    response.headers["Deprecation"] = "true"
    response.headers["Link"] = '</health/ready>; rel="successor-version"'

    # Deep probe: verify DB connectivity with SELECT 1
    from database import SessionLocal

    db_status = "connected"
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except (SQLAlchemyError, OSError):
        logger.exception("Deep health check: database unreachable")
        raise HTTPException(
            status_code=503,
            detail=HealthResponse(
                status="unhealthy",
                timestamp=datetime.now(UTC).isoformat(),
                database="unreachable",
            ).model_dump(),
        )

    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(UTC).isoformat(),
        database=db_status,
    )


# ---------------------------------------------------------------------------
# GET /health/live — liveness probe
# ---------------------------------------------------------------------------


# HEAD too: free uptime monitors (UptimeRobot) send HEAD and cannot switch to GET.
# Kept out of the OpenAPI schema (same handler; a second operation would duplicate its id).
@router.head("/health/live", include_in_schema=False)
@router.get("/health/live", response_model=LivenessResponse)
@limiter.limit(RATE_LIMIT_HEALTH)
def liveness_probe(request: Request) -> LivenessResponse:
    """Liveness probe — orchestrator should use this for restart decisions.

    Static response with zero *application* I/O (no DB, no cache reads). If
    the process can serve this, it is alive and should NOT be restarted.

    The handler is still rate-limited (AUDIT-07), so it touches the limiter's
    storage. Sprint 774 made that non-fatal: a Redis outage degrades the
    limiter to in-process counters instead of raising, so this probe keeps
    answering 200. Before that fix, a dead Redis made liveness return 500 and
    the orchestrator had no way to tell a wedged process from a dead cache.
    """
    return LivenessResponse(
        status="healthy",
        timestamp=datetime.now(UTC).isoformat(),
    )


# ---------------------------------------------------------------------------
# GET /health/ready — readiness probe
# ---------------------------------------------------------------------------


# HEAD too: free uptime monitors (UptimeRobot) send HEAD and cannot switch to GET.
# Kept out of the OpenAPI schema (same handler; a second operation would duplicate its id).
@router.head("/health/ready", include_in_schema=False)
@router.get("/health/ready", response_model=ReadinessResponse)
@limiter.limit(RATE_LIMIT_HEALTH)
def readiness_probe(request: Request) -> ReadinessResponse:
    """Readiness probe — load balancer should use this for traffic routing.

    Checks database connectivity with SELECT 1, measures latency, and
    reports connection pool statistics when available (PostgreSQL).

    Dependencies reported:
      - ``database`` — hard dependency; unreachable DB returns 503.
      - ``rate_limit_storage`` — soft dependency (Sprint 774).  Reports
        "unhealthy" when the limiter has fallen back to in-process counters,
        which downgrades overall status to "degraded" but still returns 200:
        the service is serving correctly, just enforcing limits per-process.
        This exists so a Redis outage is never silent again.
      - ``billing`` — soft dependency, present only when Stripe is enabled
        (Sprint 903).  "unhealthy" when the secret key's mode and the Solo
        price's ``livemode`` disagree; downgrades to "degraded", never 503.
    """
    from database import SessionLocal, engine
    from shared.rate_limits import get_storage_health

    # --- Rate-limit storage (soft dependency; never fails the probe) ---
    rl_health = get_storage_health()
    # Sprint 870: storage fallback, or (production) no trusted proxies, so
    # the anonymous rate-limit key is the proxy rather than the client.
    rl_degraded = bool(rl_health["degraded"]) or bool(rl_health.get("client_key_unreliable"))
    rl_dep = DependencyStatus(
        status="unhealthy" if rl_degraded else "healthy",
        latency_ms=0.0,  # read off an in-process flag; no I/O performed
        details=rl_health,
    )

    # --- Billing key/price mode (soft dependency; Sprint 903 A5) ---
    # Only reported when Stripe is enabled. A live key paired with test-mode
    # price IDs (or the reverse) boots fine and fails at the first checkout;
    # this surfaces it as "degraded" rather than exiting.
    from config import STRIPE_ENABLED

    soft_deps: dict[str, DependencyStatus] = {"rate_limit_storage": rl_dep}
    billing_degraded = False
    if STRIPE_ENABLED:
        from billing.price_config import check_billing_mode

        bill_start = time.perf_counter()
        mode = check_billing_mode()
        billing_degraded = not mode["ok"]
        soft_deps["billing"] = DependencyStatus(
            status="healthy" if mode["ok"] else "unhealthy",
            latency_ms=round((time.perf_counter() - bill_start) * 1000, 2),
            details=mode,
        )
    soft_degraded = rl_degraded or billing_degraded

    # --- Database check ---
    start = time.perf_counter()
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
        latency_ms = (time.perf_counter() - start) * 1000

        # Pool statistics — expose only in non-production to prevent
        # operational data leakage (pool size, connection counts)
        from config import ENV_MODE

        pool_details: dict | None = None
        if ENV_MODE != "production":
            pool = engine.pool
            pool_details = {"pool_class": type(pool).__name__}
            if hasattr(pool, "size"):
                pool_details.update(
                    {
                        "pool_size": pool.size(),
                        "checked_in": pool.checkedin(),  # type: ignore[attr-defined]
                        "checked_out": pool.checkedout(),  # type: ignore[attr-defined]
                        "overflow": pool.overflow(),  # type: ignore[attr-defined]
                    }
                )

        db_dep = DependencyStatus(
            status="healthy",
            latency_ms=round(latency_ms, 2),
            details=pool_details,
        )
        return ReadinessResponse(
            status="degraded" if soft_degraded else "healthy",
            timestamp=datetime.now(UTC).isoformat(),
            version=__version__,
            dependencies={"database": db_dep, **soft_deps},
        )

    except (SQLAlchemyError, OSError):
        latency_ms = (time.perf_counter() - start) * 1000
        logger.exception("Readiness probe: database unreachable")
        db_dep = DependencyStatus(
            status="unhealthy",
            latency_ms=round(latency_ms, 2),
        )
        raise HTTPException(
            status_code=503,
            detail=ReadinessResponse(
                status="unhealthy",
                timestamp=datetime.now(UTC).isoformat(),
                version=__version__,
                dependencies={"database": db_dep, **soft_deps},
            ).model_dump(),
        )


# ---------------------------------------------------------------------------
# GET /health/redis — Sprint 730 Redis availability probe
# ---------------------------------------------------------------------------


@router.get("/health/redis", response_model=DependencyStatus)
@limiter.limit(RATE_LIMIT_HEALTH)
def redis_probe(request: Request) -> DependencyStatus:
    """Redis availability probe (Sprint 730).

    When REDIS_URL is set, slowapi uses Redis as its rate-limit storage and a
    Redis outage degrades the rate limiter to fail-open. This probe makes the
    Redis health an explicit signal so an oncall alert can fire on probe
    failures rather than waiting for a credential-stuffing burst to surface
    the silent fail-open.

    When REDIS_URL is NOT set (single-worker deployments, dev), returns
    ``healthy`` with ``details.redis="not_configured"`` — the rate limiter is
    using its in-memory fallback and there's nothing to probe.
    """
    # Sprint 819: config's value, not os.environ. config resolves REDIS_URL
    # through the secrets chain; reading the environment here meant a URL
    # supplied as a secrets file was used by the rate limiter while this probe
    # reported "not_configured" and healthy — a check that was not looking.
    from config import REDIS_URL

    start = time.perf_counter()
    redis_url = (REDIS_URL or "").strip()
    if not redis_url:
        latency_ms = (time.perf_counter() - start) * 1000
        return DependencyStatus(
            status="healthy",
            latency_ms=round(latency_ms, 2),
            details={"redis": "not_configured"},
        )

    try:
        import redis as redis_lib  # noqa: WPS433  — soft import; redis is optional
    except ImportError:
        latency_ms = (time.perf_counter() - start) * 1000
        return DependencyStatus(
            status="unhealthy",
            latency_ms=round(latency_ms, 2),
            details={"redis": "library_missing"},
        )

    try:
        client = redis_lib.from_url(redis_url, socket_timeout=2, socket_connect_timeout=2)
        pong = client.ping()
        latency_ms = (time.perf_counter() - start) * 1000
        if pong:
            return DependencyStatus(
                status="healthy",
                latency_ms=round(latency_ms, 2),
                details={"redis": "connected"},
            )
        return DependencyStatus(
            status="unhealthy",
            latency_ms=round(latency_ms, 2),
            details={"redis": "ping_returned_false"},
        )
    except Exception as exc:  # noqa: BLE001 — broad on purpose; Redis client raises many subclasses
        latency_ms = (time.perf_counter() - start) * 1000
        logger.warning("Redis health probe failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail=DependencyStatus(
                status="unhealthy",
                latency_ms=round(latency_ms, 2),
                details={"redis": type(exc).__name__},
            ).model_dump(),
        )


# ---------------------------------------------------------------------------
# GET /health/r2 — Sprint 730 R2 export-share-storage probe
# ---------------------------------------------------------------------------


@router.get("/health/r2", response_model=DependencyStatus)
@limiter.limit(RATE_LIMIT_HEALTH)
def r2_probe(request: Request) -> DependencyStatus:
    """R2 export-share-storage availability probe (Sprint 730).

    When R2 is configured (R2_EXPORTS_* env vars set), this lists the bucket
    head to verify auth + connectivity. When R2 is not configured, returns
    ``healthy`` with ``details.r2="not_configured"``.

    The probe does NOT touch user data — it only verifies that the bucket is
    reachable with the configured credentials. The mass-410-vs-503 distinction
    in ``export_share_storage.download()`` is what handles per-object errors;
    this endpoint is about whether R2 is reachable at all.
    """
    from shared import export_share_storage

    start = time.perf_counter()
    if not export_share_storage.is_configured():
        latency_ms = (time.perf_counter() - start) * 1000
        reason = export_share_storage.unavailable_reason() or "not_configured"
        # 2026-12-01: R2 vars set but boto3 missing read as "healthy,
        # not_configured" for months. Only a missing configuration is healthy.
        return DependencyStatus(
            status="healthy" if reason == "not_configured" else "unhealthy",
            latency_ms=round(latency_ms, 2),
            details={"r2": reason},
        )

    try:
        # head_bucket is the canonical "is the bucket reachable + are my creds
        # valid" probe in S3-compatible APIs. Doesn't list any objects.
        client = export_share_storage._get_client()  # noqa: SLF001 — module-internal probe
        bucket = export_share_storage._bucket_name  # noqa: SLF001
        if client is None or bucket is None:
            latency_ms = (time.perf_counter() - start) * 1000
            return DependencyStatus(
                status="unhealthy",
                latency_ms=round(latency_ms, 2),
                details={"r2": "client_not_initialized"},
            )
        client.head_bucket(Bucket=bucket)
        latency_ms = (time.perf_counter() - start) * 1000
        return DependencyStatus(
            status="healthy",
            latency_ms=round(latency_ms, 2),
            details={"r2": "reachable", "bucket": bucket},
        )
    except Exception as exc:  # noqa: BLE001 — botocore raises many subclasses
        latency_ms = (time.perf_counter() - start) * 1000
        logger.warning("R2 health probe failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail=DependencyStatus(
                status="unhealthy",
                latency_ms=round(latency_ms, 2),
                details={"r2": type(exc).__name__},
            ).model_dump(),
        )


# ---------------------------------------------------------------------------
# GET /health/deletion-job — outside alarm for the account deletion job
# ---------------------------------------------------------------------------


# HEAD too: free uptime monitors send HEAD and see only the status code.
@router.head("/health/deletion-job", include_in_schema=False)
@router.get(
    "/health/deletion-job",
    response_model=DeletionJobHealthResponse,
    responses={503: {"model": DeletionJobHealthResponse, "description": "The job is stale, failing or unreadable"}},
)
@limiter.limit(RATE_LIMIT_HEALTH)
def deletion_job_probe(request: Request, response: Response) -> DeletionJobHealthResponse:
    """Whether the hourly account deletion job still runs, read from the database.

    200 for ``ok``, ``waiting`` (switched on inside the window, first run still
    to come) and ``off``; 503 for ``stale``, ``error`` and ``unknown`` (the
    database could not be read). Never use this for restarts or traffic: the API
    can be healthy while the job is not, so /health/ready does not include it.
    """
    from cleanup_scheduler import ACCOUNT_DELETION_FRESH_WINDOW, account_deletion_health
    from config import ACCOUNT_DELETION_JOB_MODE
    from database import SessionLocal

    status, age_minutes = "unknown", None
    try:
        db = SessionLocal()
        try:
            health = account_deletion_health(db)
        finally:
            db.close()
        status, age_minutes = health.status, health.age_minutes
    except (SQLAlchemyError, OSError) as exc:
        logger.warning("Deletion job probe: database unreadable (%s)", type(exc).__name__)

    # Set on the response, not raised: a poll of a stale job is not an API error.
    if status in ("stale", "error", "unknown"):
        response.status_code = 503
    return DeletionJobHealthResponse(
        status=status,  # type: ignore[arg-type]
        mode=ACCOUNT_DELETION_JOB_MODE,  # type: ignore[arg-type]
        age_minutes=age_minutes,
        window_minutes=int(ACCOUNT_DELETION_FRESH_WINDOW.total_seconds() // 60),
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.post("/waitlist", response_model=WaitlistResponse, status_code=201)
@limiter.limit("3/minute")
def join_waitlist(request: Request, entry: WaitlistRequest, db: Session = Depends(get_db)) -> WaitlistResponse:
    """Add email to waitlist (database-backed with dedup)."""
    try:
        signup = WaitlistSignup(email=entry.email)
        db.add(signup)
        db.commit()
        log_secure_operation("waitlist_signup", f"New signup: {mask_email(entry.email)}")
    except IntegrityError:
        db.rollback()
        # Duplicate email — return success silently (no information leakage)

    return WaitlistResponse(success=True, message="You're on the list! We'll be in touch soon.")
