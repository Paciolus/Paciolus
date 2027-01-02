"""
Dunning engine: failed payment state machine.

Manages the lifecycle of payment failure episodes:
  FIRST_ATTEMPT_FAILED → SECOND → THIRD → GRACE_PERIOD → CANCELED
  Any dunning state → RESOLVED (when payment succeeds)

All state transitions are idempotent — duplicate webhooks will not
cause duplicate emails or state corruption.

Email sends are non-blocking (fire-and-forget with error logging).
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from dunning_model import DunningEpisode, DunningResolution, DunningState
from models import User, UserTier
from subscription_model import (
    Subscription,
    SubscriptionStatus,
)

logger = logging.getLogger(__name__)

# Retry schedule: days after each failure before Stripe's next retry
_RETRY_DELAYS = {
    DunningState.FIRST_ATTEMPT_FAILED: 3,  # Wait 3 days
    DunningState.SECOND_ATTEMPT_FAILED: 5,  # Wait 5 more days
    DunningState.THIRD_ATTEMPT_FAILED: 7,  # 7-day grace period
}

# Grace period: days after 3rd failure before cancellation
GRACE_PERIOD_DAYS = 7


# ---------------------------------------------------------------------------
# Public API — called from webhook handlers
# ---------------------------------------------------------------------------


def handle_payment_failed(
    db: Session,
    sub: Subscription,
    stripe_invoice_id: str | None = None,
    amount: str | None = None,
) -> DunningEpisode:
    """Process a payment failure for a subscription.

    Creates or advances a dunning episode, triggers the appropriate email.
    ``amount`` is the failed invoice's amount as text (``invoice_amount_text``), or
    None to leave the amount out of the email. Every retry's webhook carries its
    own invoice, so nothing is stored on the episode.
    Idempotent: if the episode is already at or past the expected state for
    this failure count, no state change or email is sent.

    Returns the dunning episode.
    """
    episode = _get_or_create_episode(db, sub, stripe_invoice_id)

    # Determine the new state based on failure count
    old_state = episode.state
    episode.failure_count += 1
    # The grace period runs from the third failure, the date the final notice states. A later
    # retry that also fails must not move it.
    if episode.failure_count <= 3:
        episode.last_failed_at = datetime.now(UTC)

    if episode.failure_count == 1:
        new_state = DunningState.FIRST_ATTEMPT_FAILED
    elif episode.failure_count == 2:
        new_state = DunningState.SECOND_ATTEMPT_FAILED
    elif episode.failure_count >= 3:
        new_state = DunningState.THIRD_ATTEMPT_FAILED
    else:
        new_state = old_state

    # Idempotency: only advance state forward, never backward.
    # Skip this check for newly created episodes (first failure).
    is_new = getattr(episode, "_is_new", False)
    if is_new:
        episode._is_new = False  # type: ignore[attr-defined]
    else:
        state_order = _state_order()
        if state_order.get(new_state, 0) <= state_order.get(old_state, 0):
            logger.debug(
                "Dunning idempotent skip: episode %d already at %s, not moving to %s",
                episode.id,
                old_state.value,
                new_state.value,
            )
            db.flush()
            return episode

    episode.state = new_state

    # Set next retry date (for display purposes — Stripe handles actual retries)
    retry_days = _RETRY_DELAYS.get(new_state)
    if retry_days:
        episode.next_retry_at = datetime.now(UTC) + timedelta(days=retry_days)

    db.flush()

    logger.info(
        "Dunning transition: episode %d, sub %d: %s → %s (failure #%d)",
        episode.id,
        sub.id,
        old_state.value,
        new_state.value,
        episode.failure_count,
    )

    # Fire email (non-blocking)
    _send_dunning_email_for_state(db, sub, episode, new_state, amount)

    return episode


def handle_payment_recovered(db: Session, sub: Subscription, amount: str | None = None) -> DunningEpisode | None:
    """Mark active dunning episode as resolved when payment succeeds.

    ``amount`` is the paid invoice's amount as text, or None to leave it out.
    Returns the resolved episode, or None if no active episode existed.
    """
    episode = _get_active_episode(db, sub.id)
    if not episode:
        return None

    old_state = episode.state
    episode.state = DunningState.RESOLVED
    episode.resolved_at = datetime.now(UTC)
    episode.resolution = DunningResolution.PAID
    episode.next_retry_at = None
    db.flush()

    logger.info(
        "Dunning resolved (paid): episode %d, sub %d, was %s",
        episode.id,
        sub.id,
        old_state.value,
    )

    # Send recovery email
    _send_recovery_email(db, sub, amount)

    return episode


def close_open_episode(db: Session, sub: Subscription) -> DunningEpisode | None:
    """Close the open episode of a subscription that has ended or been replaced. Sends no email.

    One local row serves every subscription an account ever has, so an episode left open here would
    later cancel whatever subscription the row then holds.
    """
    episode = _get_active_episode(db, sub.id)
    if not episode:
        return None
    episode.state = DunningState.CANCELED
    episode.resolved_at = datetime.now(UTC)
    episode.resolution = DunningResolution.CANCELED
    episode.next_retry_at = None
    db.flush()
    return episode


# Tests turn this off (conftest) so a developer's .env Stripe key is never called.
STRIPE_CANCEL_ON_EXPIRY = True


def report_billing_alert(message: str) -> None:
    """Log at ERROR and send to Sentry: a billing state that needs a person to look at it."""
    logger.error(message)
    try:
        import sentry_sdk

        sentry_sdk.capture_message(message, level="error")
    except Exception:  # noqa: BLE001 — alerting must never break billing
        pass


def stripe_says_canceled(stripe: object, stripe_sub_id: str) -> bool:
    """Is the subscription already canceled (or gone) at Stripe? False when Stripe cannot be read."""
    try:
        remote = stripe.Subscription.retrieve(stripe_sub_id)  # type: ignore[attr-defined]
    except Exception as exc:  # noqa: BLE001
        # A subscription Stripe no longer has cannot be charged again.
        return getattr(exc, "code", None) == "resource_missing"
    status = remote.get("status") if hasattr(remote, "get") else getattr(remote, "status", None)
    return status == "canceled"


def _stripe_status_if_paid_up(sub: Subscription) -> SubscriptionStatus | None:
    """ACTIVE or TRIALING when Stripe says the plan is in good standing, else None.

    Webhooks can arrive late or not at all, so Stripe is asked before a plan is canceled. A failed
    lookup returns None: the cancel call that follows reports the outage and leaves the plan alone.
    """
    from config import STRIPE_ENABLED

    if not STRIPE_CANCEL_ON_EXPIRY or not STRIPE_ENABLED or not sub.stripe_subscription_id:
        return None
    try:
        from billing.stripe_client import get_stripe, to_plain_dict

        status = to_plain_dict(get_stripe().Subscription.retrieve(sub.stripe_subscription_id)).get("status")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read sub %d from Stripe before canceling (%s)", sub.id, type(exc).__name__)
        return None
    return {"active": SubscriptionStatus.ACTIVE, "trialing": SubscriptionStatus.TRIALING}.get(str(status))


def cancel_at_stripe(sub: Subscription, why: str = "Dunning grace expired") -> bool:
    """Cancel a subscription at Stripe now. Never raises.

    Returns True when Stripe confirms the subscription is canceled (or there is nothing at
    Stripe to cancel), False when the cancel failed — the caller then leaves the plan as it is
    so the next hourly run retries (marking it canceled locally while
    Stripe keeps retrying the card would charge the customer and leave them on Free).
    """
    from config import STRIPE_ENABLED

    stripe_sub_id = getattr(sub, "stripe_subscription_id", None)
    if not STRIPE_CANCEL_ON_EXPIRY or not STRIPE_ENABLED or not stripe_sub_id:
        return True
    try:
        from billing.stripe_client import get_stripe

        stripe = get_stripe()
    except Exception as exc:  # noqa: BLE001
        report_billing_alert(f"{why} but Stripe is unavailable for sub {sub.id} ({type(exc).__name__}); will retry")
        return False
    try:
        stripe.Subscription.cancel(stripe_sub_id)
        return True
    except Exception as exc:  # noqa: BLE001
        if stripe_says_canceled(stripe, stripe_sub_id):
            logger.info("%s: sub %d was already canceled at Stripe", why, sub.id)
            return True
        report_billing_alert(
            f"{why} but Stripe cancel failed for sub {sub.id} ({type(exc).__name__}); plan left unchanged, will retry"
        )
        return False


def process_grace_period_expirations(db: Session) -> int:
    """Cancel subscriptions whose grace period has expired.

    Called hourly by the scheduler. Queries episodes in
    THIRD_ATTEMPT_FAILED state where last_failed_at + 7 days < now.

    Returns count of episodes canceled. An episode whose Stripe cancel fails is
    left untouched and counted on a later run.
    """
    now = datetime.now(UTC)
    cutoff = now - timedelta(days=GRACE_PERIOD_DAYS)

    expired = (
        db.query(DunningEpisode)
        .filter(
            DunningEpisode.state == DunningState.THIRD_ATTEMPT_FAILED,
            DunningEpisode.last_failed_at <= cutoff,
        )
        .all()
    )

    # Load every subscription and user up front (two queries) instead of two per episode.
    sub_ids = {episode.subscription_id for episode in expired}
    subs_by_id = {s.id: s for s in db.query(Subscription).filter(Subscription.id.in_(sub_ids)).all()} if sub_ids else {}
    user_ids = {s.user_id for s in subs_by_id.values()}
    users_by_id = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}

    canceled_count = 0
    for episode in expired:
        sub = subs_by_id.get(episode.subscription_id)
        if not sub:
            continue

        if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING):
            handle_payment_recovered(db, sub)
            continue
        if sub.status == SubscriptionStatus.CANCELED:
            close_open_episode(db, sub)
            continue
        if sub.status not in (SubscriptionStatus.PAST_DUE, SubscriptionStatus.UNPAID):
            # A disputed plan is paused; closing the dispute decides what happens to it.
            continue
        paid_up = _stripe_status_if_paid_up(sub)
        if paid_up is not None:
            from billing.webhook_handler import restore_plan_tier

            sub.status = paid_up
            restore_plan_tier(db, sub, "dunning expiry")
            handle_payment_recovered(db, sub)
            logger.warning("Dunning expiry: sub %d is %s at Stripe; kept", sub.id, paid_up.value)
            continue

        # Cancel the subscription — at Stripe first: only once
        # Stripe confirms. Otherwise Stripe keeps retrying the card while we show Free; the
        # episode stays THIRD_ATTEMPT_FAILED so the next hourly run tries again.
        if not cancel_at_stripe(sub):
            continue
        sub.status = SubscriptionStatus.CANCELED
        user = users_by_id.get(sub.user_id)
        if user:
            user.tier = UserTier.FREE

        # Transition episode to CANCELED
        episode.state = DunningState.CANCELED
        episode.resolved_at = now
        episode.resolution = DunningResolution.CANCELED
        episode.next_retry_at = None

        db.flush()

        # Record billing event
        from billing.analytics import record_billing_event
        from subscription_model import BillingEventType

        record_billing_event(
            db,
            BillingEventType.SUBSCRIPTION_CHURNED,
            user_id=sub.user_id,
            tier=sub.tier,
            metadata={"reason": "dunning_grace_period_expired", "dunning_episode_id": episode.id},
        )

        # Send suspension email
        _send_suspension_email(db, sub, user=user)

        canceled_count += 1

        logger.info(
            "Dunning grace expired: episode %d, sub %d canceled",
            episode.id,
            sub.id,
        )

    return canceled_count


def resolve_manually(db: Session, episode_id: int, reason: str | None = None) -> DunningEpisode | None:
    """Manually resolve a dunning episode (admin action).

    Returns the resolved episode, or None if not found/already resolved.
    """
    episode = db.query(DunningEpisode).filter(DunningEpisode.id == episode_id).first()
    if not episode or not episode.is_active:
        return None

    episode.state = DunningState.RESOLVED
    episode.resolved_at = datetime.now(UTC)
    episode.resolution = DunningResolution.MANUAL_OVERRIDE
    episode.next_retry_at = None
    db.flush()

    logger.info("Dunning manually resolved: episode %d, reason=%s", episode.id, reason)

    return episode


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _get_or_create_episode(db: Session, sub: Subscription, stripe_invoice_id: str | None) -> DunningEpisode:
    """Get the active dunning episode for a subscription, or create one.

    If an active episode exists, return it (even if for a different invoice).
    If no active episode, create a new one.
    """
    active = _get_active_episode(db, sub.id)
    if active:
        # Update invoice ID if provided (Stripe may send a new invoice on retry)
        if stripe_invoice_id and active.stripe_invoice_id != stripe_invoice_id:
            active.stripe_invoice_id = stripe_invoice_id
        return active

    # Create new episode. failure_count starts at 0; handle_payment_failed
    # will increment it and set the real state.  We temporarily use
    # FIRST_ATTEMPT_FAILED as a placeholder but mark _is_new so the caller
    # knows to bypass the idempotency guard on the first transition.
    now = datetime.now(UTC)
    episode = DunningEpisode(
        subscription_id=sub.id,
        org_id=_resolve_org_id(db, sub.user_id),
        stripe_invoice_id=stripe_invoice_id,
        state=DunningState.FIRST_ATTEMPT_FAILED,
        failure_count=0,  # Will be incremented by caller
        first_failed_at=now,
        last_failed_at=now,
    )
    episode._is_new = True  # type: ignore[attr-defined]
    db.add(episode)
    db.flush()
    return episode


def _get_active_episode(db: Session, subscription_id: int) -> DunningEpisode | None:
    """Get the active (non-resolved, non-canceled) dunning episode for a subscription."""
    return (
        db.query(DunningEpisode)
        .filter(
            DunningEpisode.subscription_id == subscription_id,
            DunningEpisode.state.notin_([DunningState.CANCELED, DunningState.RESOLVED]),
        )
        .first()
    )


def _resolve_org_id(db: Session, user_id: int) -> int | None:
    """Resolve the org_id for a user."""
    user = db.query(User).filter(User.id == user_id).first()
    return user.organization_id if user else None


def _state_order() -> dict[DunningState, int]:
    """Numeric ordering of states for idempotency checks."""
    return {
        DunningState.FIRST_ATTEMPT_FAILED: 1,
        DunningState.SECOND_ATTEMPT_FAILED: 2,
        DunningState.THIRD_ATTEMPT_FAILED: 3,
        DunningState.GRACE_PERIOD: 4,
        DunningState.CANCELED: 5,
        DunningState.RESOLVED: 5,
    }


# Stripe currencies with no minor unit: the integer amount is already whole units.
_ZERO_DECIMAL_CURRENCIES = frozenset(
    {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf"}
)


def invoice_amount_text(invoice: dict, field: str) -> str | None:
    """The amount a Stripe invoice event states, as email text, or None to leave it out.

    The amount comes from the invoice. Stripe's ``amount_due`` / ``amount_remaining`` / ``amount_paid``
    already include discounts, seats, tax, credits and proration; a figure rebuilt from the list price would
    be wrong for any such invoice.

    Returns None (the email then names no amount) when the field is missing or not
    a whole number, the amount is zero or negative, or the currency is missing.
    """
    raw = invoice.get(field)
    currency = invoice.get("currency")
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        return None
    if not isinstance(currency, str) or not currency.strip():
        return None
    code = currency.strip().lower()
    if code in _ZERO_DECIMAL_CURRENCIES:
        return f"{raw:,} {code.upper()}"
    whole, cents = divmod(raw, 100)
    if code == "usd":
        return f"${whole:,}.{cents:02d}"
    return f"{whole:,}.{cents:02d} {code.upper()}"


def failed_invoice_amount_text(invoice: dict) -> str | None:
    """What is still owed on a failed invoice, or None to leave it out.

    ``amount_remaining`` (due less anything already paid) when Stripe sends it, else
    ``amount_due``. An invoice the event already shows as paid owes nothing, so no
    amount is stated.
    """
    if invoice.get("status") == "paid" or invoice.get("paid") is True:
        return None
    field = "amount_remaining" if "amount_remaining" in invoice else "amount_due"
    return invoice_amount_text(invoice, field)


def _format_plan_name(sub: Subscription) -> str:
    """Format plan name for email."""
    tier = (sub.tier or "free").capitalize()
    interval = sub.billing_interval.value if sub.billing_interval else "monthly"
    return f"Paciolus {tier} ({interval})"


def _get_portal_url(sub: Subscription) -> str:
    """Get the Stripe billing portal URL for payment method updates."""
    from config import FRONTEND_URL

    # Direct users to the billing settings page (which has a portal link)
    return f"{FRONTEND_URL}/settings/billing"


def _send_dunning_email_for_state(
    db: Session,
    sub: Subscription,
    episode: DunningEpisode,
    state: DunningState,
    amount: str | None = None,
) -> None:
    """Send the appropriate dunning email for a state transition. Non-blocking."""
    user = db.query(User).filter(User.id == sub.user_id).first()
    if not user:
        return

    portal_url = _get_portal_url(sub)
    plan_name = _format_plan_name(sub)

    try:
        from email_service import (
            send_dunning_final_notice,
            send_dunning_first_failure,
            send_dunning_second_failure,
        )

        if state == DunningState.FIRST_ATTEMPT_FAILED:
            send_dunning_first_failure(user.email, amount, plan_name, portal_url)
        elif state == DunningState.SECOND_ATTEMPT_FAILED:
            send_dunning_second_failure(user.email, amount, portal_url)
        elif state == DunningState.THIRD_ATTEMPT_FAILED:
            suspension_date = (datetime.now(UTC) + timedelta(days=GRACE_PERIOD_DAYS)).strftime("%B %d, %Y")
            send_dunning_final_notice(user.email, suspension_date, portal_url)
    except Exception:
        logger.exception("Failed to send dunning email for episode %d", episode.id)


def _send_recovery_email(db: Session, sub: Subscription, amount: str | None = None) -> None:
    """Send payment recovered email. Non-blocking."""
    user = db.query(User).filter(User.id == sub.user_id).first()
    if not user:
        return

    try:
        from email_service import send_dunning_recovered

        send_dunning_recovered(user.email, amount)
    except Exception:
        logger.exception("Failed to send recovery email for sub %d", sub.id)


def _send_suspension_email(db: Session, sub: Subscription, user: User | None = None) -> None:
    """Send account suspended email. Non-blocking.

    ``user`` may be passed when the caller already loaded it.
    """
    if user is None:
        user = db.query(User).filter(User.id == sub.user_id).first()
    if not user:
        return

    try:
        from config import FRONTEND_URL
        from email_service import send_dunning_suspended

        send_dunning_suspended(user.email, f"{FRONTEND_URL}/pricing")
    except Exception:
        logger.exception("Failed to send suspension email for sub %d", sub.id)
