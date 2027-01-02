"""A completed or archived engagement is read-only.

Completing an engagement passes the completion gate, so nothing the gate looked
at may change afterwards: its details and materiality, its follow-up items and
their comments, its expectation and misstatement workpapers, and the tool runs
linked to it. A completed engagement can be reopened
(``EngagementManager.reopen_engagement``); an archived one cannot.

Managers call :func:`lock_open_engagement` before they write: it holds the
engagement's row until the write commits, and completing, archiving and
reopening take the same lock (:func:`lock_engagement`). So a write either
commits first and the completion gate sees it, or finds the engagement closed
and is refused. A route that
runs a tool for an engagement refuses before it reads the file or computes
anything: form routes declare :func:`require_linkable_engagement`, JSON routes
call :func:`ensure_run_can_link`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from fastapi import Depends, Form, HTTPException
from sqlalchemy.orm import Session

from auth import require_verified_user
from database import get_db
from engagement_model import EngagementStatus
from models import User

if TYPE_CHECKING:
    from engagement_model import Engagement

# ``ToolActivity.tool_name`` values for engagement events: the activity feed lists them beside
# tool runs, and nothing counts them as runs. No activity-summary schema knows them, so a client cannot post one.
ENGAGEMENT_COMPLETED = "engagement_completed"
ENGAGEMENT_REOPENED = "engagement_reopened"
ENGAGEMENT_EVENT_LABELS: dict[str, str] = {
    ENGAGEMENT_COMPLETED: "Engagement completed",
    ENGAGEMENT_REOPENED: "Engagement reopened",
}

COMPLETED_MESSAGE = (
    "This engagement is completed, so its details, follow-up items, workpapers and linked runs "
    "cannot be changed. Reopen the engagement to make changes."
)
ARCHIVED_MESSAGE = "This engagement is archived, so it cannot be changed."


class EngagementClosed(HTTPException):
    """409: the engagement is completed or archived, so the write is refused."""

    def __init__(self, status: EngagementStatus) -> None:
        completed = status == EngagementStatus.COMPLETED
        super().__init__(
            status_code=409,
            detail={
                "code": "ENGAGEMENT_COMPLETED" if completed else "ENGAGEMENT_ARCHIVED",
                "message": COMPLETED_MESSAGE if completed else ARCHIVED_MESSAGE,
            },
        )


def ensure_engagement_open(engagement: Engagement) -> None:
    """Raise :class:`EngagementClosed` unless the engagement is active."""
    if engagement.status != EngagementStatus.ACTIVE:
        raise EngagementClosed(engagement.status)


def lock_engagement(db: Session, engagement: Engagement) -> None:
    """Hold the engagement's row for the rest of the transaction and reload it.

    An UPDATE that changes nothing, because it locks on both databases: PostgreSQL
    locks the row, SQLite (which ignores ``FOR UPDATE``) the database. Call it before
    changing anything: the reload replaces unsaved changes to the engagement.
    """
    from engagement_model import Engagement

    db.query(Engagement).filter(Engagement.id == engagement.id).update(
        # ``updated_at`` is named so that its onupdate default does not move it.
        {Engagement.status: Engagement.status, Engagement.updated_at: Engagement.updated_at},
        synchronize_session=False,
    )
    db.refresh(engagement)


def lock_open_engagement(db: Session, engagement: Engagement) -> None:
    """Lock the engagement for a write and raise :class:`EngagementClosed` unless it is active."""
    lock_engagement(db, engagement)
    ensure_engagement_open(engagement)


def ensure_run_can_link(db: Session, user_id: int, engagement_id: Optional[int]) -> None:
    """Refuse a tool run for an engagement that is no longer active.

    An id the caller cannot reach is left alone: the recorder saves that run unlinked.
    """
    if engagement_id is None:
        return
    from engagement_manager import EngagementManager

    engagement = EngagementManager(db).get_engagement(user_id, engagement_id)
    if engagement is not None:
        ensure_engagement_open(engagement)


def require_linkable_engagement(
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Dependency for a multipart tool route: :func:`ensure_run_can_link` on its ``engagement_id`` field."""
    ensure_run_can_link(db, current_user.id, engagement_id)
