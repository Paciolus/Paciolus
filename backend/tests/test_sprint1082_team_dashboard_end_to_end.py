"""Sprint 1082 (pre-launch order 38, 38E): the Team Dashboard's numbers for a seeded firm.

A Professional firm with a verified owner and one verified member. The owner signs in through
POST /auth/login and reads both live endpoints with the session cookie it set: no auth override.
The two bodies are the fixture the frontend page test renders
(``frontend/src/__tests__/fixtures/team-dashboard-responses.json``), so that test can't drift from
what the API sends.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from auth import hash_password
from database import get_db
from main import app
from models import ToolActivity, User, UserTier
from organization_model import Organization, OrganizationMember, OrgRole
from shared.tool_run_recorder import maybe_record_tool_run
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "src"
    / "__tests__"
    / "fixtures"
    / "team-dashboard-responses.json"
)
PASSWORD = "Seeded-Firm-1082!"
NOW = datetime.now(UTC).replace(tzinfo=None, microsecond=0)

# (who, tool, succeeded, minutes ago)
RUNS = [
    ("owner", "trial_balance", True, 50),
    ("owner", "ap_testing", True, 40),
    ("owner", "ap_testing", False, 30),
    ("owner", "ap_testing", True, 20),
    ("member", "trial_balance", True, 10),
]


@pytest.fixture
def api(db_session: Session) -> Iterator[httpx.AsyncClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def firm(db_session: Session, make_user) -> dict[str, User]:
    people = {
        "owner": make_user(
            email="owner-1082@example.com",
            name="Olive Owner",
            tier=UserTier.PROFESSIONAL,
            hashed_password=hash_password(PASSWORD),
        ),
        "member": make_user(email="member-1082@example.com", name="Max Member", tier=UserTier.PROFESSIONAL),
    }
    owner = people["owner"]
    period_start = NOW - timedelta(days=10)
    sub = Subscription(
        user_id=owner.id,
        tier="professional",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        current_period_start=period_start,
        current_period_end=period_start + timedelta(days=30),
    )
    db_session.add(sub)
    db_session.flush()
    org = Organization(name="Seeded Firm LLP", slug="seeded-1082", owner_user_id=owner.id, subscription_id=sub.id)
    db_session.add(org)
    db_session.flush()
    for role, user in people.items():
        db_session.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=OrgRole(role)))
        user.organization_id = org.id
    db_session.flush()

    # Through the recorder every tool route uses, so the firm's counter moves as it does live.
    for who, tool, succeeded, minutes_ago in RUNS:
        maybe_record_tool_run(db_session, None, people[who].id, tool, succeeded, consumes_upload=True)
        row = db_session.query(ToolActivity).order_by(ToolActivity.id.desc()).first()
        row.timestamp = NOW - timedelta(minutes=minutes_ago)
        db_session.flush()
    return people


@pytest.mark.asyncio
async def test_the_seeded_firm_sees_its_own_numbers(api, firm):
    signed_in = await api.post("/auth/login", json={"email": firm["owner"].email, "password": PASSWORD})
    assert signed_in.status_code == 200, signed_in.text

    overview = await api.get("/admin/overview")
    usage = await api.get("/admin/usage-by-member")
    assert (overview.status_code, usage.status_code) == (200, 200), (overview.text, usage.text)

    # The fixture is these bodies; only the IDs and the times differ from run to run.
    expected = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for row, who, minutes_ago in zip(expected["usage_by_member"], ("owner", "member"), (20, 10), strict=True):
        row["user_id"] = firm[who].id
        row["last_active"] = (NOW - timedelta(minutes=minutes_ago)).isoformat() + "Z"
    assert overview.json() == expected["overview"]
    assert usage.json() == expected["usage_by_member"]


@pytest.mark.asyncio
async def test_without_signing_in_the_numbers_are_refused(api, firm):
    assert (await api.get("/admin/overview")).status_code == 401
    assert (await api.get("/admin/usage-by-member")).status_code == 401
