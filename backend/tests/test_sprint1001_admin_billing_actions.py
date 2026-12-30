"""Sprint 1001 (pre-launch prompt 22): admin billing actions report what they did.

22A Refunds and credits are real Stripe operations or they fail. With Stripe
    not configured the action is refused (503); a provider error is a failure
    (502). Neither writes a success entry to the admin audit trail.
22B Admin cancellation changes access in Paciolus only, and every message and
    the audit entry say so. No provider call is made.
22C The plan override's ``effective_immediately`` option did nothing and is
    gone; the plan changes in Paciolus at once and Stripe billing is untouched.

Stripe is replaced by test doubles throughout. Nothing here calls the API.
"""

import inspect
import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from admin_audit_model import AdminActionType, AdminAuditLog
from auth import require_superadmin, require_verified_user
from database import get_db
from main import app
from models import User, UserTier
from organization_model import Organization, OrganizationMember, OrgRole
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

BILLING_CONTINUES = "Billing continues until the subscription is cancelled in Stripe."
STRIPE_UNTOUCHED = "This does not change what Stripe bills."


@pytest.fixture
def admin(db_session):
    user = User(
        email="s1001_admin@paciolus.com",
        name="Admin",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.ENTERPRISE,
        is_active=True,
        is_verified=True,
        is_superadmin=True,
    )
    db_session.add(user)
    db_session.flush()
    app.dependency_overrides[require_superadmin] = lambda: user
    app.dependency_overrides[require_verified_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    yield user
    app.dependency_overrides.clear()


@pytest.fixture
def customer(db_session):
    owner = User(
        email="s1001_owner@firm.test",
        name="Owner",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.PROFESSIONAL,
        is_active=True,
        is_verified=True,
    )
    db_session.add(owner)
    db_session.flush()
    sub = Subscription(
        user_id=owner.id,
        tier="professional",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id="cus_test_1001",
        stripe_subscription_id="sub_test_1001",
    )
    db_session.add(sub)
    db_session.flush()
    org = Organization(name="Firm 1001", slug="firm-1001", owner_user_id=owner.id, subscription_id=sub.id)
    db_session.add(org)
    db_session.flush()
    db_session.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER))
    owner.organization_id = org.id
    db_session.flush()
    return {"owner": owner, "org": org, "sub": sub}


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _audit_count(db_session, action_type):
    return db_session.query(AdminAuditLog).filter(AdminAuditLog.action_type == action_type).count()


def _fake_stripe(
    *,
    refund=None,
    refund_error=None,
    customer=None,
    customer_error=None,
    intent_customer="cus_test_1001",
):
    """``customer`` is the balance transaction Stripe returns for a credit (Sprint 1139)."""
    fake = MagicMock(name="stripe")
    fake.PaymentIntent.retrieve.return_value = {"id": "pi_test_1001", "customer": intent_customer}
    if refund_error is not None:
        fake.Refund.create.side_effect = refund_error
    else:
        fake.Refund.create.return_value = refund
    if customer_error is not None:
        fake.Customer.create_balance_transaction.side_effect = customer_error
    else:
        fake.Customer.create_balance_transaction.return_value = customer
    return fake


def _refund_body(customer):
    return {
        "target_user_id": customer["owner"].id,
        "payment_intent_id": "pi_test_1001",
        "amount_cents": 2500,
        "reason": "Duplicate charge",
    }


def _credit_body(customer):
    return {"target_user_id": customer["owner"].id, "amount_cents": 1000, "reason": "Goodwill"}


