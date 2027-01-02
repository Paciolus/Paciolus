"""Stripe events in any order, and plans that end: who keeps access and who is still billed.

Stripe does not promise the order events arrive in. A customer who has paid must keep the plan
whichever event comes first, and a plan that ends here must end at Stripe too.
"""

from datetime import UTC, datetime, timedelta
from itertools import permutations
from unittest.mock import MagicMock, patch

import pytest

from billing import dunning_engine
from billing.webhook_handler import process_webhook_event
from dunning_model import DunningEpisode, DunningState
from models import UserTier
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

CUSTOMER = "cus_event_order"
SUB = "sub_event_order"


@pytest.fixture
def customer(db_session, make_user):
    user = make_user(email="event-order@example.com", tier=UserTier.SOLO)
    sub = Subscription(
        user_id=user.id,
        tier="solo",
        status=SubscriptionStatus.PAST_DUE,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id=CUSTOMER,
        stripe_subscription_id=SUB,
    )
    db_session.add(sub)
    db_session.flush()
    episode = DunningEpisode(
        subscription_id=sub.id,
        state=DunningState.THIRD_ATTEMPT_FAILED,
        failure_count=3,
        first_failed_at=datetime.now(UTC) - timedelta(days=20),
        last_failed_at=datetime.now(UTC) - timedelta(days=8),
    )
    db_session.add(episode)
    db_session.flush()
    return user, sub, episode


@pytest.fixture
def stripe():
    """Stripe as the code sees it, with every subscription past due until a test says otherwise."""
    fake = MagicMock()
    fake.Subscription.retrieve.side_effect = lambda sub_id: {"id": sub_id, "status": "past_due"}
    fake.checkout.Session.list.return_value = {"data": []}
    with (
        patch.object(dunning_engine, "STRIPE_CANCEL_ON_EXPIRY", True),
        patch("config.STRIPE_ENABLED", True),
        patch("billing.stripe_client.get_stripe", return_value=fake),
        patch("billing.webhook_handler._resolve_tier_from_price", return_value="solo"),
        patch("email_service.send_dunning_suspended"),
        patch("email_service.send_dunning_recovered"),
        patch("email_service.send_dunning_final_notice"),
        patch("email_service.send_dunning_first_failure"),
    ):
        yield fake


def _subscription(status: str, sub_id: str = SUB, **extra) -> dict:
    return {
        "id": sub_id,
        "customer": CUSTOMER,
        "status": status,
        "metadata": {},
        "items": {"data": [{"price": {"id": "price_solo", "recurring": {"interval": "month"}}, "quantity": 1}]},
        **extra,
    }


def _invoice(sub_id: str = SUB) -> dict:
    return {
        "id": "in_1",
        "customer": CUSTOMER,
        "amount_paid": 10000,
        "currency": "usd",
        "parent": {"subscription_details": {"subscription": sub_id}},
    }


RECOVERY = {
    "invoice.paid": _invoice(),
    "invoice.payment_succeeded": _invoice(),
    "customer.subscription.updated": _subscription("active"),
}


@pytest.mark.parametrize("order", list(permutations(RECOVERY)))
def test_a_customer_who_pays_keeps_the_plan_in_every_event_order(db_session, customer, stripe, order):
    user, sub, episode = customer
    for event in order:
        process_webhook_event(db_session, event, RECOVERY[event])
    assert episode.state == DunningState.RESOLVED

    assert dunning_engine.process_grace_period_expirations(db_session) == 0
    stripe.Subscription.cancel.assert_not_called()
    assert (sub.status, user.tier) == (SubscriptionStatus.ACTIVE, UserTier.SOLO)


def test_a_plan_stripe_says_is_paid_is_not_canceled_when_no_event_arrived(db_session, customer, stripe):
    user, sub, episode = customer
    stripe.Subscription.retrieve.side_effect = lambda sub_id: {"id": sub_id, "status": "active"}
    assert dunning_engine.process_grace_period_expirations(db_session) == 0
    stripe.Subscription.cancel.assert_not_called()
    assert (sub.status, user.tier, episode.state) == (
        SubscriptionStatus.ACTIVE,
        UserTier.SOLO,
        DunningState.RESOLVED,
    )


