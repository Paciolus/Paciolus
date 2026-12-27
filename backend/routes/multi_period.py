"""
Paciolus API — Multi-Period TB Comparison Routes
"""

import logging
from datetime import UTC, datetime
from typing import Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import require_verified_user
from database import get_db
from models import User
from multi_period_comparison import (
    DE_MINIMIS_BASIS_ENGAGEMENT,
    SIGNIFICANT_VARIANCE_AMOUNT,
    SIGNIFICANT_VARIANCE_PERCENT,
    SignificanceThresholds,
    compare_three_periods,
    compare_trial_balances,
    export_movements_csv,
)
from security_utils import log_secure_operation
from shared.account_extractors import extract_multi_period_accounts
from shared.diagnostic_response_schemas import (
    MovementSummaryResponse,
    ThreeWayMovementSummaryResponse,
)
from shared.entitlement_checks import check_export_access
from shared.error_messages import sanitize_error
from shared.expectation_evaluation import (
    extract_multi_period_measurements,
    propose_expectation_actuals,
)
from shared.export_helpers import csv_response
from shared.methodology_record import record_for_rerun
from shared.methodology_schemas import MethodologyCarrier
from shared.rate_limits import RATE_LIMIT_AUDIT, RATE_LIMIT_EXPORT, limiter
from shared.testing_route import enforce_tool_access
from shared.tool_run_recorder import maybe_record_tool_run

router = APIRouter(tags=["multi_period"])


# Pre-launch order 25 (27B), owner decision 2026-12-24: the shape the trial-balance tool
# produces, so no comparison of a file that tool accepts is refused. Debit and credit are
# signed (a negative cell or a parenthesised amount stays negative); an empty name is accepted
# (a name of spaces only is stripped to "").
class AccountEntry(BaseModel):
    """One trial-balance account. Debit and credit are finite JSON numbers and may be negative."""

    account: str = Field(..., max_length=500)
    debit: float = Field(..., strict=True, allow_inf_nan=False)
    credit: float = Field(..., strict=True, allow_inf_nan=False)
    type: str = "unknown"
    # Sprint 945: the file's subtype ("Current Asset" ...); decides current / non-current.
    subtype: Optional[str] = Field(None, max_length=200)


def _engine_accounts(entries: list[AccountEntry]) -> list[dict]:
    """Validated entries as the dictionaries the comparison engine reads."""
    return [entry.model_dump() for entry in entries]


# Significance-threshold bounds for the multi-period RPT-02 override.
# 0–100% for the pct threshold; 0–$100M for the absolute threshold (well
# below any realistic single-account materiality).
_SIG_PCT_BOUNDS: tuple[float, float] = (0.0, 100.0)
_SIG_AMOUNT_BOUNDS: tuple[float, float] = (0.0, 100_000_000.0)


def _resolve_sig_thresholds(
    significant_variance_percent: Optional[float],
    significant_variance_amount: Optional[float],
) -> Optional[SignificanceThresholds]:
    """Build a validated SignificanceThresholds instance from optional overrides.

    Returns None when neither override is supplied so engine defaults apply
    (preserves historical behaviour for every existing caller)."""
    if significant_variance_percent is None and significant_variance_amount is None:
        return None
    pct = SIGNIFICANT_VARIANCE_PERCENT if significant_variance_percent is None else significant_variance_percent
    amt = SIGNIFICANT_VARIANCE_AMOUNT if significant_variance_amount is None else significant_variance_amount
    if not (_SIG_PCT_BOUNDS[0] <= pct <= _SIG_PCT_BOUNDS[1]):
        raise HTTPException(
            status_code=400,
            detail=f"significant_variance_percent must be within {_SIG_PCT_BOUNDS}",
        )
    if not (_SIG_AMOUNT_BOUNDS[0] <= amt <= _SIG_AMOUNT_BOUNDS[1]):
        raise HTTPException(
            status_code=400,
            detail=f"significant_variance_amount must be within {_SIG_AMOUNT_BOUNDS}",
        )
    return SignificanceThresholds(variance_percent=pct, variance_amount=amt)


def _engagement_clearly_trivial(engagement_id: Optional[int], user_id: int, db: Session) -> Optional[float]:
    """Sprint 917 (MP-15): the linked engagement's clearly-trivial threshold, if it has one.

    None when the run is not linked, the engagement is not the user's, or it has no
    materiality — the engine then uses 5% of the materiality supplied.
    """
    if engagement_id is None:
        return None
    from engagement_manager import EngagementManager

    mgr = EngagementManager(db)
    engagement = mgr.get_engagement(user_id, engagement_id)
    if engagement is None or not engagement.materiality_amount:
        return None
    trivial = mgr.compute_materiality(engagement).get("trivial_threshold", 0.0)
    return float(trivial) if trivial and trivial > 0 else None


