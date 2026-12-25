"""Sprint 1080 (pre-launch order 38, 38C): what the Team Dashboard's figures count.

Owner decision 2026-12-24. The overview shows the firm's metered uploads in the current allowance
period, the number the plan allowance is enforced on. The member table counts ToolActivity rows in
the same window. Both used to count ActivityLog rows: trial balance diagnostics only, logged by the
browser, this calendar month, including rows the member had cleared.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.orm import Session

from auth import create_access_token
from database import get_db
from main import app
from models import ActivityLog, ToolActivity, User, UserTier
from organization_model import Organization, OrganizationMember, OrgRole
from shared.tool_run_recorder import maybe_record_tool_run
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

pytestmark = pytest.mark.usefixtures("bypass_csrf")

NOW = datetime.now(UTC).replace(tzinfo=None)
MONTH_START = NOW.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
# The allowance period opened in the previous calendar month, so the two windows differ.
PERIOD_START = MONTH_START - timedelta(days=5)


@pytest.fixture
def api(db_session: Session) -> Iterator[httpx.AsyncClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def firm(db_session: Session, make_user) -> tuple[User, User]:
    """A Professional firm with 123 uploads used: its owner and one member."""
    owner = make_user(email="owner-1080@example.com", name="Olive Owner", tier=UserTier.PROFESSIONAL)
    member = make_user(email="member-1080@example.com", name="Max Member", tier=UserTier.PROFESSIONAL)
    sub = Subscription(
        user_id=owner.id,
        tier="professional",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        current_period_start=PERIOD_START,
        current_period_end=PERIOD_START + timedelta(days=31),
        uploads_used_current_period=123,
        uploads_window_start=PERIOD_START,
    )
    db_session.add(sub)
    db_session.flush()
    org = Organization(name="Firm 1080", slug="firm-1080", owner_user_id=owner.id, subscription_id=sub.id)
    db_session.add(org)
    db_session.flush()
    for user, role in ((owner, OrgRole.OWNER), (member, OrgRole.MEMBER)):
        db_session.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=role))
        user.organization_id = org.id
    db_session.flush()
    return owner, member


def _run(db: Session, user: User, tool: str, when: datetime) -> None:
    db.add(ToolActivity(user_id=user.id, tool_name=tool, timestamp=when))
    db.flush()


async def _get(api: httpx.AsyncClient, user: User, path: str):
    token, _ = create_access_token(user.id, user.email, user.password_changed_at)
    r = await api.get(path, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    return r.json()


async def _member_row(api: httpx.AsyncClient, owner: User, user: User) -> dict:
    rows = await _get(api, owner, "/admin/usage-by-member")
    return next((r for r in rows if r["user_id"] == user.id), {"analyses_run": 0})


@pytest.mark.asyncio
async def test_overview_is_the_metered_count_against_the_allowance(api, firm):
    overview = await _get(api, firm[0], "/admin/overview")
    assert (overview["uploads_this_period"], overview["uploads_limit"]) == (123, 500)
    assert "uploads_this_month" not in overview


@pytest.mark.asyncio
async def test_enterprise_has_no_limit(api, db_session, firm):
    owner, _ = firm
    owner.tier = UserTier.ENTERPRISE
    db_session.query(Subscription).filter_by(user_id=owner.id).one().tier = "enterprise"
    db_session.flush()
    overview = await _get(api, owner, "/admin/overview")
    assert (overview["uploads_this_period"], overview["uploads_limit"]) == (123, 0)


@pytest.mark.asyncio
async def test_an_admin_sees_the_same_firm_figures_as_the_owner(api, db_session, firm):
    owner, member = firm
    db_session.query(OrganizationMember).filter_by(user_id=member.id).one().role = OrgRole.ADMIN
    db_session.flush()
    assert await _get(api, member, "/admin/overview") == await _get(api, owner, "/admin/overview")


@pytest.mark.asyncio
async def test_a_successful_run_of_any_tool_counts_in_both_figures(api, db_session, firm):
    owner, member = firm
    maybe_record_tool_run(db_session, None, member.id, "ap_testing", True, consumes_upload=True)
    assert (await _get(api, owner, "/admin/overview"))["uploads_this_period"] == 124
    assert (await _member_row(api, owner, member))["analyses_run"] == 1


@pytest.mark.asyncio
async def test_a_failed_run_counts_for_the_member_and_not_for_the_firm(api, db_session, firm):
    owner, member = firm
    maybe_record_tool_run(db_session, None, member.id, "ap_testing", False)
    assert (await _get(api, owner, "/admin/overview"))["uploads_this_period"] == 123
    assert (await _member_row(api, owner, member))["analyses_run"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("cleared", [False, True])
async def test_browser_logged_diagnostics_are_not_counted(api, db_session, firm, cleared):
    owner, member = firm
    db_session.add(
        ActivityLog(
            user_id=member.id,
            filename_hash="a" * 64,
            timestamp=NOW,
            record_count=1,
            total_debits=1,
            total_credits=1,
            materiality_threshold=1,
            was_balanced=True,
            archived_at=NOW if cleared else None,
        )
    )
    db_session.flush()
    assert (await _get(api, owner, "/admin/overview"))["uploads_this_period"] == 123
    assert (await _member_row(api, owner, member))["analyses_run"] == 0


@pytest.mark.asyncio
async def test_the_member_window_is_the_allowance_period_not_the_calendar_month(api, db_session, firm):
    owner, member = firm
    _run(db_session, member, "ap_testing", MONTH_START - timedelta(hours=1))  # last day of the previous month
    _run(db_session, member, "ar_aging", PERIOD_START - timedelta(seconds=1))  # the period before
    row = await _member_row(api, owner, member)
    assert (row["analyses_run"], row["top_tool"]) == (1, "AP Testing")


@pytest.mark.asyncio
async def test_a_count_from_a_closed_period_reads_as_zero(api, db_session, firm):
    owner, _ = firm
    sub = db_session.query(Subscription).filter_by(user_id=owner.id).one()
    sub.uploads_window_start = PERIOD_START - timedelta(days=30)
    db_session.flush()
    assert (await _get(api, owner, "/admin/overview"))["uploads_this_period"] == 0


@pytest.mark.asyncio
async def test_top_tool_and_last_active_come_from_the_same_rows(api, db_session, firm):
    owner, member = firm
    _run(db_session, member, "trial_balance", PERIOD_START + timedelta(hours=1))
    _run(db_session, member, "trial_balance", PERIOD_START + timedelta(hours=2))
    latest = PERIOD_START + timedelta(hours=3)
    _run(db_session, member, "flux_analysis", latest)
    row = await _member_row(api, owner, member)
    assert row["analyses_run"] == 3
    assert row["top_tool"] == "TB Diagnostics"
    # Marked as UTC, so a browser doesn't read it as local time.
    assert row["last_active"] == latest.isoformat() + "Z"


@pytest.mark.asyncio
async def test_a_tie_goes_to_the_tool_used_last(api, db_session, firm):
    owner, member = firm
    _run(db_session, member, "trial_balance", PERIOD_START + timedelta(hours=1))
    _run(db_session, member, "ap_testing", PERIOD_START + timedelta(hours=2))
    assert (await _member_row(api, owner, member))["top_tool"] == "AP Testing"


# ---------------------------------------------------------------------------
# Sprint 1081 (38D): one row per member, most runs first
# ---------------------------------------------------------------------------


async def _table(api: httpx.AsyncClient, owner: User) -> list[tuple]:
    rows = await _get(api, owner, "/admin/usage-by-member")
    return [(r["user_name"], r["analyses_run"], r["top_tool"], r["last_active"]) for r in rows]


@pytest.mark.asyncio
async def test_a_member_with_no_runs_is_listed_with_zero(api, db_session, firm):
    owner, _ = firm
    _run(db_session, owner, "ap_testing", PERIOD_START)
    assert await _table(api, owner) == [
        ("Olive Owner", 1, "AP Testing", PERIOD_START.isoformat() + "Z"),
        ("Max Member", 0, None, None),
    ]


@pytest.mark.asyncio
async def test_with_no_runs_every_member_is_listed_by_name(api, firm):
    assert await _table(api, firm[0]) == [("Max Member", 0, None, None), ("Olive Owner", 0, None, None)]


@pytest.mark.asyncio
async def test_most_runs_come_first(api, db_session, firm):
    owner, member = firm
    _run(db_session, owner, "ap_testing", PERIOD_START)
    for hour in (1, 2):
        _run(db_session, member, "ap_testing", PERIOD_START + timedelta(hours=hour))
    assert [row[:2] for row in await _table(api, owner)] == [("Max Member", 2), ("Olive Owner", 1)]
