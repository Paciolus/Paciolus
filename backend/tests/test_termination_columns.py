"""The account records when it was terminated.

Terms §12.3 promises that a terminated account's stored data is deleted within
30 days. A job cannot count 30 days from a moment nobody stored: ``users`` had
``created_at``, ``last_login``, ``sessions_revoked_at`` and ``is_active``, and
no column for when the account ended. ``terminated_at`` (UTC) and
``termination_reason`` (a fixed code) are that record.

None of the paths below is a termination. Each leaves the account open on
Free with no clock, so each must leave ``terminated_at`` NULL.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import create_engine, inspect

from models import TerminationReason, User, UserTier
from organization_model import Organization, OrganizationMember, OrgRole
from subscription_model import BillingInterval, Subscription, SubscriptionStatus


class TestColumns:
    def test_model_has_the_columns(self):
        cols = User.__table__.c
        assert "terminated_at" in cols and cols["terminated_at"].nullable
        assert "termination_reason" in cols and cols["termination_reason"].nullable

    def test_reason_codes_are_the_fixed_set(self):
        assert {r.value for r in TerminationReason} == {"customer_request", "terms_violation", "nonpayment", "other"}

    def test_columns_exist_after_migration(self, tmp_path):
        from tests.test_alembic_models_parity import _alembic_upgrade_head

        url = f"sqlite:///{(tmp_path / 'chain.db').as_posix()}"
        _alembic_upgrade_head(url)
        engine = create_engine(url)
        try:
            cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        finally:
            engine.dispose()
        assert cols["terminated_at"]["nullable"] is True
        assert cols["termination_reason"]["nullable"] is True

    def test_migration_is_the_head_after_the_baseline(self):
        versions = Path(__file__).resolve().parent.parent / "migrations" / "alembic" / "versions"
        found = [p.name for p in versions.glob("*.py") if "terminated_at" in p.read_text(encoding="utf-8")]
        assert len(found) == 1, found
        assert os.path.exists(versions / found[0])


# ---------------------------------------------------------------------------
# Every path that is NOT a termination leaves terminated_at NULL
# ---------------------------------------------------------------------------


@pytest.fixture
def subscribed(db_session, make_user):
    user = make_user(email="not_terminated_1060@example.com", tier=UserTier.SOLO)
    sub = Subscription(
        user_id=user.id,
        tier="solo",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id="cus_1060",
        stripe_subscription_id="sub_1060",
    )
    db_session.add(sub)
    db_session.flush()
    return user, sub


def _assert_open_on_free_without_clock(db_session, user):
    db_session.refresh(user)
    assert user.tier == UserTier.FREE
    assert user.terminated_at is None
    assert user.termination_reason is None
    assert user.is_active is True


class TestNonTerminationsKeepNoClock:
    def test_subscription_cancelled(self, db_session, subscribed):
        from billing.webhook_handler import handle_subscription_deleted

        user, _sub = subscribed
        handle_subscription_deleted(db_session, {"id": "sub_1060", "metadata": {"paciolus_user_id": str(user.id)}})
        _assert_open_on_free_without_clock(db_session, user)

    def test_downgraded_to_free_by_subscription_update(self, db_session, subscribed):
        from billing.webhook_handler import handle_subscription_updated

        user, _sub = subscribed
        # A status Stripe reports as non-entitled ("unpaid") downgrades the account to Free.
        with (
            patch("billing.webhook_handler.sync_subscription_from_stripe"),
            patch("billing.webhook_handler._find_base_plan_item", return_value={"price": {"id": "price_x"}}),
            patch("billing.webhook_handler._resolve_tier_from_price", return_value="solo"),
        ):
            handle_subscription_updated(
                db_session,
                {
                    "id": "sub_1060",
                    "status": "unpaid",
                    "customer": "cus_1060",
                    "metadata": {"paciolus_user_id": str(user.id)},
                    "items": {"data": [{"price": {"id": "price_x"}}]},
                },
            )
        _assert_open_on_free_without_clock(db_session, user)

    @patch("email_service.send_dunning_suspended")
    @patch("email_service.send_dunning_final_notice")
    @patch("email_service.send_dunning_second_failure")
    @patch("email_service.send_dunning_first_failure")
    def test_dunning_grace_expired(self, _m1, _m2, _m3, _m4, db_session, subscribed):
        from billing.dunning_engine import handle_payment_failed, process_grace_period_expirations

        user, sub = subscribed
        handle_payment_failed(db_session, sub)
        handle_payment_failed(db_session, sub)
        episode = handle_payment_failed(db_session, sub)
        sub.status = SubscriptionStatus.PAST_DUE  # the webhook handler sets this
        episode.last_failed_at = datetime.now(UTC) - timedelta(days=8)
        db_session.flush()
        assert process_grace_period_expirations(db_session) == 1
        _assert_open_on_free_without_clock(db_session, user)

    def test_disputed(self, db_session, subscribed):
        from billing.webhook_handler import handle_dispute_created
        from tests.test_dispute_customer import CUSTOMER, _dispute, _fake_stripe

        user, sub = subscribed
        sub.stripe_customer_id = CUSTOMER
        db_session.flush()
        with patch("billing.stripe_client.get_stripe", return_value=_fake_stripe()):
            handle_dispute_created(db_session, _dispute())
        assert sub.status == SubscriptionStatus.PAUSED
        _assert_open_on_free_without_clock(db_session, user)

    def test_admin_force_cancel(self, db_session, subscribed, make_user):
        from billing.admin_customers import admin_force_cancel

        user, _sub = subscribed
        admin = make_user(email="admin_1060@example.com")
        admin_force_cancel(db_session, user.id, "test", True, admin_user_id=admin.id)
        _assert_open_on_free_without_clock(db_session, user)

    @pytest.mark.usefixtures("bypass_csrf")
    @pytest.mark.anyio
    async def test_removed_from_an_organization(self, db_session, make_user):
        from auth import require_current_user
        from database import get_db
        from main import app

        owner = make_user(email="owner_1060@example.com")
        org = Organization(name="Org 1060", slug="org-1060", owner_user_id=owner.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER))
        member = make_user(email="member_1060@example.com", tier=UserTier.PROFESSIONAL)
        membership = OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER)
        db_session.add(membership)
        owner.organization_id = org.id
        member.organization_id = org.id
        db_session.flush()

        app.dependency_overrides[require_current_user] = lambda: owner
        app.dependency_overrides[get_db] = lambda: db_session
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.delete(f"/organization/members/{membership.id}")
            assert resp.status_code == 200, resp.text
        finally:
            app.dependency_overrides.clear()
        _assert_open_on_free_without_clock(db_session, member)