class ComparePeriodAccountsRequest(BaseModel):
    """Request to compare two trial balance datasets at the account level."""

    prior_accounts: list[AccountEntry] = Field(..., description="Prior period account list")
    current_accounts: list[AccountEntry] = Field(..., description="Current period account list")
    prior_label: str = Field("Prior Period", min_length=1, max_length=100, description="Label for prior period")
    current_label: str = Field("Current Period", min_length=1, max_length=100, description="Label for current period")
    materiality_threshold: float = Field(0.0, ge=0, description="Materiality threshold in dollars")
    # RPT-02 configurable thresholds (2026-04-20).  Optional: when omitted,
    # engine defaults (10% / $10,000) apply.
    significant_variance_percent: Optional[float] = Field(
        None, ge=0, le=100, description="Override for significance variance percent (default 10%)"
    )
    significant_variance_amount: Optional[float] = Field(
        None, ge=0, description="Override for significance variance absolute $ (default $10,000)"
    )
    engagement_id: Optional[int] = Field(None, description="Optional engagement to link this run to")


class ThreeWayComparisonRequest(BaseModel):
    """Request to compare three trial balance datasets (prior + current + budget)."""

    prior_accounts: list[AccountEntry] = Field(..., description="Prior period account list")
    current_accounts: list[AccountEntry] = Field(..., description="Current period account list")
    budget_accounts: list[AccountEntry] = Field(..., description="Budget/forecast account list")
    prior_label: str = Field("Prior Year", min_length=1, max_length=100, description="Label for prior period")
    current_label: str = Field("Current Year", min_length=1, max_length=100, description="Label for current period")
    budget_label: str = Field("Budget", min_length=1, max_length=100, description="Label for budget/forecast")
    materiality_threshold: float = Field(0.0, ge=0, description="Materiality threshold in dollars")
    significant_variance_percent: Optional[float] = Field(
        None, ge=0, le=100, description="Override for significance variance percent (default 10%)"
    )
    significant_variance_amount: Optional[float] = Field(
        None, ge=0, description="Override for significance variance absolute $ (default $10,000)"
    )
    engagement_id: Optional[int] = Field(None, description="Optional engagement to link this run to")


class MovementExportRequest(MethodologyCarrier):
    """Request to export movement comparison as CSV."""

    prior_accounts: list[AccountEntry] = Field(..., description="Prior period account list")
    current_accounts: list[AccountEntry] = Field(..., description="Current period account list")
    budget_accounts: Optional[list[AccountEntry]] = Field(None, description="Optional budget account list")
    prior_label: str = Field("Prior Period", min_length=1, max_length=100, description="Label for prior period")
    current_label: str = Field("Current Period", min_length=1, max_length=100, description="Label for current period")
    budget_label: str = Field("Budget", min_length=1, max_length=100, description="Label for budget/forecast")
    materiality_threshold: float = Field(0.0, ge=0, description="Materiality threshold in dollars")
    significant_variance_percent: Optional[float] = Field(None, ge=0, le=100)
    significant_variance_amount: Optional[float] = Field(None, ge=0)
    # Sprint 917 (MP-15): the export applies the same de minimis floor as the screen.
    engagement_id: Optional[int] = Field(None, description="Optional engagement (its clearly-trivial threshold)")


