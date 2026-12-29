"""What billing sends to Stripe, and what it reads back, through the real SDK (Sprint 1137).

Pre-launch order 51 moved stripe-python 16.0.1 to 17.2.0. The other billing tests replace the
``stripe`` module, so they cannot see an SDK change what goes over the wire. These run the real
billing functions through the real SDK with only its HTTP client replaced, and compare each
request (method, path, form fields, idempotency key) with the one recorded on 16.0.1. The
expected values were recorded on 16.0.1 and must not be edited to suit a newer SDK without a
review: they are amounts, quantities, proration and cancellation.

No request leaves the process and no real key is used.
"""

import hashlib
import hmac
import json
import time
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import pytest
import stripe

from billing.stripe_client import STRIPE_API_VERSION
from models import UserTier
from subscription_model import BillingInterval, Subscription, SubscriptionStatus

WEBHOOK_SECRET = "not_a_real_webhook_secret"
NOW = int(time.time())  # relative, never a hardcoded date
PERIOD_START = NOW - 86_400
PERIOD_END = PERIOD_START + 30 * 86_400

PRO_MONTHLY, PRO_ANNUAL = "price_pro_month", "price_pro_year"
SEAT_MONTHLY, SEAT_ANNUAL = "price_seat_month", "price_seat_year"


def _item(item_id: str, price_id: str, unit_amount: int, quantity: int, interval: str = "month") -> dict:
    return {
        "id": item_id,
        "object": "subscription_item",
        "quantity": quantity,
        "current_period_start": PERIOD_START,
        "current_period_end": PERIOD_END,
        "price": {
            "id": price_id,
            "object": "price",
            "currency": "usd",
            "unit_amount": unit_amount,
            "unit_amount_decimal": str(unit_amount),
            "recurring": {"interval": interval, "interval_count": 1, "usage_type": "licensed"},
        },
        "plan": {"id": price_id, "object": "plan", "interval": interval, "amount": unit_amount},
    }


def _subscription(*items: dict, **overrides) -> dict:
    return {
        "id": "sub_wire",
        "object": "subscription",
        "status": "active",
        "customer": "cus_wire",
        "cancel_at_period_end": False,
        "collection_details": None,  # new on the object in 2026-12-16.endive
        "discounts": [],
        "metadata": {},
        "items": {"object": "list", "data": list(items), "has_more": False, "url": "/v1/subscription_items"},
        **overrides,
    }


BASE = _item("si_base", PRO_MONTHLY, 50_000, 1)
SEATS = _item("si_seat", SEAT_MONTHLY, 6_500, 3)


class _RecordingClient(stripe.HTTPClient):
    """Stands in for the network: records each request and answers from ``answers``."""

    name = "recording"

    def __init__(self) -> None:
        super().__init__()
        self.answers: dict[tuple[str, str], tuple[int, dict]] = {}
        self.requests: list[dict] = []

    def request(self, method, url, headers, post_data=None):
        parts = urlsplit(url)
        self.requests.append(
            {
                "method": method,
                "path": parts.path,
                "form": dict(parse_qsl(post_data or parts.query, keep_blank_values=True)),
                "idempotency_key": headers.get("Idempotency-Key"),
                "version": headers.get("Stripe-Version"),
            }
        )
        status, body = self.answers[(method, parts.path)]
        return json.dumps(body), status, {"Request-Id": "req_wire"}

    def close(self):
        pass

    @property
    def last(self) -> tuple[str, str, dict]:
        r = self.requests[-1]
        return r["method"], r["path"], r["form"]


@contextmanager
def _price_config():
    with (
        patch(
            "billing.price_config._load_stripe_price_ids",
            return_value={"professional": {"monthly": PRO_MONTHLY, "annual": PRO_ANNUAL}},
        ),
        patch(
            "billing.price_config._load_pro_seat_price_ids",
            return_value={"monthly": SEAT_MONTHLY, "annual": SEAT_ANNUAL},
        ),
        patch("billing.price_config._load_ent_seat_price_ids", return_value={"monthly": "", "annual": ""}),
    ):
        yield


@pytest.fixture
def wire(monkeypatch):
    client = _RecordingClient()
    monkeypatch.setattr("config.STRIPE_ENABLED", True)
    monkeypatch.setattr("config.STRIPE_SECRET_KEY", "not_a_real_key")
    monkeypatch.setattr("config.FRONTEND_URL", "https://app.example")
    monkeypatch.setattr("billing.stripe_client._stripe_module", None)
    # Put back whatever get_stripe() sets on the process-wide module.
    monkeypatch.setattr(stripe, "api_key", None)
    monkeypatch.setattr(stripe, "api_version", "set by get_stripe")
    monkeypatch.setattr(stripe, "default_http_client", client)
    with _price_config():
        yield client
    assert {r["version"] for r in client.requests} == {STRIPE_API_VERSION}


