"""
Stripe webhook event handler. Records BillingEvents for analytics.

Processes Stripe webhook events to keep local subscription state in sync. Signature verification ensures
events come from Stripe. Subscriptions can hold several items; seat add-ons are filtered out. Each handler
records a BillingEvent for decision metrics.
"""

import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from billing.subscription_manager import base_plan_interval, get_subscription, sync_subscription_from_stripe
from models import User, UserTier
from subscription_model import PAID_ACCESS_STATUSES, BillingEventType, Subscription, SubscriptionStatus

logger = logging.getLogger(__name__)


def _auto_create_organization(db: Session, user_id: int, tier: str) -> None:
    """Auto-create an organization for Professional/Enterprise checkout.

    No-op if the user already belongs to an organization.
    Pricing v3.
    """
    import re
    import secrets

    from organization_model import Organization, OrganizationMember, OrgRole
    from subscription_model import Subscription, SubscriptionStatus

    # Check if user already has an org membership — if so, just ensure linkage
    existing = db.query(OrganizationMember).filter(OrganizationMember.user_id == user_id).first()
    if existing:
        # Ensure the existing org has subscription linkage
        existing_org = db.query(Organization).filter(Organization.id == existing.organization_id).first()
        if existing_org and existing_org.subscription_id is None:
            sub = (
                db.query(Subscription)
                .filter(
                    Subscription.user_id == user_id,
                    Subscription.status.in_([SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING]),
                )
                .first()
            )
            if sub:
                existing_org.subscription_id = sub.id
                db.flush()
                logger.info("Linked subscription %d to existing org %d for user %d", sub.id, existing_org.id, user_id)
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return

    # Generate org name from user's name or email
    base_name = user.name or user.email.split("@")[0]
    org_name = f"{base_name}'s Organization"

    # Create slug
    slug = re.sub(r"[^a-z0-9]+", "-", base_name.lower().strip()).strip("-")[:90]
    if db.query(Organization).filter(Organization.slug == slug).first():
        slug = f"{slug}-{secrets.token_hex(3)}"

    # Find the subscription
    sub = (
        db.query(Subscription)
        .filter(
            Subscription.user_id == user_id,
            Subscription.status.in_([SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING]),
        )
        .first()
    )

    org = Organization(
        name=org_name,
        slug=slug,
        owner_user_id=user_id,
        subscription_id=sub.id if sub else None,
    )
    db.add(org)
    db.flush()

    # Create owner membership
    membership = OrganizationMember(
        organization_id=org.id,
        user_id=user_id,
        role=OrgRole.OWNER,
    )
    db.add(membership)

    # Link user to org
    user.organization_id = org.id

    db.flush()
    logger.info(
        "Auto-created organization '%s' (id=%d) for user %d on %s checkout",
        org.name,
        org.id,
        user_id,
        tier,
    )


def _apply_dpa_from_metadata(db: Session, user_id: int, metadata: dict) -> None:
    """Stamp dpa_accepted_at + dpa_version on the subscription from Stripe session metadata.

    Called after sync_subscription_from_stripe() in handle_checkout_completed().
    Only stamps if the metadata carries DPA fields and the subscription doesn't already
    have a recorded acceptance (preserves any acceptance recorded before checkout).
    PI1.3 / C2.1.
    """
    from datetime import UTC, datetime

    from billing.subscription_manager import get_subscription

    dpa_accepted_at_str = metadata.get("dpa_accepted_at")
    dpa_version = metadata.get("dpa_version")

    if not dpa_accepted_at_str or not dpa_version:
        return

    sub = get_subscription(db, user_id)
    if sub is None:
        return

    # Don't overwrite a later acceptance (e.g., if the user re-checked during an upgrade)
    if sub.dpa_accepted_at is None:
        try:
            parsed = datetime.fromisoformat(dpa_accepted_at_str)
            # Correct normalization: convert offset-aware to UTC, assume naive is UTC
            if parsed.tzinfo is not None:
                sub.dpa_accepted_at = parsed.astimezone(UTC)
            else:
                sub.dpa_accepted_at = parsed.replace(tzinfo=UTC)
        except ValueError:
            sub.dpa_accepted_at = datetime.now(UTC)
        sub.dpa_version = dpa_version
        db.flush()
        logger.info("DPA v%s acceptance stamped on subscription for user %d via webhook", dpa_version, user_id)


def _resolve_user_id(db: Session, event_data: dict) -> int | None:
    """Extract Paciolus user_id from webhook event metadata or customer lookup."""
    # Try metadata first
    metadata = event_data.get("metadata") or {}
    raw_user_id = metadata.get("paciolus_user_id")
    if raw_user_id is not None:
        try:
            candidate = int(raw_user_id)
        except (ValueError, TypeError):
            candidate = None
            logger.warning(
                "Invalid paciolus_user_id in webhook metadata: %r",
                raw_user_id,
            )
            # Fall through to customer ID lookup
        if candidate is not None:
            # An erased account's subscription metadata still names its user ID, and Stripe's cancellation
            # webhook can arrive after the erasure. Treat a user that no longer exists as unresolvable, so
            # every handler acknowledges the event instead of failing a foreign key and making Stripe retry.
            if db.query(User.id).filter(User.id == candidate).first() is None:
                logger.info("Webhook names a user that no longer exists (erased account); ignoring")
                return None
            return candidate

    # Try customer ID lookup
    customer_id = event_data.get("customer")
    if customer_id:
        sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
        if sub:
            return sub.user_id

    return None


def _flag_sales_only_tier(event: str, user_id: int, tier: str) -> None:
    """Log when Stripe reports a sales-only tier.

    Self-serve checkout and seat add-ons refuse Professional/Enterprise while
    ``SELF_SERVE_TEAM_TIERS_ENABLED`` is off, but Stripe itself can still put a
    customer there — a plan switch in the Billing Portal, or a subscription made
    by hand in the dashboard. The webhook records what Stripe has already billed
    (refusing it would desync access from payment), so it only flags it: an
    arranged sale is expected, anything else means the Portal allows plan
    switching to these tiers and must be reconfigured.
    """
    from billing.price_config import is_self_serve_purchasable

    if not is_self_serve_purchasable(tier):
        logger.warning(
            "%s: user %d is on sales-only tier %s (self-serve is off) — confirm this was an "
            "arranged sale, not a Billing Portal plan switch",
            event,
            user_id,
            tier,
        )


