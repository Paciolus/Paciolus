"""
Admin Dashboard Routes — Phase LXIX: Pricing v3 (Phase 7).

Team overview and member usage. Team activity history (list and CSV export) is
parked: both routes answer 501 (owner decision, 2026-12-23).
Gated to Professional+ tiers with admin_dashboard entitlement.

Route group prefix: /admin
"""

import io
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import require_verified_user
from database import get_db
from models import ToolActivity, User
from organization_model import Organization, OrganizationMember
from routes.activity import TOOL_LABELS
from shared.entitlement_checks import (
    check_admin_dashboard_access,
    get_effective_entitlements,
    upload_window_start_for,
    uploads_used_this_period,
)
from shared.export_helpers import MEDIA_CSV, attachment_response
from shared.filenames import safe_csv_writer, sanitize_csv_value
from shared.organization_schemas import (
    AdminOverviewResponse,
    UsageByMemberResponse,
)
from shared.rate_limits import RATE_LIMIT_DEFAULT, RATE_LIMIT_EXPORT, limiter
from team_activity_model import TeamActivityLog

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_admin_org(db: Session, user: User) -> Organization:
    """Get the user's org and verify admin_dashboard access."""
    # AUDIT-08: pass db so subscription status is checked (not sessionless fallback)
    check_admin_dashboard_access(user, db)

    member = db.query(OrganizationMember).filter(OrganizationMember.user_id == user.id).first()
    if not member:
        raise HTTPException(status_code=404, detail="No organization found.")

    org = db.query(Organization).filter(Organization.id == member.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")

    # Only owner/admin can access dashboard
    from organization_model import OrgRole

    if member.role not in (OrgRole.OWNER, OrgRole.ADMIN):
        logger.warning("403 access denied: user_id=%s, required_role=admin_or_owner", user.id)
        raise HTTPException(status_code=403, detail="Access denied.")

    return org


def _org_member_ids(db: Session, org_id: int) -> list[int]:
    """Get all user IDs in an organization."""
    members = db.query(OrganizationMember.user_id).filter(OrganizationMember.organization_id == org_id).all()
    return [m.user_id for m in members]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=AdminOverviewResponse)
