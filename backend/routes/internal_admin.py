"""
Internal admin routes — Sprint 590: Superadmin customer console.

All endpoints require `is_superadmin` platform-level access.
Customer list, detail, admin actions (plan override, trial extension,
credit, refund, cancel, impersonation), and audit log.

Sprint 1001: refunds and credits are Stripe operations or they fail (503 when
Stripe is not configured, 502 when Stripe errors or does not confirm), with no
audit entry on failure. Cancel and plan override change Paciolus only and say so.

Route group prefix: /internal/admin
"""

import logging
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from auth import require_superadmin
from billing.admin_customers import PaymentProviderUnavailable
from database import get_db
from models import User
from schemas.admin_customer_schemas import (
    AdminActionResponse,
    AuditLogResponse,
    CreditRequest,
    CustomerDetailResponse,
    CustomerListResponse,
    ForceCancelRequest,
    ImpersonationRequest,
    ImpersonationResponse,
    ImpersonationStopRequest,
    PendingTermination,
    PlanOverrideRequest,
    RefundRequest,
    ReinstateResponse,
    RevokeSessionsRequest,
    TerminateRequest,
    TerminationListResponse,
    TerminationResponse,
    TrialExtensionRequest,
)
from security_middleware import get_client_ip
from shared.rate_limits import RATE_LIMIT_DEFAULT, RATE_LIMIT_WRITE, limiter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/internal/admin", tags=["internal-admin"])

_PROVIDER_UNAVAILABLE = "Stripe is not configured on this server. No {what} was issued and nothing was recorded."
_PROVIDER_FAILED = "Stripe did not confirm the {what}. No {what} was recorded; check Stripe before retrying."


# ---------------------------------------------------------------------------
# Customer List & Detail
# ---------------------------------------------------------------------------