@pytest.fixture
def subscriber(db_session, make_user):
    user = make_user(email="wire@example.com", tier=UserTier.PROFESSIONAL)
    sub = Subscription(
        user_id=user.id,
        tier="professional",
        status=SubscriptionStatus.ACTIVE,
        billing_interval=BillingInterval.MONTHLY,
        seat_count=7,
        additional_seats=3,
        stripe_customer_id="cus_wire",
        stripe_subscription_id="sub_wire",
    )
    db_session.add(sub)
    db_session.flush()
    return user, sub


SUB_PATH = "/v1/subscriptions/sub_wire"


class TestRequestsAsRecorded:
    def test_checkout_with_trial_coupon_and_seats(self, wire):
        from billing.checkout import CHECKOUT_TERMS_MESSAGE, open_checkout_session

        wire.answers[("post", "/v1/checkout/sessions")] = (
            200,
            {"id": "cs_wire", "object": "checkout.session", "url": "https://checkout.example/x"},
        )
        ref = open_checkout_session(
            customer_id="cus_wire",
            plan_price_id=PRO_MONTHLY,
            user_id=7,
            trial_period_days=7,
            stripe_coupon_id="COUPON20",
            seat_price_id=SEAT_MONTHLY,
            additional_seats=3,
            idempotency_key="checkout-attempt-9",
            checkout_attempt_id=9,
            expires_at=PERIOD_END,
            promo_code="monthly20",
        )

        assert ref == ("cs_wire", "https://checkout.example/x")
        assert wire.requests[-1]["idempotency_key"] == "checkout-attempt-9"
        assert wire.last == (
            "post",
            "/v1/checkout/sessions",
            {
                "customer": "cus_wire",
                "allowed_payment_method_types[0]": "card",
                "line_items[0][price]": PRO_MONTHLY,
                "line_items[0][quantity]": "1",
                "line_items[1][price]": SEAT_MONTHLY,
                "line_items[1][quantity]": "3",
                "mode": "subscription",
                "success_url": "https://app.example/checkout/success",
                "cancel_url": "https://app.example/pricing",
                "metadata[paciolus_user_id]": "7",
                "metadata[paciolus_checkout_attempt_id]": "9",
                "subscription_data[metadata][paciolus_user_id]": "7",
                "subscription_data[metadata][paciolus_additional_seats]": "3",
                "subscription_data[metadata][paciolus_promo_code]": "MONTHLY20",
                "subscription_data[metadata][paciolus_checkout_attempt_id]": "9",
                "subscription_data[trial_period_days]": "7",
                "custom_text[submit][message]": CHECKOUT_TERMS_MESSAGE,
                "client_reference_id": "9",
                "expires_at": str(PERIOD_END),
                "discounts[0][coupon]": "COUPON20",
            },
        )

    def test_plan_change_prorates_and_swaps_both_prices(self, wire, db_session, subscriber):
        from billing.checkout_orchestrator import change_plan

        user, _ = subscriber
        wire.answers[("get", SUB_PATH)] = (200, _subscription(BASE, SEATS))
        wire.answers[("post", SUB_PATH)] = (
            200,
            _subscription(
                _item("si_base", PRO_ANNUAL, 500_000, 1, "year"), _item("si_seat", SEAT_ANNUAL, 65_000, 3, "year")
            ),
        )

        # Launch sells Solo only; the seat item needs a plan with seats, so open the sales gate here.
        with patch("billing.price_config.is_self_serve_purchasable", return_value=True):
            synced = change_plan(db_session, user.id, "professional", "annual")

        assert wire.last == (
            "post",
            SUB_PATH,
            {
                "items[0][id]": "si_base",
                "items[0][price]": PRO_ANNUAL,
                "items[1][id]": "si_seat",
                "items[1][price]": SEAT_ANNUAL,
                "proration_behavior": "create_prorations",
            },
        )
        assert synced.billing_interval == BillingInterval.ANNUAL
        assert synced.additional_seats == 3
        assert synced.status == SubscriptionStatus.ACTIVE

    def test_cancel_at_period_end_and_reactivate(self, wire, db_session, subscriber):
        from billing.subscription_manager import cancel_subscription, reactivate_subscription

        user, _ = subscriber
        wire.answers[("post", SUB_PATH)] = (200, _subscription(BASE))

        cancel_subscription(db_session, user.id)
        assert wire.last == ("post", SUB_PATH, {"cancel_at_period_end": "true"})
        reactivate_subscription(db_session, user.id)
        assert wire.last == ("post", SUB_PATH, {"cancel_at_period_end": "false"})

    def test_adding_seats_changes_only_the_seat_item(self, wire, db_session, subscriber):
        from billing.subscription_manager import add_seats

        user, sub = subscriber
        wire.answers[("get", SUB_PATH)] = (200, _subscription(BASE, SEATS))
        wire.answers[("post", "/v1/subscription_items/si_seat")] = (200, SEATS)

        assert add_seats(db_session, user.id, 2).additional_seats == 5
        assert wire.last == ("post", "/v1/subscription_items/si_seat", {"quantity": "5"})
        assert wire.requests[-1]["idempotency_key"] == f"seat-mutation-{sub.id}-v1"

    def test_first_extra_seats_create_the_seat_item(self, wire, db_session, subscriber):
        from billing.subscription_manager import add_seats

        user, sub = subscriber
        sub.additional_seats = 0
        db_session.flush()
        wire.answers[("get", SUB_PATH)] = (200, _subscription(BASE))
        wire.answers[("post", "/v1/subscription_items")] = (200, SEATS)

        add_seats(db_session, user.id, 2)
        assert wire.last == (
            "post",
            "/v1/subscription_items",
            {"subscription": "sub_wire", "price": SEAT_MONTHLY, "quantity": "2"},
        )

    def test_removing_the_last_extra_seat_deletes_the_item(self, wire, db_session, subscriber):
        from billing.subscription_manager import remove_seats

        user, sub = subscriber
        wire.answers[("get", SUB_PATH)] = (200, _subscription(BASE, SEATS))
        wire.answers[("delete", "/v1/subscription_items/si_seat")] = (200, {"id": "si_seat", "deleted": True})

        assert remove_seats(db_session, user.id, 3).additional_seats == 0
        assert wire.last == ("delete", "/v1/subscription_items/si_seat", {})
        assert wire.requests[-1]["idempotency_key"] == f"seat-mutation-{sub.id}-v1"

    def test_refund_and_credit_amounts_are_whole_cents(self, wire, db_session, subscriber, make_user):
        from billing.admin_customers import admin_issue_credit, admin_issue_refund
        from organization_model import Organization

        user, sub = subscriber
        admin = make_user(email="wire_admin@example.com")
        org = Organization(name="Wire", slug="wire", owner_user_id=user.id, subscription_id=sub.id)
        db_session.add(org)
        db_session.flush()
        wire.answers[("post", "/v1/refunds")] = (
            200,
            {"id": "re_wire", "object": "refund", "status": "succeeded", "amount": 2500, "currency": "usd"},
        )
        wire.answers[("get", "/v1/payment_intents/pi_wire")] = (
            200,
            {"id": "pi_wire", "object": "payment_intent", "customer": "cus_wire", "amount": 10000},
        )
        # Sprint 1139: a credit is a balance transaction, which adds to the balance.
        wire.answers[("post", "/v1/customers/cus_wire/balance_transactions")] = (
            200,
            {
                "id": "cbtxn_wire",
                "object": "customer_balance_transaction",
                "customer": "cus_wire",
                "amount": -1000,
                "currency": "usd",
                "ending_balance": -1500,
            },
        )

        assert admin_issue_refund(db_session, org.id, "pi_wire", 2500, "Duplicate", admin.id)["success"]
        assert [r["method"] for r in wire.requests[-2:]] == ["get", "post"]
        assert wire.last == (
            "post",
            "/v1/refunds",
            {"payment_intent": "pi_wire", "amount": "2500", "reason": "requested_by_customer"},
        )
        result = admin_issue_credit(db_session, org.id, 1000, "Goodwill", admin.id)
        assert result["success"] and "-1500" in result["message"]
        assert wire.last == (
            "post",
            "/v1/customers/cus_wire/balance_transactions",
            {"amount": "-1000", "currency": "usd", "description": "Goodwill"},
        )

    def test_dunning_cancel_and_already_gone_subscription(self, wire, subscriber):
        """``resource_missing`` is read from the real error object, whose text changed in 17.2."""
        from billing.dunning_engine import _cancel_at_stripe

        _, sub = subscriber
        missing = {"error": {"type": "invalid_request_error", "code": "resource_missing", "message": "No such sub"}}
        wire.answers[("delete", SUB_PATH)] = (404, missing)
        wire.answers[("get", SUB_PATH)] = (404, missing)
        with patch("billing.dunning_engine.STRIPE_CANCEL_ON_EXPIRY", True):
            assert _cancel_at_stripe(sub) is True
        assert [r["method"] for r in wire.requests] == ["delete", "get"]

    def test_purchase_checks_list_and_expire(self, wire, db_session, subscriber):
        from billing.purchase_admission import AlreadySubscribedError, close_open_checkouts, refuse_if_subscribed

        user, _ = subscriber
        wire.answers[("get", "/v1/subscriptions")] = (
            200,
            {"object": "list", "data": [_subscription(BASE)], "has_more": False, "url": "/v1/subscriptions"},
        )
        with pytest.raises(AlreadySubscribedError):
            refuse_if_subscribed(None, ["cus_wire"])
        assert wire.last == ("get", "/v1/subscriptions", {"customer": "cus_wire", "status": "all", "limit": "100"})

        open_session = {"id": "cs_open", "object": "checkout.session", "status": "open"}
        wire.answers[("get", "/v1/checkout/sessions")] = (
            200,
            {"object": "list", "data": [open_session], "has_more": False, "url": "/v1/checkout/sessions"},
        )
        wire.answers[("post", "/v1/checkout/sessions/cs_open/expire")] = (200, {**open_session, "status": "expired"})
        close_open_checkouts(db_session, user.id, ["cus_wire"])
        assert wire.last == ("post", "/v1/checkout/sessions/cs_open/expire", {})


