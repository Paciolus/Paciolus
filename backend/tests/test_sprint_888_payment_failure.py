"""Sprint 888 (CEO brief 13A, review AZ-12): what a failed payment does, and what we say it does.

QP-1 (CEO decision 2026-12-01) changed the policy: paid features **stay on** after a failed
payment while Stripe retries the card (``invoice.payment_failed`` sets the subscription
PAST_DUE, which is in ``PAID_ACCESS_STATUSES``). Cancellation, and the drop to Free, comes
seven days after the third failed retry (``process_grace_period_expirations``). The pricing
FAQ and every dunning email must describe that timing.
"""

import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from billing.webhook_handler import process_webhook_event
from models import User, UserTier
from shared.entitlement_checks import get_effective_entitlements
from shared.entitlements import get_entitlements
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

REPO = Path(__file__).resolve().parents[2]
PRICING_TS = REPO / "frontend" / "src" / "domain" / "pricing.ts"

CUSTOMER = "cus_sprint888"


@pytest.fixture
def solo_subscriber(db_session):
    user = User(
        email="sprint888@test.com",
        name="Sprint 888",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.SOLO,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    sub = Subscription(
        user_id=user.id,
        tier="solo",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id=CUSTOMER,
        stripe_subscription_id="sub_sprint888",
        seat_count=1,
        additional_seats=0,
    )
    db_session.add(sub)
    db_session.flush()
    return user, sub


def _subscription_event(status: str) -> dict:
    return {
        "id": "sub_sprint888",
        "customer": CUSTOMER,
        "status": status,
        "metadata": {},
        "items": {"data": [{"price": {"id": "price_solo_monthly", "recurring": {"interval": "month"}}, "quantity": 1}]},
    }


class TestFirstFailedPaymentKeepsPaidFeatures:
    @patch("email_service.send_dunning_first_failure")
    def test_first_failure_keeps_paid_entitlements(self, _mail, db_session, solo_subscriber):
        user, sub = solo_subscriber
        assert get_effective_entitlements(user, db_session).uploads_per_month == 100

        handled = process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_1", "customer": CUSTOMER})

        assert handled is True
        db_session.refresh(user)
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.PAST_DUE
        # QP-1: the user keeps Solo while Stripe retries.
        assert user.tier == UserTier.SOLO
        assert get_effective_entitlements(user, db_session) == get_entitlements(UserTier.SOLO)
        assert sub.status != SubscriptionStatus.CANCELED

    @patch("email_service.send_dunning_first_failure")
    def test_subscription_updated_past_due_keeps_paid_entitlements(self, _mail, db_session, solo_subscriber):
        user, _sub = solo_subscriber
        process_webhook_event(db_session, "customer.subscription.updated", _subscription_event("past_due"))
        db_session.refresh(user)
        assert user.tier == UserTier.SOLO
        assert get_effective_entitlements(user, db_session) == get_entitlements(UserTier.SOLO)

    def test_unpaid_or_canceled_still_drops_to_free(self, db_session, solo_subscriber):
        user, sub = solo_subscriber
        for status in (SubscriptionStatus.UNPAID, SubscriptionStatus.CANCELED):
            sub.status = status
            db_session.flush()
            assert get_effective_entitlements(user, db_session) == get_entitlements(UserTier.FREE)

    @patch("email_service.send_dunning_recovered")
    @patch("email_service.send_dunning_first_failure")
    def test_access_returns_when_stripe_reports_the_subscription_active(self, _fail, _ok, db_session, solo_subscriber):
        user, sub = solo_subscriber
        process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_1", "customer": CUSTOMER})

        with patch("billing.webhook_handler._resolve_tier_from_price", return_value="solo"):
            process_webhook_event(db_session, "customer.subscription.updated", _subscription_event("active"))

        db_session.refresh(user)
        assert user.tier == UserTier.SOLO
        assert get_effective_entitlements(user, db_session).uploads_per_month == 100

    # Sprint 888 found this failing (invoice.paid left user.tier on Free and made the matching
    # subscription.updated look stale); Sprint 893 fixed it, so it is a plain test now.
    @patch("email_service.send_dunning_recovered")
    @patch("email_service.send_dunning_first_failure")
    def test_access_returns_when_invoice_paid_arrives_first(self, _fail, _ok, db_session, solo_subscriber):
        user, sub = solo_subscriber
        process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_1", "customer": CUSTOMER})
        recovery_created = int(datetime.now(UTC).timestamp())

        process_webhook_event(db_session, "invoice.paid", {"id": "in_1", "customer": CUSTOMER})
        with patch("billing.webhook_handler._resolve_tier_from_price", return_value="solo"):
            process_webhook_event(
                db_session,
                "customer.subscription.updated",
                _subscription_event("active"),
                event_created=recovery_created,
            )

        db_session.refresh(user)
        assert user.tier == UserTier.SOLO

    @patch("email_service.send_dunning_recovered")
    @patch("email_service.send_dunning_first_failure")
    def test_invoice_paid_alone_restores_owner_and_member_tiers(self, _fail, _ok, db_session):
        """Sprint 893: recovery by invoice.paid alone puts the owner and an org member back on the plan."""
        from organization_model import Organization, OrganizationMember, OrgRole

        owner = User(
            email="owner893@test.com",
            name="Owner",
            hashed_password="x",
            tier=UserTier.PROFESSIONAL,
            is_active=True,
            is_verified=True,
        )
        member = User(
            email="member893@test.com",
            name="Member",
            hashed_password="x",
            tier=UserTier.PROFESSIONAL,
            is_active=True,
            is_verified=True,
        )
        db_session.add_all([owner, member])
        db_session.flush()
        org = Organization(name="Firm 893", slug="firm-893", owner_user_id=owner.id)
        db_session.add(org)
        db_session.flush()
        db_session.add_all(
            [
                OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER),
                OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER),
            ]
        )
        db_session.add(
            Subscription(
                user_id=owner.id,
                tier="professional",
                status=SubscriptionStatus.ACTIVE,
                billing_interval=BillingInterval.MONTHLY,
                stripe_customer_id="cus_893",
                stripe_subscription_id="sub_893",
                seat_count=1,
                additional_seats=0,
            )
        )
        db_session.flush()

        process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_893", "customer": "cus_893"})
        db_session.refresh(owner)
        db_session.refresh(member)
        # QP-1: a failed payment keeps the plan while Stripe retries.
        assert (owner.tier, member.tier) == (UserTier.PROFESSIONAL, UserTier.PROFESSIONAL)

        process_webhook_event(db_session, "invoice.paid", {"id": "in_893", "customer": "cus_893"})
        db_session.refresh(owner)
        db_session.refresh(member)
        assert owner.tier == UserTier.PROFESSIONAL
        assert member.tier == UserTier.PROFESSIONAL

    @patch("email_service.send_dunning_suspended")
    @patch("email_service.send_dunning_final_notice")
    @patch("email_service.send_dunning_second_failure")
    @patch("email_service.send_dunning_first_failure")
    def test_cancellation_comes_seven_days_after_the_third_failure(self, _1, _2, _3, _4, db_session, solo_subscriber):
        from billing.dunning_engine import process_grace_period_expirations
        from dunning_model import DunningEpisode

        user, sub = solo_subscriber
        for n in range(3):
            process_webhook_event(db_session, "invoice.payment_failed", {"id": "in_1", "customer": CUSTOMER})
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.PAST_DUE

        episode = db_session.query(DunningEpisode).filter_by(subscription_id=sub.id).one()
        episode.last_failed_at = datetime.now(UTC) - timedelta(days=6, hours=23)
        db_session.flush()
        assert process_grace_period_expirations(db_session) == 0

        episode.last_failed_at = datetime.now(UTC) - timedelta(days=7, minutes=1)
        db_session.flush()
        assert process_grace_period_expirations(db_session) == 1
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.CANCELED


