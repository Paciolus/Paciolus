"""
Book-to-Tax Adjustment Routes.

Form-input only — zero-storage. M-1 / M-3 reconciliation, deferred tax
rollforward, and a provision summary. CSV is the only export format.
"""

from __future__ import annotations

import io
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import User, require_verified_user
from book_to_tax_engine import (
    STANDARD_ADJUSTMENTS,
    AdjustmentDirection,
    AdjustmentEntry,
    BookToTaxConfig,
    BookToTaxInputError,
    DeferredTaxRollforwardInput,
    DifferenceType,
    calculate_book_to_tax,
)
from database import get_db
from shared.entitlement_checks import check_export_access
from shared.export_helpers import MEDIA_CSV, attachment_response
from shared.filenames import number_cell, safe_csv_writer
from shared.methodology_render import write_methodology_csv
from shared.methodology_schemas import MethodologyCarrier
from shared.promoted_tool_response_schemas import BookToTaxResponse
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.request_decimal import parse_request_decimal as _to_decimal
from shared.testing_route import enforce_tool_access, run_json_tool

logger = logging.getLogger(__name__)

router = APIRouter(tags=["book-to-tax"])


DirectionLiteral = Literal["add", "subtract"]
DifferenceLiteral = Literal["permanent", "temporary"]


class AdjustmentRequest(BaseModel):
    label: str = Field(..., min_length=1, max_length=200)
    amount: str = Field(..., min_length=1, max_length=24)
    difference_type: DifferenceLiteral
    direction: DirectionLiteral
    code: str | None = Field(default=None, max_length=64)


class RollforwardRequest(BaseModel):
    beginning_dta: str = Field(default="0", max_length=24)
    beginning_dtl: str = Field(default="0", max_length=24)


class BookToTaxRequest(BaseModel):
    tax_year: int = Field(..., ge=2000, le=2099)
    book_pretax_income: str = Field(..., min_length=1, max_length=24)
    total_assets: str = Field(..., min_length=1, max_length=24)
    federal_tax_rate: str = Field(..., min_length=1, max_length=12)
    state_tax_rate: str = Field(default="0", max_length=12)
    adjustments: list[AdjustmentRequest] = Field(default_factory=list, max_length=500)
    rollforward: RollforwardRequest = Field(default_factory=RollforwardRequest)
    # Optional engagement link so a run lands in the workpaper trail.
    engagement_id: Optional[int] = Field(None, description="Optional engagement to link this run to")


class BookToTaxExportRequest(BookToTaxRequest, MethodologyCarrier):
    """The analysis inputs, and the methodology record the analysis returned."""


def _build_config(payload: BookToTaxRequest) -> BookToTaxConfig:
    adjustments = [
        AdjustmentEntry(
            label=a.label,
            amount=_to_decimal("adjustment", a.amount),
            difference_type=DifferenceType(a.difference_type),
            direction=AdjustmentDirection(a.direction),
            code=a.code,
        )
        for a in payload.adjustments
    ]
    return BookToTaxConfig(
        tax_year=payload.tax_year,
        book_pretax_income=_to_decimal("book_pretax_income", payload.book_pretax_income),
        total_assets=_to_decimal("total_assets", payload.total_assets),
        federal_tax_rate=_to_decimal("federal_tax_rate", payload.federal_tax_rate),
        state_tax_rate=_to_decimal("state_tax_rate", payload.state_tax_rate),
        adjustments=adjustments,
        rollforward=DeferredTaxRollforwardInput(
            beginning_dta=_to_decimal("beginning_dta", payload.rollforward.beginning_dta),
            beginning_dtl=_to_decimal("beginning_dtl", payload.rollforward.beginning_dtl),
        ),
    )


@router.get("/audit/book-to-tax/standard-adjustments")
@limiter.limit(RATE_LIMIT_AUDIT)
def list_standard_adjustments(
    request: Request,
    current_user: User = Depends(require_verified_user),
) -> dict:
    """Return the catalog of common permanent / temporary adjustments.

    Used by the frontend to pre-populate the adjustment picker so the
    practitioner can select from the common list rather than typing
    adjustment codes from memory.
    """
    return {
        "standard_adjustments": [
            {
                "code": s.code,
                "description": s.description,
                "difference_type": s.difference_type.value,
                "typical_direction": s.typical_direction.value if s.typical_direction else None,
                "direction_note": s.direction_note,
            }
            for s in STANDARD_ADJUSTMENTS
        ]
    }