def _signed(payload: bytes) -> str:
    # Signed now, not at import: Stripe's 300-second tolerance expires during a full suite run.
    ts = int(time.time())
    mac = hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


_INVOICE = {
    "id": "in_wire",
    "object": "invoice",
    "customer": "cus_wire",
    "currency": "usd",
    "amount_due": 56_500,
    "amount_paid": 56_500,
    "total": 56_500,
    "total_taxes": [{"amount": 0, "tax_behavior": "exclusive", "taxability_reason": None}],
    "billing_reason": "subscription_cycle",
    "parent": {"type": "subscription_details", "subscription_details": {"subscription": "sub_wire", "metadata": {}}},
    "lines": {"object": "list", "data": [{"id": "il_1", "object": "line_item", "amount": 50_000}], "has_more": False},
}
_DISPUTE = {
    "id": "dp_wire",
    "object": "dispute",
    "amount": 50_000,
    "currency": "usd",
    "charge": "ch_wire",
    "payment_intent": "pi_wire",
    "reason": "fraudulent",
    "status": "lost",
    "evidence_details": {"appeal_method": None, "submission_count": 0},
}
_CHECKOUT = {
    "id": "cs_wire",
    "object": "checkout.session",
    "customer": "cus_wire",
    "subscription": "sub_wire",
    "amount_total": 50_000,
    "metadata": {"paciolus_user_id": "7"},
}