# ---------------------------------------------------------------------------
# Copy check: FAQ and dunning emails describe the same timing
# ---------------------------------------------------------------------------

_FORBIDDEN_TIMING = [
    re.compile(r"grace period", re.I),
    re.compile(r"avoid (service )?interruption", re.I),
    re.compile(r"will be suspended", re.I),
    re.compile(r"retained for 30 days", re.I),
]


def _faq_answer(question: str) -> str:
    text = PRICING_TS.read_text(encoding="utf-8")
    m = re.search(re.escape(question) + r"',\s*answer:\s*'((?:[^'\\]|\\.)*)'", text)
    assert m, f"FAQ question not found: {question}"
    return m.group(1).replace("\\'", "'")


def _captured_emails() -> dict[str, str]:
    import email_service

    sent: dict[str, str] = {}

    def capture(to_email, subject, html_body, plain_body):
        sent[subject] = f"{subject}\n{html_body}\n{plain_body}"
        return email_service.EmailResult(success=True, message="captured")

    with patch.object(email_service, "_send_dunning_email", side_effect=capture):
        email_service.send_dunning_first_failure("a@b.c", "$100.00", "Paciolus Solo (monthly)", "https://x/billing")
        email_service.send_dunning_second_failure("a@b.c", "$100.00", "https://x/billing")
        email_service.send_dunning_final_notice("a@b.c", "December 1, 2026", "https://x/billing")
        email_service.send_dunning_suspended("a@b.c", "https://x/pricing")
        email_service.send_dunning_recovered("a@b.c", "$100.00")
    assert len(sent) == 5
    return sent


