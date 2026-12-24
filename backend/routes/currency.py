"""
Currency Conversion Routes — Sprint 258
Sprint 262: Migrated from in-memory dicts to DB-backed ToolSession.

Rate table upload, manual rate entry, and rate table management.
Currency conversion is triggered during TB upload when rates are present.
"""

import asyncio
import io
import logging
from datetime import UTC, datetime
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import User, require_verified_user
from currency_engine import (
    CurrencyRateTable,
    RateValidationError,
    parse_rate_table,
    parse_single_rate,
)
from database import SessionScope, get_db, get_session_scope
from shared.currency_rate_store import (  # noqa: F401 — re-exported for existing imports
    TOOL_NAME,
    clear_user_rate_table,
    get_user_rate_table,
    set_user_rate_table,
)
from shared.error_messages import sanitize_error
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.testing_route import enforce_tool_access
from shared.upload_pipeline import (
    memory_cleanup,
    validate_file_size,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["currency"])


# =============================================================================
# DB-BACKED SESSION HELPERS (Sprint 262)
# =============================================================================


# =============================================================================
# RESPONSE MODELS
# =============================================================================


class RateTableUploadResponse(BaseModel):
    """Response for rate table upload."""

    rate_count: int
    presentation_currency: str
    currency_pairs: list[str]
    uploaded_at: str


class SingleRateResponse(BaseModel):
    """Response for single rate entry."""

    from_currency: str
    to_currency: str
    rate: str
    presentation_currency: str
    total_rates: int


class RateTableStatusResponse(BaseModel):
    """Response for rate table status check."""

    has_rates: bool
    rate_count: int = 0
    presentation_currency: Optional[str] = None
    currency_pairs: list[str] = Field(default_factory=list)


class SingleRateRequest(BaseModel):
    """Request for manual single-rate entry."""

    from_currency: str = Field(..., min_length=3, max_length=3)
    to_currency: str = Field(..., min_length=3, max_length=3)
    rate: str = Field(..., min_length=1)
    presentation_currency: Optional[str] = Field(default=None, min_length=3, max_length=3)


# =============================================================================
# ENDPOINTS
# =============================================================================


