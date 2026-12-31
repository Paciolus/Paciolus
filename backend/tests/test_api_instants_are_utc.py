"""Every instant the API returns says it is UTC; a date without a time stays a plain date.

The timestamp columns have no time zone. Without an offset a browser reads the
value as local time: 01:08 UTC on 1 January is 8:08 PM on 31 December in US
Eastern, and would be shown as 1:08 AM on 1 January.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

import routes.activity as activity_routes
from auth import UserResponse
from models import ActivityLog, ToolActivity
from shared.utc_time import utc_iso
from tests.test_firm_owned_records import _auth, api  # noqa: F401 — `api` is a fixture

pytestmark = pytest.mark.usefixtures("bypass_csrf")

BACKEND = Path(__file__).resolve().parents[1]


def test_naive_and_offset_values_name_the_same_instant():
    assert utc_iso(datetime(2027, 1, 1, 1, 8)) == "2027-01-01T01:08:00+00:00"
    eastern = timezone(timedelta(hours=-5))
    assert utc_iso(datetime(2026, 12, 31, 20, 8, tzinfo=eastern)) == "2027-01-01T01:08:00+00:00"
    assert utc_iso(None) is None


def test_engagement_instants_are_marked_and_its_period_dates_are_not(db_session, make_engagement):
    engagement = make_engagement()
    engagement.created_at = datetime(2027, 1, 1, 1, 8)
    engagement.completed_at = datetime(2027, 1, 1, 2, 0)
    db_session.flush()
    db_session.refresh(engagement)
    body = engagement.to_dict()
    assert body["created_at"] == "2027-01-01T01:08:00+00:00"
    assert body["completed_at"] == "2027-01-01T02:00:00+00:00"
    # Calendar dates: an offset would move them to 30 December west of Greenwich.
    assert body["period_start"] == "2025-01-01T00:00:00"
    assert body["period_end"] == "2025-12-31T00:00:00"


def test_a_signed_in_users_created_at_is_marked(db_session, make_user):
    user = make_user()
    user.created_at = datetime(2027, 1, 1, 1, 8)
    db_session.flush()
    db_session.refresh(user)
    assert '"created_at":"2027-01-01T01:08:00Z"' in UserResponse.model_validate(user).model_dump_json()


@pytest.mark.anyio
async def test_client_and_history_responses_are_marked(api, db_session, make_user, make_client):  # noqa: F811
    user = make_user()
    client = make_client(user=user)
    client.created_at = client.updated_at = datetime(2027, 1, 1, 1, 8)
    db_session.add(
        ActivityLog(
            user_id=user.id,
            filename_hash="h" * 64,
            filename_display="tb.csv",
            record_count=2,
            total_debits=1,
            total_credits=1,
            materiality_threshold=1,
            was_balanced=True,
            timestamp=datetime(2027, 1, 1, 1, 8),
        )
    )
    db_session.commit()
    body = (await api.get(f"/clients/{client.id}", headers=_auth(user))).json()
    assert body["created_at"] == body["updated_at"] == "2027-01-01T01:08:00+00:00"
    history = (await api.get("/activity/history", headers=_auth(user))).json()
    assert history["items"][0]["timestamp"] == "2027-01-01T01:08:00+00:00"


@pytest.mark.anyio
async def test_dashboard_counts_the_readers_own_day(api, db_session, make_user, monkeypatch):  # noqa: F811
    """8:30 PM on 31 December in US Eastern (UTC-5) is 01:30 UTC on 1 January.

    Runs at 10 AM and 8 PM Eastern on the 31st are 15:00 UTC on the 31st and
    01:00 UTC on the 1st. The reader's day began at 05:00 UTC on the 31st, so
    both are today; in the UTC day only the second is.
    """

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 1, 1, 30, tzinfo=UTC)

    monkeypatch.setattr(activity_routes, "datetime", Clock)
    user = make_user()
    for stamp in (datetime(2026, 12, 31, 15, 0), datetime(2027, 1, 1, 1, 0)):
        db_session.add(ToolActivity(user_id=user.id, tool_name="ap_testing", timestamp=stamp))
    db_session.commit()

    async def runs_today(**params) -> int:
        body = (await api.get("/dashboard/stats", params=params, headers=_auth(user))).json()
        assert body["last_assessment_date"] == "2027-01-01T01:00:00+00:00"
        return body["tool_runs_today"]

    assert await runs_today() == 1
    assert await runs_today(day_start="2026-12-31T05:00:00.000Z") == 2
    # A device clock that is days off falls back to the UTC day.
    assert await runs_today(day_start="2026-12-20T05:00:00Z") == 1
    assert await runs_today(day_start="2027-01-03T05:00:00Z") == 1


# Already carry an offset (built with datetime.now(UTC) and never stored), feed a hash, or go to a log.
_BARE_ISOFORMAT_ALLOWED = {
    "adjusting_entries.py",
    "cleanup_scheduler.py",
    "security_middleware.py",
    "shared/audit_chain.py",
}


def test_stored_instants_go_through_the_shared_helper():
    instant = re.compile(r"(_at|timestamp|last_login|locked_until|current_period_(start|end))\.isoformat\(")
    sources = [
        *BACKEND.glob("*.py"),
        *(p for d in ("routes", "shared", "services", "billing") for p in (BACKEND / d).rglob("*.py")),
    ]
    bare = {
        p.relative_to(BACKEND).as_posix() for p in sources if instant.search(p.read_text(encoding="utf-8"))
    } - _BARE_ISOFORMAT_ALLOWED
    assert not bare, f"use shared.utc_time.utc_iso for stored instants: {sorted(bare)}"