@router.post("/audit/book-to-tax", response_model=BookToTaxResponse)
@limiter.limit(RATE_LIMIT_AUDIT)
def calculate(
    request: Request,
    payload: BookToTaxRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> BookToTaxResponse:
    # Gate promoted tool at tier + upload-limit level;
    # the run is recorded on the engagement workpaper trail (success
    # synchronously, before the response). The sequence lives in
    # shared/testing_route.py::run_json_tool.
    result = run_json_tool(
        db=db,
        current_user=current_user,
        tool_name="book_to_tax",
        engagement_id=payload.engagement_id,
        compute=lambda: calculate_book_to_tax(_build_config(payload)),
        input_errors=(BookToTaxInputError,),
        error_key="book_to_tax_error",
        route_logger=logger,
        failure_log="Book-to-tax calculation failed",
    )
    return result.to_dict()  # type: ignore[return-value]  # FastAPI validates the dict against response_model


@router.post("/audit/book-to-tax/export.csv", dependencies=[Depends(check_export_access)])
@limiter.limit(RATE_LIMIT_AUDIT)
def export_book_to_tax_csv(
    request: Request,
    payload: BookToTaxExportRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> Response:
    # Gate promoted tool (export mirrors analyze-route gating).
    enforce_tool_access(current_user, "book_to_tax", db)

    try:
        result = calculate_book_to_tax(_build_config(payload))
    except BookToTaxInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ArithmeticError:
        # A huge-but-finite amount ("1e400") passes parsing, then
        # quantize() raises InvalidOperation — an input problem, not a 500.
        raise HTTPException(status_code=400, detail="An amount is too large to process.")

    buffer = io.StringIO()
    writer = safe_csv_writer(buffer)

    writer.writerow([f"Tax year {result.tax_year}"])
    writer.writerow([])
    writer.writerow(["Schedule M-1"])
    writer.writerow(["Line", "Description", "Amount"])
    writer.writerow(["1", "Book pretax income (lines 1 + 2)", number_cell(result.schedule_m1.net_income_per_books)])
    writer.writerow(
        [
            "2",
            "Federal income tax per books (included in line 1)",
            number_cell(result.schedule_m1.federal_income_tax_per_books),
        ]
    )
    writer.writerow([])
    writer.writerow(["Permanent Additions"])
    for a in result.schedule_m1.permanent_additions:
        writer.writerow(["", a.label, number_cell(a.amount)])
    writer.writerow(["Temporary Additions"])
    for a in result.schedule_m1.temporary_additions:
        writer.writerow(["", a.label, number_cell(a.amount)])
    writer.writerow(["Permanent Subtractions"])
    for a in result.schedule_m1.permanent_subtractions:
        writer.writerow(["", a.label, number_cell(a.amount)])
    writer.writerow(["Temporary Subtractions"])
    for a in result.schedule_m1.temporary_subtractions:
        writer.writerow(["", a.label, number_cell(a.amount)])
    writer.writerow([])
    writer.writerow(["", "Taxable Income", number_cell(result.schedule_m1.taxable_income)])

    writer.writerow([])
    writer.writerow(["Deferred Tax Rollforward"])
    dt = result.deferred_tax
    writer.writerow(["", "Beginning DTA", number_cell(dt.beginning_dta)])
    writer.writerow(["", "Beginning DTL", number_cell(dt.beginning_dtl)])
    writer.writerow(["", "Current-Year Temporary Net", number_cell(dt.current_year_temporary_adjustments)])
    writer.writerow(["", "Tax Rate (federal and state combined)", number_cell(dt.tax_rate)])
    writer.writerow(["", "Movement", number_cell(dt.current_year_movement)])
    writer.writerow(["", "Ending DTA", number_cell(dt.ending_dta)])
    writer.writerow(["", "Ending DTL", number_cell(dt.ending_dtl)])

    writer.writerow([])
    writer.writerow(["Tax Provision"])
    p = result.tax_provision
    writer.writerow(["", "Taxable Income", number_cell(p.taxable_income)])
    writer.writerow(["", "Current State Tax", number_cell(p.current_state_tax)])
    writer.writerow(["", "Taxable Income Less State Tax (federal base)", number_cell(p.federal_taxable_income)])
    writer.writerow(["", "Current Federal Tax", number_cell(p.current_federal_tax)])
    writer.writerow(["", "Deferred Tax Expense", number_cell(p.deferred_tax_expense)])
    writer.writerow(["", "Total Tax Expense", number_cell(p.total_tax_expense)])
    writer.writerow(["", "Effective Rate", number_cell(p.effective_rate)])

    # The limitations travel with every copy of the provision.
    writer.writerow([])
    writer.writerow(["Limitations"])
    for note in p.limitations:
        writer.writerow(["", note])

    write_methodology_csv(writer, payload.record_for(result.methodology))

    buffer.seek(0)
    return attachment_response(buffer.getvalue(), f"book_to_tax_{result.tax_year}.csv", MEDIA_CSV, quote_filename=False)
