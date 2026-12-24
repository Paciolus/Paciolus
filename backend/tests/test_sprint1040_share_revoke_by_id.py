"""Sprint 1040 (pre-launch order 36C): revoke a share link by its ID.

The token-based ``DELETE /export-sharing/{token}`` needed the raw share token,
which the server stores only as a SHA-256 and the list (rightly) never returns,
so the settings page had nothing to send. Revoke is now
``DELETE /export-sharing/shares/{share_id}``, creator only: it sets
``revoked_at`` and commits (the link stops at once), then deletes the stored
file and, only once the delete is confirmed, the row (``_retire_share``). If the
delete fails the revoked row stays for the purge. Another user's ID, a missing
ID and an already-purged share all answer 404.

Real Bearer auth throughout; R2 is the dict-backed fake from Sprint 880.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from cleanup_scheduler import purge_expired_export_shares
from models import UserTier
from tests.test_sprint_880_share_lifecycle import (  # noqa: F401  (fixtures)
    _auth,
    _create_share,
    _FakeR2,
    _key,
    _row,
    api,
    fake_r2,
)

pytestmark = [pytest.mark.usefixtures("bypass_csrf"), pytest.mark.anyio]


async def _share_id(api, user, token: str, db_session) -> int:
    row = _row(db_session, token)
    assert row is not None
    return row.id


async def test_revoke_by_id_ends_the_link_and_deletes_file_and_row(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1040_a@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    share_id = await _share_id(api, user, token, db_session)
    assert _key(token) in fake_r2.objects

    r = await api.delete(f"/export-sharing/shares/{share_id}", headers=_auth(user))
    assert r.status_code == 200, r.text
    assert r.json() == {"detail": "Share link revoked."}

    assert (await api.get(f"/export-sharing/{token}")).status_code == 404
    assert (await api.post(f"/export-sharing/{token}/download", json={})).status_code == 404
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None
    listed = (await api.get("/export-sharing/", headers=_auth(user))).json()
    assert listed == []


async def test_revoke_with_failing_delete_keeps_an_unservable_row_for_the_purge(
    api, db_session, make_user, fake_r2: _FakeR2
):
    user = make_user(email="s1040_b@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    share_id = await _share_id(api, user, token, db_session)

    fake_r2.fail_deletes = 1
    r = await api.delete(f"/export-sharing/shares/{share_id}", headers=_auth(user))
    assert r.status_code == 200, r.text

    row = _row(db_session, token)
    assert row is not None and row.revoked_at is not None
    assert _key(token) in fake_r2.objects
    assert (await api.get(f"/export-sharing/{token}")).status_code == 404
    assert (await api.post(f"/export-sharing/{token}/download", json={})).status_code == 404
    assert (await api.get("/export-sharing/", headers=_auth(user))).json() == []

    assert purge_expired_export_shares(db_session) == 1
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_another_users_id_answers_404_and_changes_nothing(api, db_session, make_user, fake_r2: _FakeR2):
    owner = make_user(email="s1040_owner@example.com", tier=UserTier.PROFESSIONAL)
    other = make_user(email="s1040_other@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, owner)
    share_id = await _share_id(api, owner, token, db_session)

    r = await api.delete(f"/export-sharing/shares/{share_id}", headers=_auth(other))
    assert r.status_code == 404
    row = _row(db_session, token)
    assert row is not None and row.revoked_at is None
    assert _key(token) in fake_r2.objects
    assert fake_r2.delete_calls == []
    assert (await api.get(f"/export-sharing/{token}")).status_code == 200


async def test_missing_and_already_purged_ids_answer_404(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1040_c@example.com", tier=UserTier.PROFESSIONAL)
    assert (await api.delete("/export-sharing/shares/999999", headers=_auth(user))).status_code == 404

    token = await _create_share(api, user)
    share_id = await _share_id(api, user, token, db_session)
    assert (await api.delete(f"/export-sharing/shares/{share_id}", headers=_auth(user))).status_code == 200
    again = await api.delete(f"/export-sharing/shares/{share_id}", headers=_auth(user))
    assert again.status_code == 404
    missing = await api.delete("/export-sharing/shares/999999", headers=_auth(user))
    assert {k: v for k, v in again.json().items() if k != "request_id"} == {
        k: v for k, v in missing.json().items() if k != "request_id"
    }


async def test_an_expired_share_revokes_cleanly(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1040_d@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    r = await api.delete(f"/export-sharing/shares/{row.id}", headers=_auth(user))
    assert r.status_code == 200
    assert _row(db_session, token) is None
    assert _key(token) not in fake_r2.objects


async def test_a_pending_share_revokes_cleanly(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1040_e@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    row.upload_pending = True  # as if the upload had not been confirmed yet
    db_session.commit()

    r = await api.delete(f"/export-sharing/shares/{row.id}", headers=_auth(user))
    assert r.status_code == 200
    assert _row(db_session, token) is None
    assert _key(token) not in fake_r2.objects


async def test_the_token_based_delete_is_gone(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1040_f@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    r = await api.delete(f"/export-sharing/{token}", headers=_auth(user))
    assert r.status_code == 405
    row = _row(db_session, token)
    assert row is not None and row.revoked_at is None
    assert (await api.get(f"/export-sharing/{token}")).status_code == 200


def test_the_revoke_route_is_registered_once_and_by_id():
    from main import app
    from tests.helpers.route_inventory import api_routes

    deletes = sorted(
        r.path for r in api_routes(app) if r.path.startswith("/export-sharing") and "DELETE" in (r.methods or set())
    )
    assert deletes == ["/export-sharing/shares/{share_id}"]
