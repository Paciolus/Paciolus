"""Sprint 997 (pre-launch prompt 6, review CHG-01/02/03): billing statements that match the code.

6A  GET /billing/subscription returns the server's own ``trial_eligible`` and ``trial_days``
    (one trial per account, ``users.trial_used_at``), so the checkout and upgrade copy stop
    guessing from the subscription record.
6B  GET /billing/subscription returns ``can_manage_payment``: whether the payment portal
    would open for this session. A past-due owner can reach it; a firm member without
    billing authority, or an account with no billing record, cannot.
6C  Failed-payment and recovery emails state the invoice's own amount (discounts, seats,
    tax, credits and proration included), and leave the amount out when it isn't known.

Stripe is never called: the status route reads the database only, and the webhook
handlers get hand-built invoice payloads.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

from auth import require_current_user
from billing.dunning_engine import failed_invoice_amount_text, invoice_amount_text
from billing.webhook_handler import process_webhook_event
from database import get_db
from main import app
from models import User, UserTier
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

CUSTOMER = "cus_sprint997"


def _subscribe(db_session, user: User, *, status=SubscriptionStatus.ACTIVE, customer: str | None = CUSTOMER):
    sub = Subscription(
        user_id=user.id,
        tier="solo",
        status=status,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id=customer,
        stripe_subscription_id="sub_sprint997" if customer else None,
        seat_count=1,
        additional_seats=0,
    )
    db_session.add(sub)
    db_session.flush()
    return sub


async def _status(db_session, user: User) -> dict:
    app.dependency_overrides[require_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/billing/subscription")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    return response.json()


async def _portal_status(db_session, user: User) -> int:
    from auth import reject_impersonation

    app.dependency_overrides[reject_impersonation] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            # The guard refuses with 503 when Stripe isn't configured (CI has no key);
            # this test is about who may manage payment, so Stripe counts as on.
            with (
                patch("billing.stripe_client.is_stripe_enabled", return_value=True),
                patch("billing.subscription_manager.create_portal_session", return_value="https://portal.test/x"),
            ):
                response = await client.get("/billing/portal-session")
    finally:
        app.dependency_overrides.clear()
    return response.status_code


# ---------------------------------------------------------------------------
# 6A — trial eligibility from the server
# ---------------------------------------------------------------------------


class TestTrialEligibilityInStatus:
    @pytest.mark.asyncio
    async def test_new_account_is_offered_the_trial(self, db_session, make_user):
        user = make_user(email="s997_new@example.com", tier=UserTier.FREE)
        data = await _status(db_session, user)
        assert data["trial_eligible"] is True
        assert data["trial_days"] == 7

    @pytest.mark.asyncio
    async def test_account_that_used_its_trial_and_cancelled_is_not(self, db_session, make_user):
        user = make_user(email="s997_used@example.com", tier=UserTier.FREE)
        user.trial_used_at = datetime.now(UTC)
        _subscribe(db_session, user, status=SubscriptionStatus.CANCELED)
        data = await _status(db_session, user)
        assert data["status"] == "canceled"
        assert data["trial_eligible"] is False
        assert data["trial_days"] == 0

    @pytest.mark.asyncio
    async def test_used_trial_without_any_subscription_row_is_not(self, db_session, make_user):
        user = make_user(email="s997_norow@example.com", tier=UserTier.FREE)
        user.trial_used_at = datetime.now(UTC)
        db_session.flush()
        data = await _status(db_session, user)
        assert data["id"] is None
        assert data["trial_eligible"] is False
        assert data["trial_days"] == 0


# ---------------------------------------------------------------------------
# 6B — who can manage payment details
# ---------------------------------------------------------------------------


class TestCanManagePayment:
    @pytest.mark.asyncio
    async def test_past_due_owner_can_manage_payment(self, db_session, make_user):
        user = make_user(email="s997_owner@example.com", tier=UserTier.SOLO)
        _subscribe(db_session, user, status=SubscriptionStatus.PAST_DUE)
        data = await _status(db_session, user)
        assert data["status"] == "past_due"
        assert data["can_manage_payment"] is True
        assert await _portal_status(db_session, user) == 200

    @pytest.mark.asyncio
    async def test_firm_member_without_billing_authority_cannot(self, db_session, make_user):
        from organization_model import Organization, OrganizationMember, OrgRole

        owner = make_user(email="s997_firm_owner@example.com", tier=UserTier.PROFESSIONAL)
        member = make_user(email="s997_firm_member@example.com", tier=UserTier.PROFESSIONAL)
        org = Organization(name="Firm 997", slug="firm-997", owner_user_id=owner.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER))
        db_session.add(OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER))
        owner.organization_id = org.id
        member.organization_id = org.id
        _subscribe(db_session, owner, status=SubscriptionStatus.PAST_DUE)

        data = await _status(db_session, member)
        assert data["can_manage_payment"] is False
        assert await _portal_status(db_session, member) == 404

    @pytest.mark.asyncio
    async def test_account_with_no_billing_record_cannot(self, db_session, make_user):
        user = make_user(email="s997_nobilling@example.com", tier=UserTier.FREE)
        data = await _status(db_session, user)
        assert data["can_manage_payment"] is False
        assert await _portal_status(db_session, user) == 404

    @pytest.mark.asyncio
    async def test_subscription_row_without_a_provider_customer_cannot(self, db_session, make_user):
        user = make_user(email="s997_nocustomer@example.com", tier=UserTier.SOLO)
        _subscribe(db_session, user, customer=None)
        data = await _status(db_session, user)
        assert data["can_manage_payment"] is False
        assert await _portal_status(db_session, user) == 404

    def test_impersonation_session_cannot(self):
        """The portal route refuses impersonation, so the status must not offer it."""
        from routes.billing import can_manage_payment

        sub = SimpleNamespace(stripe_customer_id=CUSTOMER)
        assert can_manage_payment(SimpleNamespace(state=SimpleNamespace()), sub) is True
        assert can_manage_payment(SimpleNamespace(state=SimpleNamespace(impersonation=True)), sub) is False


# ---------------------------------------------------------------------------
# 6C — the amount in failed-payment emails
# ---------------------------------------------------------------------------


def _invoice(**fields) -> dict:
    return {"id": "in_997", "customer": CUSTOMER, "currency": "usd", "status": "open", **fields}


class TestFailedInvoiceAmount:
    @pytest.mark.parametrize(
        ("fields", "expected"),
        [
            # Launch promotion: $100 list price, $80 owed.
            ({"amount_due": 8000, "amount_remaining": 8000}, "$80.00"),
            # Professional with two extra seats: base + seats on one invoice.
            ({"amount_due": 70000, "amount_remaining": 70000}, "$700.00"),
            # Sales tax on top of the plan price.
            ({"amount_due": 10825, "amount_remaining": 10825}, "$108.25"),
            # A customer credit applied before collection.
            ({"amount_due": 6000, "amount_remaining": 6000}, "$60.00"),
            # A prorated mid-period plan change.
            ({"amount_due": 3333, "amount_remaining": 3333}, "$33.33"),
            # Partly paid: only what is still owed.
            ({"amount_due": 10000, "amount_remaining": 2500, "amount_paid": 7500}, "$25.00"),
            # Older payloads without amount_remaining.
            ({"amount_due": 8000}, "$80.00"),
            ({"amount_due": 1_000_000, "amount_remaining": 1_000_000}, "$10,000.00"),
        ],
    )
    def test_amount_is_the_invoices_own(self, fields, expected):
        assert failed_invoice_amount_text(_invoice(**fields)) == expected

    @pytest.mark.parametrize(
        "fields",
        [
            {"amount_due": 0, "amount_remaining": 0},  # zero-amount invoice
            {"amount_due": 8000, "amount_remaining": 0, "status": "paid"},  # paid since
            {"amount_due": 8000, "amount_remaining": 8000, "status": "paid"},
            {"amount_due": 8000, "paid": True},
            {"amount_due": -500},  # credit note larger than the charge
            {},  # no amount at all
            {"amount_due": "8000"},  # not an integer
            {"amount_due": 8000, "currency": None},
            {"amount_due": 8000, "currency": ""},
        ],
    )
    def test_amount_left_out_when_not_known_or_not_owed(self, fields):
        assert failed_invoice_amount_text(_invoice(**fields)) is None

    def test_other_currencies(self):
        assert invoice_amount_text({"amount_due": 8000, "currency": "eur"}, "amount_due") == "80.00 EUR"
        assert invoice_amount_text({"amount_due": 8000, "currency": "JPY"}, "amount_due") == "8,000 JPY"


@pytest.fixture
def promo_subscriber(db_session, make_user):
    user = make_user(email="s997_promo@example.com", tier=UserTier.SOLO)
    sub = _subscribe(db_session, user)
    return user, sub


class TestDunningEmailsUseTheInvoice:
    @patch("email_service.send_dunning_second_failure")
    @patch("email_service.send_dunning_first_failure")
    def test_failure_emails_state_each_invoices_amount(self, first, second, db_session, promo_subscriber):
        user, _ = promo_subscriber
        process_webhook_event(db_session, "invoice.payment_failed", _invoice(amount_due=8000, amount_remaining=8000))
        assert first.call_args[0][0] == user.email
        assert first.call_args[0][1] == "$80.00"  # not the $100.00 list price

        process_webhook_event(db_session, "invoice.payment_failed", _invoice(amount_due=8000, amount_remaining=8000))
        assert second.call_args[0][1] == "$80.00"

    @patch("email_service.send_dunning_first_failure")
    def test_amount_left_out_when_the_event_has_none(self, first, db_session, promo_subscriber):
        process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_bare", "customer": CUSTOMER})
        assert first.call_args[0][1] is None

    @patch("email_service.send_dunning_first_failure")
    def test_invoice_already_paid_states_no_amount(self, first, db_session, promo_subscriber):
        process_webhook_event(
            db_session, "invoice.payment_failed", _invoice(amount_due=8000, amount_remaining=0, status="paid")
        )
        assert first.call_args[0][1] is None

    @patch("email_service.send_dunning_recovered")
    @patch("email_service.send_dunning_first_failure")
    def test_recovery_email_states_the_amount_paid(self, _first, recovered, db_session, promo_subscriber):
        process_webhook_event(db_session, "invoice.payment_failed", _invoice(amount_due=8000, amount_remaining=8000))
        process_webhook_event(db_session, "invoice.paid", _invoice(amount_paid=8000, status="paid"))
        assert recovered.call_args[0][1] == "$80.00"


class TestEmailTextWithoutAnAmount:
    """With no amount the emails read naturally and never print 'None'."""

    def _sent(self, send, *args):
        captured = {}

        def fake_send(to, subject, html, plain):
            captured.update(html=html, plain=plain)

        with patch("email_service._send_dunning_email", side_effect=fake_send):
            send("payer@example.com", *args)
        return captured

    def test_first_failure(self):
        import email_service

        out = self._sent(email_service.send_dunning_first_failure, None, "Paciolus Solo (monthly)", "https://x")
        assert "Your payment for Paciolus Solo (monthly) didn't go through." in out["plain"]
        assert "None" not in out["plain"] and "None" not in out["html"]
        out = self._sent(email_service.send_dunning_first_failure, "$80.00", "Paciolus Solo (monthly)", "https://x")
        assert "Your payment of $80.00 for Paciolus Solo (monthly)" in out["plain"]
        assert "<strong>$80.00</strong>" in out["html"]

    def test_second_failure(self):
        import email_service

        out = self._sent(email_service.send_dunning_second_failure, None, "https://x")
        assert "We've tried twice to process your payment." in out["plain"]
        assert "None" not in out["html"]
        out = self._sent(email_service.send_dunning_second_failure, "$80.00", "https://x")
        assert "process your $80.00 payment." in out["plain"]

    def test_recovered(self):
        import email_service

        out = self._sent(email_service.send_dunning_recovered, None)
        assert out["plain"].startswith("Your payment has been processed.")
        assert "None" not in out["html"]
