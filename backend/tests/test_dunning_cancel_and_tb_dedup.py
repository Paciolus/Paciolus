"""Dunning emails and upload deduplication.

When the dunning grace period ends, the plan is marked canceled only after Stripe
confirms the cancel. A failed cancel leaves everything as it was, so the next hourly run
retries; a payment that still arrives on a dunning-canceled plan raises an alert.

The trial balance duplicate-submission row is removed when the run fails, so a
retry of the same request runs instead of being answered 409.

Stripe is always mocked here; nothing calls Stripe.
"""

import io
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from billing import dunning_engine
from billing.webhook_handler import process_webhook_event
from dunning_model import DunningEpisode, DunningState
from models import User, UserTier
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

CUSTOMER = "cus_sprint970"
STRIPE_SUB = "sub_sprint970"


@pytest.fixture
def expired_episode(db_session):
    """A Solo subscriber whose third failure was eight days ago (grace expired)."""
    user = User(
        email="sprint970@test.com",
        name="Sprint 970",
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
        status=SubscriptionStatus.PAST_DUE,
        billing_interval=BillingInterval.MONTHLY,
        stripe_customer_id=CUSTOMER,
        stripe_subscription_id=STRIPE_SUB,
        seat_count=1,
        additional_seats=0,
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


def _stripe(fake: MagicMock):
    return (
        patch.object(dunning_engine, "STRIPE_CANCEL_ON_EXPIRY", True),
        patch("config.STRIPE_ENABLED", True),
        patch("billing.stripe_client.get_stripe", return_value=fake),
        patch("email_service.send_dunning_suspended"),
    )


def _run_expiry(db_session, fake: MagicMock) -> int:
    a, b, c, d = _stripe(fake)
    with a, b, c, d:
        return dunning_engine.process_grace_period_expirations(db_session)


class TestCancelOnlyAfterStripeConfirms:
    def test_confirmed_cancel_ends_the_plan(self, db_session, expired_episode):
        user, sub, episode = expired_episode
        fake = MagicMock()

        assert _run_expiry(db_session, fake) == 1

        fake.Subscription.cancel.assert_called_once_with(STRIPE_SUB)
        db_session.refresh(sub)
        db_session.refresh(user)
        db_session.refresh(episode)
        assert sub.status == SubscriptionStatus.CANCELED
        assert user.tier == UserTier.FREE
        assert episode.state == DunningState.CANCELED

    def test_failed_cancel_changes_nothing_and_the_next_run_retries(self, db_session, expired_episode):
        user, sub, episode = expired_episode
        fake = MagicMock()
        fake.Subscription.cancel.side_effect = RuntimeError("stripe down")
        fake.Subscription.retrieve.return_value = {"id": STRIPE_SUB, "status": "past_due"}

        with patch.object(dunning_engine, "report_billing_alert") as alert:
            assert _run_expiry(db_session, fake) == 0
        alert.assert_called_once()
        assert f"sub {sub.id}" in alert.call_args.args[0]

        db_session.refresh(sub)
        db_session.refresh(user)
        db_session.refresh(episode)
        assert sub.status == SubscriptionStatus.PAST_DUE
        assert user.tier == UserTier.SOLO
        assert episode.state == DunningState.THIRD_ATTEMPT_FAILED
        assert episode.resolution is None

        # Next hourly run: Stripe is back.
        fake.Subscription.cancel.side_effect = None
        assert _run_expiry(db_session, fake) == 1
        db_session.refresh(sub)
        db_session.refresh(user)
        assert sub.status == SubscriptionStatus.CANCELED
        assert user.tier == UserTier.FREE

    def test_already_canceled_at_stripe_counts_as_confirmed(self, db_session, expired_episode):
        _user, sub, _episode = expired_episode
        fake = MagicMock()
        fake.Subscription.cancel.side_effect = RuntimeError("already canceled")
        fake.Subscription.retrieve.return_value = {"id": STRIPE_SUB, "status": "canceled"}

        assert _run_expiry(db_session, fake) == 1
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.CANCELED

    def test_subscription_missing_at_stripe_counts_as_confirmed(self, db_session, expired_episode):
        _user, sub, _episode = expired_episode
        missing = RuntimeError("No such subscription")
        missing.code = "resource_missing"  # type: ignore[attr-defined]
        fake = MagicMock()
        fake.Subscription.cancel.side_effect = missing
        fake.Subscription.retrieve.side_effect = missing

        assert _run_expiry(db_session, fake) == 1
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.CANCELED

    def test_retrieve_failing_too_is_not_a_confirmation(self, db_session, expired_episode):
        _user, sub, _episode = expired_episode
        fake = MagicMock()
        fake.Subscription.cancel.side_effect = RuntimeError("timeout")
        fake.Subscription.retrieve.side_effect = RuntimeError("timeout")

        assert _run_expiry(db_session, fake) == 0
        db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.PAST_DUE


class TestPaymentAfterDunningCancel:
    def test_invoice_paid_on_a_dunning_canceled_plan_raises_an_alert(self, db_session, expired_episode):
        user, sub, _episode = expired_episode
        assert _run_expiry(db_session, MagicMock()) == 1

        with patch.object(dunning_engine, "report_billing_alert") as alert:
            process_webhook_event(db_session, "invoice.paid", {"id": "in_970", "customer": CUSTOMER})

        alert.assert_called_once()
        message = alert.call_args.args[0]
        assert "after the plan was canceled" in message and "in_970" in message
        # The cancellation boundary holds; a person decides refund or reinstatement.
        db_session.refresh(sub)
        db_session.refresh(user)
        assert sub.status == SubscriptionStatus.CANCELED
        assert user.tier == UserTier.FREE

    def test_any_payment_on_a_canceled_plan_is_an_alert_but_a_zero_invoice_is_not(self, db_session, expired_episode):
        _user, sub, episode = expired_episode
        db_session.delete(episode)
        sub.status = SubscriptionStatus.CANCELED
        db_session.flush()

        with patch.object(dunning_engine, "report_billing_alert") as alert:
            zero = {"id": "in_0", "customer": CUSTOMER, "amount_paid": 0}
            process_webhook_event(db_session, "invoice.paid", zero)
            alert.assert_not_called()
            process_webhook_event(db_session, "invoice.paid", {"id": "in_970b", "customer": CUSTOMER})
        alert.assert_called_once()

    def test_alert_goes_to_sentry(self):
        with patch("sentry_sdk.capture_message") as capture:
            dunning_engine.report_billing_alert("test alert")
        capture.assert_called_once_with("test alert", level="error")


# ---------------------------------------------------------------------------
# TB dedup row released on failure
# ---------------------------------------------------------------------------

CSV = b"""Account Name,Debit,Credit
Cash,4111.45,
Accounts Receivable,2891.33,
Revenue,,5215.11
Rent Expense,1234.55,
Retained Earnings,,3022.22
"""


@pytest.fixture
def tb_user(db_session):
    from auth import require_current_user, require_verified_user
    from database import get_db
    from main import app

    u = User(
        email="sprint970_dedup@example.com",
        name="Dedup 970",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.PROFESSIONAL,
        is_active=True,
        is_verified=True,
    )
    db_session.add(u)
    db_session.flush()
    app.dependency_overrides[require_current_user] = lambda: u
    app.dependency_overrides[require_verified_user] = lambda: u
    app.dependency_overrides[get_db] = lambda: db_session
    yield u
    app.dependency_overrides.clear()


async def _post(client: httpx.AsyncClient) -> httpx.Response:
    return await client.post(
        "/audit/trial-balance",
        files={"file": ("tb.csv", io.BytesIO(CSV), "text/csv")},
        data={"materiality_threshold": "0"},
    )


@pytest.mark.usefixtures("bypass_csrf", "tb_user")
class TestDedupReleasedOnFailure:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("error", [ValueError("bad file"), RuntimeError("engine crashed")], ids=["400", "500"])
    async def test_retry_after_a_failed_run_is_not_a_duplicate(self, error):
        from main import app

        with patch("routes.audit_pipeline.audit_trial_balance_streaming", side_effect=error):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
            ) as client:
                failed = await _post(client)
        assert failed.status_code in (400, 500)

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            retry = await _post(client)
            assert retry.status_code == 200, retry.text
            # A successful run still holds the key: the identical request is a duplicate.
            again = await _post(client)
        assert again.status_code == 409