@router.post("/audit/compare-periods", response_model=MovementSummaryResponse)
@limiter.limit(RATE_LIMIT_AUDIT)
def compare_period_trial_balances(
    request: Request,
    payload: ComparePeriodAccountsRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Compare two trial balance datasets at the account level."""
    # Sprint 678: multi-period is a paid tool — gate Free tier
    enforce_tool_access(current_user, "multi_period", db)
    log_secure_operation(
        "compare_period_trial_balances",
        f"User {current_user.id} comparing {len(payload.prior_accounts)} vs {len(payload.current_accounts)} accounts",
    )

    thresholds = _resolve_sig_thresholds(payload.significant_variance_percent, payload.significant_variance_amount)
    result = compare_trial_balances(
        prior_accounts=_engine_accounts(payload.prior_accounts),
        current_accounts=_engine_accounts(payload.current_accounts),
        prior_label=payload.prior_label,
        current_label=payload.current_label,
        materiality_threshold=payload.materiality_threshold,
        thresholds=thresholds,
        de_minimis=_engagement_clearly_trivial(payload.engagement_id, current_user.id, db),
        de_minimis_basis=DE_MINIMIS_BASIS_ENGAGEMENT,
    )

    result_dict = result.to_dict()
    flagged = extract_multi_period_accounts(result_dict)
    # Sprint 887 (OUT-20): material + significant movements are the run's flagged items.
    by_sig = result_dict.get("movements_by_significance") or {}
    tool_run_id = maybe_record_tool_run(
        db,
        payload.engagement_id,
        current_user.id,
        "multi_period",
        True,
        None,
        flagged,
        flag_count=int(by_sig.get("material", 0)) + int(by_sig.get("significant", 0)),
    )

    # Sprint 879b (DH-04): propose actuals for open ISA 520 expectations;
    # nothing is saved until the auditor captures them.
    if payload.engagement_id is not None:
        result_dict["proposed_actuals"] = propose_expectation_actuals(
            db,
            current_user.id,
            payload.engagement_id,
            extract_multi_period_measurements(result_dict),
            source="multi_period",
            tool_run_id=tool_run_id,
        )

    return result_dict


@router.post("/audit/compare-three-way", response_model=ThreeWayMovementSummaryResponse)
@limiter.limit(RATE_LIMIT_AUDIT)
def compare_three_way_trial_balances(
    request: Request,
    payload: ThreeWayComparisonRequest,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Compare three trial balance datasets: Prior vs Current vs Budget/Forecast."""
    enforce_tool_access(current_user, "multi_period", db)
    log_secure_operation(
        "compare_three_way_trial_balances",
        f"User {current_user.id} three-way: {len(payload.prior_accounts)} vs "
        f"{len(payload.current_accounts)} vs {len(payload.budget_accounts)} accounts",
    )

    thresholds = _resolve_sig_thresholds(payload.significant_variance_percent, payload.significant_variance_amount)
    result = compare_three_periods(
        prior_accounts=_engine_accounts(payload.prior_accounts),
        current_accounts=_engine_accounts(payload.current_accounts),
        budget_accounts=_engine_accounts(payload.budget_accounts),
        prior_label=payload.prior_label,
        current_label=payload.current_label,
        budget_label=payload.budget_label,
        materiality_threshold=payload.materiality_threshold,
        thresholds=thresholds,
        de_minimis=_engagement_clearly_trivial(payload.engagement_id, current_user.id, db),
        de_minimis_basis=DE_MINIMIS_BASIS_ENGAGEMENT,
    )

    result_dict = result.to_dict()
    flagged = extract_multi_period_accounts(result_dict)
    # Sprint 887 (OUT-20): material + significant movements are the run's flagged items.
    by_sig = result_dict.get("movements_by_significance") or {}
    tool_run_id = maybe_record_tool_run(
        db,
        payload.engagement_id,
        current_user.id,
        "multi_period",
        True,
        None,
        flagged,
        flag_count=int(by_sig.get("material", 0)) + int(by_sig.get("significant", 0)),
    )

    # Sprint 879b (DH-04): propose actuals for open ISA 520 expectations;
    # nothing is saved until the auditor captures them.
    if payload.engagement_id is not None:
        result_dict["proposed_actuals"] = propose_expectation_actuals(
            db,
            current_user.id,
            payload.engagement_id,
            extract_multi_period_measurements(result_dict),
            source="multi_period",
            tool_run_id=tool_run_id,
        )

    return result_dict


@router.post("/export/csv/movements", dependencies=[Depends(check_export_access)])
@limiter.limit(RATE_LIMIT_EXPORT)
def export_csv_movements(
    request: Request,
    payload: MovementExportRequest = ...,  # type: ignore[assignment]
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export movement comparison data as CSV."""
    log_secure_operation("csv_movements_export_start", f"User {current_user.id} exporting movements CSV")

    try:
        sent = payload.methodology.model_dump() if payload.methodology is not None else None
        has_budget = payload.budget_accounts is not None and len(payload.budget_accounts) > 0
        thresholds = _resolve_sig_thresholds(payload.significant_variance_percent, payload.significant_variance_amount)
        clearly_trivial = _engagement_clearly_trivial(payload.engagement_id, current_user.id, db)

        if has_budget:
            three_way = compare_three_periods(
                prior_accounts=_engine_accounts(payload.prior_accounts),
                current_accounts=_engine_accounts(payload.current_accounts),
                budget_accounts=_engine_accounts(payload.budget_accounts or []),
                prior_label=payload.prior_label,
                current_label=payload.current_label,
                budget_label=payload.budget_label,
                materiality_threshold=payload.materiality_threshold,
                thresholds=thresholds,
                de_minimis=clearly_trivial,
                de_minimis_basis=DE_MINIMIS_BASIS_ENGAGEMENT,
            )
            csv_content = export_movements_csv(
                three_way,  # type: ignore[arg-type]
                include_budget=True,
                budget_data=True,  # type: ignore[arg-type]
                methodology=record_for_rerun(sent, three_way.methodology),
            )
        else:
            two_way = compare_trial_balances(
                prior_accounts=_engine_accounts(payload.prior_accounts),
                current_accounts=_engine_accounts(payload.current_accounts),
                prior_label=payload.prior_label,
                current_label=payload.current_label,
                materiality_threshold=payload.materiality_threshold,
                thresholds=thresholds,
                de_minimis=clearly_trivial,
                de_minimis_basis=DE_MINIMIS_BASIS_ENGAGEMENT,
            )
            csv_content = export_movements_csv(two_way, methodology=record_for_rerun(sent, two_way.methodology))

        csv_bytes = csv_content.encode("utf-8-sig")

        timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        download_filename = f"Movement_Comparison_{timestamp}.csv"

        log_secure_operation("csv_movements_export_complete", f"CSV movements generated: {len(csv_bytes)} bytes")

        return csv_response(csv_bytes, download_filename)

    except (ValueError, KeyError, TypeError, UnicodeEncodeError) as e:
        logger.exception("Multi-period CSV movements export failed")
        raise HTTPException(status_code=500, detail=sanitize_error(e, "export", "csv_movements_export_error"))