def test_old_failed_payments_do_not_cancel_a_new_subscription(db_session, customer, stripe):
    user, sub, _episode = customer
    process_webhook_event(db_session, "customer.subscription.deleted", _subscription("canceled"))
    process_webhook_event(db_session, "customer.subscription.created", _subscription("active", "sub_2"))
    assert sub.stripe_subscription_id == "sub_2"
    sub.status = SubscriptionStatus.PAST_DUE  # even if the new one is late with a payment of its own
    db_session.flush()

    assert dunning_engine.process_grace_period_expirations(db_session) == 0
    stripe.Subscription.cancel.assert_not_called()
    assert user.tier == UserTier.SOLO


def test_a_later_retry_does_not_move_the_cancellation_date(db_session, customer, stripe):
    _user, sub, episode = customer
    third_failure = episode.last_failed_at
    dunning_engine.handle_payment_failed(db_session, sub)
    assert episode.failure_count == 4
    assert episode.last_failed_at == third_failure


def _dispute(status: str) -> dict:
    return {"id": "dp_1", "customer": CUSTOMER, "status": status, "reason": "fraudulent"}


def test_a_lost_dispute_cancels_at_stripe(db_session, customer, stripe):
    user, sub, episode = customer
    process_webhook_event(db_session, "charge.dispute.closed", _dispute("lost"))
    stripe.Subscription.cancel.assert_called_once_with(SUB)
    assert (sub.status, user.tier, episode.state) == (
        SubscriptionStatus.CANCELED,
        UserTier.FREE,
        DunningState.CANCELED,
    )


def test_a_lost_dispute_is_retried_when_stripe_cannot_cancel(db_session, customer, stripe):
    _user, sub, _episode = customer
    stripe.Subscription.cancel.side_effect = RuntimeError("stripe down")
    with pytest.raises(RuntimeError):
        process_webhook_event(db_session, "charge.dispute.closed", _dispute("lost"))
    assert sub.status == SubscriptionStatus.PAST_DUE


def test_an_open_dispute_keeps_the_plan_suspended_until_it_is_won(db_session, customer, stripe):
    user, sub, _episode = customer
    process_webhook_event(db_session, "charge.dispute.created", _dispute("needs_response"))
    update = _subscription("active", cancel_at_period_end=True)
    process_webhook_event(db_session, "customer.subscription.updated", update)
    assert (sub.status, user.tier, sub.cancel_at_period_end) == (SubscriptionStatus.PAUSED, UserTier.FREE, True)

    process_webhook_event(db_session, "charge.dispute.closed", _dispute("won"))
    assert (sub.status, user.tier) == (SubscriptionStatus.ACTIVE, UserTier.SOLO)


def test_winning_a_dispute_does_not_bring_back_a_plan_that_ended(db_session, customer, stripe):
    user, sub, _episode = customer
    process_webhook_event(db_session, "customer.subscription.deleted", _subscription("canceled"))
    process_webhook_event(db_session, "charge.dispute.created", _dispute("needs_response"))
    process_webhook_event(db_session, "charge.dispute.closed", _dispute("won"))
    assert (sub.status, user.tier) == (SubscriptionStatus.CANCELED, UserTier.FREE)


def test_a_late_created_event_does_not_take_back_access(db_session, customer, stripe):
    user, sub, _episode = customer
    sub.status = SubscriptionStatus.ACTIVE
    db_session.flush()
    process_webhook_event(db_session, "customer.subscription.created", _subscription("incomplete"))
    assert (sub.status, user.tier) == (SubscriptionStatus.ACTIVE, UserTier.SOLO)


def test_a_late_failure_does_not_reopen_a_canceled_plan(db_session, customer, stripe):
    _user, sub, _episode = customer
    sub.status = SubscriptionStatus.CANCELED
    db_session.flush()
    process_webhook_event(db_session, "invoice.payment_failed", _invoice())
    assert sub.status == SubscriptionStatus.CANCELED


def test_a_returning_customers_first_payment_is_not_reported_as_a_mistake(db_session, customer, stripe):
    _user, sub, _episode = customer
    sub.status = SubscriptionStatus.CANCELED
    db_session.flush()
    with patch.object(dunning_engine, "report_billing_alert") as alert:
        process_webhook_event(db_session, "invoice.paid", _invoice("sub_2"))
        alert.assert_not_called()
        process_webhook_event(db_session, "invoice.paid", _invoice())
        alert.assert_called_once()


