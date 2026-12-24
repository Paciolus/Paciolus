"""Sprint 1043 (pre-launch order 36, data handling): every shared file is deleted on its path.

docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md says shared report files are kept
24 hours (Professional) or 48 hours (Enterprise) and the row is removed only after
R2 confirms deletion. Each test runs the real routes (real Bearer auth) and the
real purge / reconciliation functions, with R2 replaced by the Sprint 880 fake:

1. a revoked share's file is deleted at revoke, or by the next purge if that delete fails;
2. a consumed single-use share's file is deleted by the next purge;
3. an expired share's file is deleted when the link is opened or by the next purge;
4. an abandoned pending upload is deleted after its grace period;
5. a stored file with no row is deleted by the reconciliation.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta

import pytest

from cleanup_scheduler import (
    EXPORT_SHARE_PENDING_GRACE,
    purge_expired_export_shares,
    reconcile_export_share_objects,
)
from models import UserTier
from shared.export_provenance import sign_export
from tests.test_sprint_880_share_lifecycle import (  # noqa: F401  (fixtures)
    PDF_BYTES,
    _auth,
    _create_share,
    _FakeR2,
    _key,
    _row,
    api,
    fake_r2,
)

pytestmark = [pytest.mark.usefixtures("bypass_csrf"), pytest.mark.anyio]


async def test_revoked_file_is_deleted_at_revoke(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_revoke@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    assert (await api.delete(f"/export-sharing/shares/{row.id}", headers=_auth(user))).status_code == 200
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_revoked_file_with_failing_delete_goes_at_the_next_purge(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_revoke_fail@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    fake_r2.fail_deletes = 1
    assert (await api.delete(f"/export-sharing/shares/{row.id}", headers=_auth(user))).status_code == 200
    assert _key(token) in fake_r2.objects
    assert purge_expired_export_shares(db_session) == 1
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_consumed_single_use_file_is_deleted_by_the_next_purge(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_single@example.com", tier=UserTier.PROFESSIONAL)
    r = await api.post(
        "/export-sharing/create",
        json={
            "tool_name": "trial_balance",
            "export_format": "pdf",
            "export_data_b64": base64.b64encode(PDF_BYTES).decode(),
            "export_token": sign_export(user_id=user.id, export_format="pdf", data=PDF_BYTES),
            "single_use": True,
        },
        headers=_auth(user),
    )
    assert r.status_code == 200, r.text
    token = r.json()["share_token"]
    assert (await api.get(f"/export-sharing/{token}")).content == PDF_BYTES
    assert (await api.get(f"/export-sharing/{token}")).status_code == 404  # consumed
    assert _key(token) in fake_r2.objects  # still stored until the purge

    assert purge_expired_export_shares(db_session) == 1
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_expired_file_is_deleted_when_the_link_is_opened(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_expired_open@example.com", tier=UserTier.ENTERPRISE)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert (await api.get(f"/export-sharing/{token}")).status_code == 410
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_expired_file_is_deleted_by_the_next_purge_if_never_opened(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_expired_purge@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    assert purge_expired_export_shares(db_session) == 0  # live: untouched
    assert _key(token) in fake_r2.objects
    row = _row(db_session, token)
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert purge_expired_export_shares(db_session) == 1
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_abandoned_pending_upload_is_deleted_after_its_grace_period(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_pending@example.com", tier=UserTier.PROFESSIONAL)
    token = await _create_share(api, user)
    row = _row(db_session, token)
    assert row is not None
    row.upload_pending = True  # as if the upload was never confirmed
    db_session.commit()
    assert purge_expired_export_shares(db_session) == 0  # inside the grace period
    assert _key(token) in fake_r2.objects

    row = _row(db_session, token)
    assert row is not None
    row.created_at = datetime.now(UTC) - EXPORT_SHARE_PENDING_GRACE - timedelta(seconds=1)
    db_session.commit()
    assert purge_expired_export_shares(db_session) == 1
    assert _key(token) not in fake_r2.objects
    assert _row(db_session, token) is None


async def test_stored_file_with_no_row_is_deleted_by_the_reconciliation(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1043_orphan@example.com", tier=UserTier.PROFESSIONAL)
    live = await _create_share(api, user)
    orphan = "shares/" + "9" * 64
    fake_r2.put(orphan, PDF_BYTES, age=EXPORT_SHARE_PENDING_GRACE + timedelta(seconds=1))

    assert reconcile_export_share_objects(db_session) == 1
    assert orphan not in fake_r2.objects
    assert _key(live) in fake_r2.objects  # a file with a row is kept