def _resolve_tier_from_price(price_id: str) -> str | None:
    """Map a Stripe Price ID to a Paciolus tier.

    Returns None if the price ID is unrecognized or is a seat add-on price.
    Callers must handle None (log + skip sync) — never silently default.
    """
    from billing.price_config import _load_stripe_price_ids, get_all_seat_price_ids

    # Skip seat add-on prices — they don't map to a tier
    if price_id in get_all_seat_price_ids():
        return None

    for tier, intervals in _load_stripe_price_ids().items():
        if price_id in intervals.values():
            return tier

    logger.warning("Unrecognized Stripe Price ID: %s — cannot resolve tier", price_id)
    return None


def _find_base_plan_item(items: list[dict]) -> dict | None:
    """Find the base plan line item (not a seat add-on) from subscription items.

    Returns the first item whose price ID is NOT a seat add-on.
    Falls back to the first item if all items are unrecognized (backward compat).
    """
    from billing.price_config import get_all_seat_price_ids

    seat_ids = get_all_seat_price_ids()
    for item in items:
        price_id = item.get("price", {}).get("id", "")
        if price_id not in seat_ids:
            return item
    return items[0] if items else None


def handle_checkout_completed(db: Session, event_data: dict) -> None:
    """Handle checkout.session.completed — new subscription created."""
    user_id = _resolve_user_id(db, event_data)
    if user_id is None:
        logger.warning("checkout.session.completed: could not resolve user_id")
        return

    subscription_id = event_data.get("subscription")
    customer_id = event_data.get("customer")

    if not subscription_id or not customer_id:
        logger.warning("checkout.session.completed: missing subscription or customer ID")
        return

    # Fetch the full subscription from Stripe
    from billing.stripe_client import get_stripe, to_plain_dict

    stripe = get_stripe()
    stripe_sub = to_plain_dict(stripe.Subscription.retrieve(subscription_id))

    # Resolve tier from the base plan item (skip seat add-ons)
    items = stripe_sub.get("items", {}).get("data", [])
    base_item = _find_base_plan_item(items)
    tier: str | None = None
    if base_item:
        price_id = base_item.get("price", {}).get("id", "")
        tier = _resolve_tier_from_price(price_id)

    # The session's checkout attempt is done, whatever follows.
    from billing.purchase_admission import mark_attempt_completed

    mark_attempt_completed(db, event_data)

    if tier is None:
        logger.error(
            "checkout.session.completed: could not resolve tier for user %d (subscription %s)",
            user_id,
            subscription_id,
        )
        return

    from billing.subscription_manager import is_conflicting_subscription

    existing_sub = get_subscription(db, user_id)
    conflict = existing_sub is not None and is_conflicting_subscription(
        existing_sub, stripe_sub.get("id", subscription_id)
    )
    sync_subscription_from_stripe(db, user_id, stripe_sub, customer_id, tier)
    if conflict:
        # A second live subscription: flagged by sync, nothing else is applied.
        return
    logger.info("checkout.session.completed: synced user %d to tier %s", user_id, tier)

    # Backfill org subscription linkage: if user already has an org but it has no
    # subscription_id, link it now (handles "org-first, purchase-afterward" lifecycle).
    from organization_model import Organization, OrganizationMember

    existing_membership = db.query(OrganizationMember).filter(OrganizationMember.user_id == user_id).first()
    if existing_membership:
        existing_org = db.query(Organization).filter(Organization.id == existing_membership.organization_id).first()
        if existing_org and existing_org.subscription_id is None:
            local_sub = get_subscription(db, user_id)
            if local_sub:
                existing_org.subscription_id = local_sub.id
                db.flush()
                logger.info(
                    "Backfilled subscription_id=%d on org %d for user %d",
                    local_sub.id,
                    existing_org.id,
                    user_id,
                )

    # Auto-create organization for Professional/Enterprise tiers
    if tier in ("professional", "enterprise"):
        _auto_create_organization(db, user_id, tier)

    # Stamp DPA acceptance if carried in session metadata
    _apply_dpa_from_metadata(db, user_id, event_data.get("metadata", {}))

    # Record billing event
    from billing.analytics import record_billing_event

    stripe_status = stripe_sub.get("status", "")
    interval = base_plan_interval(items)
    interval_mapped = interval.value if interval else None
    if interval is None:
        logger.warning(
            "checkout.session.completed: no billing interval on the base plan of subscription %s; "
            "the analytics event is recorded without one",
            subscription_id,
        )

    if stripe_status == "trialing":
        record_billing_event(
            db,
            BillingEventType.TRIAL_STARTED,
            user_id=user_id,
            tier=tier,
            interval=interval_mapped,
        )
    else:
        record_billing_event(
            db,
            BillingEventType.SUBSCRIPTION_CREATED,
            user_id=user_id,
            tier=tier,
            interval=interval_mapped,
        )

    # The post-checkout confirmation email.
    _queue_subscription_confirmation(db, user_id, stripe_sub, stripe_sub.get("id") or subscription_id, tier)


# ---------------------------------------------------------------------------
# Post-checkout confirmation email
# ---------------------------------------------------------------------------

POST_COMMIT_ACTIONS_KEY = "post_commit_actions"
CONFIRMATION_MARKER_PREFIX = "confirmation-email:"


def add_post_commit_action(db: Session, action: Callable[[], None]) -> None:
    """Run ``action`` only once the webhook's transaction has committed.

    ``billing.webhook_service`` runs these after ``db.commit()`` and drops them on rollback, so
    an email is never sent for changes that did not persist (a failed event is retried by Stripe
    and would otherwise send twice).
    """
    db.info.setdefault(POST_COMMIT_ACTIONS_KEY, []).append(action)


