"""
Tests for Health & Waitlist API Endpoints — Sprint 244, updated Sprint 305

Tests cover:
- GET /health — returns 200 with status (shallow)
- GET /health?deep=true — returns 200 with DB status or 503
- GET /health/live — liveness probe (static, zero I/O)
- GET /health/ready — readiness probe (DB + pool stats)
- POST /waitlist — valid email submission
"""

import sys
from unittest.mock import MagicMock, patch

import httpx
import pytest
from sqlalchemy.exc import OperationalError

sys.path.insert(0, "..")

from database import get_db
from main import app
from models import WaitlistSignup

# =============================================================================
# GET /health (shallow)
# =============================================================================


class TestHealthCheck:
    """Tests for GET /health endpoint."""

    @pytest.mark.asyncio
    async def test_returns_healthy(self):
        """GET /health returns 200 with healthy status."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert "timestamp" in data
            assert "version" not in data  # removed from public endpoint (security hardening)

    @pytest.mark.asyncio
    async def test_no_auth_required(self):
        """GET /health works without authentication."""
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_shallow_has_no_database_field(self):
        """GET /health (shallow) omits database field."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert data.get("database") is None


# =============================================================================
# GET /health?deep=true (deep probe)
# =============================================================================


class TestHealthDeepProbe:
    """Tests for GET /health?deep=true — DB connectivity check."""

    @pytest.mark.asyncio
    async def test_deep_healthy_returns_200(self):
        """GET /health?deep=true returns 200 with database=connected when DB is up."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health", params={"deep": "true"})
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["database"] == "connected"
            assert "version" not in data  # removed from public endpoint (security hardening)

    @pytest.mark.asyncio
    async def test_deep_has_deprecation_header(self):
        """GET /health?deep=true includes Deprecation and Link headers."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health", params={"deep": "true"})
            assert response.status_code == 200
            assert response.headers.get("Deprecation") == "true"
            assert "/health/ready" in response.headers.get("Link", "")
            assert 'rel="successor-version"' in response.headers.get("Link", "")

    @pytest.mark.asyncio
    async def test_shallow_has_no_deprecation_header(self):
        """GET /health (shallow) does NOT include Deprecation header."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200
            assert "Deprecation" not in response.headers

    @pytest.mark.asyncio
    async def test_readiness_has_no_deprecation_header(self):
        """GET /health/ready does NOT include Deprecation header."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 200
            assert "Deprecation" not in response.headers

    @pytest.mark.asyncio
    async def test_deep_db_down_returns_503(self):
        """GET /health?deep=true returns 503 when DB is unreachable."""
        mock_session = MagicMock()
        mock_session.execute.side_effect = OSError("Connection refused")

        with patch("database.SessionLocal", return_value=mock_session):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health", params={"deep": "true"})
                assert response.status_code == 503
                data = response.json()
                detail = data["detail"]
                assert detail["status"] == "unhealthy"
                assert detail["database"] == "unreachable"


# =============================================================================
# GET /health/live (liveness probe)
# =============================================================================


class TestLivenessProbe:
    """Tests for GET /health/live — static liveness probe."""

    @pytest.mark.asyncio
    async def test_returns_200_healthy(self):
        """GET /health/live returns 200 with status=healthy and no version field."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/live")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert "timestamp" in data
            # Security remediation: exact version is no longer leaked from the
            # public liveness probe (fingerprinting reduction).
            assert "version" not in data

    @pytest.mark.asyncio
    async def test_no_auth_required(self):
        """GET /health/live works without authentication."""
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/live")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_no_dependencies_field(self):
        """GET /health/live response has no dependencies, database, or version field."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/live")
            data = response.json()
            assert "dependencies" not in data
            assert "database" not in data
            # Security remediation: exact version is not exposed publicly.
            assert "version" not in data

    @pytest.mark.asyncio
    async def test_healthy_even_when_db_down(self):
        """GET /health/live returns 200 even when DB is unreachable (zero I/O)."""
        mock_session = MagicMock()
        mock_session.execute.side_effect = OSError("Connection refused")

        with patch("database.SessionLocal", return_value=mock_session):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/live")
                assert response.status_code == 200
                assert response.json()["status"] == "healthy"


# =============================================================================
# GET /health/ready (readiness probe)
# =============================================================================


