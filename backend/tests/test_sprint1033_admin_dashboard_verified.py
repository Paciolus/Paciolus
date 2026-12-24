"""Sprint 1033 (pre-launch order 34, item 34A): the team dashboard routes
require a verified email.

Owner decision 2026-12-23: the team activity export, and with it the other
team dashboard routes, require a verified email. Real access tokens, no auth
overrides, so the dependency the route declares is what gets tested.
"""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy.orm import Session

from auth import create_access_token
from database import get_db
from main import app
from models import User, UserTier
from organization_model import Organization, OrganizationMember, OrgRole

_ROUTES = (
    "/admin/overview",
    "/admin/team-activity",
    "/admin/usage-by-member",
    "/admin/export-activity-csv",
)
_PARKED = {"/admin/team-activity", "/admin/export-activity-csv"}


@pytest.fixture
def api(db_session: Session) -> Iterator[httpx.AsyncClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    finally:
        app.dependency_overrides.clear()


def _auth(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.email, user.password_changed_at)
    return {"Authorization": f"Bearer {token}"}


def _professional_owner(db_session: Session, make_user, *, email: str, verified: bool) -> User:
    user = make_user(email=email, tier=UserTier.PROFESSIONAL, is_verified=verified)
    org = Organization(name="Verified Firm", slug=f"firm-{user.id}", owner_user_id=user.id)
    db_session.add(org)
    db_session.flush()
    db_session.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=OrgRole.OWNER))
    user.organization_id = org.id
    db_session.flush()
    return user


@pytest.mark.usefixtures("bypass_csrf")
class TestTeamDashboardRequiresVerifiedEmail:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", _ROUTES)
    async def test_unverified_owner_is_refused(self, api, db_session, make_user, path):
        user = _professional_owner(db_session, make_user, email="unverified-1033@example.com", verified=False)
        r = await api.get(path, headers=_auth(user))
        assert r.status_code == 403, r.text
        assert r.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", _ROUTES)
    async def test_verified_owner_gets_through(self, api, db_session, make_user, path):
        # Team activity history is parked (order 32, owner decision 2026-12-23): a verified
        # owner passes the checks and gets its 501; the other two routes answer 200.
        user = _professional_owner(db_session, make_user, email="verified-1033@example.com", verified=True)
        r = await api.get(path, headers=_auth(user))
        expected = 501 if path in _PARKED else 200
        assert r.status_code == expected, r.text