def _email_tz() -> Any:
    """Dates in the confirmation email are US Pacific dates (launch is US-only, CO-6).

    Stripe Checkout shows the trial end in the buyer's local time. For a buyer anywhere in the
    mainland US the Pacific date of an instant is never later than their local date, so "you
    won't be charged before <date>" and "cancel before <date>" stay true; UTC would read a day
    late for an evening checkout. Falls back to UTC if the time-zone database is missing.
    """
    from datetime import UTC

    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo("America/Los_Angeles")
    except Exception:  # pragma: no cover — tzdata ships with pandas
        return UTC


def _format_date(epoch_seconds: Any) -> str | None:
    from datetime import datetime

    if not epoch_seconds:
        return None
    try:
        when = datetime.fromtimestamp(int(epoch_seconds), tz=_email_tz())
    except (OSError, OverflowError, TypeError, ValueError):
        return None
    return f"{when.strftime('%B')} {when.day}, {when.year}"


def _confirmation_details(stripe_sub: dict, tier: str) -> dict | None:
    """Plan, price and dates for the confirmation email, all read from the Stripe subscription."""
    items = stripe_sub.get("items", {}).get("data", [])
    if not items:
        return None
    base_item = _find_base_plan_item(items) or items[0]
    price = base_item.get("price", {}) or {}
    interval = (price.get("recurring") or {}).get("interval") or (base_item.get("plan") or {}).get("interval")
    if interval not in ("month", "year"):
        return None
    # The charge covers every item (seat add-ons included), as the checkout page's subtotal does.
    total_cents = 0
    for item in items:
        unit = (item.get("price") or {}).get("unit_amount")
        if unit is None:
            return None
        total_cents += int(unit) * int(item.get("quantity") or 1)
    currency = (price.get("currency") or "usd").lower()
    if currency != "usd":
        return None

    from billing.subscription_manager import _extract_period_bounds

    _start, period_end = _extract_period_bounds(stripe_sub, items)
    trialing = stripe_sub.get("status") == "trialing"
    trial_end = _format_date(stripe_sub.get("trial_end")) if trialing else None
    if trialing and trial_end is None:
        return None
    renewal = _format_date(period_end.timestamp()) if period_end else None
    return {
        "plan_name": f"Paciolus {tier.title()}",
        "price": f"${total_cents / 100:,.2f}",
        "interval_word": interval,
        "discounted": bool(stripe_sub.get("discounts") or stripe_sub.get("discount")),
        "trial_end": trial_end,
        "renewal_date": None if trialing else renewal,
    }


def _queue_subscription_confirmation(
    db: Session, user_id: int, stripe_sub: dict, subscription_id: str, tier: str
) -> None:
    """Queue the confirmation email: at most one per subscription.

    A marker row ``confirmation-email:<subscription id>`` in ``processed_webhook_events`` (the
    webhook de-duplication table; its key is unique) is written in the webhook's transaction, and
    the email goes out only after that transaction commits. A Stripe retry, a second delivery or
    a replayed event finds the marker and sends nothing. If the send itself fails after the
    commit, it is logged (Sentry) and not retried: one email at most, never two.
    """
    if stripe_sub.get("status") not in ("trialing", "active") or not subscription_id:
        return
    from subscription_model import ProcessedWebhookEvent

    marker = f"{CONFIRMATION_MARKER_PREFIX}{subscription_id}"
    if db.get(ProcessedWebhookEvent, marker) is not None:
        logger.info("checkout.session.completed: confirmation email already sent for this subscription")
        return

    user = db.query(User).filter(User.id == user_id).first()
    details = _confirmation_details(stripe_sub, tier)
    if user is None or not user.email or details is None:
        logger.warning("checkout.session.completed: no confirmation email for user %d (missing details)", user_id)
        return

    db.add(ProcessedWebhookEvent(stripe_event_id=marker))
    db.flush()

    from config import FRONTEND_URL

    to_email = user.email

    def _send() -> None:
        try:
            from email_service import send_subscription_confirmation_email

            result = send_subscription_confirmation_email(
                to_email=to_email,
                billing_url=f"{FRONTEND_URL}/settings/billing",
                terms_url=f"{FRONTEND_URL}/terms#section-8",
                **details,
            )
            if result.success:
                logger.info("subscription confirmation email dispatched for user %d (%s)", user_id, result.message)
            else:
                logger.error("subscription confirmation email failed for user %d: %s", user_id, result.message)
        except Exception as exc:  # pragma: no cover — defensive; never fail the webhook
            logger.exception("subscription confirmation email raised: %s", type(exc).__name__)

    add_post_commit_action(db, _send)


