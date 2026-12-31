"""
Paciolus API — Activity Logging & Dashboard Routes

Multi-tool activity tracking, unified dashboard stats,
user tool preferences (favorites).
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from security_utils import log_secure_operation

logger = logging.getLogger(__name__)
from auth import require_current_user, require_verified_user
from database import get_db
from models import ActivityLog, Client, ToolActivity, User
from shared.activity_summary import (
    MAX_COUNT,
    ActivitySummaryError,
    load_stored_summary,
    validate_activity_summary,
)
from shared.audit_chain import compute_chain_hash, previous_chain_hash, verify_audit_chain
from shared.client_access import client_scope
from shared.db_unit_of_work import db_transaction
from shared.engagement_lock import ENGAGEMENT_EVENT_LABELS
from shared.filenames import (
    get_filename_display,
    hash_filename,
)
from shared.rate_limits import RATE_LIMIT_WRITE, limiter
from shared.soft_delete import soft_delete_bulk
from tools_registry import TOOLS

router = APIRouter(tags=["activity"])


class ActivityLogCreate(BaseModel):
    filename: str = Field(..., min_length=1, max_length=500)
    record_count: int
    total_debits: float
    total_credits: float
    materiality_threshold: float
    was_balanced: bool
    anomaly_count: int = 0
    material_count: int = 0
    immaterial_count: int = 0
    is_consolidated: bool = False
    sheet_count: Optional[int] = None


class ActivityLogResponse(BaseModel):
    id: int
    filename_hash: str
    filename_display: Optional[str]
    timestamp: str
    record_count: int
    total_debits: float
    total_credits: float
    materiality_threshold: float
    was_balanced: bool
    anomaly_count: int
    material_count: int
    immaterial_count: int
    is_consolidated: bool
    sheet_count: Optional[int]
    chain_hash: Optional[str] = None


from shared.pagination import PaginatedResponse, PaginationParams
from shared.utc_time import as_utc, utc_iso

# Backward compat alias
ActivityHistoryResponse = PaginatedResponse[ActivityLogResponse]


class ChainVerifyResponse(BaseModel):
    is_valid: bool
    records_checked: int
    first_broken_id: Optional[int] = None
    error_message: Optional[str] = None
    unchained_records: int = 0  # Rows that predate chaining


class DashboardStatsResponse(BaseModel):
    total_clients: int
    assessments_today: int
    last_assessment_date: Optional[str]
    total_assessments: int
    # Multi-tool stats
    tool_runs_today: int = 0
    total_tool_runs: int = 0
    active_workspaces: int = 0
    tools_used: int = 0


class ToolActivityResponse(BaseModel):
    """Unified tool activity entry for the dashboard feed."""

    id: int
    tool_name: str
    tool_label: str
    filename: Optional[str] = None
    record_count: Optional[int] = None
    summary: Optional[dict[str, Any]] = None
    created_at: str


class UserPreferencesResponse(BaseModel):
    """User tool preferences (favorites, etc.)."""

    favorite_tools: list[str] = Field(default_factory=list)


class UserPreferencesInput(BaseModel):
    """Input for updating user preferences."""

    favorite_tools: list[str] = Field(default_factory=list, max_length=15)


@router.post("/activity/log", response_model=ActivityLogResponse, status_code=201)
@limiter.limit(RATE_LIMIT_WRITE)
def log_activity(
    request: Request,
    activity: ActivityLogCreate,
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> ActivityLogResponse:
    """Log audit activity. Stores only aggregate metadata, filename is hashed."""
    log_secure_operation("activity_log_create", f"User {current_user.id} logging audit activity")

    db_activity = ActivityLog(
        user_id=current_user.id,
        filename_hash=hash_filename(activity.filename),
        filename_display=get_filename_display(activity.filename),
        record_count=activity.record_count,
        total_debits=activity.total_debits,
        total_credits=activity.total_credits,
        materiality_threshold=activity.materiality_threshold,
        was_balanced=activity.was_balanced,
        anomaly_count=activity.anomaly_count,
        material_count=activity.material_count,
        immaterial_count=activity.immaterial_count,
        is_consolidated=activity.is_consolidated,
        sheet_count=activity.sheet_count,
    )

    with db_transaction(
        db,
        log_label="db_activity_create",
        log_message="Database error creating activity log",
    ):
        db.add(db_activity)
        db.flush()  # Assigns ID + timestamp before chain hash computation

        # Compute cryptographic chain hash (SOC 2 CC7.4).
        # Per-user chain, the same rule verification uses.
        db_activity.chain_hash = compute_chain_hash(previous_chain_hash(db, db_activity), db_activity)

    db.refresh(db_activity)

    log_secure_operation("activity_log_created", f"Activity {db_activity.id} created for user {current_user.id}")

    return ActivityLogResponse(
        id=db_activity.id,
        filename_hash=db_activity.filename_hash,
        filename_display=db_activity.filename_display,
        timestamp=utc_iso(db_activity.timestamp),
        record_count=db_activity.record_count,
        total_debits=float(db_activity.total_debits),
        total_credits=float(db_activity.total_credits),
        materiality_threshold=float(db_activity.materiality_threshold),
        was_balanced=db_activity.was_balanced,
        anomaly_count=db_activity.anomaly_count,
        material_count=db_activity.material_count,
        immaterial_count=db_activity.immaterial_count,
        is_consolidated=db_activity.is_consolidated,
        sheet_count=db_activity.sheet_count,
        chain_hash=db_activity.chain_hash,
    )


class RecentActivityResponse(BaseModel):
    """Lightweight activity entry for dashboard recent-history widget."""

    id: int
    filename: Optional[str]
    created_at: str
    was_balanced: bool
    record_count: int
    anomaly_count: int


@router.get("/activity/recent", response_model=list[RecentActivityResponse])
def get_recent_activity(
    limit: int = Query(default=5, ge=1, le=50),
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> list[RecentActivityResponse]:
    """Get the most recent activity entries for the dashboard.

    Returns a flat JSON array (not paginated) of the N most recent
    activity log entries for the authenticated user.
    """
    activities = (
        db.query(ActivityLog)
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.archived_at.is_(None),
        )
        .order_by(ActivityLog.timestamp.desc(), ActivityLog.id.desc())
        .limit(limit)
        .all()
    )

    return [
        RecentActivityResponse(
            id=a.id,
            filename=a.filename_display,
            created_at=utc_iso(a.timestamp),
            was_balanced=a.was_balanced,
            record_count=a.record_count,
            anomaly_count=a.anomaly_count,
        )
        for a in activities
    ]


@router.get("/activity/history", response_model=PaginatedResponse[ActivityLogResponse])
def get_activity_history(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ActivityLogResponse]:
    """Get the authenticated user's audit activity history."""
    log_secure_operation(
        "activity_history_fetch", f"User {current_user.id} fetching activity history (page {pagination.page})"
    )

    results = (
        db.query(ActivityLog, func.count(ActivityLog.id).over().label("total_count"))
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.archived_at.is_(None),
        )
        .order_by(ActivityLog.timestamp.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
        .all()
    )

    if not results:
        return PaginatedResponse[ActivityLogResponse](
            items=[],
            total_count=0,
            page=pagination.page,
            page_size=pagination.page_size,
        )

    total_count = results[0][1]
    activities = [row[0] for row in results]

    return PaginatedResponse[ActivityLogResponse](
        items=[
            ActivityLogResponse(
                id=a.id,
                filename_hash=a.filename_hash,
                filename_display=a.filename_display,
                timestamp=utc_iso(a.timestamp),
                record_count=a.record_count,
                total_debits=float(a.total_debits),
                total_credits=float(a.total_credits),
                materiality_threshold=float(a.materiality_threshold),
                was_balanced=a.was_balanced,
                anomaly_count=a.anomaly_count,
                material_count=a.material_count,
                immaterial_count=a.immaterial_count,
                is_consolidated=a.is_consolidated,
                sheet_count=a.sheet_count,
                chain_hash=a.chain_hash,
            )
            for a in activities
        ],
        total_count=total_count,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.delete("/activity/clear", status_code=204)
@limiter.limit(RATE_LIMIT_WRITE)
def clear_activity_history(
    request: Request, current_user: User = Depends(require_current_user), db: Session = Depends(get_db)
) -> None:
    """Clear all activity history for the user (soft-delete: sets archived_at)."""
    log_secure_operation("activity_clear_request", f"User {current_user.id} requesting activity history archival")

    with db_transaction(
        db,
        log_label="db_activity_clear",
        log_message="Database error archiving activity history",
    ):
        archived_count = soft_delete_bulk(
            db,
            db.query(ActivityLog).filter(
                ActivityLog.user_id == current_user.id,
                ActivityLog.archived_at.is_(None),
            ),
            user_id=current_user.id,
            reason="user_clear_history",
        )

    log_secure_operation(
        "activity_clear_complete", f"Archived {archived_count} activity entries for user {current_user.id}"
    )


def _today_start(day_start: Optional[datetime]) -> datetime:
    """The start of "today" for the reader: their own midnight, else the UTC day.

    A local day began at most 25 hours ago (the day the clocks go back). Anything
    else comes from a wrong device clock, so the UTC day is used instead.
    """
    now = datetime.now(UTC)
    if day_start is not None:
        start = as_utc(day_start)
        if now - timedelta(hours=25) <= start <= now:
            return start
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


# Engagement events share the activity table with tool runs and are not counted as runs.
_IS_TOOL_RUN = ToolActivity.tool_name.notin_(ENGAGEMENT_EVENT_LABELS)


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    day_start: Optional[datetime] = Query(
        default=None, description="When the reader's own day began; the 'today' counts start here"
    ),
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Get dashboard statistics — includes multi-tool activity."""
    log_secure_operation("dashboard_stats_fetch", f"User {current_user.id} fetching dashboard stats")

    today_start = _today_start(day_start)

    total_clients = (
        db.query(func.count(Client.id)).filter(Client.user_id == current_user.id, Client.archived_at.is_(None)).scalar()
        or 0
    )

    # TB-only stats
    activity_stats = (
        db.query(
            func.count(ActivityLog.id).label("total_assessments"),
            func.sum(case((ActivityLog.timestamp >= today_start, 1), else_=0)).label("assessments_today"),
            func.max(ActivityLog.timestamp).label("last_assessment_date"),
        )
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.archived_at.is_(None),
        )
        .first()
    )

    total_assessments = activity_stats.total_assessments or 0 if activity_stats else 0
    assessments_today = activity_stats.assessments_today or 0 if activity_stats else 0
    last_activity = activity_stats.last_assessment_date if activity_stats else None

    # Multi-tool stats from ToolActivity
    tool_stats = (
        db.query(
            func.count(ToolActivity.id).label("total_tool_runs"),
            func.sum(case((ToolActivity.timestamp >= today_start, 1), else_=0)).label("tool_runs_today"),
            func.count(func.distinct(ToolActivity.tool_name)).label("tools_used"),
        )
        .filter(ToolActivity.user_id == current_user.id, _IS_TOOL_RUN)
        .first()
    )

    total_tool_runs = tool_stats.total_tool_runs or 0 if tool_stats else 0
    tool_runs_today = tool_stats.tool_runs_today or 0 if tool_stats else 0
    tools_used = tool_stats.tools_used or 0 if tool_stats else 0

    # Use ToolActivity last timestamp if newer than ActivityLog
    tool_last = db.query(func.max(ToolActivity.timestamp)).filter(ToolActivity.user_id == current_user.id).scalar()
    if tool_last and (last_activity is None or tool_last > last_activity):
        last_activity = tool_last

    # Active workspaces count (Engagement uses status enum, not SoftDeleteMixin)
    from engagement_model import Engagement, EngagementStatus

    # A deleted (archived) client's workspaces keep
    # their ACTIVE status but are out of reach, so they are not counted.
    active_workspaces = (
        db.query(func.count(Engagement.id))
        .join(Client, Engagement.client_id == Client.id)
        .filter(
            Engagement.created_by == current_user.id,
            Engagement.status == EngagementStatus.ACTIVE,
            Client.archived_at.is_(None),
        )
        .scalar()
    ) or 0

    return DashboardStatsResponse(
        total_clients=total_clients,
        assessments_today=assessments_today,
        last_assessment_date=utc_iso(last_activity),
        total_assessments=total_assessments,
        tool_runs_today=tool_runs_today,
        total_tool_runs=total_tool_runs,
        active_workspaces=active_workspaces,
        tools_used=tools_used,
    )


# =============================================================================
# Multi-Tool Activity Feed & User Preferences
# =============================================================================

# Mapping from backend tool_name to user-friendly label. Labels come from the tool registry
# (``short_label``). Flux Analysis is recorded as a tool run but is not a registry tool: an explicit
# override.
TOOL_LABEL_OVERRIDES: dict[str, str] = {"flux_analysis": "Flux Analysis"}
TOOL_LABELS: dict[str, str] = {t.slug: t.short_label or t.display_name for t in TOOLS} | TOOL_LABEL_OVERRIDES


def _event_client_names(db: Session, user_id: int, activities: list[ToolActivity]) -> dict[int, str]:
    """Client name per engagement event, for clients the user can still reach."""
    from engagement_model import Engagement

    ids = [a.id for a in activities if a.tool_name in ENGAGEMENT_EVENT_LABELS]
    if not ids:
        return {}
    rows = (
        db.query(ToolActivity.id, Client.name)
        .join(Engagement, ToolActivity.engagement_id == Engagement.id)
        .join(Client, Engagement.client_id == Client.id)
        .filter(ToolActivity.id.in_(ids), client_scope(db, user_id))
        .all()
    )
    return {activity_id: name for activity_id, name in rows}


@router.get("/activity/tool-feed", response_model=list[ToolActivityResponse])
def get_tool_activity_feed(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> list[ToolActivityResponse]:
    """Get unified tool activity feed across all tools for the dashboard."""
    activities = (
        db.query(ToolActivity)
        .filter(ToolActivity.user_id == current_user.id)
        .order_by(ToolActivity.timestamp.desc())
        .limit(limit)
        .all()
    )

    clients = _event_client_names(db, current_user.id, activities)

    result = []
    for a in activities:
        # A stored summary that fails the schema is not shown.
        summary = load_stored_summary(a.tool_name, a.summary_json)

        result.append(
            ToolActivityResponse(
                id=a.id,
                tool_name=a.tool_name,
                tool_label=ENGAGEMENT_EVENT_LABELS.get(a.tool_name) or TOOL_LABELS.get(a.tool_name, a.tool_name),
                # An engagement event has no file; it is titled with its client.
                filename=clients.get(a.id, "Engagement")
                if a.tool_name in ENGAGEMENT_EVENT_LABELS
                else a.filename_display,
                record_count=a.record_count,
                summary=summary,
                created_at=utc_iso(a.timestamp),
            )
        )
    return result


class ToolLogRequest(BaseModel):
    """A typed JSON body — no values in the query string."""

    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(..., min_length=1, max_length=50)
    filename: Optional[str] = Field(default=None, max_length=500)
    record_count: Optional[int] = Field(default=None, ge=0, le=MAX_COUNT)
    summary: Optional[dict[str, Any]] = None
    engagement_id: Optional[int] = None

    @model_validator(mode="after")
    def _approved_summary(self) -> "ToolLogRequest":
        try:
            self.summary = validate_activity_summary(self.tool_name, self.summary)
        except ActivitySummaryError as e:
            raise ValueError(str(e)) from None
        return self


@router.post("/activity/tool-log", response_model=ToolActivityResponse, status_code=201)
@limiter.limit(RATE_LIMIT_WRITE)
def log_tool_activity(
    request: Request,
    data: ToolLogRequest,
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> ToolActivityResponse:
    """Log a tool execution to the unified activity feed.

    The summary must be an approved aggregate for the tool
    (``shared.activity_summary``) — the same validator the internal recorder uses.
    """
    display_name = get_filename_display(data.filename) if data.filename else None
    engagement_id = data.engagement_id

    # Attach the engagement only if this user can see it, as shared.tool_run_recorder does. Storing the raw
    # ID would make an unknown ID a foreign-key 500 and an existing one a 201, telling the caller which
    # engagement IDs exist across tenants.
    if engagement_id is not None:
        from engagement_manager import EngagementManager

        if not EngagementManager(db).get_engagement(current_user.id, engagement_id):
            engagement_id = None

    db_activity = ToolActivity(
        user_id=current_user.id,
        tool_name=data.tool_name,
        filename_display=display_name,
        record_count=data.record_count,
        summary_json=json.dumps(data.summary) if data.summary else None,
        engagement_id=engagement_id,
    )

    with db_transaction(
        db,
        log_label="db_tool_activity",
        log_message="Database error creating tool activity",
    ):
        db.add(db_activity)
    db.refresh(db_activity)

    return ToolActivityResponse(
        id=db_activity.id,
        tool_name=db_activity.tool_name,
        tool_label=TOOL_LABELS.get(db_activity.tool_name, db_activity.tool_name),
        filename=db_activity.filename_display,
        record_count=db_activity.record_count,
        summary=load_stored_summary(db_activity.tool_name, db_activity.summary_json),
        created_at=utc_iso(db_activity.timestamp),
    )


@router.get("/settings/preferences", response_model=UserPreferencesResponse)
def get_user_preferences(
    current_user: User = Depends(require_current_user),
) -> UserPreferencesResponse:
    """Get the current user's tool preferences (favorites)."""
    try:
        settings = json.loads(current_user.settings or "{}")
    except (json.JSONDecodeError, TypeError):
        settings = {}

    return UserPreferencesResponse(
        favorite_tools=settings.get("favorite_tools", []),
    )


@router.put("/settings/preferences", response_model=UserPreferencesResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def update_user_preferences(
    request: Request,
    prefs: UserPreferencesInput,
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> UserPreferencesResponse:
    """Update user tool preferences (favorites)."""
    try:
        settings = json.loads(current_user.settings or "{}")
    except (json.JSONDecodeError, TypeError):
        settings = {}

    # Validate tool names
    valid_tools = set(TOOL_LABELS.keys())
    for tool in prefs.favorite_tools:
        if tool not in valid_tools:
            raise HTTPException(status_code=422, detail=f"Unknown tool: {tool}")

    settings["favorite_tools"] = prefs.favorite_tools

    with db_transaction(
        db,
        log_label="db_prefs_update",
        log_message="Database error updating user preferences",
    ):
        current_user.settings = json.dumps(settings)

    return UserPreferencesResponse(favorite_tools=prefs.favorite_tools)


# =============================================================================
# Audit Chain Verification (SOC 2 CC7.4)
# =============================================================================


@router.get("/audit/chain-verify", response_model=ChainVerifyResponse)
def verify_chain(
    start_id: int = Query(..., ge=1),
    end_id: int = Query(..., ge=1),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ChainVerifyResponse:
    """Verify the integrity of the audit log hash chain between two record IDs.

    Traverses the chain from start_id to end_id and recomputes each HMAC-SHA512
    hash to detect tampering. Requires a verified user account.

    Cryptographic audit log chaining (SOC 2 CC7.4).
    """
    if end_id < start_id:
        raise HTTPException(
            status_code=422,
            detail="end_id must be greater than or equal to start_id.",
        )

    log_secure_operation(
        "audit_chain_verify",
        f"User {current_user.id} verifying chain integrity (IDs {start_id}-{end_id})",
    )

    result = verify_audit_chain(db, start_id, end_id, user_id=current_user.id)

    return ChainVerifyResponse(
        is_valid=result.is_valid,
        records_checked=result.records_checked,
        first_broken_id=result.first_broken_id,
        error_message=result.error_message,
        unchained_records=result.unchained_records,
    )
