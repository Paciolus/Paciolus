"""
Follow-Up Items model for Phase X Engagement Layer.

ZERO-STORAGE EXCEPTION: This module stores ONLY:
- Narrative descriptions (text summaries, never account numbers or amounts)
- Severity classification (high/medium/low)
- Disposition tracking (auditor workflow state)
- Auditor notes (free-text commentary)

PROHIBITED (AccountingExpertAuditor Guardrail 2):
- account_number, account_name, amount, debit, credit
- transaction_id, entry_id, vendor_name, employee_name
- Any personally identifiable information (PII)
"""

from datetime import UTC, datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base
from shared.soft_delete import SoftDeleteMixin

if TYPE_CHECKING:
    from engagement_model import Engagement, ToolRun
    from models import User


class FollowUpSeverity(str, PyEnum):
    """Severity level for follow-up items."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FollowUpDisposition(str, PyEnum):
    """Auditor disposition workflow states."""

    NOT_REVIEWED = "not_reviewed"
    INVESTIGATED_NO_ISSUE = "investigated_no_issue"
    INVESTIGATED_ADJUSTMENT_POSTED = "investigated_adjustment_posted"
    INVESTIGATED_FURTHER_REVIEW = "investigated_further_review"
    IMMATERIAL = "immaterial"


class FollowUpItem(SoftDeleteMixin, Base):
    """
    Follow-up item — narrative-only anomaly tracker tied to an engagement.

    PROHIBITED fields (AccountingExpertAuditor guardrail):
    - account_number, account_name, amount, debit, credit
    - transaction_id, entry_id, vendor_name, employee_name
    - Any field storing financial data or PII
    """

    __tablename__ = "follow_up_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Engagement link (CASCADE: removed with engagement)
    # Sprint 987: no index=True: ix_follow_up_engagement_severity (engagement_id, severity) serves it.
    engagement_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("engagements.id", ondelete="CASCADE"),
        nullable=False,
    )
    engagement: Mapped["Engagement"] = relationship("Engagement", back_populates="follow_up_items")

    # Optional link to the specific tool run that generated this item
    tool_run_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("tool_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    tool_run: Mapped["ToolRun | None"] = relationship("ToolRun", back_populates="follow_up_items")

    # Narrative description — NEVER embed account numbers or dollar amounts
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Source tool that generated this item
    tool_source: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # Severity classification
    severity: Mapped[FollowUpSeverity] = mapped_column(
        Enum(FollowUpSeverity),
        nullable=False,
        default=FollowUpSeverity.MEDIUM,
        index=True,
    )

    # Auditor disposition
    disposition: Mapped[FollowUpDisposition] = mapped_column(
        Enum(FollowUpDisposition),
        nullable=False,
        default=FollowUpDisposition.NOT_REVIEWED,
        index=True,
    )

    # Auditor free-text notes
    auditor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Assignment — nullable FK to user (Sprint 113)
    assigned_to: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), server_default=func.now()
    )

    # Reverse relationship (Sprint 280: backref → back_populates)
    comments: Mapped[list["FollowUpItemComment"]] = relationship(
        "FollowUpItemComment", back_populates="follow_up_item", passive_deletes=True, cascade="all, delete-orphan"
    )

    # Composite index for efficient filtering
    __table_args__ = (
        Index("ix_follow_up_engagement_severity", "engagement_id", "severity"),
        Index("ix_follow_up_engagement_disposition", "engagement_id", "disposition"),
    )

    def __repr__(self) -> str:
        return f"<FollowUpItem(id={self.id}, engagement_id={self.engagement_id}, severity={self.severity})>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "engagement_id": self.engagement_id,
            "tool_run_id": self.tool_run_id,
            "description": self.description,
            "tool_source": self.tool_source,
            "severity": self.severity.value if self.severity else None,
            "disposition": self.disposition.value if self.disposition else None,
            "auditor_notes": self.auditor_notes,
            "assigned_to": self.assigned_to,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "archived_at": self.archived_at.isoformat() if self.archived_at else None,
            "archived_by": self.archived_by,
            "archive_reason": self.archive_reason,
        }


class FollowUpItemComment(SoftDeleteMixin, Base):
    """
    Threaded comment on a follow-up item.

    Supports flat and nested (parent_comment_id) comment threads.
    Stores ONLY narrative text — no financial data, account numbers, or PII.

    Sprint 112: Finding Comments — Backend Model.
    """

    __tablename__ = "follow_up_item_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Follow-up item link (CASCADE: removed with item)
    # Sprint 987: no index=True: ix_comment_item_parent (follow_up_item_id, parent_comment_id) serves it.
    follow_up_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("follow_up_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    follow_up_item: Mapped["FollowUpItem"] = relationship("FollowUpItem", back_populates="comments")

    # Author
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    # Comment text — NEVER embed account numbers, amounts, or PII
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)

    # Threading — nullable self-FK for nested replies
    parent_comment_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("follow_up_item_comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    replies: Mapped[list["FollowUpItemComment"]] = relationship(
        "FollowUpItemComment",
        back_populates="parent",
        cascade="all, delete-orphan",
    )
    parent: Mapped["FollowUpItemComment | None"] = relationship(
        "FollowUpItemComment",
        back_populates="replies",
        remote_side="FollowUpItemComment.id",
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), server_default=func.now()
    )

    # Composite index for efficient thread queries
    __table_args__ = (Index("ix_comment_item_parent", "follow_up_item_id", "parent_comment_id"),)

    def __repr__(self) -> str:
        return f"<FollowUpItemComment(id={self.id}, item_id={self.follow_up_item_id}, user_id={self.user_id})>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "follow_up_item_id": self.follow_up_item_id,
            "user_id": self.user_id,
            "author_name": self.author.name if self.author else None,
            "comment_text": self.comment_text,
            "parent_comment_id": self.parent_comment_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "archived_at": self.archived_at.isoformat() if self.archived_at else None,
            "archived_by": self.archived_by,
            "archive_reason": self.archive_reason,
        }