class TestReadinessProbe:
    """Tests for GET /health/ready — DB connectivity + pool stats."""

    @pytest.mark.asyncio
    async def test_returns_200_with_db_status(self):
        """GET /health/ready returns 200 with database dependency when DB is up."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert "timestamp" in data
            assert "version" in data
            db = data["dependencies"]["database"]
            assert db["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_db_latency_is_nonnegative(self):
        """GET /health/ready reports non-negative latency_ms."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            data = response.json()
            latency = data["dependencies"]["database"]["latency_ms"]
            assert isinstance(latency, (int, float))
            assert latency >= 0

    @pytest.mark.asyncio
    async def test_pool_details_present(self):
        """GET /health/ready includes pool_class in details."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            data = response.json()
            details = data["dependencies"]["database"]["details"]
            assert "pool_class" in details

    @pytest.mark.asyncio
    async def test_no_auth_required(self):
        """GET /health/ready works without authentication."""
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_db_unreachable_returns_503(self):
        """GET /health/ready returns 503 when DB raises OSError."""
        mock_session = MagicMock()
        mock_session.execute.side_effect = OSError("Connection refused")

        with patch("database.SessionLocal", return_value=mock_session):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
                assert response.status_code == 503
                data = response.json()
                detail = data["detail"]
                assert detail["status"] == "unhealthy"
                assert detail["dependencies"]["database"]["status"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_sqlalchemy_error_returns_503(self):
        """GET /health/ready returns 503 on SQLAlchemy errors."""
        mock_session = MagicMock()
        mock_session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("DB down"))

        with patch("database.SessionLocal", return_value=mock_session):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
                assert response.status_code == 503
                data = response.json()
                detail = data["detail"]
                assert detail["status"] == "unhealthy"


# =============================================================================
# POST /waitlist
# =============================================================================


@pytest.mark.usefixtures("bypass_csrf")
class TestWaitlist:
    """Tests for POST /waitlist endpoint (database-backed)."""

    @pytest.mark.asyncio
    async def test_valid_email_submission(self, db_session):
        """POST /waitlist with valid email returns 201."""
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/waitlist",
                    json={
                        "email": "waitlist_test@example.com",
                    },
                )
                assert response.status_code == 201
                data = response.json()
                assert data["success"] is True

                # Verify row was written to DB
                row = db_session.query(WaitlistSignup).filter_by(email="waitlist_test@example.com").first()
                assert row is not None
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_duplicate_email_returns_success(self, db_session):
        """POST /waitlist with duplicate email returns 201 silently (no info leak)."""
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                # First signup
                await client.post("/waitlist", json={"email": "dedup@example.com"})
                # Duplicate signup
                response = await client.post("/waitlist", json={"email": "dedup@example.com"})
                assert response.status_code == 201
                assert response.json()["success"] is True

                # Only one row in DB
                count = db_session.query(WaitlistSignup).filter_by(email="dedup@example.com").count()
                assert count == 1
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_invalid_email_422(self):
        """POST /waitlist with invalid email returns 422."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/waitlist",
                json={
                    "email": "not-an-email",
                },
            )
            assert response.status_code == 422


# =============================================================================
# GET /health/ready — rate_limit_storage dependency (Sprint 774)
# =============================================================================


class TestReadinessRateLimitStorage:
    """Readiness reports limiter storage health so an outage is never silent.

    The 2026-05 → 2026-10 incident was invisible precisely because every
    probe returned 500 with no indication of the cause. Reporting the
    limiter's live fallback state gives operators a signal that survives the
    outage it describes.
    """

    @pytest.mark.asyncio
    async def test_readiness_includes_rate_limit_storage_dependency(self):
        """GET /health/ready always reports a rate_limit_storage dependency."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 200
            deps = response.json()["dependencies"]
            assert "rate_limit_storage" in deps
            details = deps["rate_limit_storage"]["details"]
            assert details["configured_backend"] in ("redis", "memory")
            assert details["active_backend"] in ("redis", "memory")

    @pytest.mark.asyncio
    async def test_degraded_storage_downgrades_status_but_still_200(self):
        """A limiter on its fallback reports degraded — without failing the probe.

        Still 200 because the service is serving correctly; only cross-worker
        limit sharing is lost. Returning 503 here would pull a healthy
        instance out of the load balancer over a cache outage, turning a
        soft degradation back into the hard outage this sprint removed.
        """
        degraded = {
            "configured_backend": "redis",
            "active_backend": "memory",
            "degraded": True,
            "reachable_at_boot": False,
        }
        with patch("shared.rate_limits.get_storage_health", return_value=degraded):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
                assert response.status_code == 200
                body = response.json()
                assert body["status"] == "degraded"
                assert body["dependencies"]["rate_limit_storage"]["status"] == "unhealthy"
                assert body["dependencies"]["database"]["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_healthy_storage_keeps_overall_status_healthy(self):
        """Non-degraded limiter storage leaves overall status healthy."""
        healthy = {
            "configured_backend": "redis",
            "active_backend": "redis",
            "degraded": False,
            "reachable_at_boot": True,
        }
        with patch("shared.rate_limits.get_storage_health", return_value=healthy):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
                assert response.status_code == 200
                assert response.json()["status"] == "healthy"
                assert response.json()["dependencies"]["rate_limit_storage"]["status"] == "healthy"


# =============================================================================
# HEAD on the probes — free uptime monitors (UptimeRobot) send HEAD and
# cannot switch to GET; a 405 there reads as an outage.
# =============================================================================


class TestProbesAnswerHead:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", ["/health/live", "/health/ready"])
    async def test_head_returns_200_without_body(self, path):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.head(path)
            assert response.status_code == 200
            assert response.content == b""