class TestDedupReleaseOwnsItsRow:
    """A failed run must not release a later force_resubmit run's row."""

    KEY = "970:0:abcdef0123456789:trial_balance"

    def _reserve(self, db_session, created_at):
        from sqlalchemy import text

        db_session.execute(text("DELETE FROM upload_dedup WHERE dedup_key = :key"), {"key": self.KEY})
        db_session.execute(
            text("INSERT INTO upload_dedup (dedup_key, created_at, expires_at) VALUES (:key, :now, :exp)"),
            {"key": self.KEY, "now": created_at, "exp": created_at + timedelta(minutes=5)},
        )
        db_session.commit()

    @staticmethod
    def _scope(db_session):
        """The release takes a session factory (it runs in the thread pool)."""
        from contextlib import nullcontext

        return lambda: nullcontext(db_session)

    def _held(self, db_session) -> bool:
        from sqlalchemy import text

        row = db_session.execute(text("SELECT 1 FROM upload_dedup WHERE dedup_key = :key"), {"key": self.KEY})
        return row.first() is not None

    def test_a_later_reservation_survives_the_earlier_runs_failure(self, db_session):
        from routes.audit_pipeline import _release_dedup_key

        first_run = datetime.now(UTC)
        second_run = first_run + timedelta(seconds=2)
        self._reserve(db_session, second_run)  # force_resubmit replaced the first run's row

        _release_dedup_key(self._scope(db_session), self.KEY, reserved_at=first_run)
        assert self._held(db_session)

    def test_the_failed_runs_own_reservation_is_released(self, db_session):
        from routes.audit_pipeline import _release_dedup_key

        run = datetime.now(UTC)
        self._reserve(db_session, run)

        _release_dedup_key(self._scope(db_session), self.KEY, reserved_at=run)
        assert not self._held(db_session)
