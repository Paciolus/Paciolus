"""
Paciolus Configuration Module
Hard fails if required variables are not set in any secrets backend.

Secret resolution priority: env vars (.env if present) > Docker secrets > cloud providers.
Cloud platforms (Render, etc.) inject env vars directly — .env file is optional.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from db_url import normalize_database_url
from secrets_manager import get_secret as _resolve_secret
from secrets_manager import get_secrets_manager

# Determine the .env file path
ENV_FILE = Path(__file__).parent / ".env"


import logging as _logging

_config_logger = _logging.getLogger("paciolus.config")


def _hard_fail(message: str) -> None:
    """Log error message and exit with failure code."""
    _config_logger.critical(
        "CONFIGURATION ERROR - Paciolus cannot start: %s | "
        "Please create a .env file based on .env.example. Expected location: %s",
        message,
        ENV_FILE,
    )
    sys.exit(1)


def _load_required(var_name: str) -> str:
    """Load a required config value (env > Docker secrets > cloud) or hard fail."""
    value = _resolve_secret(var_name)
    if value is None or value.strip() == "":
        _hard_fail(f"Required configuration '{var_name}' is not set in any secrets backend.")
        raise SystemExit(1)  # unreachable, but satisfies mypy
    return value.strip()


def _load_optional(var_name: str, default: str) -> str:
    """Load an optional config value (env > Docker secrets > cloud) with a default."""
    value = _resolve_secret(var_name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


# Load environment variables from .env file if present.
# Cloud platforms (Render, etc.) inject env vars directly — no .env file needed.
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    load_dotenv()  # Still pick up any .env in parent dirs or pre-set env vars

# =============================================================================
# REQUIRED CONFIGURATION
# =============================================================================

# Environment mode (development/test/production)
ENV_MODE = _load_optional("ENV_MODE", "development")

# Sprint 852 (security review L2): ENV_MODE must fail closed. Every production
# guard below is `ENV_MODE == "production"`, so a typo ("prod", "Production")
# used to silently disable Secure cookies, HSTS/CSP, the secret hard-fails and
# the DB guards. Only exact allow-listed values are accepted, and a Render host
# (Render sets RENDER=true on every service) must run in production mode.
VALID_ENV_MODES = frozenset({"development", "test", "production"})
if ENV_MODE not in VALID_ENV_MODES:
    _hard_fail(f"ENV_MODE={ENV_MODE!r} is not one of {sorted(VALID_ENV_MODES)} (values are case-sensitive).")
if os.getenv("RENDER") and ENV_MODE != "production":
    _hard_fail(
        f"Running on Render (RENDER is set) with ENV_MODE={ENV_MODE!r}. "
        "Render services must set ENV_MODE=production so the production guards apply."
    )

# API URL that the backend is served from (used for CORS)
API_HOST = _load_required("API_HOST")
API_PORT = int(_load_required("API_PORT"))

# Allowed frontend origins for CORS (comma-separated)
_cors_raw = _load_required("CORS_ORIGINS")
CORS_ORIGINS = [
    origin.strip()
    for origin in _cors_raw.split(",")
    if origin.strip()  # Filter empty strings
]

# Production CORS validation (Sprint 24)
if ENV_MODE == "production":
    # Validate no wildcards in production
    if "*" in _cors_raw:
        _hard_fail(
            "Wildcard (*) CORS origins are not allowed in production mode.\n"
            "Please specify explicit origins in CORS_ORIGINS."
        )
    # Validate HTTPS in production — hard fail on non-HTTPS origins
    for origin in CORS_ORIGINS:
        if not origin.startswith("https://"):
            _hard_fail(
                f"Non-HTTPS CORS origin in production: {origin}\nAll CORS_ORIGINS must use https:// in production mode."
            )

# =============================================================================
# OPTIONAL CONFIGURATION
# =============================================================================

# Debug mode (enables detailed error messages)
DEBUG = _load_optional("DEBUG", "false").lower() == "true"

# Cookie security — HttpOnly cookies use Secure flag in production
COOKIE_SECURE = ENV_MODE == "production"
REFRESH_COOKIE_NAME = "paciolus_refresh"
ACCESS_COOKIE_NAME = "paciolus_access"

# =============================================================================
# AUTHENTICATION CONFIGURATION (Day 13)
# =============================================================================

# JWT Secret Key - REQUIRED for production, auto-generated for development
_jwt_secret = _resolve_secret("JWT_SECRET_KEY")
_using_generated_jwt = False

if _jwt_secret is None or _jwt_secret.strip() == "":
    if ENV_MODE == "production":
        _hard_fail("JWT_SECRET_KEY is required in production mode.")
    else:
        # Development fallback - generate a random key (not for production!)
        import secrets

        _jwt_secret = secrets.token_hex(32)
        _using_generated_jwt = True
        _config_logger.warning("JWT_SECRET_KEY not set. Using auto-generated key for development.")

# Sprint 25: Additional security validation
# Warn if using auto-generated key while bound to public interfaces
if _using_generated_jwt and API_HOST in ("0.0.0.0", "::"):  # nosec B104 — comparison check, not a bind
    _config_logger.warning(
        "SECURITY: Auto-generated JWT key with public binding to '%s'. "
        "JWT tokens can be forged and sessions will be invalidated on restart. "
        "Set JWT_SECRET_KEY in your .env file.",
        API_HOST,
    )

JWT_SECRET_KEY = _jwt_secret

# Validate JWT secret strength (minimum 32 characters for HS256)
if not _using_generated_jwt and JWT_SECRET_KEY is not None and len(JWT_SECRET_KEY) < 32:
    if ENV_MODE == "production":
        _hard_fail(
            f"JWT_SECRET_KEY is too short ({len(JWT_SECRET_KEY)} chars).\n"
            "For HS256, use at least 32 characters (64 hex chars recommended).\n"
            f'Generate a secure key with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    else:
        _config_logger.warning(
            "JWT_SECRET_KEY is short (%d chars). Use at least 32 characters for production.",
            len(JWT_SECRET_KEY),
        )

# Hardcoded — only HS256 is supported. Operator-configurable algorithms
# risk downgrade attacks (e.g., "none" algorithm). Sprint 279.
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = int(
    _load_optional("JWT_EXPIRATION_MINUTES", "15")
)  # 15 minutes default (reduced from 30 to limit XSS blast radius)
REFRESH_TOKEN_EXPIRATION_DAYS = int(_load_optional("REFRESH_TOKEN_EXPIRATION_DAYS", "7"))
# Sprint 914: a refresh-token chain (one sign-in, rotated on every refresh) ends
# this many days after sign-in, however often it is used. Without "Remember me"
# the chain ends with the refresh token's own lifetime.
REFRESH_SESSION_MAX_DAYS_REMEMBER_ME = int(_load_optional("REFRESH_SESSION_MAX_DAYS_REMEMBER_ME", "30"))
REFRESH_SESSION_MAX_DAYS = int(_load_optional("REFRESH_SESSION_MAX_DAYS", str(REFRESH_TOKEN_EXPIRATION_DAYS)))

# =============================================================================
# CSRF SECRET (Packet 6: Separate from JWT secret)
# =============================================================================

# CSRF Secret Key - REQUIRED for production, auto-generated for development
# Used exclusively for HMAC-signing stateless CSRF tokens. Must differ from JWT secret.
_csrf_secret = _resolve_secret("CSRF_SECRET_KEY")
_using_generated_csrf = False

if _csrf_secret is None or _csrf_secret.strip() == "":
    if ENV_MODE == "production":
        _hard_fail(
            "CSRF_SECRET_KEY is required in production mode.\n"
            'Generate a secure key with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    else:
        import secrets as _csrf_secrets_mod

        _csrf_secret = _csrf_secrets_mod.token_hex(32)
        _using_generated_csrf = True
        _config_logger.warning("CSRF_SECRET_KEY not set. Using auto-generated key for development.")

CSRF_SECRET_KEY = _csrf_secret

# Validate CSRF secret strength (minimum 32 characters)
if not _using_generated_csrf and CSRF_SECRET_KEY is not None and len(CSRF_SECRET_KEY) < 32:
    if ENV_MODE == "production":
        _hard_fail(
            f"CSRF_SECRET_KEY is too short ({len(CSRF_SECRET_KEY)} chars).\n"
            "Use at least 32 characters (64 hex chars recommended).\n"
            f'Generate a secure key with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    else:
        _config_logger.warning(
            "CSRF_SECRET_KEY is short (%d chars). Use at least 32 characters for production.",
            len(CSRF_SECRET_KEY),
        )

# Production guardrail: CSRF and JWT secrets must differ
if (
    ENV_MODE == "production"
    and not _using_generated_jwt
    and not _using_generated_csrf
    and CSRF_SECRET_KEY == JWT_SECRET_KEY
):
    _hard_fail(
        "CSRF_SECRET_KEY must differ from JWT_SECRET_KEY in production.\n"
        "Using the same key for both weakens the security boundary.\n"
        'Generate a separate key with: python -c "import secrets; print(secrets.token_hex(32))"'
    )

# =============================================================================
# AUDIT CHAIN SECRET (Secret domain separation — independent from JWT)
# =============================================================================

# Audit Chain Secret Key — HMAC key for audit log chain integrity (SOC 2 CC7.4).
# In production, hard-fail when missing or equal to JWT_SECRET_KEY: sharing the
# JWT key destroys the cryptographic boundary, and a JWT secret rotation would
# silently break audit-chain verification. In non-production, fall back to the
# JWT key for dev ergonomics, but emit an explicit warning each time.
_audit_chain_secret = _resolve_secret("AUDIT_CHAIN_SECRET_KEY")
_audit_chain_secret_provided = _audit_chain_secret is not None and _audit_chain_secret.strip() != ""

if not _audit_chain_secret_provided:
    if ENV_MODE == "production":
        _hard_fail(
            "AUDIT_CHAIN_SECRET_KEY is required in production mode.\n"
            "Sharing JWT_SECRET_KEY would let JWT rotation silently break audit-chain\n"
            "verification (SOC 2 CC7.4) and weakens cryptographic domain separation.\n"
            'Generate a dedicated key with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    _config_logger.warning(
        "AUDIT_CHAIN_SECRET_KEY not set — falling back to JWT_SECRET_KEY for development. "
        "Set a dedicated key in production."
    )
    _audit_chain_secret = JWT_SECRET_KEY
else:
    _audit_chain_secret = _audit_chain_secret.strip()

AUDIT_CHAIN_SECRET_KEY = _audit_chain_secret

# Production guardrail: AUDIT_CHAIN_SECRET_KEY must not equal JWT_SECRET_KEY.
# Reusing the JWT key collapses the secret boundary (CC7.4) and lets a JWT
# rotation invalidate every prior audit-log chain entry without warning.
if (
    ENV_MODE == "production"
    and AUDIT_CHAIN_SECRET_KEY is not None
    and JWT_SECRET_KEY is not None
    and AUDIT_CHAIN_SECRET_KEY == JWT_SECRET_KEY
):
    _hard_fail(
        "AUDIT_CHAIN_SECRET_KEY must differ from JWT_SECRET_KEY in production.\n"
        "Sharing the JWT key destroys cryptographic domain separation and ties\n"
        "audit-chain integrity to JWT rotation cadence.\n"
        'Generate a dedicated key with: python -c "import secrets; print(secrets.token_hex(32))"'
    )

# Validate strength when explicitly set (not falling back to JWT)
if AUDIT_CHAIN_SECRET_KEY != JWT_SECRET_KEY and AUDIT_CHAIN_SECRET_KEY is not None and len(AUDIT_CHAIN_SECRET_KEY) < 32:
    if ENV_MODE == "production":
        _hard_fail(
            f"AUDIT_CHAIN_SECRET_KEY is too short ({len(AUDIT_CHAIN_SECRET_KEY)} chars).\n"
            "Use at least 32 characters (64 hex chars recommended).\n"
            'Generate a secure key with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    else:
        _config_logger.warning(
            "AUDIT_CHAIN_SECRET_KEY is short (%d chars). Use at least 32 characters for production.",
            len(AUDIT_CHAIN_SECRET_KEY),
        )

# =============================================================================
# PROXY TRUST (Sprint 279 — X-Forwarded-For spoofing protection)
# =============================================================================

# Comma-separated list of trusted reverse proxy IPs.
# Only X-Forwarded-For from these IPs is honored for rate limiting.
# Default: empty (trust direct connection IP only).
# Typical: "127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
_trusted_raw = _load_optional("TRUSTED_PROXY_IPS", "")
TRUSTED_PROXY_IPS: frozenset[str] = frozenset(ip.strip() for ip in _trusted_raw.split(",") if ip.strip())

# =============================================================================
# REDIS (Optional — shared rate-limit storage)
# =============================================================================
# When set, rate-limit counters are stored in Redis and shared across all
# Gunicorn workers and server instances.  When empty, in-memory counters
# are used (reset on restart, not shared across workers).
REDIS_URL = _load_optional("REDIS_URL", "")

# Fail-closed mode: refuse to start if Redis is unavailable.
# Default: true in production, false in development/test.
_strict_default = "true" if ENV_MODE == "production" else "false"
RATE_LIMIT_STRICT_MODE = _load_optional("RATE_LIMIT_STRICT_MODE", _strict_default).lower() == "true"

# 2026-04-20 hardening: production deployments MUST run with strict mode
# enabled.  Disabling strict in production used to be a silent operator
# footgun — an operator could set RATE_LIMIT_STRICT_MODE=false and
# unknowingly degrade to per-worker memory storage, losing cross-worker
# rate-limit enforcement.
#
# A break-glass override follows the DB_TLS_OVERRIDE pattern:
# ``RATE_LIMIT_STRICT_OVERRIDE=TICKET-ID:YYYY-MM-DD``.  The override is
# parsed, logged to secure-operations, and REJECTED if the date has
# elapsed — no indefinite escape hatches.
RATE_LIMIT_STRICT_OVERRIDE = _load_optional("RATE_LIMIT_STRICT_OVERRIDE", "")

_override_active = False
if ENV_MODE == "production" and not RATE_LIMIT_STRICT_MODE:
    if not RATE_LIMIT_STRICT_OVERRIDE:
        _hard_fail(
            "RATE_LIMIT_STRICT_MODE=false is not allowed in production.\n"
            "Set RATE_LIMIT_STRICT_MODE=true (recommended) or provide an explicit\n"
            "break-glass override: RATE_LIMIT_STRICT_OVERRIDE=TICKET-ID:YYYY-MM-DD\n"
            "Overrides expire automatically at the specified date."
        )
    try:
        _ticket, _expiry_str = RATE_LIMIT_STRICT_OVERRIDE.split(":", 1)
        from datetime import date as _date
        from datetime import datetime as _dt

        _expiry_date = _dt.strptime(_expiry_str.strip(), "%Y-%m-%d").date()
        if _date.today() > _expiry_date:
            _hard_fail(
                f"RATE_LIMIT_STRICT_OVERRIDE expired on {_expiry_str} (ticket {_ticket}).\n"
                "Set RATE_LIMIT_STRICT_MODE=true or issue a new dated override."
            )
        _override_active = True
        _config_logger.warning(
            "SECURITY: RATE_LIMIT_STRICT_MODE override active — ticket=%s expiry=%s. "
            "Rate limits may degrade to memory backend under Redis outage.",
            _ticket.strip(),
            _expiry_str.strip(),
        )
    except ValueError:
        _hard_fail(
            f"RATE_LIMIT_STRICT_OVERRIDE must be in the form TICKET-ID:YYYY-MM-DD (got {RATE_LIMIT_STRICT_OVERRIDE!r})."
        )

# Production guardrail: strict mode requires REDIS_URL to be configured
if RATE_LIMIT_STRICT_MODE and not REDIS_URL:
    _hard_fail(
        "RATE_LIMIT_STRICT_MODE is enabled but REDIS_URL is not set.\n"
        "Rate limiting requires shared Redis storage in strict mode to prevent\n"
        "per-worker counter isolation under multi-instance deployments.\n"
        "Either set REDIS_URL or disable strict mode: RATE_LIMIT_STRICT_MODE=false"
    )

# Storage-failure policy (Sprint 774): what happens when REDIS_URL is
# configured but the backend is UNREACHABLE.
#
# Deliberately separate from RATE_LIMIT_STRICT_MODE above, which governs
# whether Redis must be *configured* at all.  Conflating the two turned a
# transient cache outage into an unrecoverable startup failure: the process
# exits, the orchestrator restart-loops, and nothing self-heals until an
# operator intervenes.  Observed in production 2026-05 → 2026-10 (the
# Upstash host stopped resolving; every endpoint 500'd for ~5.5 months).
#
#   degrade      (default) — serve using slowapi's in-memory fallback.  Same
#                limit values, enforced per-process.  slowapi re-probes the
#                primary and restores shared counters automatically with no
#                restart.  Degradation is logged CRITICAL and reported on
#                /health/ready as a "degraded" rate_limit_storage dependency.
#   fail_closed  — refuse to start (pre-Sprint-774 behavior).  Choose this
#                only where under-enforcement is worse than being offline.
#
# Rationale for the default: rate limiting is an abuse control, not an
# integrity control.  Losing it briefly is strictly less harmful than total
# unavailability, provided the degradation is loud and self-healing.
RATE_LIMIT_STORAGE_FAILURE_POLICY = _load_optional("RATE_LIMIT_STORAGE_FAILURE_POLICY", "degrade").strip().lower()

if RATE_LIMIT_STORAGE_FAILURE_POLICY not in ("degrade", "fail_closed"):
    _hard_fail(
        "RATE_LIMIT_STORAGE_FAILURE_POLICY must be 'degrade' or 'fail_closed' "
        f"(got {RATE_LIMIT_STORAGE_FAILURE_POLICY!r})."
    )

# =============================================================================
# RATE LIMIT TIER OVERRIDES (Sprint 306 — tiered rate limiting)
# =============================================================================

# Per-tier, per-category limits.  Override any cell in the matrix via env var:
#   RATE_LIMIT_{TIER}_{CATEGORY}  (e.g. RATE_LIMIT_PROFESSIONAL_AUDIT=50/minute)
# Defaults are defined in shared/rate_limits.py _DEFAULT_POLICIES.
# No variables are loaded here — _load_optional is called lazily from
# rate_limits._load_tier_policies() to keep config.py free of 20 entries.

# Frontend URL for email verification links and CORS
FRONTEND_URL = _load_optional("FRONTEND_URL", "http://localhost:3000")

# Database URL - SQLite by default for local development.
# Sprint 786b: a driverless postgresql:// (or postgres://) URL is pinned to
# postgresql+psycopg2:// — SQLAlchemy 2.1 otherwise defaults it to psycopg 3,
# which is not installed. See db_url.py. Every engine (app, Alembic, the
# Dockerfile probe, admin scripts) reads this normalized value.
DATABASE_URL = normalize_database_url(
    _load_optional("DATABASE_URL", f"sqlite:///{Path(__file__).parent / 'paciolus.db'}")
)

# Production guardrail: SQLite is not suitable for production deployments
if ENV_MODE == "production" and DATABASE_URL.startswith("sqlite"):
    _hard_fail(
        "SQLite is not supported in production mode.\n"
        "Configure a PostgreSQL DATABASE_URL in your .env file.\n"
        "Example: DATABASE_URL=postgresql://user:password@host:5432/paciolus_db"
    )

# DB TLS enforcement: require TLS at both connection-string and session level.
# Default: true in production, false in dev/test.
_db_tls_default = "true" if ENV_MODE == "production" else "false"
DB_TLS_REQUIRED = _load_optional("DB_TLS_REQUIRED", _db_tls_default).lower() == "true"

# Break-glass exception: TICKET_ID:YYYY-MM-DD (e.g., "SEC-1234:2026-04-15").
# Allows temporary TLS bypass with documented approval and expiration.
DB_TLS_OVERRIDE = _load_optional("DB_TLS_OVERRIDE", "")

# Validate override format and expiration if provided
_db_tls_override_valid = False
_db_tls_override_ticket = ""
if DB_TLS_OVERRIDE:
    _override_parts = DB_TLS_OVERRIDE.split(":", 1)
    if len(_override_parts) != 2:
        _config_logger.warning(
            "DB_TLS_OVERRIDE malformed (expected TICKET_ID:YYYY-MM-DD): %r — override ignored",
            DB_TLS_OVERRIDE,
        )
    else:
        _db_tls_override_ticket = _override_parts[0].strip()
        _override_expiry_str = _override_parts[1].strip()
        try:
            from datetime import date as _date_cls

            _override_expiry = _date_cls.fromisoformat(_override_expiry_str)
            if _override_expiry < _date_cls.today():
                _config_logger.warning(
                    "DB_TLS_OVERRIDE expired on %s (ticket %s) — override ignored",
                    _override_expiry_str,
                    _db_tls_override_ticket,
                )
            elif not _db_tls_override_ticket:
                _config_logger.warning("DB_TLS_OVERRIDE has empty ticket ID — override ignored")
            else:
                _db_tls_override_valid = True
                _config_logger.warning(
                    "DB_TLS_OVERRIDE active: ticket=%s, expires=%s. "
                    "TLS enforcement bypassed under documented exception.",
                    _db_tls_override_ticket,
                    _override_expiry_str,
                )
        except ValueError:
            _config_logger.warning(
                "DB_TLS_OVERRIDE has invalid date (expected YYYY-MM-DD): %r — override ignored",
                _override_expiry_str,
            )

DB_TLS_OVERRIDE_VALID = _db_tls_override_valid
DB_TLS_OVERRIDE_TICKET = _db_tls_override_ticket

# Production guardrail: PostgreSQL connections must use TLS in connection string
if DB_TLS_REQUIRED and not DATABASE_URL.startswith("sqlite") and not DB_TLS_OVERRIDE_VALID:
    from urllib.parse import parse_qs as _parse_qs
    from urllib.parse import urlparse as _urlparse_db

    _db_params = _parse_qs(_urlparse_db(DATABASE_URL).query)
    _ssl_mode = (_db_params.get("sslmode") or ["disable"])[0]
    _SECURE_SSL_MODES = {"require", "verify-ca", "verify-full"}
    if _ssl_mode not in _SECURE_SSL_MODES:
        _hard_fail(
            "Insecure PostgreSQL transport — DB_TLS_REQUIRED is enabled.\n"
            "DATABASE_URL must include ?sslmode=require (or verify-ca / verify-full).\n"
            "Example: postgresql://user:password@host:5432/db?sslmode=require\n"
            f"Current sslmode: {_ssl_mode!r}\n"
            "To temporarily bypass, set DB_TLS_OVERRIDE=TICKET_ID:YYYY-MM-DD"
        )

# =============================================================================
# PostgreSQL CONNECTION POOL TUNING (Sprint 274)
# =============================================================================
# These only apply when DATABASE_URL is PostgreSQL.
# SQLite uses NullPool (single-threaded) and ignores these settings.


def _load_optional_int(var_name: str, default: int) -> int:
    """Load an optional integer config value with a default."""
    raw = _resolve_secret(var_name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError:
        _config_logger.warning("%s=%r is not a valid integer, using default %d", var_name, raw, default)
        return default


DB_POOL_SIZE = _load_optional_int("DB_POOL_SIZE", 10)
DB_MAX_OVERFLOW = _load_optional_int("DB_MAX_OVERFLOW", 20)
DB_POOL_RECYCLE = _load_optional_int("DB_POOL_RECYCLE", 3600)

# =============================================================================
# SENTRY APM (Sprint 275 — optional, disabled by default)
# =============================================================================

SENTRY_DSN = _load_optional("SENTRY_DSN", "")


def _load_optional_float(var_name: str, default: float) -> float:
    """Load an optional float config value with a default."""
    raw = _resolve_secret(var_name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw.strip())
    except ValueError:
        _config_logger.warning("%s=%r is not a valid float, using default %s", var_name, raw, default)
        return default


SENTRY_TRACES_SAMPLE_RATE = _load_optional_float("SENTRY_TRACES_SAMPLE_RATE", 0.1)

# =============================================================================
# LOKI LOG AGGREGATION (Sprint 716 — optional, disabled by default)
# =============================================================================
# Forwards structured logs to Grafana Cloud Loki (Free tier) via HTTPS push.
# Additive to stdout — Render's log tail continues to work identically.
# All three vars must be set for the handler to attach; otherwise no-op.

LOKI_URL = _load_optional("LOKI_URL", "")
LOKI_USER = _load_optional("LOKI_USER", "")
LOKI_TOKEN = _load_optional("LOKI_TOKEN", "")
LOKI_ENABLED = bool(LOKI_URL and LOKI_USER and LOKI_TOKEN)

# =============================================================================
# CLEANUP SCHEDULER (Sprint 307 — recurring background cleanup)
# =============================================================================

# =============================================================================
# STRIPE BILLING (Sprint 364 — optional, disabled by default)
# =============================================================================

STRIPE_SECRET_KEY = _load_optional("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = _load_optional("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = _load_optional("STRIPE_WEBHOOK_SECRET", "")
STRIPE_ENABLED = bool(STRIPE_SECRET_KEY)

# Production guardrail: Stripe keys required in production if billing is expected
if ENV_MODE == "production" and not STRIPE_SECRET_KEY:
    _config_logger.warning("STRIPE_SECRET_KEY not set in production. Billing features disabled.")

# Sprint 719 hardening: in production, reject obvious test-mode credentials
# at startup. Pre-cutover misconfiguration (test secret pasted into live env
# vars) is silent — every webhook returns 400 in production, customers don't
# appear in the admin dashboard, dispute events miss SLA. The cheapest
# detection is a startup format check.
#
# Stripe live keys: sk_live_*, pk_live_*, whsec_* (no _test_ infix on whsec).
# Stripe test keys: sk_test_*, pk_test_*, whsec_test_* are observed but most
# whsec values from the dashboard for *test* webhook endpoints carry a
# different prefix shape; we reject the most common test-leak pattern.


def _stripe_secret_format_violations(
    *,
    env_mode: str,
    secret_key: str,
    publishable_key: str,
    webhook_secret: str,
) -> list[str]:
    """Return list of human-readable violations for Stripe secrets in this env.

    Pure function so it's directly unit-testable without subprocess invocation
    of the full config module. Empty list = OK.
    """
    if env_mode != "production":
        return []
    violations: list[str] = []
    if secret_key and secret_key.startswith("sk_test_"):
        violations.append(
            "STRIPE_SECRET_KEY is a TEST-mode key (sk_test_*) in production mode.\n"
            "Live mode must use sk_live_* keys. Either set ENV_MODE=development for "
            "test-mode work, or rotate STRIPE_SECRET_KEY to a live key from the "
            "Stripe Dashboard (Developers → API keys → Standard keys → Live mode)."
        )
    if publishable_key and publishable_key.startswith("pk_test_"):
        violations.append("STRIPE_PUBLISHABLE_KEY is a TEST-mode key (pk_test_*) in production mode.")
    if webhook_secret and "_test_" in webhook_secret:
        violations.append(
            "STRIPE_WEBHOOK_SECRET appears to be a test-mode secret in production mode.\n"
            "Live-mode webhook secrets are minted via Stripe Dashboard → Developers → "
            "Webhooks → <endpoint> → Signing secret (in Live mode, not Test mode)."
        )
    return violations


_stripe_format_violations = _stripe_secret_format_violations(
    env_mode=ENV_MODE,
    secret_key=STRIPE_SECRET_KEY or "",
    publishable_key=STRIPE_PUBLISHABLE_KEY or "",
    webhook_secret=STRIPE_WEBHOOK_SECRET or "",
)
if _stripe_format_violations:
    _hard_fail("\n\n".join(_stripe_format_violations))

# Sprint 903 (CO-3): require the Terms-of-Service checkbox on Stripe Checkout so
# acceptance is recorded by Stripe (session.consent.terms_of_service). Stripe
# rejects the session (400) unless the account's Terms URL is set in Dashboard →
# Settings → Public details, separately for test and live mode — so this stays
# off until the CEO has set it (Phase 4.1 cutover checklist).
STRIPE_TERMS_CONSENT_REQUIRED = _load_optional("STRIPE_TERMS_CONSENT_REQUIRED", "false").lower() == "true"

# Stripe Coupon IDs for promotional pricing (Phase LIX Sprint C)
# Create these in Stripe Dashboard, then set the IDs here.
# MONTHLY_20: 20% off first 3 months (duration=repeating, duration_in_months=3, percent_off=20)
# ANNUAL_10: 10% off first annual invoice (duration=once, percent_off=10)
STRIPE_COUPON_MONTHLY_20 = _load_optional("STRIPE_COUPON_MONTHLY_20", "")
STRIPE_COUPON_ANNUAL_10 = _load_optional("STRIPE_COUPON_ANNUAL_10", "")

# =============================================================================
# ENTITLEMENT ENFORCEMENT (Sprint 363 — tier-based feature gating)
# =============================================================================

# "hard" = block requests exceeding tier limits (default)
# "soft" = log warnings only (useful during rollout)
ENTITLEMENT_ENFORCEMENT = _load_optional("ENTITLEMENT_ENFORCEMENT", "hard")

# Production guardrail: soft enforcement bypasses all tier restrictions
if ENV_MODE == "production" and ENTITLEMENT_ENFORCEMENT == "soft":
    _config_logger.warning(
        "ENTITLEMENT_ENFORCEMENT=soft in production. "
        "All tier restrictions are logged but NOT enforced. "
        "Set ENTITLEMENT_ENFORCEMENT=hard for production deployments."
    )

# Seat enforcement mode (Phase LIX Sprint B)
# "hard" = block requests when team exceeds seat allocation (default)
# "soft" = log seat limit violations but allow (only for rollout debugging)
SEAT_ENFORCEMENT_MODE = _load_optional("SEAT_ENFORCEMENT_MODE", "hard")

if ENV_MODE == "production" and SEAT_ENFORCEMENT_MODE == "soft":
    _config_logger.warning(
        "SEAT_ENFORCEMENT_MODE=soft in production. "
        "Seat limits are logged but NOT enforced. "
        "Set SEAT_ENFORCEMENT_MODE=hard for production deployments."
    )

# PRICING_V2_ENABLED retired (Phase LXIX) — all V2 features merged into main path.
PRICING_V2_ENABLED = True  # Always enabled; retained for backward compat during transition

# =============================================================================
# ANALYTICS (Sprint 375 — billing telemetry)
# =============================================================================

ANALYTICS_WRITE_KEY = _load_optional("ANALYTICS_WRITE_KEY", "")

# =============================================================================
# EMAIL SERVICE (Sprint 571 — production guardrail)
# =============================================================================
# The Resend API key is loaded in email_service.py (same secret chain), not here.
# This guardrail validates that it is set in production so user registration
# and email verification work correctly. Sprint 915: Resend replaced SendGrid.

_resend_key = _resolve_secret("RESEND_API_KEY")
if ENV_MODE == "production" and (not _resend_key or not _resend_key.strip()):
    _hard_fail(
        "RESEND_API_KEY is required in production mode.\n"
        "Without it, user registration succeeds but verification emails are never sent,\n"
        "leaving users permanently unverified. Set RESEND_API_KEY in your environment."
    )

# =============================================================================
# PER-FORMAT FEATURE FLAGS (Sprint 436 — format rollout control)
# =============================================================================

# Set to "false" to disable a format. Restart required to apply.
FORMAT_ODS_ENABLED = _load_optional("FORMAT_ODS_ENABLED", "false").lower() == "true"
FORMAT_PDF_ENABLED = _load_optional("FORMAT_PDF_ENABLED", "true").lower() == "true"
FORMAT_IIF_ENABLED = _load_optional("FORMAT_IIF_ENABLED", "true").lower() == "true"
FORMAT_OFX_ENABLED = _load_optional("FORMAT_OFX_ENABLED", "true").lower() == "true"
FORMAT_QBO_ENABLED = _load_optional("FORMAT_QBO_ENABLED", "true").lower() == "true"
FORMAT_DOCX_ENABLED = _load_optional("FORMAT_DOCX_ENABLED", "true").lower() == "true"

CLEANUP_SCHEDULER_ENABLED = _load_optional("CLEANUP_SCHEDULER_ENABLED", "true").lower() == "true"
CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES = _load_optional_int("CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES", 60)
CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES = _load_optional_int("CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES", 60)
CLEANUP_TOOL_SESSION_INTERVAL_MINUTES = _load_optional_int("CLEANUP_TOOL_SESSION_INTERVAL_MINUTES", 30)
CLEANUP_RETENTION_INTERVAL_HOURS = _load_optional_int("CLEANUP_RETENTION_INTERVAL_HOURS", 24)

# Sprint 1062 (pre-launch order 37C): the hourly job that erases terminated
# accounts before day 30 (cleanup_scheduler.purge_terminated_accounts).
#   off     — the job does nothing.
#   dry_run — selects and checks each due account and logs counts of what it
#             would erase; deletes nothing and calls neither R2 nor Stripe.
#   on      — erases each due account through services.account_erasure.
# The same setting governs accounts whose email is never verified (Sprint 1077):
# one reminder 23 days after sign-up (sent only when "on") and erasure at 30 days.
# Defaults to dry_run. Switching it to "on" is an owner decision
# (tasks/ceo-actions.md).
ACCOUNT_DELETION_JOB_MODES = ("off", "dry_run", "on")
DEFAULT_ACCOUNT_DELETION_JOB_MODE = "dry_run"


def parse_account_deletion_job_mode(raw: str | None) -> str:
    """Parse ACCOUNT_DELETION_JOB_MODE. Blank means the default; anything unknown is refused."""
    if raw is None or raw.strip() == "":
        return DEFAULT_ACCOUNT_DELETION_JOB_MODE
    mode = raw.strip().lower()
    if mode not in ACCOUNT_DELETION_JOB_MODES:
        raise ValueError(f"ACCOUNT_DELETION_JOB_MODE={raw!r} must be one of: {', '.join(ACCOUNT_DELETION_JOB_MODES)}.")
    return mode


try:
    ACCOUNT_DELETION_JOB_MODE = parse_account_deletion_job_mode(_resolve_secret("ACCOUNT_DELETION_JOB_MODE"))
except ValueError as _deletion_mode_error:
    _hard_fail(str(_deletion_mode_error))
    raise SystemExit(1)  # unreachable, but satisfies mypy

# =============================================================================
# DATA RETENTION
# =============================================================================
# activity_logs and diagnostic_summaries older than RETENTION_DAYS are archived
# (retention_cleanup.py, at startup and on the scheduler). There is no "off"
# value: zero or a negative number would put every record past the cutoff and
# archive all of it, so either refuses to start.

DEFAULT_RETENTION_DAYS = 365


def parse_retention_days(raw: str | None) -> int:
    """Return the retention window in days; raise ValueError unless it is a positive integer."""
    if raw is None or raw.strip() == "":
        return DEFAULT_RETENTION_DAYS
    try:
        days = int(raw.strip())
    except ValueError:
        raise ValueError(f"RETENTION_DAYS={raw!r} is not a whole number of days.") from None
    if days <= 0:
        raise ValueError(
            f"RETENTION_DAYS={days} would archive every activity log and diagnostic summary "
            "(records older than RETENTION_DAYS are archived). Zero does not disable cleanup. "
            f"Use a positive number of days (default {DEFAULT_RETENTION_DAYS})."
        )
    return days


try:
    RETENTION_DAYS = parse_retention_days(_resolve_secret("RETENTION_DAYS"))
except ValueError as _retention_error:
    _hard_fail(str(_retention_error))
    raise SystemExit(1)  # unreachable, but satisfies mypy

# =============================================================================
# CONFIGURATION SUMMARY (logged at startup)
# =============================================================================


def _mask_database_url(url: str) -> str:
    """Mask credentials in DATABASE_URL for safe logging.

    Replaces user:password with user:*** in PostgreSQL URLs.
    SQLite URLs have no credentials and are returned as-is.
    """
    if url.startswith("sqlite"):
        return url
    from urllib.parse import urlparse as _urlparse_mask

    try:
        parsed = _urlparse_mask(url)
        if parsed.password:
            masked = url.replace(f":{parsed.password}@", ":***@", 1)
            return masked
    except Exception:
        pass
    return url[:20] + "..."


def print_config_summary() -> None:
    """Log configuration summary for verification."""
    _config_logger.info(
        "Paciolus Configuration Loaded: env=%s, secrets=%s, host=%s:%s, "
        "cors=%s, debug=%s, jwt_algo=%s, jwt_exp=%dm, refresh_exp=%dd, "
        "csrf=%s, db=%s, db_tls=%s, redis=%s, rate_limit_strict=%s, stripe=%s, entitlement=%s",
        ENV_MODE,
        get_secrets_manager().get_provider(),
        API_HOST,
        API_PORT,
        CORS_ORIGINS,
        DEBUG,
        JWT_ALGORITHM,
        JWT_EXPIRATION_MINUTES,
        REFRESH_TOKEN_EXPIRATION_DAYS,
        "[auto-generated]" if _using_generated_csrf else "[configured]",
        _mask_database_url(DATABASE_URL),
        f"required{f' (override:{DB_TLS_OVERRIDE_TICKET})' if DB_TLS_OVERRIDE_VALID else ''}"
        if DB_TLS_REQUIRED
        else "not-required",
        REDIS_URL.split("@")[-1] if REDIS_URL else "disabled",
        RATE_LIMIT_STRICT_MODE,
        "enabled" if STRIPE_ENABLED else "disabled",
        ENTITLEMENT_ENFORCEMENT,
    )
    _config_logger.info(
        "Observability: sentry=%s, loki=%s",
        "enabled" if SENTRY_DSN else "disabled",
        "enabled" if LOKI_ENABLED else "disabled",
    )
