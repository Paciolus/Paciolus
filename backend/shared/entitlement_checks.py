"""
FastAPI dependency functions for tier-based entitlement enforcement.

Phase LXIX: Pricing Restructure v3.
- Renamed diagnostic→upload limits
- Added feature-level check functions (export_sharing, admin_dashboard, etc.)
- Updated seat enforcement with org member counting

These are injected as Depends() on routes that need gating.
When ENTITLEMENT_ENFORCEMENT is "soft", violations are logged but not blocked.
When "hard" (default), violations return 403 with upgrade_url.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import require_current_user
from database import get_db
from models import Client, User, UserTier
from shared.entitlements import TierEntitlements, get_entitlements

logger = logging.getLogger(__name__)


_SUB_CACHE_KEY = "_paciolus_subscription_by_user"


def _user_subscription(db: Session, user_id: int) -> object:
    """The user's Subscription row, queried at most once per session.

    Sprint 821: a testing upload resolved it three times (tool access, then
    the upload limit twice). The row is remembered in the session's own
    ``info`` dict — it lives exactly as long as the request's session — and is
    re-validated on every use: a row deleted, detached or re-pointed since is
    dropped and re-queried, and an expired one refreshes on attribute access
    as usual. A miss is not remembered, so a row created later in the request
    is still found.
    """
    from sqlalchemy import inspect as sa_inspect

    from subscription_model import Subscription

    cache: dict[int, object] = db.info.setdefault(_SUB_CACHE_KEY, {})
    sub = cache.get(user_id)
    if sub is not None:
        state = sa_inspect(sub)
        if state.session is db and not state.deleted and not state.was_deleted and not state.detached:
            if sub.user_id == user_id:
                return sub
        cache.pop(user_id, None)
    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if sub is not None:
        cache[user_id] = sub
    return sub


def get_effective_entitlements(user: User, db: object) -> TierEntitlements:
    """Derive entitlements from BOTH User.tier AND Subscription.status.

    AUDIT-06 FIX 2: Subscription-status-aware entitlement resolution.

    Rules:
    - If user.tier is FREE and the user is in no organization -> free-tier
      entitlements (no subscription check needed)
    - If user has an active or trialing subscription -> tier-based entitlements
    - If user's subscription is PAST_DUE, CANCELED, or UNPAID -> free-tier entitlements
    - If the user has no subscription row and is a non-owner member of an
      organization -> the organization's (owner's) live subscription decides:
      ACTIVE/TRIALING -> its tier, anything else (or none) -> free tier
    - If user.tier is paid but no subscription row exists (and the user is not
      a non-owner org member) -> tier-based entitlements
      (in production, paid-tier users always have subscriptions via checkout flow)
    - If db is not a valid Session (e.g., unresolved Depends in direct calls) -> tier-based

    Sprint 849 (security review M5): a member's ``user.tier`` is copied from
    the owner's plan when they join and was then trusted indefinitely,
    because members never have a Subscription row of their own. An owner who
    moved Enterprise -> Solo (or was force-canceled by an admin) left every
    member on Enterprise. For members, ``user.tier`` is now only a display
    cache; the owner's subscription is read on every check.
    """
    # An int check, not truthiness: a mock user's auto-attribute is not an org.
    is_org_member = isinstance(getattr(user, "organization_id", None), int)
    if user.tier == UserTier.FREE and not is_org_member:
        return get_entitlements(UserTier.FREE)

    # Gracefully handle non-Session db (e.g., unresolved Depends from unit tests)
    if not isinstance(db, Session):
        return get_entitlements(UserTier(user.tier.value))

    sub = _user_subscription(db, user.id)

    if sub is None and is_org_member:
        member_entitlements = _org_member_entitlements(db, user)
        if member_entitlements is not None:
            return member_entitlements

    if user.tier == UserTier.FREE:
        return get_entitlements(UserTier.FREE)

    if sub is None:
        # No subscription row — trust the tier (checkout flow always creates one in production)
        return get_entitlements(UserTier(user.tier.value))

    from subscription_model import PAID_ACCESS_STATUSES

    if sub.status in PAID_ACCESS_STATUSES:
        return get_entitlements(UserTier(user.tier.value))

    # CANCELED, UNPAID or any other non-paying status -> free tier (PAST_DUE keeps access: QP-1)
    return get_entitlements(UserTier.FREE)


def _org_member_entitlements(db: Session, user: User) -> TierEntitlements | None:
    """Entitlements a non-owner org member inherits from the org's subscription.

    Sprint 849 (security review M5). Returns None when the user is not a
    non-owner member (a dangling ``organization_id``, or the user owns the
    org) so the caller falls through to the user's own rules: an owner's
    entitlements still come from their own subscription row.
    """
    from organization_model import Organization

    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    if org is None or org.owner_user_id == user.id:
        return None
    return _resolve_subscription_for_org(db, org)[1]


def _get_enforcement_mode() -> str:
    """Get entitlement enforcement mode from config (lazy to avoid circular import)."""
    from config import _load_optional

    return _load_optional("ENTITLEMENT_ENFORCEMENT", "hard")


def _raise_or_log(user: User, resource: str, detail: str, extra: dict | None = None) -> None:
    """Raise 403 in hard mode, log warning in soft mode.

    ``extra`` adds fields to the error detail (Sprint 903: ``resets_on`` for the
    upload cap, which the frontend states instead of "upgrade").
    """
    mode = _get_enforcement_mode()
    msg = f"Tier limit ({user.tier.value}): {detail} [user_id={user.id}]"

    if mode == "soft":
        logger.warning("SOFT entitlement block: %s", msg)
        return

    raise HTTPException(
        status_code=403,
        detail={
            "code": "TIER_LIMIT_EXCEEDED",
            "message": detail,
            "resource": resource,
            "current_tier": user.tier.value,
            "upgrade_url": "/pricing",
            **(extra or {}),
        },
    )


# A billing period at most this long is a monthly period: its allowance window
# is the period itself. Stripe's monthly periods run 28-31 days.
_MONTHLY_PERIOD_MAX = timedelta(days=32)


def _naive_utc(dt: datetime | None) -> datetime | None:
    """Naive UTC, the representation the DateTime columns hold on both dialects."""
    if dt is None:
        return None
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


def _monthly_anniversary_on_or_before(anchor: datetime, now: datetime) -> datetime:
    """The latest monthly anniversary of ``anchor`` that is <= ``now`` (both naive UTC).

    The day of month is clamped to the month's length, so a Jan 31 anchor falls
    on Feb 28 (29 in a leap year), Mar 31, Apr 30, ...
    """
    import calendar

    year, month = now.year, now.month
    for _ in range(2):
        day = min(anchor.day, calendar.monthrange(year, month)[1])
        candidate = anchor.replace(year=year, month=month, day=day)
        if candidate <= now:
            return candidate
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return candidate  # unreachable: the previous month's anniversary is always <= now


def upload_window_start(sub: object, now: datetime | None = None) -> datetime:
    """Start of the monthly allowance window ``sub`` is in at ``now`` (naive UTC).

    Sprint 790 (PR #227 review): the allowance is **monthly** on every billing
    interval, but the counter used to reset only when the billing period did -
    once a year on an annual plan, so an annual subscriber at the cap in month 1
    would have been locked out for eleven months.

    - **Monthly period** (``current_period_start``..``current_period_end`` spans
      at most 32 days): the window is the period itself, exactly as before.
    - **Anything longer, or no period on record** (annual plans, admin-extended
      periods, rows without Stripe dates): the window is the latest monthly
      anniversary of the billing anchor - ``current_period_start``, else
      ``created_at`` - that is <= now, with day-of-month clamping.
    """
    now_n = _naive_utc(now or datetime.now(UTC))
    assert now_n is not None
    start = _naive_utc(getattr(sub, "current_period_start", None))
    end = _naive_utc(getattr(sub, "current_period_end", None))
    if start is not None and end is not None and end - start <= _MONTHLY_PERIOD_MAX and start <= now_n:
        return start
    anchor = start or _naive_utc(getattr(sub, "created_at", None))
    if anchor is None:
        # No date at all to anchor on: fall back to the calendar month.
        return now_n.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return _monthly_anniversary_on_or_before(anchor, now_n)


def upload_window_start_for(db: Session, user_id: int) -> datetime:
    """Start of the allowance window ``uploads_used_this_period`` counts in (naive UTC; Sprint 1080)."""
    sub = _meter_subscription(db, user_id)
    if sub is not None:
        return upload_window_start(sub)
    now_n = _naive_utc(datetime.now(UTC))
    assert now_n is not None
    return now_n.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def upload_window_reset(db: Session, user_id: int, now: datetime | None = None) -> datetime:
    """When the user's current monthly upload allowance resets (naive UTC; Sprint 903).

    Mirrors ``uploads_used_this_period``: a metered subscription resets at the end
    of a monthly billing period, or at the next monthly anniversary of its window
    start; everyone else (Free, lapsed) on the 1st of next calendar month.
    """
    import calendar

    now_n = _naive_utc(now or datetime.now(UTC))
    assert now_n is not None
    sub = _meter_subscription(db, user_id)
    if sub is None:
        year, month = (now_n.year + 1, 1) if now_n.month == 12 else (now_n.year, now_n.month + 1)
        return datetime(year, month, 1)
    start = _naive_utc(getattr(sub, "current_period_start", None))
    end = _naive_utc(getattr(sub, "current_period_end", None))
    if start is not None and end is not None and end - start <= _MONTHLY_PERIOD_MAX and start <= now_n:
        return end
    window = upload_window_start(sub, now_n)
    anchor_day = (start or _naive_utc(getattr(sub, "created_at", None)) or window).day
    year, month = (window.year + 1, 1) if window.month == 12 else (window.year, window.month + 1)
    return window.replace(year=year, month=month, day=min(anchor_day, calendar.monthrange(year, month)[1]))


def _metered_subscription(sub: object) -> bool:
    """Whether the subscription's own counter is the meter for this user.

    Sprint 790: only an ACTIVE or TRIALING subscription has a counter that is
    reset each billing period (``reset_upload_quotas`` and the period-rollover
    reset in ``billing.subscription_manager``). A PAST_DUE / CANCELED / UNPAID
    row is never reset again, so once the counter actually moves it would
    accumulate for ever and lock a lapsed subscriber out of the Free allowance
    permanently. Those users are metered exactly like a user with no row.
    """
    if sub is None or getattr(sub, "uploads_used_current_period", None) is None:
        return False
    # QP-1: PAST_DUE keeps paid access, so it keeps its paid meter. The monthly
    # window (``uploads_window_start``) stops a stale count from accumulating.
    from subscription_model import PAID_ACCESS_STATUSES

    return getattr(sub, "status", None) in PAID_ACCESS_STATUSES


def _meter_subscription(db: Session, user_id: int) -> object | None:
    """The subscription whose counter meters ``user_id``, or None for the usage ledger.

    Mirrors ``get_effective_entitlements``, so the allowance a user is held to
    and the counter it is checked against come from the same subscription:

    - the user's own ACTIVE/TRIALING subscription;
    - else, for a non-owner firm member with no subscription row of their own,
      the firm's ACTIVE/TRIALING subscription - one allowance shared by the
      firm (Sprint 878, CEO decision; review AZ-05). Before, a member was
      counted alone, from ActivityLog, against the firm's allowance;
    - else None: Free, or a lapsed plan, metered on ``upload_usage_events``.
    """
    sub = _user_subscription(db, user_id)
    if _metered_subscription(sub):
        return sub
    if sub is not None:
        return None
    from organization_model import Organization

    user = db.get(User, user_id)
    org_id = getattr(user, "organization_id", None)
    if not isinstance(org_id, int):
        return None
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org is None or org.owner_user_id == user_id:
        return None
    firm_sub = _resolve_subscription_for_org(db, org)[0]
    return firm_sub if _metered_subscription(firm_sub) else None


def uploads_used_this_period(db: Session, user_id: int) -> int:
    """Uploads consumed in the current period - the number the quota compares against.

    Metering unit (Sprint 790): **one successful analysis run is one upload.**
    A run that takes two files in one request (AR aging TB + sub-ledger, three-way
    match, flux current + prior) costs one; a run that fails costs nothing. The
    counter is advanced by ``increment_upload_count`` from the success path of
    ``shared.tool_run_recorder.maybe_record_tool_run(..., consumes_upload=True)``
    and nowhere else. Bulk upload consumes nothing: it runs no engine yet.

    Source of the count (``_meter_subscription`` decides which):
    - an ACTIVE/TRIALING subscription - the user's own, or for a firm member
      without one, the firm's -> ``Subscription.uploads_used_current_period``,
      counted only while ``uploads_window_start`` is the current monthly window
      (see ``upload_window_start``) - a count from a closed window reads as 0;
    - otherwise (Free, or a lapsed subscription) -> this calendar month's rows in
      the server-side usage ledger ``upload_usage_events`` (Sprint 878). It used
      to be ``ActivityLog``, which the browser writes and "Clear history"
      archives. Exactly one source is ever read, so a user is never counted twice.
    """
    sub = _meter_subscription(db, user_id)
    if sub is not None:
        stored = _naive_utc(getattr(sub, "uploads_window_start", None))
        if stored is None or stored < upload_window_start(sub):
            # The count belongs to an allowance window that has closed (or was
            # never opened): this month's allowance is untouched.
            return 0
        return int(sub.uploads_used_current_period or 0)  # type: ignore[attr-defined]

    from upload_usage_model import UploadUsageEvent

    month_start = _naive_utc(datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0))
    return (
        db.query(func.count(UploadUsageEvent.id))
        .filter(UploadUsageEvent.user_id == user_id, UploadUsageEvent.consumed_at >= month_start)
        .scalar()
    ) or 0


def check_upload_limit(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user hasn't exceeded their monthly upload limit.

    See ``uploads_used_this_period`` for the metering unit and the count source.
    Every endpoint that calls this must reach an increment on its success path
    (``maybe_record_tool_run(..., consumes_upload=True)`` or
    ``increment_upload_count``) - ``tests/test_sprint_790_upload_metering.py``
    enforces that mechanically. Returns the user if allowed, raises 403 if the
    limit is reached.
    """
    entitlements = get_effective_entitlements(user, db)

    if entitlements.uploads_per_month == 0:
        return user  # unlimited

    count = uploads_used_this_period(db, user.id)

    if count >= entitlements.uploads_per_month:
        resets = upload_window_reset(db, user.id)
        resets_text = f"{resets.strftime('%B')} {resets.day}, {resets.year}"
        if user.tier == UserTier.FREE:
            message = (
                f"Monthly upload limit reached ({count}/{entitlements.uploads_per_month}). "
                f"Upgrade your plan for more uploads."
            )
        else:
            # Sprint 903 (A8): Solo is the only self-serve plan, so "upgrade" has
            # nowhere to go — say when the allowance resets and who to contact.
            message = (
                f"Monthly upload limit reached ({count}/{entitlements.uploads_per_month}). "
                f"Your allowance resets on {resets_text}. Need more? Contact sales@paciolus.com."
            )
        _raise_or_log(user, "uploads", message, extra={"resets_on": resets.date().isoformat()})

    return user


# Backward compatibility alias
check_diagnostic_limit = check_upload_limit


def increment_upload_count(db: Session, user_id: int, tool_name: str | None = None) -> None:
    """Consume one unit of the user's upload allowance.

    Called after a successful analysis run (see ``uploads_used_this_period``),
    and advances exactly the source that function reads:

    - metered on a subscription (their own, or their firm's) -> the counter
      below;
    - otherwise (Free, lapsed) -> one row in ``upload_usage_events``, committed
      here. Sprint 878 (review AZ-05): this used to return early, leaving Free
      metered by ActivityLog rows the browser writes and can clear.

    One atomic ``UPDATE``, so concurrent runs cannot lose an increment, which
    also rolls the monthly window over in the same statement: if the stored
    window is missing or older than the current one, the counter restarts at 1
    and the window moves to the current start; otherwise it is ``n + 1``. The
    database re-evaluates the CASE against the row it locks, so two runs racing
    across a window boundary yield 1 then 2, not 1 and 1.

    **It must not move ``updated_at``** (PR #227 review). The webhook handler
    orders Stripe events against ``Subscription.updated_at`` and acknowledges
    an event created at-or-before it *without processing it*. The column's ORM
    ``onupdate`` fires for any ORM-enabled UPDATE that does not set it, so a
    routine upload landing between an event's creation and its delivery would
    have silently dropped a renewal, cancellation or payment-status change.
    Assigning the column to itself keeps it out of ``onupdate``'s reach.

    Commits only when a row was updated; the commit expires every loaded
    instance (including the per-session cached row), so the next read sees the
    new values.
    """
    from sqlalchemy import case, or_, update

    from subscription_model import Subscription

    sub = _meter_subscription(db, user_id)
    if sub is None:
        from upload_usage_model import UploadUsageEvent

        db.add(UploadUsageEvent(user_id=user_id, tool_name=tool_name))
        db.commit()
        return
    window = upload_window_start(sub)

    rolled_over = or_(
        Subscription.uploads_window_start.is_(None),
        Subscription.uploads_window_start < window,
    )
    result = db.execute(
        update(Subscription)
        # By id, not user_id: a firm member's run advances the firm's row.
        .where(Subscription.id == sub.id)  # type: ignore[attr-defined]
        .values(
            uploads_used_current_period=case(
                (rolled_over, 1),
                else_=func.coalesce(Subscription.uploads_used_current_period, 0) + 1,
            ),
            uploads_window_start=case((rolled_over, window), else_=Subscription.uploads_window_start),
            updated_at=Subscription.updated_at,
        )
        .execution_options(synchronize_session=False)
    )
    if not result.rowcount:  # type: ignore[attr-defined]
        return
    db.commit()


def check_client_limit(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user hasn't exceeded their client limit."""
    entitlements = get_effective_entitlements(user, db)

    if entitlements.max_clients == 0:
        return user  # unlimited

    # Sprint 920: an archived ("deleted") client frees its slot.
    count = (
        db.query(func.count(Client.id)).filter(Client.user_id == user.id, Client.archived_at.is_(None)).scalar()
    ) or 0

    if count >= entitlements.max_clients:
        _raise_or_log(
            user,
            "clients",
            f"Client limit reached ({count}/{entitlements.max_clients}). Upgrade your plan to add more clients.",
        )

    return user


def check_format_access(format_name: str) -> object:
    """Factory that returns a dependency checking format access for the given format."""

    def _dependency(
        user: Annotated[User, Depends(require_current_user)],
        db: Session = Depends(get_db),
    ) -> User:
        entitlements = get_effective_entitlements(user, db)

        # Empty set = all formats allowed
        if not entitlements.formats_allowed:
            return user

        if format_name not in entitlements.formats_allowed:
            _raise_or_log(
                user,
                "format_access",
                f"File format '{format_name}' is not available on your current plan. Upgrade to access this format.",
            )

        return user

    return _dependency


def enforce_format_access(user: User, db: Session, filename: str | None, file_bytes: bytes | None = None) -> None:
    """Programmatic format-access check for upload routes.

    Sprint 678: format is determined from the uploaded file at request time,
    so the dependency-factory form of ``check_format_access`` (which needs the
    format name at route definition time) does not fit. This helper takes a
    filename and extracts the extension without the leading dot, lower-cased,
    matching ``TierEntitlements.formats_allowed``.

    Sprint 878 (review AZ-04): when the name carries no extension, the parser
    detects the format from the bytes (``shared.file_formats.detect_format``),
    so a PDF named ``trial_balance`` was parsed as a PDF while this check
    returned early. Pass ``file_bytes`` and the same detection decides here.
    Callers must pass the name and bytes of the input they will actually
    process - for a preflight token, the cached file, not the new upload.

    Invoked from ``routes/audit_pipeline.py``, ``routes/audit_preview.py`` and
    ``routes/audit_upload.py`` after the file is received but before heavy
    processing.
    """
    import os

    ext = os.path.splitext(filename or "")[1].lower().lstrip(".")
    if not ext and file_bytes:
        from shared.file_formats import FileFormat, detect_format

        detected = detect_format(file_bytes=file_bytes).format
        if detected != FileFormat.UNKNOWN:
            ext = detected.value
    if not ext:
        return

    entitlements = get_effective_entitlements(user, db)
    if not entitlements.formats_allowed:
        return

    if ext not in entitlements.formats_allowed:
        _raise_or_log(
            user,
            "format_access",
            f"File format '.{ext}' is not available on your current plan. Upgrade for access.",
        )


def check_workspace_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes engagement workspace access."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.workspace:
        _raise_or_log(
            user,
            "workspace",
            "Engagement workspace is not available on your current plan. Upgrade to Solo or higher.",
        )

    return user


def check_export_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier allows any export (PDF/Excel/CSV).

    Free tier has no export capability (view-only).
    """
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.pdf_export and not entitlements.excel_export and not entitlements.csv_export:
        _raise_or_log(
            user,
            "export",
            "Exports are not available on the Free plan. Upgrade to Solo or higher for export access.",
        )

    return user


def check_export_sharing_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes export sharing (Professional+)."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.export_sharing:
        _raise_or_log(
            user,
            "export_sharing",
            "Export sharing is not available on your current plan. Upgrade to Professional or higher.",
        )

    return user


def check_admin_dashboard_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes admin dashboard access (Professional+)."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.admin_dashboard:
        _raise_or_log(
            user,
            "admin_dashboard",
            "Admin dashboard is not available on your current plan. Upgrade to Professional or higher.",
        )

    return user


def check_activity_log_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes team activity log access (Professional+)."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.activity_logs:
        _raise_or_log(
            user,
            "activity_logs",
            "Team activity logs are not available on your current plan. Upgrade to Professional or higher.",
        )

    return user


def check_bulk_upload_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes bulk upload (Enterprise only)."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.bulk_upload:
        _raise_or_log(
            user,
            "bulk_upload",
            "Bulk upload is not available on your current plan. Upgrade to Enterprise for bulk upload.",
        )

    return user


def check_custom_branding_access(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's tier includes custom branding (Enterprise only)."""
    entitlements = get_effective_entitlements(user, db)

    if not entitlements.custom_branding:
        _raise_or_log(
            user,
            "custom_branding",
            "Custom branding is not available on your current plan. Upgrade to Enterprise for custom branding.",
        )

    return user


def _get_seat_enforcement_mode() -> str:
    """Get seat enforcement mode from config (lazy to avoid circular import)."""
    from config import _load_optional

    return _load_optional("SEAT_ENFORCEMENT_MODE", "hard")


# Default free-tier seat cap applied when no org subscription exists
_FREE_TIER_SEAT_CAP = 1


def _resolve_org_subscription(db: Session, org_id: int) -> tuple:
    """Resolve the authoritative subscription for an organization.

    Looks up via org.subscription_id first. Falls back to the org owner's
    active subscription if subscription_id is null (org-first lifecycle).
    Returns (Subscription | None, TierEntitlements).
    """
    from organization_model import Organization

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        return None, get_entitlements(UserTier.FREE)
    return _resolve_subscription_for_org(db, org)


def _resolve_subscription_for_org(db: Session, org: object) -> tuple:
    """``_resolve_org_subscription`` for an already-loaded Organization row.

    Sprint 849: split out so member entitlement resolution, which has already
    loaded the org to compare its owner, does not query it twice.
    """
    from subscription_model import PAID_ACCESS_STATUSES, Subscription

    sub = None
    if org.subscription_id:
        sub = db.query(Subscription).filter(Subscription.id == org.subscription_id).first()

    # Fallback: resolve from org owner's active subscription
    if sub is None and org.owner_user_id:
        sub = (
            db.query(Subscription)
            .filter(
                Subscription.user_id == org.owner_user_id,
                Subscription.status.in_(PAID_ACCESS_STATUSES),
            )
            .first()
        )
        # Backfill the linkage if found
        if sub is not None:
            org.subscription_id = sub.id
            db.flush()

    if sub is None:
        return None, get_entitlements(UserTier.FREE)

    # AUDIT-06 FIX 2: Check subscription status — CANCELED/UNPAID -> free tier (PAST_DUE keeps access: QP-1)
    if sub.status not in PAID_ACCESS_STATUSES:
        return sub, get_entitlements(UserTier.FREE)

    tier = UserTier(sub.tier) if sub.tier else UserTier.FREE
    return sub, get_entitlements(tier)


def check_seat_limit_for_org(db: Session, org_id: int, exclude_invite_id: int | None = None) -> None:
    """Check seat limit against the org's subscription (not the caller's).

    Raises HTTPException 403 if the org has exceeded its seat allocation.
    If no org subscription exists, enforces a default free-tier seat cap.

    Args:
        exclude_invite_id: If provided, subtract 1 from the pending invite count.
            Used during invite acceptance to avoid double-counting the invite being
            consumed (it converts from pending to accepted, not adding a new seat).
    """
    from organization_model import OrganizationMember
    from subscription_model import PAID_ACCESS_STATUSES

    sub, entitlements = _resolve_org_subscription(db, org_id)

    # Sprint 881 (AZ-08): the paid allocation holds only while the subscription is
    # paying (QP-1: active, trialing, or past due during Stripe's retries). Cancelled,
    # unpaid, paused or incomplete leaves the Free allowance — existing members
    # stay, no new seat is reserved or taken.
    if sub is not None and sub.status in PAID_ACCESS_STATUSES:
        total_seats = sub.total_seats
    else:
        total_seats = _FREE_TIER_SEAT_CAP

    if total_seats <= 0:
        return

    member_count = (
        db.query(func.count(OrganizationMember.id)).filter(OrganizationMember.organization_id == org_id).scalar()
    ) or 0

    # Include pending invites in count to prevent over-invitation.
    # Sprint 691: exclude PENDING invites whose expires_at has lapsed — without
    # this filter, stale invites that were never accepted (or swept to EXPIRED
    # at acceptance time per routes/organization.py:288) consume a seat forever.
    from organization_model import InviteStatus, OrganizationInvite

    pending_invites = (
        db.query(func.count(OrganizationInvite.id))
        .filter(
            OrganizationInvite.organization_id == org_id,
            OrganizationInvite.status == InviteStatus.PENDING,
            OrganizationInvite.expires_at > datetime.now(UTC),
        )
        .scalar()
    ) or 0

    # When accepting an invite, exclude the invite being accepted from the
    # pending count — it's being converted, not adding a new seat.
    if exclude_invite_id is not None and pending_invites > 0:
        pending_invites -= 1

    effective_count = member_count + pending_invites

    mode = _get_seat_enforcement_mode()
    if effective_count >= total_seats:
        tier_label = sub.tier if sub else "free"
        detail = f"Organization seat limit reached ({effective_count}/{total_seats}). Add more seats or remove members."
        msg = f"Seat limit ({tier_label}): {detail} [org_id={org_id}]"
        if mode == "soft":
            logger.warning("SOFT seat enforcement: %s", msg)
        else:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "TIER_LIMIT_EXCEEDED",
                    "message": detail,
                    "resource": "seats",
                    "current_tier": tier_label,
                    "upgrade_url": "/pricing",
                },
            )


def check_seat_limit(
    user: Annotated[User, Depends(require_current_user)],
    db: Session = Depends(get_db),
) -> User:
    """Check that the user's organization hasn't exceeded its seat allocation.

    Delegates to check_seat_limit_for_org using the user's org context,
    ensuring enforcement runs against the org subscription regardless of
    who the caller is.
    """
    if not user.organization_id:
        return user

    check_seat_limit_for_org(db, user.organization_id)

    return user