def handle_subscription_updated(db: Session, event_data: dict) -> None:
    """Handle customer.subscription.updated — plan change, renewal, etc.

    Guards against re-activating a cancelled subscription from stale events.
    """
    user_id = _resolve_user_id(db, event_data)
    if user_id is None:
        logger.warning("customer.subscription.updated: could not resolve user_id")
        return

    # Guard: if local subscription is already CANCELED, reject re-activation
    existing_sub = get_subscription(db, user_id)
    new_status = event_data.get("status", "")

    # An update to a second live subscription is flagged, not applied.
    from billing.subscription_manager import flag_conflicting_subscription, is_conflicting_subscription

    if existing_sub is not None and is_conflicting_subscription(existing_sub, event_data.get("id")):
        flag_conflicting_subscription(db, existing_sub, str(event_data.get("id")))
        return
    # past_due grants access, so a late past_due update after the dunning grace expired must not restore a
    # locally canceled plan.
    if (
        existing_sub
        and existing_sub.status == SubscriptionStatus.CANCELED
        and new_status
        in (
            "active",
            "trialing",
            "past_due",
        )
    ):
        logger.warning(
            "customer.subscription.updated: ignoring %s status for user %d — subscription already canceled",
            new_status,
            user_id,
        )
        return

    # A disputed plan stays suspended until the dispute closes, whatever else changes on it (the customer can
    # still press "cancel at period end", which sends an "active" update).
    if (
        existing_sub
        and existing_sub.status == SubscriptionStatus.PAUSED
        and new_status in ("active", "trialing", "past_due")
        and _has_open_dispute(db, user_id)
    ):
        existing_sub.cancel_at_period_end = bool(event_data.get("cancel_at_period_end", False))
        db.flush()
        logger.warning("customer.subscription.updated: user %d has an open dispute — still suspended", user_id)
        return

    customer_id = event_data.get("customer")

    # Resolve tier from the base plan item (skip seat add-ons)
    items = event_data.get("items", {}).get("data", [])
    base_item = _find_base_plan_item(items)
    tier: str | None = None
    if base_item:
        price_id = base_item.get("price", {}).get("id", "")
        tier = _resolve_tier_from_price(price_id)

    if tier is None:
        logger.error(
            "customer.subscription.updated: could not resolve tier for user %d",
            user_id,
        )
        return

    # Detect trial→paid conversion or tier change before sync
    from billing.analytics import record_billing_event

    old_status = existing_sub.status if existing_sub else None
    old_tier = existing_sub.tier if existing_sub else None

    sync_subscription_from_stripe(db, user_id, event_data, customer_id or "", tier)
    logger.info("customer.subscription.updated: synced user %d to tier %s", user_id, tier)
    _flag_sales_only_tier("customer.subscription.updated", user_id, tier)
    if existing_sub is not None and new_status in ("active", "trialing"):
        from billing.dunning_engine import handle_payment_recovered

        handle_payment_recovered(db, existing_sub)

    # If subscription transitions to any non-entitled state, downgrade
    # past_due is not here — it keeps paid access during Stripe's retries.
    if new_status in ("canceled", "unpaid", "incomplete", "incomplete_expired", "paused"):
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.tier = UserTier.FREE
        _downgrade_org_members_to_free(db, user_id)
        db.flush()
        logger.info(
            "customer.subscription.updated: user %d and org members downgraded (status=%s)", user_id, new_status
        )

    # Trial → paid conversion
    if old_status == SubscriptionStatus.TRIALING and new_status == "active":
        record_billing_event(
            db,
            BillingEventType.TRIAL_CONVERTED,
            user_id=user_id,
            tier=tier,
        )
    # Tier upgrade/downgrade (only if both old and new tier are known)
    elif old_tier and old_tier != tier:
        _TIER_RANK = {"free": 0, "solo": 1, "professional": 2, "enterprise": 3}
        old_rank = _TIER_RANK.get(old_tier, 0)
        new_rank = _TIER_RANK.get(tier, 0)
        if new_rank > old_rank:
            record_billing_event(
                db,
                BillingEventType.SUBSCRIPTION_UPGRADED,
                user_id=user_id,
                tier=tier,
                metadata={"from_tier": old_tier},
            )
        elif new_rank < old_rank:
            record_billing_event(
                db,
                BillingEventType.SUBSCRIPTION_DOWNGRADED,
                user_id=user_id,
                tier=tier,
                metadata={"from_tier": old_tier},
            )


def _downgrade_org_members_to_free(db: Session, user_id: int) -> int:
    """Downgrade all org members (including the owner) to FREE tier.

    A non-owner member who pays for an ACTIVE/TRIALING subscription of their own keeps it — the org's plan
    ending must not switch off a separately billed one. Their entitlements follow their own row
    (``get_effective_entitlements``), which reads ``User.tier``, so their tier is left as is.

    Returns the number of members downgraded.
    """
    from organization_model import Organization, OrganizationMember

    # Find the org owned by this user (subscription owner)
    org = db.query(Organization).filter(Organization.owner_user_id == user_id).first()
    if not org:
        return 0

    members = db.query(OrganizationMember).filter(OrganizationMember.organization_id == org.id).all()

    member_user_ids = [m.user_id for m in members]
    if not member_user_ids:
        return 0

    member_users = db.query(User).filter(User.id.in_(member_user_ids)).all()
    users_by_id = {u.id: u for u in member_users}

    independently_paid = {
        row.user_id
        for row in db.query(Subscription.user_id).filter(
            Subscription.user_id.in_(member_user_ids),
            Subscription.user_id != user_id,
            Subscription.status.in_(PAID_ACCESS_STATUSES),
        )
    }

    count = 0
    for member in members:
        member_user = users_by_id.get(member.user_id)
        if member_user is None or member_user.id in independently_paid:
            continue
        if member_user.tier != UserTier.FREE:
            member_user.tier = UserTier.FREE
            count += 1

    if count:
        logger.info(
            "Downgraded %d org member(s) to FREE for org %d (owner user %d)",
            count,
            org.id,
            user_id,
        )

    return count


def handle_subscription_deleted(db: Session, event_data: dict) -> None:
    """Handle customer.subscription.deleted — subscription canceled.

    Downgrades the owner AND all org members to FREE tier in a single transaction.
    """
    user_id = _resolve_user_id(db, event_data)
    if user_id is None:
        logger.warning("customer.subscription.deleted: could not resolve user_id")
        return

    sub = get_subscription(db, user_id)

    # Deleting a duplicate subscription (the remedy for a flagged
    # conflict) must not cancel the live one the account is using.
    deleted_id = event_data.get("id")
    if sub and sub.stripe_subscription_id and deleted_id and deleted_id != sub.stripe_subscription_id:
        if sub.conflicting_stripe_subscription_id == deleted_id:
            sub.conflicting_stripe_subscription_id = None
            sub.conflict_detected_at = None
            db.flush()
        logger.warning(
            "customer.subscription.deleted: %s is not user %d's stored subscription %s — local state unchanged",
            deleted_id,
            user_id,
            sub.stripe_subscription_id,
        )
        return

    if sub:
        from billing.dunning_engine import close_open_episode

        sub.status = SubscriptionStatus.CANCELED
        sub.cancel_at_period_end = False
        close_open_episode(db, sub)

    # Downgrade owner to free tier
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.tier = UserTier.FREE

    # Downgrade ALL org members to free tier (not just the owner)
    _downgrade_org_members_to_free(db, user_id)

    db.flush()

    logger.info("customer.subscription.deleted: user %d and org members downgraded to free", user_id)

    # Record churn event (subscription actually ended)
    from billing.analytics import record_billing_event

    old_tier = sub.tier if sub else None
    record_billing_event(
        db,
        BillingEventType.SUBSCRIPTION_CHURNED,
        user_id=user_id,
        tier=old_tier,
    )