@limiter.limit(RATE_LIMIT_DEFAULT)
def get_overview(
    request: Request,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Overview: seats, the firm's metered uploads this allowance period, active members."""
    org = _get_admin_org(db, user)
    member_ids = _org_member_ids(db, org.id)

    # Seat count
    total_members = len(member_ids)

    # The firm has one upload counter, on its owner's subscription. Sprint 1080 (owner decision
    # 2026-12-24): show that number, the one billing enforces, not browser-written ActivityLog rows.
    owner = db.query(User).filter(User.id == org.owner_user_id).one()

    now = datetime.now(UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Active members (any activity in last 30 days)
    thirty_days_ago = now - timedelta(days=30)
    active_members = (
        db.query(func.count(func.distinct(TeamActivityLog.user_id)))
        .filter(
            TeamActivityLog.organization_id == org.id,
            TeamActivityLog.created_at >= thirty_days_ago,
        )
        .scalar()
        or 0
    )

    # Tool usage distribution (TeamActivityLog has tool_name; ActivityLog does not)
    tool_usage = (
        db.query(TeamActivityLog.tool_name, func.count(TeamActivityLog.id))
        .filter(
            TeamActivityLog.organization_id == org.id,
            TeamActivityLog.created_at >= month_start,
        )
        .group_by(TeamActivityLog.tool_name)
        .all()
    )

    return {
        "total_members": total_members,
        "uploads_this_period": uploads_used_this_period(db, owner.id),
        "uploads_limit": get_effective_entitlements(owner, db).uploads_per_month,
        "active_members_30d": active_members,
        "tool_usage": {name: count for name, count in tool_usage if name},
        "organization_name": org.name,
    }


# Team activity history is parked (owner decision, 2026-12-23): nothing records a
# TeamActivityLog row yet, so these two routes answer 501 after the access checks
# (401 / 403 / 422 still come first). The query code stays in the helpers below.
TEAM_ACTIVITY_NOT_AVAILABLE = "Team activity history is not available yet."


@router.get(
    "/team-activity",
    status_code=501,
    responses={501: {"description": TEAM_ACTIVITY_NOT_AVAILABLE}},
)
@limiter.limit(RATE_LIMIT_DEFAULT)
def get_team_activity(
    request: Request,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
    days: int = Query(default=30, ge=1, le=90),
    tool_name: str | None = Query(default=None),
    member_id: int | None = Query(default=None),
) -> None:
    """Not available yet: nothing records team activity, so there is no history to list."""
    _get_admin_org(db, user)
    raise HTTPException(status_code=501, detail=TEAM_ACTIVITY_NOT_AVAILABLE)


# Parked, not offered at launch: no route or screen uses this (owner decision, 2026-12-23). Kept on purpose; don't delete as unused.
def _team_activity_rows(
    db: Session, org: Organization, days: int, tool_name: str | None, member_id: int | None
) -> list[dict[str, Any]]:
    """Filterable team activity log (the body of GET /admin/team-activity before it was parked)."""
    query = db.query(TeamActivityLog).filter(
        TeamActivityLog.organization_id == org.id,
        TeamActivityLog.created_at >= datetime.now(UTC) - timedelta(days=days),
    )

    if tool_name:
        query = query.filter(TeamActivityLog.tool_name == tool_name)
    if member_id:
        query = query.filter(TeamActivityLog.user_id == member_id)

    activities = query.order_by(TeamActivityLog.created_at.desc()).limit(500).all()

    # Enrich with user names
    member_ids = _org_member_ids(db, org.id)
    users = {u.id: u for u in db.query(User).filter(User.id.in_(member_ids)).all()}

    results = []
    for act in activities:
        d = act.to_dict()
        u = users.get(act.user_id)
        d["user_name"] = u.name or u.email if u else "Unknown"
        results.append(d)

    return results


@router.get("/usage-by-member", response_model=list[UsageByMemberResponse])
@limiter.limit(RATE_LIMIT_DEFAULT)
def get_usage_by_member(
    request: Request,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Per-member analysis runs in the firm's current allowance period.

    Sprint 1080 (owner decision 2026-12-24): counted from ToolActivity, which the server writes
    for each tool run, failed ones included; the metered count is not split by member.
    Every member has a row, with 0 for no runs; most runs first, then by name (Sprint 1081).
    """
    org = _get_admin_org(db, user)
    member_ids = _org_member_ids(db, org.id)

    runs = (
        db.query(
            ToolActivity.user_id,
            ToolActivity.tool_name,
            func.count(ToolActivity.id),
            func.max(ToolActivity.timestamp),
        )
        .filter(
            ToolActivity.user_id.in_(member_ids),
            ToolActivity.timestamp >= upload_window_start_for(db, org.owner_user_id),
        )
        .group_by(ToolActivity.user_id, ToolActivity.tool_name)
        .all()
    )

    by_member: dict[int, list[tuple[int, datetime, str]]] = {}
    for uid, tool_name, count, latest in runs:
        by_member.setdefault(uid, []).append((count, latest, tool_name))

    users = {u.id: u for u in db.query(User).filter(User.id.in_(member_ids)).all()}

    usage: list[dict[str, Any]] = []
    for uid in member_ids:
        tools = by_member.get(uid, [])
        # Most runs; between equals, the tool used last.
        top_tool = max(tools)[2] if tools else None
        usage.append(
            {
                "user_id": uid,
                "user_name": users[uid].name or users[uid].email if uid in users else "Unknown",
                "analyses_run": sum(count for count, _, _ in tools),
                "top_tool": TOOL_LABELS.get(top_tool, top_tool) if top_tool else None,
                # The column holds naive UTC; say so, or a browser reads it as local time.
                "last_active": max(latest for _, latest, _ in tools).replace(tzinfo=UTC) if tools else None,
            }
        )
    return sorted(usage, key=lambda row: (-row["analyses_run"], row["user_name"].casefold()))


@router.get(
    "/export-activity-csv",
    status_code=501,
    responses={501: {"description": TEAM_ACTIVITY_NOT_AVAILABLE}},
)
@limiter.limit(RATE_LIMIT_EXPORT)
def export_activity_csv(
    request: Request,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
    days: int = Query(default=90, ge=1, le=90),
) -> None:
    """Not available yet: nothing records team activity, so there is nothing to export."""
    _get_admin_org(db, user)
    raise HTTPException(status_code=501, detail=TEAM_ACTIVITY_NOT_AVAILABLE)


# Parked, not offered at launch: no route or screen uses this (owner decision, 2026-12-23). Kept on purpose; don't delete as unused.
def _team_activity_csv(db: Session, org: Organization, days: int) -> Response:
    """Team activity as CSV (the body of GET /admin/export-activity-csv before it was parked)."""
    activities = (
        db.query(TeamActivityLog)
        .filter(
            TeamActivityLog.organization_id == org.id,
            TeamActivityLog.created_at >= datetime.now(UTC) - timedelta(days=days),
        )
        .order_by(TeamActivityLog.created_at.desc())
        .all()
    )

    member_ids = _org_member_ids(db, org.id)
    users = {u.id: u for u in db.query(User).filter(User.id.in_(member_ids)).all()}

    output = io.StringIO()
    writer = safe_csv_writer(output)
    writer.writerow(["Date", "User", "Action", "Tool"])

    for act in activities:
        u = users.get(act.user_id)
        writer.writerow(
            [
                act.created_at.isoformat() if act.created_at else "",
                sanitize_csv_value(u.name or u.email if u else "Unknown"),
                sanitize_csv_value(act.action_type.value if act.action_type else ""),
                sanitize_csv_value(act.tool_name or ""),
            ]
        )

    output.seek(0)
    return attachment_response(output.getvalue(), "team-activity.csv", MEDIA_CSV, quote_filename=False)
