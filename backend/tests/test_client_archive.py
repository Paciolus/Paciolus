""" "Delete client" archives; a 500 carries CORS headers.

Deleting a client archives it: it and everything under it drop out of reach, the rows stay, and account
erasure still removes them. A physical delete of a client with a workspace would raise an IntegrityError
(``engagements.client_id`` is NOT NULL, RESTRICT).
"""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from config import CORS_ORIGINS
from engagement_model import Engagement
from main import app
from models import Client, DiagnosticSummary
from services.account_erasure import erase_account
from tests.helpers.route_inventory import all_routes
from tests.test_firm_owned_records import _auth, api  # noqa: F401 — `api` is a fixture

pytestmark = pytest.mark.usefixtures("bypass_csrf")


async def _client_with_history(api, db_session, user):  # noqa: ANN001, ANN202
    hdr = _auth(user)
    r = await api.post("/clients", json={"name": "Busy Co"}, headers=hdr)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    r = await api.post(
        "/engagements",
        json={"client_id": cid, "period_start": "2026-01-01T00:00:00", "period_end": "2026-12-31T00:00:00"},
        headers=hdr,
    )
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    db_session.add(DiagnosticSummary(client_id=cid, user_id=user.id, period_date=date(2026, 12, 31), total_assets=100))
    db_session.commit()
    return hdr, cid, eid


class TestDeleteClientArchives:
    @pytest.mark.asyncio
    async def test_client_with_workspace_and_history_deletes(self, api, db_session, make_user):
        user = make_user(email="s920_busy@example.com")
        hdr, cid, eid = await _client_with_history(api, db_session, user)

        r = await api.delete(f"/clients/{cid}", headers=hdr)
        assert r.status_code == 204, r.text

        db_session.expire_all()
        client = db_session.get(Client, cid)
        assert client is not None and client.archived_at is not None
        assert db_session.get(Engagement, eid) is not None  # records kept, not erased
        assert db_session.query(DiagnosticSummary).filter_by(client_id=cid).count() == 1

    @pytest.mark.asyncio
    async def test_archived_client_and_its_workspaces_are_out_of_reach(self, api, db_session, make_user):
        user = make_user(email="s920_reach@example.com")
        hdr, cid, eid = await _client_with_history(api, db_session, user)
        r = await api.post("/clients", json={"name": "Kept Co"}, headers=hdr)
        kept_id = r.json()["id"]
        assert (await api.delete(f"/clients/{cid}", headers=hdr)).status_code == 204

        assert (await api.get(f"/clients/{cid}", headers=hdr)).status_code == 404
        assert (await api.get(f"/engagements/{eid}", headers=hdr)).status_code == 404
        assert (await api.delete(f"/clients/{cid}", headers=hdr)).status_code == 404  # not twice

        listed = (await api.get("/clients", headers=hdr)).json()
        ids = [c["id"] for c in listed["items"]]
        assert ids == [kept_id]
        assert listed["total_count"] == 1

        stats = (await api.get("/dashboard/stats", headers=hdr)).json()
        assert stats["total_clients"] == 1
        assert stats["active_workspaces"] == 0  # The archived client's workspace is not counted

        # A new workspace cannot be opened under the archived client.
        r = await api.post(
            "/engagements",
            json={"client_id": cid, "period_start": "2027-01-01T00:00:00", "period_end": "2027-12-31T00:00:00"},
            headers=hdr,
        )
        assert r.status_code in (403, 404), r.text

    def test_account_erasure_still_removes_archived_clients(self, db_session, make_user, make_client):
        user = make_user(email="s920_erase@example.com")
        client = make_client(user=user, name="Archived Co")
        from datetime import UTC, datetime

        client.archived_at = datetime.now(UTC)
        db_session.commit()
        cid = client.id

        erase_account(db_session, user)

        db_session.expire_all()
        assert db_session.get(Client, cid) is None


class TestServerErrorCarriesCors:
    """The catch-all handler runs outside CORSMiddleware; it must add the headers itself."""

    @pytest.fixture
    def boom_route(self):
        path = "/__test__/boom-cors"

        async def boom() -> None:
            raise RuntimeError("boom")

        # Added directly: an included router is one entry without a path, which the cleanup would miss.
        app.add_api_route(path, boom, methods=["GET"])
        yield path
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != path]
        assert path not in {r.path for r in all_routes(app)}

    async def _get(self, path: str, origin: str | None) -> httpx.Response:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        headers = {"Origin": origin} if origin else {}
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path, headers=headers)

    @pytest.mark.asyncio
    async def test_allowed_origin_gets_cors_headers_on_500(self, boom_route):
        origin = CORS_ORIGINS[0]
        r = await self._get(boom_route, origin)
        assert r.status_code == 500
        assert r.headers.get("access-control-allow-origin") == origin
        assert r.headers.get("access-control-allow-credentials") == "true"
        assert "Origin" in r.headers.get("vary", "")
        assert "boom" not in r.text  # still no detail leaked

    @pytest.mark.asyncio
    async def test_other_origin_gets_no_cors_headers(self, boom_route):
        r = await self._get(boom_route, "https://evil.example")
        assert r.status_code == 500
        assert "access-control-allow-origin" not in r.headers
