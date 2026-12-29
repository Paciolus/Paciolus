"""
Scheduler lock model for preventing multi-worker job duplication.

AUDIT-06 FIX 3: DB-backed execution lock for APScheduler jobs.

When running under Gunicorn with WEB_CONCURRENCY > 1, every worker starts
its own APScheduler instance. Without coordination, all jobs run N times.
This table provides a distributed lock so only one worker executes each job.

The row stays between runs. After a run, ``expires_at`` is the earliest time the
job may start again, and the ``last_*`` columns say when and how it last ended, so
any worker or process can tell whether a job is still running. All times are UTC.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class SchedulerLock(Base):
    """DB-backed lock for scheduler job deduplication across workers."""

    __tablename__ = "scheduler_locks"

    job_name: Mapped[str] = mapped_column(String(100), primary_key=True)
    locked_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), server_default=func.now())
    locked_by: Mapped[str] = mapped_column(String(100), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_outcome: Mapped[str | None] = mapped_column(String(10), nullable=True)  # ok | error
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Since when an outside alarm has expected the job to run (account_deletion only)
    watched_since: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<SchedulerLock(job={self.job_name}, by={self.locked_by}, expires={self.expires_at})>"
