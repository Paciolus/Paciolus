"""Sprint 1061 (pre-launch order 37B): a superadmin can record a termination.

Terminations ("the customer asks to close the account" by email, or "we
terminate under Terms §12.2") had no tool but the immediate erase. Three
superadmin routes now record one, list the ones awaiting erasure, and undo one
before erasure. A termination ends access at once (Terms §12.3) and is refused
on day 0 for anything that would block the erasure on day 30.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from admin_audit_model import AdminAuditLog
from analytical_expectations_model import AnalyticalExpectation, ExpectationTargetType
from auth import create_access_token, hash_password
from database import get_db
from main import app
from models import User
from organization_model import Organization, OrganizationMember, OrgRole
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

PASSWORD = "Correct-Horse-Battery-9"

pytestmark = pytest.mark.usefixtures("bypass_csrf")


def _headers(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.email)
    return {"Authorization": f"Bearer {token}"}


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _audit(db_session, action: str) -> list[AdminAuditLog]:
    return [e for e in db_session.query(AdminAuditLog).all() if e.action_type.name == action]


@pytest.fixture(autouse=True)
def _db(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def admin(db_session, make_user):
    user = make_user(email="terminate_admin@example.com")
    user.is_superadmin = True
    db_session.commit()
    return user


@pytest.fixture
def customer(db_session, make_user):
    user = make_user(email="terminate_me@example.com", hashed_password=hash_password(PASSWORD))
    db_session.commit()
    return user


async def _terminate(user_id: int, admin: User, reason: str = "terms_violation") -> httpx.Response:
    async with _client() as c:
        return await c.post(
            f"/internal/admin/users/{user_id}/terminate", json={"reason": reason}, headers=_headers(admin)
        )


class TestTerminate:
    @pytest.mark.asyncio
    async def test_records_the_termination_and_ends_access(self, db_session, admin, customer):
        customer_headers = _headers(customer)
        async with _client() as c:
            assert (await c.get("/auth/me", headers=customer_headers)).status_code == 200
        before = datetime.now(UTC).replace(microsecond=0)

        r = await _terminate(customer.id, admin, "customer_request")

        assert r.status_code == 200, r.text
        body = r.json()
        assert body["changed"] is True and body["reason"] == "customer_request"
        db_session.refresh(customer)
        terminated_at = customer.terminated_at.replace(tzinfo=UTC)
        assert terminated_at >= before
        assert customer.termination_reason == "customer_request"
        assert customer.is_active is False
        assert customer.sessions_revoked_at is not None
        assert datetime.fromisoformat(body["due_at"]) - datetime.fromisoformat(body["terminated_at"]) == timedelta(
            days=30
        )
        async with _client() as c:
            assert (await c.get("/auth/me", headers=customer_headers)).status_code == 403
        entries = _audit(db_session, "ACCOUNT_TERMINATED")
        assert len(entries) == 1
        assert entries[0].target_user_id == customer.id
        assert json.loads(entries[0].details_json) == {"reason": "customer_request"}

    @pytest.mark.asyncio
    async def test_refresh_tokens_are_revoked(self, db_session, admin, customer, make_refresh_token):
        _raw, token = make_refresh_token(user=customer)
        db_session.commit()
        assert (await _terminate(customer.id, admin)).status_code == 200
        db_session.refresh(token)
        assert token.revoked_at is not None

    @pytest.mark.asyncio
    async def test_terminating_twice_changes_nothing(self, db_session, admin, customer):
        first = (await _terminate(customer.id, admin, "nonpayment")).json()
        second = await _terminate(customer.id, admin, "other")
        assert second.status_code == 200
        assert second.json()["changed"] is False
        assert second.json()["terminated_at"] == first["terminated_at"]
        db_session.refresh(customer)
        assert customer.termination_reason == "nonpayment"
        assert len(_audit(db_session, "ACCOUNT_TERMINATED")) == 1

    @pytest.mark.asyncio
    async def test_free_text_reason_is_refused(self, admin, customer):
        assert (await _terminate(customer.id, admin, "he was rude")).status_code == 422

    @pytest.mark.asyncio
    async def test_unknown_user_is_404(self, admin):
        assert (await _terminate(999_999, admin)).status_code == 404


class TestRefusedOnDayZero:
    """Each refusal answers 409 with its code and records nothing."""

    async def _assert_refused(self, db_session, admin, target, code):
        r = await _terminate(target.id, admin)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["code"] == code
        db_session.refresh(target)
        assert target.terminated_at is None and target.termination_reason is None
        assert target.is_active is True
        assert target.sessions_revoked_at is None
        assert _audit(db_session, "ACCOUNT_TERMINATED") == []

    @pytest.mark.asyncio
    async def test_superadmin_target(self, db_session, admin, make_user):
        other_admin = make_user(email="other_admin_1061@example.com")
        other_admin.is_superadmin = True
        db_session.commit()
        await self._assert_refused(db_session, admin, other_admin, "ERASURE_SUPERADMIN")

    @pytest.mark.asyncio
    async def test_owner_whose_firm_still_has_members(self, db_session, admin, customer, make_user):
        member = make_user(email="member_1061@example.com")
        org = Organization(name="Firm 1061", slug="firm-1061", owner_user_id=customer.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=customer.id, role=OrgRole.OWNER))
        db_session.add(OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER))
        db_session.commit()
        await self._assert_refused(db_session, admin, customer, "ERASURE_ORG_HAS_MEMBERS")

    @pytest.mark.asyncio
    async def test_a_firm_owners_termination_never_cascades_to_members(self, db_session, admin, customer, make_user):
        """Owner decision 2026-12-24 (Sprint 1078): members are separate customers.

        The owner is refused while the firm has another member and the member is left
        alone; once the member is removed, only the owner is terminated.
        """
        member = make_user(email="member_1078@example.com")
        org = Organization(name="Firm 1078", slug="firm-1078", owner_user_id=customer.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=customer.id, role=OrgRole.OWNER))
        membership = OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER)
        db_session.add(membership)
        db_session.commit()

        def _assert_member_untouched():
            db_session.refresh(member)
            assert member.terminated_at is None and member.is_active is True
            assert member.sessions_revoked_at is None

        await self._assert_refused(db_session, admin, customer, "ERASURE_ORG_HAS_MEMBERS")
        _assert_member_untouched()

        db_session.delete(membership)
        db_session.commit()
        assert (await _terminate(customer.id, admin)).status_code == 200
        db_session.refresh(customer)
        assert customer.terminated_at is not None
        _assert_member_untouched()

    @pytest.mark.asyncio
    async def test_author_of_entries_in_someone_elses_engagement(
        self, db_session, admin, customer, make_user, make_client, make_engagement
    ):
        colleague = make_user(email="colleague_1061@example.com")
        engagement = make_engagement(client=make_client(user=colleague, name="Colleague client"), user=colleague)
        db_session.add(
            AnalyticalExpectation(
                engagement_id=engagement.id,
                procedure_target_type=ExpectationTargetType.ACCOUNT,
                procedure_target_label="Revenue",
                expected_value=Decimal("1000.00"),
                precision_threshold_amount=Decimal("50.00"),
                corroboration_basis_text="Prior period",
                corroboration_tags_json='["prior_period"]',
                created_by=customer.id,
            )
        )
        db_session.commit()
        await self._assert_refused(db_session, admin, customer, "ERASURE_FOREIGN_ENTRIES")

    @pytest.mark.asyncio
    async def test_live_stripe_subscription(self, db_session, admin, customer):
        db_session.add(
            Subscription(
                user_id=customer.id,
                tier="solo",
                status=SubscriptionStatus.ACTIVE,
                billing_interval=BillingInterval.MONTHLY,
                stripe_customer_id="cus_1061",
                stripe_subscription_id="sub_1061",
            )
        )
        db_session.commit()
        await self._assert_refused(db_session, admin, customer, "TERMINATION_LIVE_SUBSCRIPTION")

    @pytest.mark.asyncio
    async def test_cancelled_stripe_subscription_is_not_live(self, db_session, admin, customer):
        db_session.add(
            Subscription(
                user_id=customer.id,
                tier="solo",
                status=SubscriptionStatus.CANCELED,
                billing_interval=BillingInterval.MONTHLY,
                stripe_customer_id="cus_1061c",
                stripe_subscription_id="sub_1061c",
            )
        )
        db_session.commit()
        assert (await _terminate(customer.id, admin)).status_code == 200


class TestListAndReinstate:
    @pytest.mark.asyncio
    async def test_list_shows_pending_terminations_with_due_date(self, db_session, admin, customer, make_user):
        still_open = make_user(email="still_open_1061@example.com")
        db_session.commit()
        await _terminate(customer.id, admin, "nonpayment")
        async with _client() as c:
            r = await c.get("/internal/admin/terminations", headers=_headers(admin))
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["user_id"] for i in items] == [customer.id]
        assert still_open.id not in [i["user_id"] for i in items]
        item = items[0]
        assert item["reason"] == "nonpayment"
        assert datetime.fromisoformat(item["due_at"]) - datetime.fromisoformat(item["terminated_at"]) == timedelta(
            days=30
        )
        assert set(item) == {"user_id", "terminated_at", "due_at", "reason"}

    @pytest.mark.asyncio
    async def test_reinstate_restores_access(self, db_session, admin, customer):
        await _terminate(customer.id, admin)
        async with _client() as c:
            r = await c.post(f"/internal/admin/users/{customer.id}/reinstate", headers=_headers(admin))
        assert r.status_code == 200, r.text
        assert r.json()["reinstated"] is True
        db_session.refresh(customer)
        assert customer.terminated_at is None and customer.termination_reason is None
        assert customer.is_active is True
        async with _client() as c:
            assert (await c.get("/auth/me", headers=_headers(customer))).status_code == 200
            listed = (await c.get("/internal/admin/terminations", headers=_headers(admin))).json()
        assert listed["total"] == 0
        assert len(_audit(db_session, "ACCOUNT_REINSTATED")) == 1

    @pytest.mark.asyncio
    async def test_reinstating_an_open_account_changes_nothing(self, db_session, admin, customer):
        async with _client() as c:
            r = await c.post(f"/internal/admin/users/{customer.id}/reinstate", headers=_headers(admin))
        assert r.json()["reinstated"] is False
        assert _audit(db_session, "ACCOUNT_REINSTATED") == []


class TestCustomersCannotUseTheRoutes:
    @pytest.mark.asyncio
    async def test_all_three_routes_refuse_a_customer(self, db_session, customer, make_user):
        victim = make_user(email="victim_1061@example.com")
        db_session.commit()
        headers = _headers(customer)
        async with _client() as c:
            responses = [
                await c.post(f"/internal/admin/users/{victim.id}/terminate", json={"reason": "other"}, headers=headers),
                await c.get("/internal/admin/terminations", headers=headers),
                await c.post(f"/internal/admin/users/{victim.id}/reinstate", headers=headers),
            ]
        assert [r.status_code for r in responses] == [403, 403, 403]
        db_session.refresh(victim)
        assert victim.terminated_at is None


class TestLoginOfATerminatedAccount:
    """Observed behaviour, not changed here: sign-in of an inactive account."""

    @pytest.mark.asyncio
    async def test_login_issues_tokens_that_then_answer_403(self, db_session, admin, customer):
        await _terminate(customer.id, admin)
        async with _client() as c:
            login = await c.post(
                "/auth/login",
                json={"email": customer.email, "password": PASSWORD},
                headers={"X-Token-Response": "bearer"},
            )
            assert login.status_code == 200, login.text
            token = login.json()["access_token"]
            me = await c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 403
        assert me.json()["detail"] == "User account is deactivated"
