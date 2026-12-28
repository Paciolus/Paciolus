"""Bulk upload route tests.

Bulk upload is unavailable. The registered placeholder requires verification and refuses processing.

Covered here: both routes are registered; POST /upload/bulk answers 401 without a
session, 403 EMAIL_NOT_VERIFIED for an unverified account, and 501 with no job stored
for any verified account whatever its plan; the status route answers 401 without a
session and 404 for any job ID, since no job can be created.
"""

import sys
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from tests.helpers.route_inventory import all_routes

sys.path.insert(0, str(Path(__file__).parent.parent))

from auth import require_verified_user
from database import get_db
from main import app
from models import User, UserTier

# Sprint 812: exercise these routes with the rate limiter ON (see conftest.limiter_enabled).
pytestmark = pytest.mark.usefixtures("limiter_enabled")

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def enterprise_user(db_session):
    """Create an Enterprise-tier verified user."""
    user = User(
        email="bulk_enterprise@example.com",
        name="Enterprise User",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.ENTERPRISE,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def solo_user(db_session):
    """Create a Solo-tier verified user."""
    user = User(
        email="bulk_solo@example.com",
        name="Solo User",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.SOLO,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def override_enterprise(db_session, enterprise_user):
    """Override auth for Enterprise user."""
    app.dependency_overrides[require_verified_user] = lambda: enterprise_user
    app.dependency_overrides[get_db] = lambda: db_session
    yield enterprise_user
    app.dependency_overrides.clear()


@pytest.fixture
def override_solo(db_session, solo_user):
    """Override auth for Solo user."""
    app.dependency_overrides[require_verified_user] = lambda: solo_user
    app.dependency_overrides[get_db] = lambda: db_session
    yield solo_user
    app.dependency_overrides.clear()


# =============================================================================
# Route Registration
# =============================================================================


class TestBulkUploadRouteRegistration:
    """Verify bulk upload routes are registered."""

    def test_bulk_upload_route_exists(self):
        paths = [r.path for r in all_routes(app) if hasattr(r, "path")]
        assert "/upload/bulk" in paths

    def test_bulk_status_route_exists(self):
        paths = [r.path for r in all_routes(app) if hasattr(r, "path")]
        assert "/upload/bulk/{job_id}/status" in paths


# =============================================================================
# POST /upload/bulk
# =============================================================================


@pytest.mark.usefixtures("bypass_csrf")
class TestBulkUpload:
    """Tests for POST /upload/bulk."""

    @pytest.mark.asyncio
    async def test_bulk_upload_no_auth_returns_401(self):
        """POST without auth returns 401."""
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/upload/bulk",
                files=[("files", ("test.csv", b"header\ndata", "text/csv"))],
            )
            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_bulk_upload_unverified_user_is_refused(self, db_session, make_user):
        """A real session for an unverified account: 403 EMAIL_NOT_VERIFIED, before the 501."""
        from auth import create_access_token

        app.dependency_overrides.clear()
        app.dependency_overrides[get_db] = lambda: db_session
        user = make_user(email="bulk_unverified@example.com", tier=UserTier.ENTERPRISE, is_verified=False)
        token, _ = create_access_token(user.id, user.email, user.password_changed_at)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/upload/bulk",
                    headers={"Authorization": f"Bearer {token}"},
                    files=[("files", ("test.csv", b"header\ndata", "text/csv"))],
                )
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("override", ["override_solo", "override_enterprise"])
    async def test_bulk_upload_refuses_processing_with_501_for_any_verified_user(self, request, override):
        """Sprint 888: bulk upload runs no analysis, so it answers 501 and stores no job, on every plan."""
        request.getfixturevalue(override)
        from shared import bulk_job_store

        with patch.object(bulk_job_store, "put") as put:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/upload/bulk",
                    files=[("files", ("test.csv", b"header\ndata", "text/csv"))],
                )
        assert response.status_code == 501
        assert response.json()["detail"] == "Bulk upload is not available yet."
        put.assert_not_called()


# =============================================================================
# GET /upload/bulk/{job_id}/status
# =============================================================================


@pytest.mark.usefixtures("bypass_csrf")
class TestBulkUploadStatus:
    """Tests for GET /upload/bulk/{job_id}/status."""

    @pytest.mark.asyncio
    async def test_status_not_found(self, override_enterprise):
        """Non-existent job returns 404."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/upload/bulk/nonexistent-job-id/status")
            assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_status_no_auth_returns_401(self):
        """GET without auth returns 401."""
        app.dependency_overrides.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/upload/bulk/some-job-id/status")
            assert response.status_code == 401
