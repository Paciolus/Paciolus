"""
1099 Vendor Threshold Review Routes.

Form-input only — zero-storage. Accepts a vendor list and a payment
list, returns filing candidates. CSV is the only export format.
"""

from __future__ import annotations

import io
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import User, require_verified_user
from database import get_db
from form_1099_engine import (
    EntityType,
    Form1099Config,
    Form1099InputError,
    InterestPayer,
    PaymentCategory,
    PaymentMethod,
    VendorPayment,
    VendorRecord,
    prepare_1099s,
)
from shared.entitlement_checks import check_export_access
from shared.export_helpers import MEDIA_CSV, attachment_response
from shared.filenames import number_cell, safe_csv_writer
from shared.methodology_render import write_methodology_csv
from shared.methodology_schemas import MethodologyCarrier
from shared.promoted_tool_response_schemas import Form1099Response
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.request_decimal import parse_request_decimal as _to_decimal
from shared.tax_figure_sources_schema import TaxFigureSourcesResponse, TaxYearOptionsResponse
from shared.testing_route import enforce_tool_access, run_json_tool
from tax_figures_status import (
    FORM_1099_TAX_FIGURES_BANNER,
    enforce_tax_year_signed_off,
    figure_sources,
    tax_year_options,
    write_sources_csv_block,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["form-1099"])


VendorEntity = Literal[
    "individual",
    "partnership",
    "llc",
    "corporation",
    "s_corporation",
    "government",
    "tax_exempt",
    "unknown",
]

PaymentMethodLiteral = Literal["check", "ach", "wire", "cash", "credit_card", "paypal", "unknown"]

PaymentCategoryLiteral = Literal[
    "nonemployee_comp", "attorney_fees", "rents", "royalties", "medical", "legal", "interest", "other"
]


class VendorRequest(BaseModel):
    vendor_id: str = Field(..., min_length=1, max_length=64)
    vendor_name: str = Field(..., min_length=1, max_length=200)
    tin: str | None = Field(default=None, max_length=24)
    entity_type: VendorEntity = "unknown"
    address_line_1: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=24)
    postal_code: str | None = Field(default=None, max_length=24)


class PaymentRequest(BaseModel):
    vendor_id: str = Field(..., min_length=1, max_length=64)
    amount: str = Field(..., min_length=1, max_length=24)
    payment_category: PaymentCategoryLiteral = "nonemployee_comp"
    payment_method: PaymentMethodLiteral = "check"
    payment_date: str | None = Field(default=None, max_length=20)
    invoice_number: str | None = Field(default=None, max_length=80)


class Form1099Request(BaseModel):
    tax_year: int = Field(..., ge=2000, le=2099)
    vendors: list[VendorRequest] = Field(default_factory=list, max_length=5000)
    payments: list[PaymentRequest] = Field(default_factory=list, max_length=50000)
    interest_payer: Literal["trade_or_business", "bank_or_similar"] = Field(
        "trade_or_business",
        description=(
            "Who pays any interest in the payments: a business in the course of its trade (the year's general "
            "threshold), or a bank, broker, insurer or similar payer or issuer of publicly offered or registered "
            "debt ($10)."
        ),
    )
    # Optional engagement link so a run lands in the workpaper trail.
    engagement_id: Optional[int] = Field(None, description="Optional engagement to link this run to")


class Form1099ExportRequest(Form1099Request, MethodologyCarrier):
    """The analysis inputs, and the methodology record the analysis returned."""


def _build_config(payload: Form1099Request) -> Form1099Config:
    vendors = [
        VendorRecord(
            vendor_id=v.vendor_id,
            vendor_name=v.vendor_name,
            tin=v.tin,
            entity_type=EntityType(v.entity_type),
            address_line_1=v.address_line_1,
            city=v.city,
            state=v.state,
            postal_code=v.postal_code,
        )
        for v in payload.vendors
    ]
    payments = [
        VendorPayment(
            vendor_id=p.vendor_id,
            amount=_to_decimal("payment amount", p.amount),
            payment_category=PaymentCategory(p.payment_category),
            payment_method=PaymentMethod(p.payment_method),
            payment_date=p.payment_date,
            invoice_number=p.invoice_number,
        )
        for p in payload.payments
    ]
    return Form1099Config(
        tax_year=payload.tax_year,
        vendors=vendors,
        payments=payments,
        interest_payer=InterestPayer(payload.interest_payer),
    )


@router.get("/audit/form-1099/supported-years", response_model=TaxYearOptionsResponse)
def get_supported_tax_years() -> TaxYearOptionsResponse:
    """The tax years the page offers. Public reference data, like the W-2 list."""
    return TaxYearOptionsResponse(
        **tax_year_options("form_1099"),
        note=(
            "Each year's reporting thresholds are built in from the IRS documents and need a practitioner's "
            "sign-off. Years before 2025 use the 2025 thresholds."
        ),
    )