class TestWebhookPayloadIsReadUnchanged:
    @pytest.mark.parametrize(
        ("event_type", "obj"),
        [
            ("checkout.session.completed", _CHECKOUT),
            ("customer.subscription.created", _subscription(BASE, SEATS)),
            ("customer.subscription.updated", _subscription(BASE, SEATS, status="past_due")),
            ("customer.subscription.deleted", _subscription(BASE, status="canceled")),
            ("customer.subscription.trial_will_end", _subscription(BASE, status="trialing", trial_end=PERIOD_END)),
            ("invoice.created", _INVOICE),
            ("invoice.paid", _INVOICE),
            ("invoice.payment_succeeded", _INVOICE),
            ("invoice.payment_failed", {**_INVOICE, "amount_paid": 0}),
            ("charge.dispute.created", {**_DISPUTE, "status": "needs_response"}),
            ("charge.dispute.closed", _DISPUTE),
        ],
    )
    def test_handlers_get_exactly_what_stripe_sent(self, event_type, obj):
        """Every handled event type: nothing is dropped, renamed or converted on the way in."""
        from billing.stripe_client import to_plain_dict
        from billing.webhook_handler import WEBHOOK_HANDLERS

        assert event_type in WEBHOOK_HANDLERS
        event = {"id": "evt_wire", "object": "event", "type": event_type, "created": NOW, "data": {"object": obj}}
        payload = json.dumps(event).encode()
        parsed = to_plain_dict(stripe.Webhook.construct_event(payload, _signed(payload), WEBHOOK_SECRET))
        # default=str: the SDK turns ``unit_amount_decimal`` into a Decimal (16 and 17); billing never reads it.
        assert json.loads(json.dumps(parsed, default=str)) == event

    @pytest.mark.parametrize("status", [s.value for s in SubscriptionStatus])
    def test_every_subscription_status_maps_to_itself(self, db_session, make_user, status):
        from billing.stripe_client import to_plain_dict
        from billing.subscription_manager import sync_subscription_from_stripe

        user = make_user(email=f"wire_{status}@example.com", tier=UserTier.FREE)
        obj = stripe.Subscription.construct_from(_subscription(BASE, status=status), "not_a_real_key")
        with _price_config():
            sub = sync_subscription_from_stripe(db_session, user.id, to_plain_dict(obj), "cus_wire", "professional")
        assert sub.status.value == status