# ---------------------------------------------------------------------------
# 22A: refunds
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("bypass_csrf")
class TestRefundNeedsTheProvider:
    @pytest.mark.asyncio
    async def test_refused_when_stripe_is_not_configured(self, admin, customer, db_session):
        fake = _fake_stripe()
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=False),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 503, r.text
        assert "not configured" in r.json()["detail"]
        assert "No refund was issued" in r.json()["detail"]
        fake.Refund.create.assert_not_called()
        assert _audit_count(db_session, AdminActionType.REFUND_ISSUED) == 0

    @pytest.mark.asyncio
    async def test_provider_error_is_a_failure_with_no_audit_entry(self, admin, customer, db_session):
        fake = _fake_stripe(refund_error=RuntimeError("card_declined"))
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 502, r.text
        assert _audit_count(db_session, AdminActionType.REFUND_ISSUED) == 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("status", ["failed", "canceled"])
    async def test_refund_stripe_reports_as_failed_is_a_failure(self, admin, customer, db_session, status):
        fake = _fake_stripe(refund={"id": "re_test_1001", "status": status, "amount": 2500})
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 502, r.text
        assert _audit_count(db_session, AdminActionType.REFUND_ISSUED) == 0

    @pytest.mark.asyncio
    async def test_success_is_reported_after_stripe_confirms(self, admin, customer, db_session):
        fake = _fake_stripe(refund={"id": "re_test_1001", "status": "succeeded", "amount": 2500})
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["success"] is True
        assert "re_test_1001" in data["message"]
        assert "succeeded" in data["message"]
        fake.Refund.create.assert_called_once_with(
            payment_intent="pi_test_1001", amount=2500, reason="requested_by_customer"
        )
        entry = db_session.get(AdminAuditLog, data["audit_log_id"])
        assert entry.action_type == AdminActionType.REFUND_ISSUED
        details = json.loads(entry.details_json)
        assert details["stripe_refund_id"] == "re_test_1001"
        assert details["stripe_refund_status"] == "succeeded"
        assert details["stripe_customer_id"] == "cus_test_1001"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("intent_customer", ["cus_someone_else", None, {"id": "cus_someone_else"}])
    async def test_payment_of_another_customer_is_not_refunded(self, admin, customer, db_session, intent_customer):
        """Sprint 1139: Stripe would refund any payment intent in the account."""
        fake = _fake_stripe(
            refund={"id": "re_test_1001", "status": "succeeded", "amount": 2500}, intent_customer=intent_customer
        )
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 404, r.text
        assert "does not belong to this customer" in r.json()["detail"]
        fake.PaymentIntent.retrieve.assert_called_once_with("pi_test_1001")
        fake.Refund.create.assert_not_called()
        assert _audit_count(db_session, AdminActionType.REFUND_ISSUED) == 0

    @pytest.mark.asyncio
    async def test_expanded_customer_on_the_payment_is_accepted(self, admin, customer, db_session):
        fake = _fake_stripe(
            refund={"id": "re_test_1001", "status": "succeeded", "amount": 2500},
            intent_customer={"id": "cus_test_1001", "object": "customer"},
        )
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/refund", json=_refund_body(customer)
                )
        assert r.status_code == 200, r.text
        fake.Refund.create.assert_called_once()


