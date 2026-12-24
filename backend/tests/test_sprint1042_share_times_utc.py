"""Sprint 1042 (pre-launch order 36E): share times carry an explicit UTC offset.

``created_at``, ``expires_at`` and ``revoked_at`` are DateTime columns without a
time zone, so a value read back from the database is naive and ``isoformat()``
wrote it with no offset. A browser reads an ISO date-time without an offset as
local time: in US Eastern the countdown showed about five hours more than the
link had left. The share responses now write UTC with ``+00:00``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from export_share_model import ExportShare
from models import UserTier
from tests.test_sprint_880_share_lifecycle import (  # noqa: F401  (fixtures)
    _auth,
    _create_share,
    _FakeR2,
    _row,
    api,
    fake_r2,
)

pytestmark = [pytest.mark.usefixtures("bypass_csrf"), pytest.mark.anyio]


def _parsed(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    assert parsed.tzinfo is not None, f"{value!r} has no offset: a browser reads it as local time"
    assert parsed.utcoffset() == timedelta(0)
    return parsed


async def test_list_returns_times_with_an_offset_at_the_right_instant(api, db_session, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1042_list@example.com", tier=UserTier.PROFESSIONAL)
    before = datetime.now(UTC)
    await _create_share(api, user)
    rows = (await api.get("/export-sharing/", headers=_auth(user))).json()
    assert len(rows) == 1
    created = _parsed(rows[0]["created_at"])
    expires = _parsed(rows[0]["expires_at"])
    assert rows[0]["revoked_at"] is None
    # Professional: 24 hours from creation, as the stored instant.
    assert abs((expires - before) - timedelta(hours=24)) < timedelta(minutes=1)
    assert abs(created - before) < timedelta(minutes=1)


async def test_create_returns_times_with_an_offset(api, db_session, make_user, fake_r2: _FakeR2):
    import base64

    from shared.export_provenance import sign_export

    user = make_user(email="s1042_create@example.com", tier=UserTier.ENTERPRISE)
    data = b"%PDF-1.4 s1042"
    before = datetime.now(UTC)
    r = await api.post(
        "/export-sharing/create",
        json={
            "tool_name": "trial_balance",
            "export_format": "pdf",
            "export_data_b64": base64.b64encode(data).decode(),
            "export_token": sign_export(user_id=user.id, export_format="pdf", data=data),
        },
        headers=_auth(user),
    )
    assert r.status_code == 200, r.text
    expires = _parsed(r.json()["expires_at"])
    _parsed(r.json()["created_at"])
    assert abs((expires - before) - timedelta(hours=48)) < timedelta(minutes=1)


def test_a_share_read_back_from_the_database_writes_utc(db_session, make_user):
    user = make_user(email="s1042_db@example.com", tier=UserTier.PROFESSIONAL)
    stored = datetime(2026, 12, 24, 15, 0, 0, tzinfo=UTC)
    share = ExportShare(
        user_id=user.id,
        share_token_hash="h" * 64,
        tool_name="ap_testing",
        export_format="csv",
        export_data=b"a,b\n",
        created_at=stored,
        expires_at=stored + timedelta(hours=24),
        revoked_at=stored + timedelta(hours=1),
    )
    db_session.add(share)
    db_session.commit()
    db_session.expire_all()
    fresh = db_session.get(ExportShare, share.id)
    assert fresh is not None
    out = fresh.to_dict()
    assert out["created_at"] == "2026-12-24T15:00:00+00:00"
    assert out["expires_at"] == "2026-12-25T15:00:00+00:00"
    assert out["revoked_at"] == "2026-12-24T16:00:00+00:00"