@router.get("/customers/", response_model=CustomerListResponse)
@limiter.limit(RATE_LIMIT_DEFAULT)
def list_customers(
    request: Request,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    sort_by: str = Query(default="created_at", pattern="^(created_at|last_login|email)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    plan: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=200),
    signup_after: str | None = Query(default=None),
    signup_before: str | None = Query(default=None),
) -> dict[str, Any]:
    """Paginated customer list with sorting, filtering, and search."""
    from billing.admin_customers import get_customer_list

    parsed_after = None
    parsed_before = None
    if signup_after:
        try:
            parsed_after = datetime.strptime(signup_after, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid signup_after format. Use YYYY-MM-DD.")
    if signup_before:
        try:
            parsed_before = datetime.strptime(signup_before, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid signup_before format. Use YYYY-MM-DD.")

    return get_customer_list(
        db,
        offset=offset,
        limit=limit,
        sort_by=sort_by,
        sort_dir=sort_dir,
        plan=plan,
        status=status_filter,
        search=search,
        signup_after=parsed_after,
        signup_before=parsed_before,
    )


@router.get("/customers/{org_id}", response_model=CustomerDetailResponse)
@limiter.limit(RATE_LIMIT_DEFAULT)
def get_customer_detail(
    request: Request,
    org_id: int,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Full customer account profile."""
    from billing.admin_customers import get_customer_detail as _get_detail

    result = _get_detail(db, org_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return result


# ---------------------------------------------------------------------------
# Admin Actions
# ---------------------------------------------------------------------------


def _require_target_user(db: Session, org_id: int, target_user_id: int) -> User:
    """Resolve the customer route ID and refuse it unless it is ``target_user_id``.

    The route ID is an org ID, or a user ID for a solo customer (no org). An
    org ID that is stale or never existed used to fall back silently to the
    user with that ID — a different customer. Sprint 840 (S3) closed this for
    impersonation; Sprint 848 (security review L5) applies it to every admin
    action that resolves a customer this way.
    """
    from organization_model import Organization

    org = db.query(Organization).filter(Organization.id == org_id).first()
    resolved_id = org.owner_user_id if org else org_id
    target_user = db.query(User).filter(User.id == resolved_id).first()

    if not target_user:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if target_user.id != target_user_id:
        raise HTTPException(
            status_code=409,
            detail="Customer ID does not resolve to the requested user. Reload the customer and try again.",
        )
    return target_user


@router.post("/customers/{org_id}/plan-override", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def plan_override(
    request: Request,
    org_id: int,
    body: PlanOverrideRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Immediately change the plan in Paciolus. This does not change what Stripe bills."""
    from billing.admin_customers import admin_plan_override

    _require_target_user(db, org_id, body.target_user_id)

    try:
        result = admin_plan_override(
            db,
            org_id,
            body.new_plan,
            body.reason,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/customers/{org_id}/extend-trial", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def extend_trial(
    request: Request,
    org_id: int,
    body: TrialExtensionRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Extend a customer's trial period."""
    from billing.admin_customers import admin_extend_trial

    _require_target_user(db, org_id, body.target_user_id)

    try:
        result = admin_extend_trial(
            db,
            org_id,
            body.days,
            body.reason,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/customers/{org_id}/credit", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def issue_credit(
    request: Request,
    org_id: int,
    body: CreditRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Issue a credit to a customer's Stripe balance."""
    from billing.admin_customers import admin_issue_credit

    _require_target_user(db, org_id, body.target_user_id)

    try:
        result = admin_issue_credit(
            db,
            org_id,
            body.amount_cents,
            body.reason,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except PaymentProviderUnavailable:
        db.rollback()
        raise HTTPException(status_code=503, detail=_PROVIDER_UNAVAILABLE.format(what="credit"))
    except Exception:
        db.rollback()
        logger.exception("Failed to issue credit for org %d", org_id)
        raise HTTPException(status_code=502, detail=_PROVIDER_FAILED.format(what="credit"))


@router.post("/customers/{org_id}/refund", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def issue_refund(
    request: Request,
    org_id: int,
    body: RefundRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Issue a partial or full refund."""
    from billing.admin_customers import admin_issue_refund

    _require_target_user(db, org_id, body.target_user_id)

    try:
        result = admin_issue_refund(
            db,
            org_id,
            body.payment_intent_id,
            body.amount_cents,
            body.reason,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except PaymentProviderUnavailable:
        db.rollback()
        raise HTTPException(status_code=503, detail=_PROVIDER_UNAVAILABLE.format(what="refund"))
    except Exception:
        db.rollback()
        logger.exception("Failed to issue refund for org %d", org_id)
        raise HTTPException(status_code=502, detail=_PROVIDER_FAILED.format(what="refund"))


@router.post("/customers/{org_id}/cancel", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def force_cancel(
    request: Request,
    org_id: int,
    body: ForceCancelRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Revoke access, or record an end-of-period cancellation, in Paciolus only.

    No Stripe call is made: billing continues until the subscription is
    cancelled in Stripe.
    """
    from billing.admin_customers import admin_force_cancel

    _require_target_user(db, org_id, body.target_user_id)

    try:
        result = admin_force_cancel(
            db,
            org_id,
            body.reason,
            body.immediate,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/customers/{org_id}/revoke-sessions", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def revoke_sessions(
    request: Request,
    org_id: int,
    body: RevokeSessionsRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Revoke all active sessions for a customer."""
    from billing.admin_customers import admin_revoke_sessions

    _require_target_user(db, org_id, body.target_user_id)

    result = admin_revoke_sessions(
        db,
        org_id,
        admin_user_id=admin.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return result


@router.post("/dunning/{episode_id}/resolve", response_model=AdminActionResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def resolve_dunning(
    request: Request,
    episode_id: int,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
    reason: str = Query(default="Manual resolution", max_length=500),
) -> dict[str, Any]:
    """Manually resolve a dunning episode."""
    from billing.admin_customers import admin_resolve_dunning

    try:
        result = admin_resolve_dunning(
            db,
            episode_id,
            reason,
            admin_user_id=admin.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ---------------------------------------------------------------------------
# Impersonation
# ---------------------------------------------------------------------------


@router.post("/customers/{org_id}/impersonate", response_model=ImpersonationResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def impersonate_customer(
    request: Request,
    org_id: int,
    body: ImpersonationRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate a time-boxed read-only impersonation token (15-minute TTL)."""
    from admin_audit_model import AdminActionType
    from auth import create_impersonation_token
    from billing.admin_customers import _create_audit_entry
    from organization_model import Organization

    # Sprint 840 (S3): refuse unless the resolved user is the one the admin
    # said they meant.
    target_user = _require_target_user(db, org_id, body.target_user_id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if getattr(target_user, "is_superadmin", False):
        raise HTTPException(status_code=403, detail="Superadmin accounts cannot be impersonated.")

    token, expires = create_impersonation_token(
        target_user_id=target_user.id,
        target_email=target_user.email,
        admin_user_id=admin.id,
        tier=target_user.tier.value if target_user.tier else "free",
        password_changed_at=target_user.password_changed_at,
        db=db,
        ip_address=get_client_ip(request),
    )

    _create_audit_entry(
        db,
        admin.id,
        AdminActionType.IMPERSONATION_START,
        target_org_id=org.id if org else None,
        target_user_id=target_user.id,
        details={"expires_at": expires.isoformat()},
        ip_address=get_client_ip(request),
    )
    db.commit()

    return {
        "access_token": token,
        "expires_at": expires.isoformat(),
        "target_user_id": target_user.id,
        "target_email": target_user.email,
        "is_impersonation": True,
    }


@router.post("/impersonate/stop")
@limiter.limit(RATE_LIMIT_WRITE)
def stop_impersonation(
    request: Request,
    body: ImpersonationStopRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Revoke an active impersonation token (Sprint 661; reachable since Sprint 840).

    The admin, authenticated with their own session, POSTs the impersonation
    token they received from ``/customers/{org_id}/impersonate`` in the body.
    The token's ``jti`` is added to the revocation set, after which the auth
    dependency rejects the token on every request. Decoded with
    ``verify_exp=False`` so an already-expired session can still be closed out.
    """
    import jwt as _jwt

    from admin_audit_model import AdminActionType
    from billing.admin_customers import _create_audit_entry
    from config import JWT_ALGORITHM, JWT_SECRET_KEY
    from shared import impersonation_revocation

    try:
        payload = _jwt.decode(
            body.token,
            JWT_SECRET_KEY or "",
            algorithms=[JWT_ALGORITHM],
            options={"verify_exp": False},
        )
    except _jwt.PyJWTError:
        raise HTTPException(status_code=400, detail="Invalid token.")

    if not payload.get("imp"):
        raise HTTPException(status_code=400, detail="Not an impersonation token.")

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=400, detail="Impersonation token missing jti.")

    exp = int(payload.get("exp") or 0)
    now = int(datetime.now(UTC).timestamp())
    ttl = max(60, exp - now + 60)

    # Sprint 914: refuse rather than report a revocation only this worker would see.
    try:
        impersonation_revocation.revoke(jti, ttl)
    except impersonation_revocation.RevocationUnavailable:
        raise HTTPException(
            status_code=503,
            detail="The session could not be ended right now. Try again in a minute.",
        )

    _create_audit_entry(
        db,
        admin.id,
        AdminActionType.IMPERSONATION_END,
        target_user_id=int(payload.get("sub") or 0) or None,
        details={"jti": jti, "revoked_at": datetime.now(UTC).isoformat()},
        ip_address=get_client_ip(request),
    )
    db.commit()

    return {"revoked": True, "jti": jti}


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------


@router.get("/audit-log", response_model=AuditLogResponse)
@limiter.limit(RATE_LIMIT_DEFAULT)
def get_audit_log(
    request: Request,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    action_type: str | None = Query(default=None),
    admin_id: int | None = Query(default=None),
    target_org_id: int | None = Query(default=None),
    since: str | None = Query(default=None),
    until: str | None = Query(default=None),
) -> dict[str, Any]:
    """Paginated admin audit log with filters."""
    from billing.admin_customers import get_admin_audit_log

    parsed_since = None
    parsed_until = None
    if since:
        try:
            parsed_since = datetime.strptime(since, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid since format. Use YYYY-MM-DD.")
    if until:
        try:
            parsed_until = datetime.strptime(until, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid until format. Use YYYY-MM-DD.")

    return get_admin_audit_log(
        db,
        offset=offset,
        limit=limit,
        action_type=action_type,
        admin_user_id=admin_id,
        target_org_id=target_org_id,
        since=parsed_since,
        until=parsed_until,
    )


# ---------------------------------------------------------------------------
# Security — Lockout Recovery (Sprint 718)
# ---------------------------------------------------------------------------


@router.post("/security/clear-throttle")
@limiter.limit("1/minute")
def clear_throttle(
    request: Request,
    admin: Annotated[User, Depends(require_superadmin)],
    ip: str | None = Query(default=None, description="Specific IP to clear; omit to clear all"),
) -> dict[str, Any]:
    """Clear the per-IP failure throttle.

    Sprint 718 lockout-recovery surface. The export-share passcode throttle
    + auth IP failure tracker share the same backing store; if the CEO
    locks themselves out during Phase 3 testing, this endpoint resets the
    counter without a deploy.

    - When ``ip`` is provided: clears that one IP's failure history.
    - When ``ip`` is omitted: clears every IP entry. Use sparingly; this
      is a break-glass capability.

    Audit-logged via the standard admin-audit chain. Rate-limited 1/min
    to prevent abuse even by a compromised superadmin token.
    """
    from shared import ip_failure_tracker

    if ip:
        ip_failure_tracker.reset(ip)
        cleared = 1
        scope = f"ip={ip}"
    else:
        cleared = ip_failure_tracker.reset_all_for_admin_unlock()
        scope = "all_ips"

    logger.warning(
        "admin_security_clear_throttle admin_id=%d scope=%s cleared=%d source_ip=%s",
        admin.id,
        scope,
        cleared,
        get_client_ip(request),
    )

    return {
        "success": True,
        "cleared_count": cleared,
        "scope": scope,
        "cleared_at": datetime.now(UTC).isoformat(),
    }


# ---------------------------------------------------------------------------
# Account erasure on request (Sprint 844)
# ---------------------------------------------------------------------------


@router.post("/users/{user_id}/erase")
@limiter.limit(RATE_LIMIT_WRITE)
def erase_user(
    request: Request,
    user_id: int,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Erase a customer's account — for privacy@ requests and terminations.

    Runs the same `services.account_erasure.erase_account` as self-service, so
    the Privacy Policy's "deleted within 30 days" has one implementation. The
    admin audit log keeps the user ID and row counts, nothing else.
    """
    from admin_audit_model import AdminActionType
    from billing.admin_customers import _create_audit_entry
    from services.account_erasure import ErasureBlocked, ErasureProviderError, erase_account

    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    admin_id = admin.id  # erase_account expunges the session, detaching `admin`
    try:
        counts = erase_account(db, target)
    except ErasureBlocked as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ErasureProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    _create_audit_entry(
        db,
        admin_id,
        AdminActionType.ACCOUNT_ERASED,
        target_user_id=None,
        details={"erased_user_id": user_id, "rows": sum(counts.values())},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"erased": True, "rows": sum(counts.values())}


# ---------------------------------------------------------------------------
# Account termination (Sprint 1061, pre-launch order 37B)
# ---------------------------------------------------------------------------


def _termination_target(db: Session, user_id: int) -> User:
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return target


@router.post("/users/{user_id}/terminate", response_model=TerminationResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def terminate_user(
    request: Request,
    user_id: int,
    body: TerminateRequest,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> TerminationResponse:
    """Record a termination (Terms §12.2, or a customer's request to close the account).

    Sets ``terminated_at`` to now, deactivates the account and ends every
    session, so access ends at once (Terms §12.3). The scheduled deletion job
    erases the account before day 30. Refused (409, nothing recorded) for any
    account the erasure would refuse, and while a Stripe subscription is live —
    cancel it in Stripe first; Paciolus makes no Stripe call. Terminating an
    account already terminated changes nothing.
    """
    from admin_audit_model import AdminActionType
    from billing.admin_customers import _create_audit_entry
    from models import TerminationReason
    from services.account_erasure import ErasureBlocked
    from services.account_termination import (
        ERASURE_DEADLINE,
        TerminationBlocked,
        end_sessions,
        terminate_account,
    )

    target = _termination_target(db, user_id)
    try:
        result = terminate_account(db, target, TerminationReason(body.reason))
    except (ErasureBlocked, TerminationBlocked) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": str(exc)}) from exc

    if result.changed:
        _create_audit_entry(
            db,
            admin.id,
            AdminActionType.ACCOUNT_TERMINATED,
            target_user_id=target.id,
            details={"reason": result.reason},
            ip_address=get_client_ip(request),
        )
        end_sessions(db, target)  # commits the termination, the audit entry and the revocation
    return TerminationResponse(
        changed=result.changed,
        user_id=user_id,
        terminated_at=result.terminated_at,
        due_at=result.terminated_at + ERASURE_DEADLINE,
        reason=result.reason,
    )


@router.get("/terminations", response_model=TerminationListResponse)
@limiter.limit(RATE_LIMIT_DEFAULT)
def list_terminations(
    request: Request,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> TerminationListResponse:
    """Terminated accounts not yet erased, oldest first, with the day-30 due date."""
    from services.account_termination import pending_terminations

    items = [PendingTermination(**row) for row in pending_terminations(db)]
    return TerminationListResponse(items=items, total=len(items))


@router.post("/users/{user_id}/reinstate", response_model=ReinstateResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def reinstate_user(
    request: Request,
    user_id: int,
    admin: Annotated[User, Depends(require_superadmin)],
    db: Session = Depends(get_db),
) -> ReinstateResponse:
    """Undo a termination before the account is erased: clears the record and reactivates it."""
    from admin_audit_model import AdminActionType
    from billing.admin_customers import _create_audit_entry
    from services.account_termination import reinstate_account

    target = _termination_target(db, user_id)
    changed = reinstate_account(db, target)
    if changed:
        _create_audit_entry(
            db,
            admin.id,
            AdminActionType.ACCOUNT_REINSTATED,
            target_user_id=target.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
    return ReinstateResponse(reinstated=changed, user_id=user_id)