class TestDeletingAnAccount:
    def test_a_plan_canceled_only_here_is_canceled_at_stripe(self, db_session, customer, stripe):
        from services.account_erasure import _cancel_stripe

        user, sub, _episode = customer
        sub.status = SubscriptionStatus.CANCELED
        db_session.flush()
        _cancel_stripe(db_session, user.id)
        stripe.Subscription.cancel.assert_called_once_with(SUB)

    def test_a_plan_already_canceled_at_stripe_is_left_alone(self, db_session, customer, stripe):
        from services.account_erasure import _cancel_stripe

        user, sub, _episode = customer
        sub.status = SubscriptionStatus.CANCELED
        db_session.flush()
        stripe.Subscription.retrieve.side_effect = lambda sub_id: {"id": sub_id, "status": "canceled"}
        _cancel_stripe(db_session, user.id)
        stripe.Subscription.cancel.assert_not_called()

    def test_an_open_checkout_is_closed(self, db_session, customer, stripe):
        from services.account_erasure import _cancel_stripe

        user, _sub, _episode = customer
        stripe.checkout.Session.list.return_value = {"data": [{"id": "cs_open"}]}
        _cancel_stripe(db_session, user.id)
        stripe.checkout.Session.expire.assert_called_once_with("cs_open")

    def test_an_account_with_an_open_checkout_is_deleted(self, db_session, make_user, stripe):
        from models import User
        from services.account_erasure import erase_account
        from subscription_model import CheckoutAttempt, CheckoutAttemptStatus

        user = make_user(email="open-checkout@example.com")
        user_id = user.id
        db_session.add(
            CheckoutAttempt(
                user_id=user_id,
                status=CheckoutAttemptStatus.OPEN.value,
                stripe_customer_id=CUSTOMER,
                stripe_checkout_session_id="cs_open",
                tier="solo",
                billing_interval="monthly",
            )
        )
        db_session.flush()
        stripe.checkout.Session.list.return_value = {"data": [{"id": "cs_open"}]}
        with db_session.no_autoflush:  # the app's sessions do not autoflush
            erase_account(db_session, user)
        stripe.checkout.Session.expire.assert_called_once_with("cs_open")
        assert db_session.query(User).filter(User.id == user_id).first() is None


def test_the_trial_ending_email_states_the_amount_and_date(db_session, customer, stripe):
    from email_service import EmailResult

    ends = int(datetime(2027, 3, 5, 20, tzinfo=UTC).timestamp())
    price = {"id": "price_solo", "unit_amount": 10000, "currency": "usd", "recurring": {"interval": "month"}}
    event = _subscription("trialing", trial_end=ends) | {"items": {"data": [{"price": price, "quantity": 1}]}}
    sent: list[tuple] = []
    with (
        patch("billing.webhook_handler._find_base_plan_item", side_effect=lambda items: items[0]),
        patch("billing.webhook_handler._portal_url_for_user", return_value="https://billing.example/portal"),
        patch(
            "email_service._send_dunning_email",
            side_effect=lambda *args: sent.append(args) or EmailResult(success=True, message="sent"),
        ),
    ):
        process_webhook_event(db_session, "customer.subscription.trial_will_end", event)
    plain = sent[0][3]
    assert "The first charge is $100.00 on March 5, 2027, then every month until you cancel." in plain
    assert "change plans" not in sent[0][2]


def test_a_signed_event_that_cannot_be_applied_is_logged_as_an_error(caplog):
    """Only errors reach Sentry, and a customer may have paid."""
    from contextlib import contextmanager

    from billing.webhook_service import handle_stripe_webhook

    fake = MagicMock()
    fake.Webhook.construct_event.return_value = {"id": None, "type": "invoice.paid", "data": {"object": {}}}

    @contextmanager
    def scope():
        session = MagicMock()
        session.info = {}
        yield session

    with (
        patch("billing.stripe_client.get_stripe", return_value=fake),
        patch("billing.webhook_handler.process_webhook_event", side_effect=ValueError("bad data")),
        caplog.at_level("ERROR"),
    ):
        assert handle_stripe_webhook(b"{}", "sig", scope).status_code == 400
    assert any(r.levelname == "ERROR" and "Webhook data error" in r.getMessage() for r in caplog.records)
