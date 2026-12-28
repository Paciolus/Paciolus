"""Account termination: the record the scheduled deletion counts from (Sprint 1061).

Terms §12.3: on termination "Your access to Paciolus will be revoked
immediately" and "Your stored data ... will be deleted within 30 days". A
termination is recorded here, by a superadmin, on the day it is decided or
requested. ``cleanup_scheduler.purge_terminated_accounts`` erases the account
through ``services.account_erasure.erase_account`` before day 30.

Only this module sets ``users.terminated_at``. A cancelled, dunned, disputed or
force-cancelled subscription, and removal from an organization, leave the
account open on Free with no clock. Self-service deletion and the admin erase
route are immediate and never pass through here.

A termination is refused (409) on day 0 for anything that would block the
erasure on day 30 (``check_erasable``), and while the account has a live Stripe
subscription: the admin cancels it in Stripe first, as with force cancel.
Paciolus makes no Stripe call here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from models import TerminationReason, User

# Terms §12.3: stored data is deleted within 30 days of termination.
ERASURE_DEADLINE = timedelta(days=30)


class TerminationBlocked(Exception):
    """The account cannot be terminated now; ``code`` says why."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def has_live_stripe_subscription(db: Session, user_id: int) -> bool:
    """True when Stripe would still bill this account (the case erasure would cancel)."""
    from subscription_model import Subscription, SubscriptionStatus

    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if sub is None or not sub.stripe_subscription_id:
        return False
    return sub.status != SubscriptionStatus.CANCELED


def check_terminable(db: Session, user: User) -> None:
    """Raise ``ErasureBlocked`` or ``TerminationBlocked`` if the account cannot be terminated."""
    from services.account_erasure import check_erasable

    # No cascade (owner, 2026-12-24): members are separate customers; transfer ownership or remove members first.
    check_erasable(db, user)  # same refusals and codes as the erasure on day 30
    if has_live_stripe_subscription(db, user.id):
        raise TerminationBlocked(
            "This account has a live Stripe subscription. Cancel it in Stripe first, then record the termination.",
            "TERMINATION_LIVE_SUBSCRIPTION",
        )


@dataclass(frozen=True)
class TerminationResult:
    changed: bool
    terminated_at: datetime
    reason: str


def terminate_account(
    db: Session, user: User, reason: TerminationReason, *, now: datetime | None = None
) -> TerminationResult:
    """Record the termination, deactivate the account and end every session.

    An account already terminated is left exactly as it is (``changed=False``).
    Raises before changing anything if the account cannot be terminated. Does
    not commit the termination itself: the caller writes its audit entry, then
    ``end_sessions`` commits both.
    """
    if user.terminated_at is not None:
        return TerminationResult(False, _aware(user.terminated_at), str(user.termination_reason or ""))
    check_terminable(db, user)
    moment = now or datetime.now(UTC)
    user.terminated_at = moment
    user.termination_reason = TerminationReason(reason).value
    user.is_active = False
    db.flush()
    return TerminationResult(True, moment, user.termination_reason)


def end_sessions(db: Session, user: User) -> int:
    """End every session the way "revoke all sessions" does. Commits."""
    from services.auth.sessions import revoke_all_user_sessions

    return revoke_all_user_sessions(db, user)


def reinstate_account(db: Session, user: User) -> bool:
    """Undo a termination before erasure. Returns False if the account was not terminated.

    Locks the user's row first (PR #508 review, Codex P1): the scheduled erasure holds the
    same lock through its deletion, so a reinstatement waits for an erasure in progress and
    then finds the account gone (False) instead of reinstating an account being deleted.
    """
    locked = db.query(User).filter(User.id == user.id).with_for_update().populate_existing().first()
    if locked is None or locked.terminated_at is None:
        return False
    user = locked
    user.terminated_at = None
    user.termination_reason = None
    user.is_active = True
    db.flush()
    return True


def pending_terminations(db: Session) -> list[dict[str, Any]]:
    """Terminated accounts not yet erased, oldest first (an erased account has no row)."""
    rows = (
        db.query(User.id, User.terminated_at, User.termination_reason)
        .filter(User.terminated_at.is_not(None))
        .order_by(User.terminated_at.asc(), User.id.asc())
        .all()
    )
    return [
        {
            "user_id": user_id,
            "terminated_at": _aware(terminated_at),
            "due_at": _aware(terminated_at) + ERASURE_DEADLINE,
            "reason": reason,
        }
        for user_id, terminated_at, reason in rows
    ]