@router.post(
    "/audit/currency-rates",
    response_model=RateTableUploadResponse,
    status_code=201,
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def upload_rate_table(
    request: Request,
    file: UploadFile = File(...),
    presentation_currency: str = Form(default="USD"),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> RateTableUploadResponse:
    """Upload a CSV rate table for multi-currency conversion.

    Expected CSV columns: effective_date, from_currency, to_currency, rate
    """
    # Sprint 986 (council C-04): the tier gate and the save run in the thread pool, each in a
    # session of its own (``database.get_session_scope``).
    user_id = current_user.id

    def _gate() -> None:
        with session_scope() as db:
            # Sprint 678: currency_rates is a paid tool — gate Free tier
            enforce_tool_access(current_user, "currency_rates", db)

    await asyncio.to_thread(_gate)
    with memory_cleanup():
        try:
            file_bytes = await validate_file_size(file)
            filename = (file.filename or "").lower()

            # Parse CSV
            def _parse() -> list:
                if filename.endswith(".xlsx") or filename.endswith(".xls"):
                    # Sprint 942: a Paciolus input template is read from its data sheet,
                    # never its Instructions or Example tab. Unmarked workbooks: first sheet, as before.
                    from shared.template_marker import template_data_sheet

                    sheet = template_data_sheet(file_bytes) if filename.endswith(".xlsx") else None
                    from security_utils import excel_engine_for

                    df = pd.read_excel(
                        io.BytesIO(file_bytes),
                        sheet_name=sheet if sheet is not None else 0,
                        engine=excel_engine_for(file_bytes, filename),
                    )
                else:
                    df = pd.read_csv(io.BytesIO(file_bytes))

                rows = df.to_dict(orient="records")
                return parse_rate_table(rows)

            rates = await asyncio.to_thread(_parse)

            # Validate presentation currency
            pres_curr = presentation_currency.strip().upper()
            if len(pres_curr) != 3:
                raise HTTPException(
                    status_code=400,
                    detail="Presentation currency must be a 3-letter ISO 4217 code",
                )

            table = CurrencyRateTable(
                rates=rates,
                uploaded_at=datetime.now(UTC),
                presentation_currency=pres_curr,
            )

            def _save() -> None:
                with session_scope() as db:
                    set_user_rate_table(db, user_id, table)

            await asyncio.to_thread(_save)

            table_dict = table.to_dict()

            logger.info(
                "Rate table uploaded: %d rates, presentation=%s, user=%d",
                len(rates),
                pres_curr,
                current_user.id,
            )

            return RateTableUploadResponse(
                rate_count=table_dict["rate_count"],
                presentation_currency=pres_curr,
                currency_pairs=table_dict["currency_pairs"],
                uploaded_at=table.uploaded_at.isoformat() if table.uploaded_at else "",
            )

        except RateValidationError as e:
            raise HTTPException(
                status_code=400,
                detail=sanitize_error(e, "upload", "rate_validation", allow_passthrough=True),
            )
        except (ValueError, KeyError, TypeError) as e:
            logger.exception("Rate table upload failed")
            raise HTTPException(status_code=400, detail=sanitize_error(e, "upload", "rate_upload_error"))


@router.post(
    "/audit/currency-rate",
    response_model=SingleRateResponse,
    status_code=201,
)
@limiter.limit(RATE_LIMIT_AUDIT)
def add_single_rate(
    request: Request,
    rate_data: SingleRateRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SingleRateResponse:
    """Add a single exchange rate for simple conversions.

    If a rate table already exists, the rate is appended.
    Otherwise, a new single-rate table is created.

    Sprint 678: paid tool — Free tier is blocked.
    """
    enforce_tool_access(current_user, "currency_rates", db)
    try:
        rate = parse_single_rate(
            rate_data.from_currency,
            rate_data.to_currency,
            rate_data.rate,
        )

        pres_curr = (rate_data.presentation_currency or rate_data.to_currency).strip().upper()

        existing = get_user_rate_table(db, current_user.id)
        if existing is not None:
            existing.rates.append(rate)
            existing.presentation_currency = pres_curr
            set_user_rate_table(db, current_user.id, existing)
            total = len(existing.rates)
        else:
            table = CurrencyRateTable(
                rates=[rate],
                uploaded_at=datetime.now(UTC),
                presentation_currency=pres_curr,
            )
            set_user_rate_table(db, current_user.id, table)
            total = 1

        return SingleRateResponse(
            from_currency=rate.from_currency,
            to_currency=rate.to_currency,
            rate=str(rate.rate),
            presentation_currency=pres_curr,
            total_rates=total,
        )

    except RateValidationError as e:
        raise HTTPException(
            status_code=400,
            detail=sanitize_error(e, "upload", "rate_validation", allow_passthrough=True),
        )


@router.get(
    "/audit/currency-rates",
    response_model=RateTableStatusResponse,
)
@limiter.limit("30/minute")
def get_rate_status(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> RateTableStatusResponse:
    """Check if the user has an active rate table in their session."""
    table = get_user_rate_table(db, current_user.id)
    if table is None:
        return RateTableStatusResponse(has_rates=False)

    table_dict = table.to_dict()
    return RateTableStatusResponse(
        has_rates=True,
        rate_count=table_dict["rate_count"],
        presentation_currency=table_dict["presentation_currency"],
        currency_pairs=table_dict["currency_pairs"],
    )


@router.delete(
    "/audit/currency-rates",
    status_code=204,
)
@limiter.limit(RATE_LIMIT_AUDIT)
def clear_rate_table(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Clear the user's rate table from the session."""
    clear_user_rate_table(db, current_user.id)
