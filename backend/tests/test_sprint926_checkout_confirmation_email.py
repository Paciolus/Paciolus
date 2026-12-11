"""Sprint 926 (launch review QP-9): the post-checkout confirmation email.

After ``checkout.session.completed`` the buyer gets one email with the plan, price, trial end and
first charge date (or the next charge), renewal, how to cancel and the 30-day money-back
guarantee as the Terms state it. At most one per subscription: Stripe retries, duplicate
deliveries and failed-then-retried events never send a second one, and nothing is sent when the
webhook's transaction does not commit.

The email provider is mocked throughout; nothing is sent.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from billing.webhook_service import handle_stripe_webhook
from email_service import SUBSCRIPTION_REFUND_LINE, EmailResult, send_subscription_confirmation_email
from subscription_model import ProcessedWebhookEvent

REPO = Path(__file__).resolve().parents[2]
TRIAL_END = int(datetime(2026, 12, 16, 15, 0, tzinfo=UTC).timestamp())
PERIOD_END = int(datetime(2027, 1, 9, 15, 0, tzinfo=UTC).timestamp())


def _subscription(
    sub_id: str, status: str = "trialing", *, discounts: list | None = None, interval: str = "month"
) -> dict:
    amount = 10000 if interval == "month" else 100000
    return {
        "id": sub_id,
        "object": "subscription",
        "status": status,
        "customer": "cus_926",
        "trial_end": TRIAL_END if status == "trialing" else None,
        "cancel_at_period_end": False,
        "discounts": discounts or [],
        "items": {
            "data": [
                {
                    "id": "si_926",
                    "quantity": 1,
                    "current_period_start": TRIAL_END - 7 * 86400,
                    "current_period_end": TRIAL_END if status == "trialing" else PERIOD_END,
                    "price": {
                        "id": "price_solo_v3",
                        "unit_amount": amount,
                        "currency": "usd",
                        "recurring": {"interval": interval},
                    },
                    "plan": {"interval": interval},
                }
            ]
        },
    }


def _event(event_id: str, user_id: int, sub_id: str) -> dict:
    return {
        "id": event_id,
        "type": "checkout.session.completed",
        "created": 1765000000,
        "data": {
            "object": {
                "id": f"cs_{event_id}",
                "customer": "cus_926",
                "subscription": sub_id,
                "metadata": {"paciolus_user_id": str(user_id)},
            }
        },
    }


@pytest.fixture
def stripe_env():
    """A fake Stripe whose ``construct_event`` returns ``stripe_env.event`` and whose subscription is
    ``stripe_env.subscription``; the email sender is a mock."""
    fake = MagicMock()
    fake.error.SignatureVerificationError = type("SignatureVerificationError", (Exception,), {})
    state = MagicMock()
    fake.Webhook.construct_event.side_effect = lambda *_a, **_k: state.event
    fake.Subscription.retrieve.side_effect = lambda *_a, **_k: state.subscription
    sent = MagicMock(return_value=EmailResult(success=True, message="mock"))
    state.sent = sent
    with (
        patch("billing.stripe_client.get_stripe", return_value=fake),
        patch("billing.subscription_manager.get_stripe", return_value=fake),
        patch("config.STRIPE_WEBHOOK_SECRET", "FAKE_WEBHOOK_SECRET_FOR_TESTING"),
        patch("config.FRONTEND_URL", "https://paciolus.test"),
        patch("billing.webhook_handler._resolve_tier_from_price", return_value="solo"),
        patch("email_service.send_subscription_confirmation_email", sent),
    ):
        yield state


def _deliver(db_session, state, event: dict, subscription: dict):
    state.event = event
    state.subscription = subscription

    @contextmanager
    def scope():
        yield db_session

    return handle_stripe_webhook(b"{}", "t=1,v1=sig", scope)


class TestOneEmailPerSubscription:
    def test_trial_checkout_sends_one_email_with_the_details(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_trial@example.com")
        outcome = _deliver(
            db_session, stripe_env, _event("evt_926_a", user.id, "sub_926_a"), _subscription("sub_926_a")
        )
        assert outcome.status_code == 200
        stripe_env.sent.assert_called_once()
        kwargs = stripe_env.sent.call_args.kwargs
        assert kwargs["to_email"] == "qp9_trial@example.com"
        assert kwargs["plan_name"] == "Paciolus Solo"
        assert kwargs["price"] == "$100.00"
        assert kwargs["interval_word"] == "month"
        assert kwargs["trial_end"] == "December 16, 2026"
        assert kwargs["renewal_date"] is None
        assert kwargs["discounted"] is False
        assert kwargs["billing_url"] == "https://paciolus.test/settings/billing"
        assert kwargs["terms_url"] == "https://paciolus.test/terms#section-8"
        assert db_session.get(ProcessedWebhookEvent, "confirmation-email:sub_926_a") is not None

    def test_a_redelivered_event_sends_nothing(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_dup@example.com")
        event = _event("evt_926_b", user.id, "sub_926_b")
        _deliver(db_session, stripe_env, event, _subscription("sub_926_b"))
        _deliver(db_session, stripe_env, event, _subscription("sub_926_b"))
        assert stripe_env.sent.call_count == 1

    def test_a_second_event_for_the_same_subscription_sends_nothing(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_replay@example.com")
        _deliver(db_session, stripe_env, _event("evt_926_c1", user.id, "sub_926_c"), _subscription("sub_926_c"))
        _deliver(db_session, stripe_env, _event("evt_926_c2", user.id, "sub_926_c"), _subscription("sub_926_c"))
        assert stripe_env.sent.call_count == 1

    def test_a_failed_event_sends_nothing_and_its_retry_sends_once(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_retry@example.com")
        db_session.commit()  # the failed event's rollback must not take the user with it
        event = _event("evt_926_d", user.id, "sub_926_d")
        with patch("billing.analytics.record_billing_event", side_effect=RuntimeError("db down")):
            failed = _deliver(db_session, stripe_env, event, _subscription("sub_926_d"))
        assert failed.status_code == 500
        stripe_env.sent.assert_not_called()
        assert db_session.get(ProcessedWebhookEvent, "confirmation-email:sub_926_d") is None

        retried = _deliver(db_session, stripe_env, event, _subscription("sub_926_d"))
        assert retried.status_code == 200
        assert stripe_env.sent.call_count == 1

    def test_nothing_is_sent_when_the_commit_fails(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_commit@example.com")
        with patch.object(db_session, "commit", side_effect=RuntimeError("commit failed")):
            outcome = _deliver(
                db_session, stripe_env, _event("evt_926_e", user.id, "sub_926_e"), _subscription("sub_926_e")
            )
        assert outcome.status_code == 500
        stripe_env.sent.assert_not_called()

    def test_a_paid_checkout_without_trial_names_the_next_charge_and_the_promo(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_paid@example.com")
        sub = _subscription("sub_926_f", status="active", discounts=["di_monthly20"])
        _deliver(db_session, stripe_env, _event("evt_926_f", user.id, "sub_926_f"), sub)
        kwargs = stripe_env.sent.call_args.kwargs
        assert kwargs["trial_end"] is None
        assert kwargs["renewal_date"] == "January 9, 2027"
        assert kwargs["discounted"] is True

    def test_annual_plan(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_annual@example.com")
        _deliver(
            db_session,
            stripe_env,
            _event("evt_926_g", user.id, "sub_926_g"),
            _subscription("sub_926_g", interval="year"),
        )
        kwargs = stripe_env.sent.call_args.kwargs
        assert (kwargs["price"], kwargs["interval_word"]) == ("$1,000.00", "year")

    def test_an_evening_checkout_names_the_date_the_buyer_saw(self, db_session, make_user, stripe_env):
        """Sandbox 2026-12-08 20:17 ET: Stripe Checkout said the trial ends December 15; the trial end
        is 01:17 UTC on December 16. The email must not name the later (UTC) date."""
        user = make_user(email="qp9_evening@example.com")
        sub = _subscription("sub_926_j")
        sub["trial_end"] = int(datetime(2026, 12, 16, 1, 17, tzinfo=UTC).timestamp())
        _deliver(db_session, stripe_env, _event("evt_926_j", user.id, "sub_926_j"), sub)
        assert stripe_env.sent.call_args.kwargs["trial_end"] == "December 15, 2026"

    def test_an_incomplete_subscription_gets_no_email(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_incomplete@example.com")
        _deliver(
            db_session,
            stripe_env,
            _event("evt_926_h", user.id, "sub_926_h"),
            _subscription("sub_926_h", status="incomplete"),
        )
        stripe_env.sent.assert_not_called()

    def test_an_email_failure_does_not_fail_the_webhook(self, db_session, make_user, stripe_env):
        user = make_user(email="qp9_fail@example.com")
        stripe_env.sent.return_value = EmailResult(success=False, message="Failed (status 500)")
        outcome = _deliver(
            db_session, stripe_env, _event("evt_926_i", user.id, "sub_926_i"), _subscription("sub_926_i")
        )
        assert outcome.status_code == 200
        assert db_session.get(ProcessedWebhookEvent, "confirmation-email:sub_926_i") is not None


class TestWording:
    """The email says only what the Terms and the checkout page say."""

    def _render(self, **overrides):
        args = dict(
            to_email="buyer@example.com",
            plan_name="Paciolus Solo",
            price="$100.00",
            interval_word="month",
            discounted=False,
            trial_end="December 16, 2026",
            renewal_date=None,
            billing_url="https://paciolus.test/settings/billing",
            terms_url="https://paciolus.test/terms#section-8",
        )
        args.update(overrides)
        with patch("email_service._send_dunning_email", return_value=EmailResult(success=True, message="x")) as send:
            send_subscription_confirmation_email(**args)
        _to, subject, html, plain = send.call_args.args
        return subject, html, plain

    def test_trial_email(self):
        subject, html, plain = self._render()
        assert subject == "Your Paciolus Solo subscription is confirmed"
        for text in (plain, html):
            assert "Paciolus Solo, billed monthly" in text
            assert "$100.00 per month" in text
            assert "ends December 16, 2026 — you won't be charged before then" in text
            assert "$100.00 on December 16, 2026" in text
            assert "renews automatically every month until you cancel" in text
            assert "You can cancel at any time in Settings → Billing." in text
            assert "Cancel before December 16, 2026 and you won't be charged." in text
            assert SUBSCRIPTION_REFUND_LINE in text
        assert "https://paciolus.test/settings/billing" in plain

    def test_paid_email_with_promo(self):
        _s, _h, plain = self._render(trial_end=None, renewal_date="January 9, 2027", discounted=True)
        assert "First charge: $100.00 less your promo discount, at checkout" in plain
        # Codex #416: the promo can still apply at the next charge; never state the list price as fact.
        assert "Next charge: $100.00 less your promo discount while it applies, on January 9, 2027" in plain
        assert "Cancel before" not in plain

    def test_paid_email_without_promo_states_the_price(self):
        _s, html, plain = self._render(trial_end=None, renewal_date="January 9, 2027")
        assert "First charge: $100.00, at checkout" in plain
        assert "Next charge: $100.00 on January 9, 2027" in plain
        assert "promo" not in plain and "promo" not in html

    def test_refund_line_matches_the_checkout_page_and_the_terms(self):
        """Pin the guarantee to the live wording: the checkout page's disclosure and Terms §8.3."""
        checkout = (REPO / "frontend/src/app/(auth)/checkout/page.tsx").read_text(encoding="utf-8")
        flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\{' '\}", " ", checkout))
        assert (
            "First-time paid subscribers are covered by a 30-day money-back guarantee — email support@paciolus.com"
            in flat
        )
        terms = (REPO / "frontend/src/app/(marketing)/terms/page.tsx").read_text(encoding="utf-8")
        assert "30-day money-back guarantee for first-time paid subscribers" in terms
        assert "Subscriptions auto-renew unless cancelled" in terms
        assert "You may cancel at any time with no penalty" in terms
        assert SUBSCRIPTION_REFUND_LINE == (
            "First-time paid subscribers are covered by a 30-day money-back guarantee — email support@paciolus.com."
        )

    def test_no_new_promises(self):
        _s, html, plain = self._render()
        for phrase in (
            "prorat",
            "partial refund",
            "guaranteed uptime",
            "no questions asked",
            "instant refund",
            "full refund",
        ):
            assert phrase not in plain.lower()
            assert phrase not in html.lower()