class TestPaymentFailureCopy:
    def test_faq_says_paid_features_stay_on_while_the_card_is_retried(self):
        answer = _faq_answer("What happens if a payment fails?")
        assert re.search(r"paid features stay on", answer, re.I)
        assert re.search(r"retried", answer, re.I)
        assert re.search(r"canceled", answer, re.I)
        assert re.search(r"7 days after the (third|final) (failed )?(retry|attempt)", answer, re.I)
        assert re.search(r"continues on the Free plan", answer, re.I)
        assert re.search(r"remain readable", answer, re.I)
        assert not re.search(r"paid features pause", answer, re.I)
        for pattern in _FORBIDDEN_TIMING:
            assert not pattern.search(answer), pattern.pattern

    def test_trial_answer_does_not_promise_a_grace_period(self):
        answer = _faq_answer("What happens when my trial expires?")
        for pattern in _FORBIDDEN_TIMING:
            assert not pattern.search(answer), pattern.pattern

    def test_failure_emails_say_paid_features_stay_on(self):
        emails = _captured_emails()
        failure_emails = [body for subject, body in emails.items() if "received" not in subject.lower()]
        assert len(failure_emails) == 4
        for body in failure_emails:
            for pattern in _FORBIDDEN_TIMING:
                assert not pattern.search(body), (pattern.pattern, body[:120])
            assert re.search(r"remain readable", body, re.I), body[:120]
        first, second, final = failure_emails[0], failure_emails[1], failure_emails[2]
        for body in (first, second, final):
            assert re.search(r"paid features (stay on|are still on)", body, re.I), body[:120]
            assert not re.search(r"paused", body, re.I), body[:120]
        assert re.search(r"will be canceled on December 1, 2026", final)

    def test_recovered_email_says_the_subscription_is_up_to_date(self):
        emails = _captured_emails()
        (body,) = [b for s, b in emails.items() if "received" in s.lower()]
        assert re.search(r"subscription is up to date", body, re.I)


class TestCancellationBoundaryHolds:
    """PR #370 review: past_due keeps access, so it must not reopen a plan the dunning grace already ended."""

    def test_late_past_due_update_does_not_restore_a_canceled_plan(self, db_session, solo_subscriber):
        user, sub = solo_subscriber
        sub.status = SubscriptionStatus.CANCELED
        user.tier = UserTier.FREE
        db_session.flush()

        process_webhook_event(db_session, "customer.subscription.updated", _subscription_event("past_due"))

        db_session.refresh(user)
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.CANCELED
        assert user.tier == UserTier.FREE
        assert get_effective_entitlements(user, db_session) == get_entitlements(UserTier.FREE)

    def test_grace_expiry_cancels_at_stripe(self, db_session, solo_subscriber):
        from unittest.mock import MagicMock

        from billing import dunning_engine

        _user, sub = solo_subscriber
        fake = MagicMock()
        with (
            patch.object(dunning_engine, "STRIPE_CANCEL_ON_EXPIRY", True),
            patch("config.STRIPE_ENABLED", True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            dunning_engine._cancel_at_stripe(sub)
        fake.Subscription.cancel.assert_called_once_with(sub.stripe_subscription_id)

    def test_stripe_cancel_failure_does_not_raise(self, db_session, solo_subscriber):
        from unittest.mock import MagicMock

        from billing import dunning_engine

        _user, sub = solo_subscriber
        fake = MagicMock()
        fake.Subscription.cancel.side_effect = RuntimeError("stripe down")
        with (
            patch.object(dunning_engine, "STRIPE_CANCEL_ON_EXPIRY", True),
            patch("config.STRIPE_ENABLED", True),
            patch("billing.stripe_client.get_stripe", return_value=fake),
        ):
            dunning_engine._cancel_at_stripe(sub)  # logs, does not raise
