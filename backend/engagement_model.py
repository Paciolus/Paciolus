"""
Engagement and ToolRun models for Phase X Engagement Layer.

ZERO-STORAGE EXCEPTION: This module stores ONLY:
- Engagement metadata (client_id, period, status, materiality parameters)
- Tool run metadata (tool_name, run_number, composite_score, timestamp)

Financial data (account numbers, amounts, transactions) is NEVER persisted.
"""

import json
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base
from shared.soft_delete import SoftDeleteMixin

if TYPE_CHECKING:
    from analytical_expectations_model import AnalyticalExpectation
    from follow_up_items_model import FollowUpItem
    from models import Client, User
    from uncorrected_misstatements_model import UncorrectedMisstatement


class EngagementStatus(str, PyEnum):
    """Engagement lifecycle status."""

    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


# Valid forward transitions — archived is terminal
VALID_ENGAGEMENT_TRANSITIONS: dict[EngagementStatus, set[EngagementStatus]] = {
    EngagementStatus.ACTIVE: {EngagementStatus.COMPLETED, EngagementStatus.ARCHIVED},
    EngagementStatus.COMPLETED: {EngagementStatus.ARCHIVED},
    EngagementStatus.ARCHIVED: set(),
}


class InvalidEngagementTransitionError(ValueError):
    """Raised when an engagement status transition violates the workflow."""


def validate_engagement_transition(
    current: EngagementStatus,
    target: EngagementStatus,
) -> None:
    """Validate that an engagement status transition is allowed.

    Raises InvalidEngagementTransitionError if the transition violates the workflow.
    """
    allowed = VALID_ENGAGEMENT_TRANSITIONS.get(current, set())
    if target not in allowed:
        if not allowed:
            raise InvalidEngagementTransitionError(f"Cannot transition from '{current.value}': status is terminal")
        allowed_names = ", ".join(sorted(s.value for s in allowed))
        raise InvalidEngagementTransitionError(
            f"Cannot transition from '{current.value}' to '{target.value}'. Allowed transitions: {allowed_names}"
        )


class MaterialityBasis(str, PyEnum):
    """Basis for materiality calculation."""

    REVENUE = "revenue"
    ASSETS = "assets"
    MANUAL = "manual"


class ToolName(str, PyEnum):
    """Tool identifiers matching the tool suite."""

    TRIAL_BALANCE = "trial_balance"
    MULTI_PERIOD = "multi_period"
    JOURNAL_ENTRY_TESTING = "journal_entry_testing"
    AP_TESTING = "ap_testing"
    BANK_RECONCILIATION = "bank_reconciliation"
    PAYROLL_TESTING = "payroll_testing"
    THREE_WAY_MATCH = "three_way_match"
    REVENUE_TESTING = "revenue_testing"
    AR_AGING = "ar_aging"
    FIXED_ASSET_TESTING = "fixed_asset_testing"
    INVENTORY_TESTING = "inventory_testing"
    STATISTICAL_SAMPLING = "statistical_sampling"
    FLUX_ANALYSIS = "flux_analysis"
    # Sprint 787: the six tools added by Sprint 689 (689b-g). Values match
    # tools_registry.py slugs, which is what shared/tool_run_recorder.py passes in.
    SOD_CHECKER = "sod_checker"
    INTERCOMPANY_ELIMINATION = "intercompany_elimination"
    W2_RECONCILIATION = "w2_reconciliation"
    FORM_1099 = "form_1099"
    BOOK_TO_TAX = "book_to_tax"
    CASH_FLOW_PROJECTOR = "cash_flow_projector"


class ToolRunStatus(str, PyEnum):
    """Outcome of a tool run."""

    COMPLETED = "completed"
    FAILED = "failed"