def _invoice_subscription_id(invoice: dict) -> str | None:
    """The subscription an invoice bills, from either place Stripe's API versions put it."""
    details = (invoice.get("parent") or {}).get("subscription_details") or {}
    value = details.get("subscription") or invoice.get("subscription")
    return _customer_id_of(value)


def _bills_another_subscription(sub: Subscription, invoice: dict) -> bool:
    """True when the invoice names a subscription other than the one stored for this customer."""
    invoiced = _invoice_subscription_id(invoice)
    return bool(invoiced and sub.stripe_subscription_id and invoiced != sub.stripe_subscription_id)


def handle_invoice_payment_failed(db: Session, event_data: dict) -> None:
    """Handle invoice.payment_failed — payment issue.

    Revokes paid access (user.tier → FREE) and
    downgrades org members, not just sub.status.
    """
    customer_id = event_data.get("customer")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    if sub and (sub.status == SubscriptionStatus.CANCELED or _bills_another_subscription(sub, event_data)):
        logger.warning("invoice.payment_failed: not for user %d's current plan — local state unchanged", sub.user_id)
        return
    if sub:
        # PAST_DUE keeps paid access while Stripe retries (PAID_ACCESS_STATUSES). The dunning engine cancels
        # and drops the user to Free 7 days after the third failure, so there is no downgrade here.
        sub.status = SubscriptionStatus.PAST_DUE

        db.flush()
        logger.warning("invoice.payment_failed: user %d is now past_due (paid access kept during retries)", sub.user_id)

        # Record payment failure event
        from billing.analytics import record_billing_event

        record_billing_event(
            db,
            BillingEventType.PAYMENT_FAILED,
            user_id=sub.user_id,
            tier=sub.tier,
        )

        # Advance dunning state machine
        from billing.dunning_engine import failed_invoice_amount_text, handle_payment_failed

        stripe_invoice_id = event_data.get("id")
        # The email states this invoice's own amount, not a list price.
        handle_payment_failed(
            db, sub, stripe_invoice_id=stripe_invoice_id, amount=failed_invoice_amount_text(event_data)
        )


def restore_plan_tier(db: Session, sub: Subscription, event: str) -> None:
    """Give the subscription owner their plan tier back, and their org members' cached tiers."""
    from billing.subscription_manager import _refresh_org_member_tiers

    user = db.query(User).filter(User.id == sub.user_id).first()
    if user is None or not sub.tier:
        return
    try:
        user.tier = UserTier(sub.tier)
    except ValueError:
        logger.warning("%s: unknown tier '%s' for user %d", event, sub.tier, sub.user_id)
        return
    _refresh_org_member_tiers(db, sub.user_id, user.tier)


def handle_invoice_paid(db: Session, event_data: dict) -> None:
    """Handle invoice.paid — successful payment (renewal or recovery)."""
    customer_id = event_data.get("customer")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    if sub and _bills_another_subscription(sub, event_data):
        # A returning customer's first invoice can arrive before the checkout event that stores the new
        # subscription; that event sets the plan.
        logger.info("invoice.paid: not for user %d's stored subscription — local state unchanged", sub.user_id)
        return
    if sub and sub.status == SubscriptionStatus.PAST_DUE:
        sub.status = SubscriptionStatus.ACTIVE
        # invoice.payment_failed set user.tier to FREE, so recovery gives the plan
        # back here. Stripe's customer.subscription.updated for the same recovery is often
        # skipped as stale (this write bumps updated_at), so it cannot be relied on.
        restore_plan_tier(db, sub, "invoice.paid")
        db.flush()
        logger.info("invoice.paid: user %d recovered to active", sub.user_id)

        # Record payment recovery event
        from billing.analytics import record_billing_event

        record_billing_event(
            db,
            BillingEventType.PAYMENT_RECOVERED,
            user_id=sub.user_id,
            tier=sub.tier,
        )

        # Resolve dunning episode on payment recovery
        from billing.dunning_engine import handle_payment_recovered, invoice_amount_text

        handle_payment_recovered(db, sub, amount=invoice_amount_text(event_data, "amount_paid"))
    elif sub and sub.status == SubscriptionStatus.ACTIVE:
        # Another event for the same payment already made the plan active.
        from billing.dunning_engine import handle_payment_recovered, invoice_amount_text

        handle_payment_recovered(db, sub, amount=invoice_amount_text(event_data, "amount_paid"))
    elif sub and sub.status == SubscriptionStatus.CANCELED:
        _alert_if_paid_after_cancel(sub, event_data)


def _alert_if_paid_after_cancel(sub: Subscription, event_data: dict) -> None:
    """A payment on a plan that is already canceled here needs a person.

    The customer was charged but is on Free; access is not restored automatically (the
    cancellation boundary holds), so a refund or a manual reinstatement is needed.
    """
    if event_data.get("amount_paid") == 0:
        return
    from billing.dunning_engine import report_billing_alert

    report_billing_alert(
        f"invoice.paid for sub {sub.id} (user {sub.user_id}) after the plan was canceled "
        f"(invoice {event_data.get('id')}): customer charged while on Free; refund or reinstate by hand"
    )


