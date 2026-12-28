"""
ExportShare model — Phase LXIX: Pricing v3 (Phase 6).

Temporary shared export links for Professional+ tiers.
Export data (PDF/Excel/CSV bytes) stored temporarily with tier-configurable TTL.
Auto-purged by cleanup scheduler.

ZERO-STORAGE NOTE: This stores rendered export ARTIFACTS (cached outputs),
NOT source financial data. All records auto-expire within 24–48 hours.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Boolean, DateTime, Integer, LargeBinary, String, false, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey

from database import Base

DEFAULT_SHARE_EXPIRY_HOURS = 24


def _utc_iso(value: datetime | None) -> str | None:
    """ISO 8601 in UTC with an explicit ``+00:00`` (Sprint 1042, pre-launch order 36E).

    The timestamp columns have no time zone, so a value read back is naive. It
    holds UTC (written as ``datetime.now(UTC)``; the expiry check reads it the
    same way), but without an offset a browser parses it as local time.
    """
    if value is None:
        return None
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return aware.isoformat()


class ExportShare(Base):
    """Temporary export share link with cached export data."""

    __tablename__ = "export_shares"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    organization_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id"), nullable=True, index=True
    )

    # Token stored as SHA-256 hash
    share_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    # Export metadata
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    export_format: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf, xlsx, csv

    # Cached export bytes.  Sprint 611 migrated production storage to R2
    # (``object_key`` below); this column stays nullable so shares created
    # before the R2 flip keep resolving until they age out of TTL, and so
    # environments without R2 configured (dev / test) can continue using
    # the inline path.  Exactly one of ``export_data`` / ``object_key``
    # is populated on any given row.
    export_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)

    # R2 object key for the cached export bytes (Sprint 611).  When set,
    # the bytes live in the ``paciolus-exports`` R2 bucket at
    # ``shares/<share_token_hash>``; this column stores only the key.
    object_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # Sprint 880 (DH-09): True from the moment the row is committed until the
    # upload is confirmed. A share is committed pending *before* its file is
    # uploaded, so a crash or failed commit at any point still leaves a row that
    # leads to the file. Pending rows are never served or listed; the purge
    # deletes their file and then the row after a short grace period.
    upload_pending: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)

    # Security: optional passcode protection.
    # Historically a 64-char SHA-256 hex hash; as of 2026-04-20 this column
    # stores bcrypt hashes (~60 chars, salt built in).  Column widened to 255
    # to accommodate the new format.  Mixed-format rows are rejected at
    # verification time — SHA-256 rows from pre-migration shares are
    # invalidated and must be re-created (shares are ephemeral, ≤48h TTL).
    passcode_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Brute-force protection for passcode-protected shares (2026-04-20).
    # Tracks consecutive failed passcode attempts and an absolute lockout
    # timestamp.  Lockout is token-scoped, not global — one attacker
    # brute-forcing one share cannot lock out another share's legitimate
    # owner.
    passcode_failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passcode_locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Single-use: auto-revoke after first download
    single_use: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Metadata
    shared_by_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Timestamps & lifecycle
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC) + timedelta(hours=DEFAULT_SHARE_EXPIRY_HOURS),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    access_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        """Convert to dictionary for API response (excludes export_data bytes)."""
        return {
            "id": self.id,
            "tool_name": self.tool_name,
            "export_format": self.export_format,
            "shared_by_name": self.shared_by_name,
            "created_at": _utc_iso(self.created_at),
            "expires_at": _utc_iso(self.expires_at),
            "revoked_at": _utc_iso(self.revoked_at),
            "access_count": self.access_count,
            "single_use": self.single_use,
            "has_passcode": self.passcode_hash is not None,
        }