@router.get("/audit/form-1099/sources", response_model=TaxFigureSourcesResponse)
def get_threshold_sources(
    tax_year: Optional[int] = Query(None, ge=2000, le=2099, description="Defaults to the latest year a run can use."),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> TaxFigureSourcesResponse:
    """Where each built-in threshold for ``tax_year`` was read, and its sign-off.

    Each threshold's value, citation, IRS document URL and the sentence that
    states it. Years before the first table use it (``figures_from_tax_year``).
    Gated like the tool itself. A year after the latest table is 400
    ``TAX_YEAR_NOT_AVAILABLE``.
    """
    enforce_tool_access(current_user, "form_1099", db)
    return TaxFigureSourcesResponse.model_validate(figure_sources("form_1099", tax_year))


@router.post("/audit/form-1099", response_model=Form1099Response)
@limiter.limit(RATE_LIMIT_AUDIT)
def prepare_1099_candidates(
    request: Request,
    payload: Form1099Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> Form1099Response:
    # Gate promoted tool at tier + upload-limit level;
    # the run is recorded on the engagement workpaper trail (success
    # synchronously, before the response). The sequence lives in
    # shared/testing_route.py::run_json_tool.
    enforce_tax_year_signed_off("form_1099", payload.tax_year)  # Per-year sign-off
    result = run_json_tool(
        db=db,
        current_user=current_user,
        tool_name="form_1099",
        engagement_id=payload.engagement_id,
        compute=lambda: prepare_1099s(_build_config(payload)),
        input_errors=(Form1099InputError,),
        error_key="form_1099_error",
        route_logger=logger,
        failure_log="1099 threshold review failed",
    )
    return result.to_dict()  # type: ignore[return-value]  # FastAPI validates the dict against response_model


@router.post("/audit/form-1099/export.csv", dependencies=[Depends(check_export_access)])
@limiter.limit(RATE_LIMIT_AUDIT)
def export_1099_csv(
    request: Request,
    payload: Form1099ExportRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> Response:
    # Gate promoted tool (export mirrors analyze-route gating).
    enforce_tax_year_signed_off("form_1099", payload.tax_year)  # Per-year sign-off
    enforce_tool_access(current_user, "form_1099", db)

    try:
        result = prepare_1099s(_build_config(payload))
    except Form1099InputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ArithmeticError:
        # A huge-but-finite amount ("1e400") passes parsing, then
        # quantize() raises InvalidOperation — an input problem, not a 500.
        raise HTTPException(status_code=400, detail="An amount is too large to process.")

    buffer = io.StringIO()
    writer = safe_csv_writer(buffer)
    # The export is what gets filed, so it carries the same
    # tax-figures banner as the page, as its first line.
    writer.writerow([FORM_1099_TAX_FIGURES_BANNER])
    writer.writerow([])
    writer.writerow([f"Tax year {result.tax_year}"])
    writer.writerow([])
    writer.writerow(
        [
            "Tax Year",
            "Form Type",
            "Vendor ID",
            "Vendor Name",
            "Total Reportable",
            "Categories",
            "Payment Count",
            "Excluded Amount",
            "Review Required",
            "Review Reasons",
        ]
    )
    for candidate in result.candidates:
        categories = "; ".join(f"{b.category} (box {b.box})={b.amount}" for b in candidate.box_amounts)
        writer.writerow(
            [
                result.tax_year,
                candidate.form_type,
                candidate.vendor_id,
                candidate.vendor_name,
                number_cell(candidate.total_reportable),
                categories,
                candidate.payment_count,
                number_cell(candidate.excluded_amount),
                "Yes" if candidate.flagged_for_review else "No",
                "; ".join(candidate.review_reasons),
            ]
        )

    # The CSV carries the same transparency as the API response —
    # payees below the year's threshold, any notice, and the thresholds applied.
    if result.below_threshold_payees:
        writer.writerow([])
        writer.writerow([f"Below the {result.tax_year} reporting threshold — not required, shown for review"])
        writer.writerow(["Tax Year", "Form Type", "Vendor ID", "Vendor Name", "Total", "Categories", "Reason"])
        for payee in result.below_threshold_payees:
            categories = "; ".join(f"{b.category} (box {b.box})={b.amount}" for b in payee.box_amounts)
            writer.writerow(
                [
                    result.tax_year,
                    payee.form_type,
                    payee.vendor_id,
                    payee.vendor_name,
                    number_cell(payee.total),
                    categories,
                    payee.reason,
                ]
            )

    if result.notices:
        writer.writerow([])
        writer.writerow(["Notices"])
        for notice in result.notices:
            writer.writerow([notice])

    if result.thresholds is not None:
        writer.writerow([])
        writer.writerow([f"Thresholds applied for tax year {result.tax_year}"])
        writer.writerow(["Form Type", "Box", "Description", "Threshold", "Basis", "Needs Confirmation"])
        for item in result.thresholds.items:
            row = item.to_dict()
            writer.writerow(
                [
                    row["form_type"],
                    row["box"],
                    row["description"],
                    row["amount"],
                    row["basis"],
                    "Yes" if row["needs_confirmation"] else "No",
                ]
            )
        writer.writerow([result.thresholds.confirm_against()])

    # Where each built-in threshold came from, after the data.
    write_sources_csv_block(writer, "form_1099", result.tax_year)

    write_methodology_csv(writer, payload.record_for(result.methodology))

    buffer.seek(0)
    return attachment_response(
        buffer.getvalue(), f"form_1099_candidates_{result.tax_year}.csv", MEDIA_CSV, quote_filename=False
    )