def handle_subscription_trial_will_end(db: Session, event_data: dict) -> None:
    """Handle customer.subscription.trial_will_end — 3 days before trial expires.

    Logs the event for monitoring.

    Sends the trial-ending email via ``send_trial_ending_email``. This is the standard 3-day warning that
    Stripe's hook is designed to trigger.
    """
    user_id = _resolve_user_id(db, event_data)
    trial_end = event_data.get("trial_end")

    if user_id is None:
        logger.warning("customer.subscription.trial_will_end: could not resolve user_id")
        return

    logger.info(
        "customer.subscription.trial_will_end: user %d trial ends at %s",
        user_id,
        trial_end,
    )

    # Record trial ending warning (3-day notice — NOT actual expiration)
    from billing.analytics import record_billing_event

    sub = get_subscription(db, user_id)
    record_billing_event(
        db,
        BillingEventType.TRIAL_ENDING,
        user_id=user_id,
        tier=sub.tier if sub else None,
    )

    # Fire the trial-ending email.
    # Wrapped in try/except so an email-provider outage or bad template cannot break
    # webhook processing — the billing event is the source of truth; email
    # is best-effort. Failures are surfaced via secure_operation logs.
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None or not user.email:
            return

        tier_label = sub.tier.title() if sub and sub.tier else "paid"
        days_remaining = _days_until(trial_end)

        portal_url = _portal_url_for_user(db, user_id)

        from email_service import send_trial_ending_email

        details = _confirmation_details(event_data, sub.tier if sub and sub.tier else "") or {}
        result = send_trial_ending_email(
            to_email=user.email,
            days_remaining=days_remaining,
            plan_name=f"Paciolus {tier_label}",
            portal_url=portal_url,
            price=details.get("price"),
            interval_word=details.get("interval_word"),
            charge_date=details.get("trial_end"),
            discounted=bool(details.get("discounted")),
        )
        if not result.success:
            # ERROR so Sentry records it (params are scrubbed).
            logger.error(
                "trial_will_end email dispatch failed for user %d: %s",
                user_id,
                result.message,
            )
    except Exception as exc:  # pragma: no cover — defensive
        logger.exception("trial_will_end email dispatch raised: %s", type(exc).__name__)