# ---------------------------------------------------------------------------
# 22A: credits
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("bypass_csrf")
class TestCreditNeedsTheProvider:
    @pytest.mark.asyncio
    async def test_refused_when_stripe_is_not_configured(self, admin, customer, db_session):
        fake = _fake_stripe()
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=False),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/credit", json=_credit_body(customer)
                )
        assert r.status_code == 503, r.text
        assert "not configured" in r.json()["detail"]
        assert "No credit was issued" in r.json()["detail"]
        fake.Customer.create_balance_transaction.assert_not_called()
        fake.Customer.modify.assert_not_called()
        assert _audit_count(db_session, AdminActionType.CREDIT_ISSUED) == 0

    @pytest.mark.asyncio
    async def test_provider_error_is_a_failure_with_no_audit_entry(self, admin, customer, db_session):
        fake = _fake_stripe(customer_error=RuntimeError("resource_missing"))
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/credit", json=_credit_body(customer)
                )
        assert r.status_code == 502, r.text
        assert _audit_count(db_session, AdminActionType.CREDIT_ISSUED) == 0

    @pytest.mark.asyncio
    async def test_success_is_reported_after_stripe_confirms(self, admin, customer, db_session):
        fake = _fake_stripe(
            customer={"id": "cbtxn_1001", "customer": "cus_test_1001", "amount": -1000, "ending_balance": -1500}
        )
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/credit", json=_credit_body(customer)
                )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["success"] is True
        assert "-1500" in data["message"]
        # Sprint 1139: a balance transaction adds to the balance; setting it replaced it.
        fake.Customer.create_balance_transaction.assert_called_once_with(
            "cus_test_1001", amount=-1000, currency="usd", description="Goodwill"
        )
        fake.Customer.modify.assert_not_called()
        entry = db_session.get(AdminAuditLog, data["audit_log_id"])
        assert entry.action_type == AdminActionType.CREDIT_ISSUED
        details = json.loads(entry.details_json)
        assert details["stripe_customer_id"] == "cus_test_1001"
        assert details["stripe_balance_transaction_id"] == "cbtxn_1001"
        assert details["stripe_balance_after_cents"] == -1500

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "answer",
        [{"customer": "cus_test_1001", "ending_balance": -1000}, {"id": "cbtxn_x", "customer": "cus_other"}],
    )
    async def test_unconfirmed_balance_transaction_is_a_failure(self, admin, customer, db_session, answer):
        fake = _fake_stripe(customer=answer)
        with (
            patch("billing.stripe_client.is_stripe_enabled", return_value=True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/credit", json=_credit_body(customer)
                )
        assert r.status_code == 502, r.text
        assert _audit_count(db_session, AdminActionType.CREDIT_ISSUED) == 0


class TestServiceRefusesWithoutProvider:
    def test_refund_and_credit_raise_when_stripe_is_off(self, db_session, admin, customer):
        from billing.admin_customers import PaymentProviderUnavailable, admin_issue_credit, admin_issue_refund

        with patch("billing.stripe_client.is_stripe_enabled", return_value=False):
            with pytest.raises(PaymentProviderUnavailable):
                admin_issue_refund(db_session, customer["org"].id, "pi_x", 100, "r", admin_user_id=admin.id)
            with pytest.raises(PaymentProviderUnavailable):
                admin_issue_credit(db_session, customer["org"].id, 100, "r", admin_user_id=admin.id)
        assert db_session.query(AdminAuditLog).count() == 0


# ---------------------------------------------------------------------------
# 22B: cancellation is local and says so
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("bypass_csrf")
class TestCancellationSaysItIsPaciolusOnly:
    @pytest.mark.asyncio
    async def test_immediate_revokes_access_in_paciolus_and_calls_no_provider(self, admin, customer, db_session):
        fake = _fake_stripe()
        with patch("billing.stripe_client.get_stripe", return_value=fake) as get_stripe:
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/cancel",
                    json={"target_user_id": customer["owner"].id, "reason": "Fraud", "immediate": True},
                )
        assert r.status_code == 200, r.text
        message = r.json()["message"]
        assert message == f"Access revoked in Paciolus. {BILLING_CONTINUES}"
        get_stripe.assert_not_called()
        assert fake.mock_calls == []
        entry = db_session.get(AdminAuditLog, r.json()["audit_log_id"])
        details = json.loads(entry.details_json)
        assert details["action"] == "Revoke access in Paciolus"
        assert details["note"] == BILLING_CONTINUES
        db_session.refresh(customer["sub"])
        assert customer["sub"].status == SubscriptionStatus.CANCELED

    @pytest.mark.asyncio
    async def test_end_of_period_records_it_in_paciolus_and_calls_no_provider(self, admin, customer, db_session):
        fake = _fake_stripe()
        with patch("billing.stripe_client.get_stripe", return_value=fake) as get_stripe:
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/cancel",
                    json={"target_user_id": customer["owner"].id, "reason": "Request", "immediate": False},
                )
        assert r.status_code == 200, r.text
        assert r.json()["message"] == f"End-of-period cancellation recorded in Paciolus. {BILLING_CONTINUES}"
        get_stripe.assert_not_called()
        entry = db_session.get(AdminAuditLog, r.json()["audit_log_id"])
        details = json.loads(entry.details_json)
        assert details["action"] == "Record end-of-period cancellation in Paciolus"
        assert details["note"] == BILLING_CONTINUES
        db_session.refresh(customer["sub"])
        assert customer["sub"].cancel_at_period_end is True

    def test_no_cancellation_message_claims_the_subscription_was_canceled(self):
        from billing import admin_customers

        source = inspect.getsource(admin_customers.admin_force_cancel)
        assert "Subscription canceled" not in source


# ---------------------------------------------------------------------------
# 22C: plan override has no timing option
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("bypass_csrf")
class TestPlanOverrideHasNoTimingOption:
    def test_schema_and_service_have_no_effective_immediately(self):
        from billing.admin_customers import admin_plan_override
        from schemas.admin_customer_schemas import PlanOverrideRequest

        assert "effective_immediately" not in PlanOverrideRequest.model_fields
        assert "effective_immediately" not in inspect.signature(admin_plan_override).parameters

    def test_docstring_says_what_it_does(self):
        from billing.admin_customers import admin_plan_override

        assert inspect.getdoc(admin_plan_override) == (
            "Immediately change the plan in Paciolus and record the administrator's reason. "
            "This does not change what Stripe bills."
        )

    @pytest.mark.asyncio
    async def test_override_changes_paciolus_only_and_says_so(self, admin, customer, db_session):
        fake = _fake_stripe()
        with patch("billing.stripe_client.get_stripe", return_value=fake) as get_stripe:
            async with _client() as client:
                r = await client.post(
                    f"/internal/admin/customers/{customer['org'].id}/plan-override",
                    json={"target_user_id": customer["owner"].id, "new_plan": "enterprise", "reason": "VIP"},
                )
        assert r.status_code == 200, r.text
        assert r.json()["message"].endswith(STRIPE_UNTOUCHED)
        get_stripe.assert_not_called()
        entry = db_session.get(AdminAuditLog, r.json()["audit_log_id"])
        details = json.loads(entry.details_json)
        assert "immediate" not in details
        db_session.refresh(customer["owner"])
        assert customer["owner"].tier == UserTier.ENTERPRISE