class Engagement(Base):
    """
    Engagement model — metadata-only wrapper tying tool runs to a client+period.

    PROHIBITED fields (AccountingExpertAuditor guardrail):
    - risk_level, audit_opinion, control_effectiveness
    - Any field storing financial data (amounts, account numbers, PII)
    """

    __tablename__ = "engagements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Client link (RESTRICT: cannot delete client with active engagements)
    client_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("clients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    client: Mapped["Client"] = relationship("Client", back_populates="engagements")

    # Period
    period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Status
    status: Mapped[EngagementStatus] = mapped_column(
        Enum(EngagementStatus),
        default=EngagementStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    # Materiality parameters
    materiality_basis: Mapped[MaterialityBasis | None] = mapped_column(Enum(MaterialityBasis), nullable=True)
    materiality_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    materiality_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 2), nullable=True
    )  # Sprint 341: monetary precision
    performance_materiality_factor: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    trivial_threshold_factor: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)

    # Completion metadata (Sprint 359)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    # Parked, not offered at launch: no route or screen uses this (owner decision, 2026-12-23). Kept on purpose; don't delete as unused.
    # Sprint 764 (Intercompany layered detection): engagement-scoped
    # counterparty mapping for ISA 550 related-party identification.
    # JSON-encoded ``{"<account_name>": "<counterparty>", ...}`` — both
    # sides case-folded by the resolver before lookup.  Null when the
    # auditor has not yet recorded an explicit mapping; in that case the
    # detection layer falls back to the heuristic separator parser.
    # Per-run mappings (passed on the diagnostic request body) override
    # this engagement-level default — see ``shared.intercompany_resolver``.
    # Same Text+JSON pattern as ``ToolRun.flagged_accounts`` for cross-DB
    # portability (SQLite + Postgres).
    intercompany_counterparties: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Audit trail
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    creator: Mapped["User"] = relationship("User", back_populates="engagements", foreign_keys=[created_by])
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), server_default=func.now()
    )

    # Tool runs (CASCADE: deleting engagement removes its tool runs)
    tool_runs: Mapped[list["ToolRun"]] = relationship(
        "ToolRun", back_populates="engagement", cascade="all, delete-orphan"
    )

    # Follow-up items (Sprint 280: backref → back_populates)
    follow_up_items: Mapped[list["FollowUpItem"]] = relationship(
        "FollowUpItem", back_populates="engagement", passive_deletes=True
    )

    # Analytical expectations (Sprint 728a: ISA 520 workpaper)
    analytical_expectations: Mapped[list["AnalyticalExpectation"]] = relationship(
        "AnalyticalExpectation", back_populates="engagement", passive_deletes=True
    )

    # Uncorrected misstatements (Sprint 729a: ISA 450 SUM schedule)
    uncorrected_misstatements: Mapped[list["UncorrectedMisstatement"]] = relationship(
        "UncorrectedMisstatement", back_populates="engagement", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Engagement(id={self.id}, client_id={self.client_id}, status={self.status})>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "client_id": self.client_id,
            "period_start": self.period_start.isoformat() if self.period_start else None,
            "period_end": self.period_end.isoformat() if self.period_end else None,
            "status": self.status.value if self.status else None,
            "materiality_basis": self.materiality_basis.value if self.materiality_basis else None,
            "materiality_percentage": self.materiality_percentage,
            "materiality_amount": str(self.materiality_amount) if self.materiality_amount is not None else None,
            "performance_materiality_factor": self.performance_materiality_factor,
            "trivial_threshold_factor": self.trivial_threshold_factor,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "completed_by": self.completed_by,
            # Sprint 764: surface counterparty mapping (JSON-decoded) so
            # callers can pre-fill the form when planning the next run.
            "intercompany_counterparties": (
                json.loads(self.intercompany_counterparties) if self.intercompany_counterparties else None
            ),
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ToolRun(SoftDeleteMixin, Base):
    """
    Record of a single tool execution within an engagement.
    Stores only metadata — never financial results.
    """

    __tablename__ = "tool_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Engagement link (CASCADE: removed with engagement)
    # Sprint 987: no index=True: ix_tool_runs_engagement_tool (engagement_id, tool_name) serves it.
    engagement_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("engagements.id", ondelete="CASCADE"),
        nullable=False,
    )
    engagement: Mapped["Engagement"] = relationship("Engagement", back_populates="tool_runs")

    # Follow-up items (Sprint 280: backref → back_populates)
    follow_up_items: Mapped[list["FollowUpItem"]] = relationship("FollowUpItem", back_populates="tool_run")

    # Tool identification
    tool_name: Mapped[ToolName] = mapped_column(Enum(ToolName), nullable=False, index=True)
    run_number: Mapped[int] = mapped_column(Integer, nullable=False)  # Auto-incremented per engagement+tool

    # Outcome
    status: Mapped[ToolRunStatus] = mapped_column(Enum(ToolRunStatus), nullable=False)
    composite_score: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )  # 0-100 for testing tools, None for others
    flagged_accounts: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # JSON-encoded list of account name strings
    # Sprint 887 (OUT-20): items the run flagged. None = not recorded (runs before
    # this column, tools without a count) — the anomaly summary says "results
    # unavailable", never "no exceptions flagged".
    flag_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Timestamp
    run_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False, index=True
    )

    # Composite index for efficient run_number queries + uniqueness enforcement
    __table_args__ = (
        Index("ix_tool_runs_engagement_tool", "engagement_id", "tool_name"),
        Index(
            "uq_tool_runs_engagement_tool_run",
            "engagement_id",
            "tool_name",
            "run_number",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ToolRun(id={self.id}, engagement_id={self.engagement_id}, tool={self.tool_name}, run={self.run_number})>"
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API response."""
        return {
            "id": self.id,
            "engagement_id": self.engagement_id,
            "tool_name": self.tool_name.value if self.tool_name else None,
            "run_number": self.run_number,
            "status": self.status.value if self.status else None,
            "composite_score": self.composite_score,
            "flagged_accounts": json.loads(self.flagged_accounts) if self.flagged_accounts else [],
            "run_at": self.run_at.isoformat() if self.run_at else None,
            "archived_at": self.archived_at.isoformat() if self.archived_at else None,
            "archived_by": self.archived_by,
            "archive_reason": self.archive_reason,
        }