def _days_until(epoch_seconds: int | None) -> int:
    """Convert a Stripe epoch-seconds timestamp into an integer
    "days from now" count, clamped to [0, 365]. Returns 3 when the timestamp
    is missing (Stripe's trial_will_end hook fires 3 days before conversion
    by default, so 3 is the best guess when the field is absent)."""
    if not epoch_seconds:
        return 3

    from datetime import UTC, datetime

    try:
        end = datetime.fromtimestamp(int(epoch_seconds), tz=UTC)
    except (OSError, OverflowError, TypeError, ValueError):
        return 3

    delta = (end - datetime.now(UTC)).total_seconds()
    days = int(delta // 86400)
    return max(0, min(365, days))


def _portal_url_for_user(db: Session, user_id: int) -> str:
    """Resolve a Stripe Customer Portal URL for the trial-ending
    email CTA. Falls back to the in-app billing-settings page if the portal
    session cannot be created — the webhook handler must never crash on a
    URL lookup and the in-app settings page always works for authenticated
    users.

    Prefers the pre-generated portal URL if the subscription row has a
    cached one; otherwise builds a fresh session via Stripe."""
    from config import FRONTEND_URL

    default_url = f"{FRONTEND_URL}/settings/billing"
    try:
        sub = get_subscription(db, user_id)
        if sub is None or not sub.stripe_customer_id:
            return default_url

        from billing.subscription_manager import create_portal_session

        return create_portal_session(sub.stripe_customer_id, return_url=default_url) or default_url
    except Exception:
        return default_url


def handle_subscription_created(db: Session, event_data: dict) -> None:
    """Handle customer.subscription.created — subscription created outside Checkout.

    Catches subscriptions created via API, Stripe dashboard, or future
    integrations that bypass checkout.session.completed. Calls sync_subscription_from_stripe
    to ensure local state is consistent. If checkout.session.completed already handled
    this subscription, this is a no-op reconciliation.
    """
    user_id = _resolve_user_id(db, event_data)
    if user_id is None:
        logger.warning("customer.subscription.created: could not resolve user_id")
        return

    customer_id = event_data.get("customer")
    stripe_subscription_id = event_data.get("id")
    if not customer_id or not stripe_subscription_id:
        logger.warning("customer.subscription.created: missing customer or subscription ID")
        return

    # Check if a local subscription already exists (checkout.session.completed arrived first)
    existing_sub = get_subscription(db, user_id)
    is_new = existing_sub is None or existing_sub.stripe_subscription_id != stripe_subscription_id

    if not is_new:
        # "created" is the oldest state a subscription has. One that is already stored came from a later
        # event, so this payload (often "incomplete") must not overwrite it.
        logger.info("customer.subscription.created: %s is already stored — unchanged", stripe_subscription_id)
        return

    # Resolve tier from the base plan item
    items = event_data.get("items", {}).get("data", [])
    base_item = _find_base_plan_item(items)
    tier: str | None = None
    if base_item:
        price_id = base_item.get("price", {}).get("id", "")
        tier = _resolve_tier_from_price(price_id)

    if tier is None:
        logger.error(
            "customer.subscription.created: could not resolve tier for user %d (subscription %s)",
            user_id,
            stripe_subscription_id,
        )
        return

    from billing.subscription_manager import is_conflicting_subscription

    conflict = existing_sub is not None and is_conflicting_subscription(existing_sub, stripe_subscription_id)
    sync_subscription_from_stripe(db, user_id, event_data, customer_id, tier)
    if conflict:
        # A second live subscription — flagged by sync, nothing else applied.
        return
    logger.info("customer.subscription.created: synced user %d to tier %s", user_id, tier)
    _flag_sales_only_tier("customer.subscription.created", user_id, tier)

    # Record analytics only if this handler is the first to create the local row
    if is_new:
        from billing.analytics import record_billing_event

        stripe_status = event_data.get("status", "")
        if stripe_status == "trialing":
            record_billing_event(
                db,
                BillingEventType.TRIAL_STARTED,
                user_id=user_id,
                tier=tier,
            )
        else:
            record_billing_event(
                db,
                BillingEventType.SUBSCRIPTION_CREATED,
                user_id=user_id,
                tier=tier,
            )


def handle_invoice_payment_succeeded(db: Session, event_data: dict) -> None:
    """Handle invoice.payment_succeeded — successful payment confirmation.

    Complements invoice.paid. Restores access from non-entitled states
    (PAST_DUE, INCOMPLETE, UNPAID) back to ACTIVE with the plan-appropriate tier.
    No-op if subscription is already ACTIVE (idempotent).
    """
    customer_id = event_data.get("customer")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    if not sub or _bills_another_subscription(sub, event_data):
        return

    from billing.dunning_engine import handle_payment_recovered, invoice_amount_text

    # Idempotent: if already active, nothing to do
    if sub.status == SubscriptionStatus.ACTIVE:
        return

    # Restore from non-entitled states
    if sub.status in (SubscriptionStatus.PAST_DUE, SubscriptionStatus.INCOMPLETE, SubscriptionStatus.UNPAID):
        sub.status = SubscriptionStatus.ACTIVE

        # Restore user tier to plan-appropriate tier
        user = db.query(User).filter(User.id == sub.user_id).first()
        if user and sub.tier:
            try:
                user.tier = UserTier(sub.tier)
            except ValueError:
                logger.warning(
                    "invoice.payment_succeeded: unknown tier '%s' for user %d",
                    sub.tier,
                    sub.user_id,
                )

        db.flush()
        logger.info("invoice.payment_succeeded: user %d restored to active (tier=%s)", sub.user_id, sub.tier)

        from billing.analytics import record_billing_event

        record_billing_event(
            db,
            BillingEventType.PAYMENT_SUCCEEDED,
            user_id=sub.user_id,
            tier=sub.tier,
        )
        handle_payment_recovered(db, sub, amount=invoice_amount_text(event_data, "amount_paid"))


def _customer_id_of(value: object) -> str | None:
    """A Stripe ``customer`` field as an ID, whether a string or an expanded object."""
    if isinstance(value, str) and value:
        return value
    if isinstance(value, dict):
        nested = value.get("id")
        return nested if isinstance(nested, str) and nested else None
    return None


def _resolve_dispute_customer_id(event_data: dict, event_type: str) -> str | None:
    """Find the customer a Dispute belongs to.

    Stripe's Dispute object has no ``customer`` field, and a webhook delivers ``charge`` as a ``ch_...``
    string, not an expanded object. Both forms are resolved, or the dispute policy (suspend on open,
    restore/cancel on close) would never run.

    Order: a ``customer`` on the payload (test doubles, future API versions);
    an expanded ``charge``; the ``charge`` ID via ``Charge.retrieve``; failing
    that, the ``payment_intent`` ID via ``PaymentIntent.retrieve``.

    A Stripe API error is **not** caught: it propagates to the webhook route,
    which rolls back the dedup marker and answers 500 so Stripe redelivers.
    Returns None only when Stripe answered and the payment has no customer
    (a guest charge) — retrying cannot change that.
    """
    direct = _customer_id_of(event_data.get("customer"))
    if direct:
        return direct

    charge = event_data.get("charge")
    if isinstance(charge, dict):
        from_expanded = _customer_id_of(charge.get("customer"))
        if from_expanded:
            return from_expanded
        charge = charge.get("id")

    payment_intent = event_data.get("payment_intent")
    if isinstance(payment_intent, dict):
        from_expanded = _customer_id_of(payment_intent.get("customer"))
        if from_expanded:
            return from_expanded
        payment_intent = payment_intent.get("id")

    if not (isinstance(charge, str) and charge) and not (isinstance(payment_intent, str) and payment_intent):
        logger.warning("%s: dispute carries no charge or payment_intent to resolve a customer from", event_type)
        return None

    from billing.stripe_client import get_stripe, to_plain_dict

    stripe = get_stripe()
    if isinstance(charge, str) and charge:
        found = _customer_id_of(to_plain_dict(stripe.Charge.retrieve(charge)).get("customer"))
        if found:
            return found
    if isinstance(payment_intent, str) and payment_intent:
        found = _customer_id_of(to_plain_dict(stripe.PaymentIntent.retrieve(payment_intent)).get("customer"))
        if found:
            return found

    logger.warning("%s: the disputed payment has no customer (guest charge) — nothing to suspend", event_type)
    return None


def _has_open_dispute(db: Session, user_id: int) -> bool:
    """True when the last dispute event recorded for the account is an opening."""
    from subscription_model import BillingEvent

    last = (
        db.query(BillingEvent.event_type)
        .filter(
            BillingEvent.user_id == user_id,
            BillingEvent.event_type.in_(
                (
                    BillingEventType.DISPUTE_CREATED,
                    BillingEventType.DISPUTE_RESOLVED_WON,
                    BillingEventType.DISPUTE_RESOLVED_LOST,
                )
            ),
        )
        .order_by(BillingEvent.id.desc())
        .first()
    )
    return last is not None and last[0] == BillingEventType.DISPUTE_CREATED


def handle_dispute_created(db: Session, event_data: dict) -> None:
    """Handle charge.dispute.created — payment dispute opened.

    Dispute access policy: On dispute, immediately suspend access
    (status → PAUSED, tier → FREE) pending resolution. This protects against
    fraud and forced payment reversals on a financial SaaS platform.
    """
    customer_id = _resolve_dispute_customer_id(event_data, "charge.dispute.created")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    if not sub:
        logger.warning("charge.dispute.created: no subscription for customer %s", customer_id)
        return

    # Suspend access. A plan that has already ended stays canceled, so winning cannot bring it back.
    if sub.status != SubscriptionStatus.CANCELED:
        sub.status = SubscriptionStatus.PAUSED

    user = db.query(User).filter(User.id == sub.user_id).first()
    if user:
        user.tier = UserTier.FREE

    _downgrade_org_members_to_free(db, sub.user_id)
    db.flush()

    dispute_id = event_data.get("id", "unknown")
    dispute_reason = event_data.get("reason", "unknown")
    logger.warning(
        "charge.dispute.created: user %d suspended — dispute %s reason=%s",
        sub.user_id,
        dispute_id,
        dispute_reason,
    )

    from billing.analytics import record_billing_event

    record_billing_event(
        db,
        BillingEventType.DISPUTE_CREATED,
        user_id=sub.user_id,
        tier=sub.tier,
        metadata={"dispute_id": dispute_id, "reason": dispute_reason},
    )


def handle_dispute_closed(db: Session, event_data: dict) -> None:
    """Handle charge.dispute.closed — dispute resolved.

    Dispute resolution policy:
    - Won (merchant prevails): restore access to plan tier.
    - Lost (customer prevails): cancel subscription, downgrade permanently.
    - Other statuses: leave suspended, log for operator review.
    """
    customer_id = _resolve_dispute_customer_id(event_data, "charge.dispute.closed")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    if not sub:
        logger.warning("charge.dispute.closed: no subscription for customer %s", customer_id)
        return

    dispute_status = event_data.get("status", "")
    dispute_id = event_data.get("id", "unknown")
    user = db.query(User).filter(User.id == sub.user_id).first()

    from billing.analytics import record_billing_event

    if dispute_status == "won":
        # Merchant won — restore access, unless the plan ended in the meantime
        if sub.status != SubscriptionStatus.CANCELED:
            sub.status = SubscriptionStatus.ACTIVE
            restore_plan_tier(db, sub, "charge.dispute.closed")
        db.flush()
        logger.info("charge.dispute.closed: dispute %s won, user %d is %s", dispute_id, sub.user_id, sub.status.value)
        record_billing_event(
            db,
            BillingEventType.DISPUTE_RESOLVED_WON,
            user_id=sub.user_id,
            tier=sub.tier,
            metadata={"dispute_id": dispute_id},
        )
    elif dispute_status == "lost":
        # Customer won — cancel at Stripe first, or the card is charged again next period. Raising
        # answers 500, so Stripe delivers the event again.
        from billing.dunning_engine import cancel_at_stripe, close_open_episode

        if not cancel_at_stripe(sub, why="Dispute lost"):
            raise RuntimeError("Dispute lost: the subscription could not be canceled at Stripe")
        sub.status = SubscriptionStatus.CANCELED
        close_open_episode(db, sub)
        if user:
            user.tier = UserTier.FREE
        _downgrade_org_members_to_free(db, sub.user_id)
        db.flush()
        logger.warning("charge.dispute.closed: user %d canceled — dispute %s lost", sub.user_id, dispute_id)
        record_billing_event(
            db,
            BillingEventType.DISPUTE_RESOLVED_LOST,
            user_id=sub.user_id,
            tier=sub.tier,
            metadata={"dispute_id": dispute_id},
        )
    else:
        # Other status — leave suspended, log for review
        db.flush()
        logger.info(
            "charge.dispute.closed: user %d dispute %s status=%s — leaving suspended",
            sub.user_id,
            dispute_id,
            dispute_status,
        )
        record_billing_event(
            db,
            BillingEventType.DISPUTE_CLOSED_OTHER,
            user_id=sub.user_id,
            tier=sub.tier,
            metadata={"dispute_id": dispute_id, "status": dispute_status},
        )


def handle_invoice_created(db: Session, event_data: dict) -> None:
    """Handle invoice.created — invoice lifecycle visibility.

    Observability only — records analytics event for invoice creation
    (including proration invoices). No status/tier changes.
    """
    customer_id = event_data.get("customer")
    if not customer_id:
        return

    sub = db.query(Subscription).filter(Subscription.stripe_customer_id == customer_id).first()
    user_id = sub.user_id if sub else None

    invoice_id = event_data.get("id", "unknown")
    amount_due = event_data.get("amount_due")
    billing_reason = event_data.get("billing_reason")

    logger.info(
        "invoice.created: invoice=%s amount_due=%s reason=%s user=%s",
        invoice_id,
        amount_due,
        billing_reason,
        user_id,
    )

    from billing.analytics import record_billing_event

    record_billing_event(
        db,
        BillingEventType.INVOICE_CREATED,
        user_id=user_id,
        tier=sub.tier if sub else None,
        metadata={
            "invoice_id": invoice_id,
            "amount_due": amount_due,
            "billing_reason": billing_reason,
        },
    )


# Event type → handler mapping
WEBHOOK_HANDLERS: dict[str, Callable] = {
    # Existing
    "checkout.session.completed": handle_checkout_completed,
    "customer.subscription.updated": handle_subscription_updated,
    "customer.subscription.deleted": handle_subscription_deleted,
    "customer.subscription.trial_will_end": handle_subscription_trial_will_end,
    "invoice.payment_failed": handle_invoice_payment_failed,
    "invoice.paid": handle_invoice_paid,
    # Dispute and refund handlers
    "customer.subscription.created": handle_subscription_created,
    "invoice.payment_succeeded": handle_invoice_payment_succeeded,
    "charge.dispute.created": handle_dispute_created,
    "charge.dispute.closed": handle_dispute_closed,
    "invoice.created": handle_invoice_created,
}


def process_webhook_event(
    db: Session,
    event_type: str,
    event_data: dict,
    event_created: int | None = None,
) -> bool:
    """Process a Stripe webhook event.

    Args:
        event_created: Unix timestamp from the Stripe event envelope (event.created).
            Used for out-of-order event detection on subscription state changes.

    Returns True if the event was handled, False if ignored.
    """
    handler = WEBHOOK_HANDLERS.get(event_type)
    if handler is None:
        logger.debug("Ignoring unhandled webhook event: %s", event_type)
        return False

    # For subscription events, check event ordering before processing
    if (
        event_type
        in (
            "customer.subscription.updated",
            "customer.subscription.deleted",
        )
        and event_created is not None
    ):
        user_id = _resolve_user_id(db, event_data)
        if user_id is not None:
            sub = get_subscription(db, user_id)
            if sub and sub.updated_at:
                from datetime import UTC, datetime

                event_time = datetime.fromtimestamp(event_created, tz=UTC)
                sub_updated = sub.updated_at
                if sub_updated.tzinfo is None:
                    sub_updated = sub_updated.replace(tzinfo=UTC)
                # `<=`, so equal-second events are also treated as stale. event_created is second-resolution
                # from Stripe; sub.updated_at is millisecond-precision from our write. event_time ==
                # sub_updated overwhelmingly means "Stripe redelivered the same event we already processed,"
                # not "a brand-new event landed in the same second" — handlers are idempotent regardless,
                # but skipping is the safer default and matches what every other audit-time check in this
                # file already does.
                if event_time <= sub_updated:
                    logger.warning(
                        "Stale %s event (created=%s) arrived at-or-before local update (%s) for user %d — skipping",
                        event_type,
                        event_time.isoformat(),
                        sub_updated.isoformat(),
                        user_id,
                    )
                    return True  # Return 200 to Stripe but skip processing

    handler(db, event_data)
    return True
