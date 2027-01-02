"""
Paciolus API — Audit Diagnostic Routes (Preflight, Population, Expense, Accrual)
"""

import asyncio
import logging
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile

from auth import require_verified_user
from database import SessionScope, call_in_session, get_session_scope
from models import User
from security_utils import log_secure_operation
from services.audit.file_tool_scaffold import execute_file_tool
from shared.diagnostic_response_schemas import (
    AccrualCompletenessReportFileResponse,
    ExpenseCategoryReportFileResponse,
    PopulationProfileFileResponse,
    PreFlightReportResponse,
)
from shared.engagement_lock import require_linkable_engagement
from shared.file_reading import trial_balance_notes
from shared.materiality_resolver import resolve_materiality
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.row_limits import TRIAL_BALANCE
from shared.upload_pipeline import parse_uploaded_file

logger = logging.getLogger(__name__)

router = APIRouter(tags=["audit"])


@router.post(
    "/audit/preflight", response_model=PreFlightReportResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def preflight_check(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> PreFlightReportResponse:
    """Run a lightweight data quality pre-flight assessment on a trial balance file."""
    log_secure_operation("preflight_upload", f"Pre-flight check for file: {file.filename}")

    def _analyze(file_bytes: bytes, filename: str) -> dict[str, Any]:
        from preflight_engine import run_preflight
        from shared.intake_utils import count_raw_data_rows

        column_names, rows = parse_uploaded_file(file_bytes, filename, tool=TRIAL_BALANCE)
        # Pass raw data-row count so the PreFlight intake summary
        # can reconcile submitted vs accepted and surface any rows silently
        # consumed by pandas header inference on header-less files.
        raw_count = count_raw_data_rows(file_bytes, filename)
        report = run_preflight(column_names, rows, filename, rows_submitted=raw_count)
        result = report.to_dict()
        del column_names, rows
        return result

    return await execute_file_tool(  # type: ignore[return-value]
        file,
        "preflight",
        _analyze,
        background_tasks,
        session_scope,
        engagement_id,
        current_user,
        "preflight_error",
        composite_score_key="readiness_score",
    )


@router.post(
    "/audit/population-profile",
    response_model=PopulationProfileFileResponse,
    dependencies=[Depends(require_linkable_engagement)],
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def population_profile_check(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> PopulationProfileFileResponse:
    """Compute population profile statistics for a trial balance file."""
    log_secure_operation("population_profile_upload", f"Population profile for file: {file.filename}")

    def _analyze(file_bytes: bytes, filename: str) -> dict[str, Any]:
        from population_profile_engine import run_population_profile

        column_names, rows = parse_uploaded_file(file_bytes, filename, tool=TRIAL_BALANCE)
        report = run_population_profile(column_names, rows, filename)
        result = report.to_dict()
        result["reading_notes"] = trial_balance_notes(column_names, rows)
        del column_names, rows
        return result

    return await execute_file_tool(  # type: ignore[return-value]
        file,
        "population_profile",
        _analyze,
        background_tasks,
        session_scope,
        engagement_id,
        current_user,
        "population_profile_error",
    )


# --- Expense Category Analytical Procedures ---


@router.post(
    "/audit/expense-category-analytics",
    response_model=ExpenseCategoryReportFileResponse,
    dependencies=[Depends(require_linkable_engagement)],
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def expense_category_analytics(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    materiality_threshold: float = Form(default=0.0),
    prior_cogs: Optional[float] = Form(default=None),
    prior_opex: Optional[float] = Form(default=None),
    prior_total_expenses: Optional[float] = Form(default=None),
    prior_revenue: Optional[float] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> ExpenseCategoryReportFileResponse:
    """Compute expense category analytical procedures for a trial balance file."""
    # Resolve materiality from engagement cascade if not explicitly set
    materiality_threshold, _exp_mat_source = await asyncio.to_thread(
        call_in_session, session_scope, resolve_materiality, materiality_threshold, engagement_id, current_user.id
    )
    log_secure_operation("expense_category_upload", f"Expense category analytics for file: {file.filename}")

    def _analyze(file_bytes: bytes, filename: str) -> dict[str, Any]:
        from expense_category_engine import run_expense_category_analytics

        column_names, rows = parse_uploaded_file(file_bytes, filename, tool=TRIAL_BALANCE)
        report = run_expense_category_analytics(
            column_names,
            rows,
            filename,
            materiality_threshold=materiality_threshold,
            prior_cogs=prior_cogs,
            prior_opex=prior_opex,
            prior_total_expenses=prior_total_expenses,
            prior_revenue=prior_revenue,
        )
        result = report.to_dict()
        result["reading_notes"] = trial_balance_notes(column_names, rows)
        del column_names, rows
        return result

    return await execute_file_tool(  # type: ignore[return-value]
        file,
        "expense_category",
        _analyze,
        background_tasks,
        session_scope,
        engagement_id,
        current_user,
        "expense_category_error",
    )


# --- Accrual Completeness Estimator ---


@router.post(
    "/audit/accrual-completeness",
    response_model=AccrualCompletenessReportFileResponse,
    dependencies=[Depends(require_linkable_engagement)],
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def accrual_completeness_check(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    prior_operating_expenses: Optional[float] = Form(default=None),
    # None = the Paciolus default; the memo says which.
    threshold_pct: Optional[float] = Form(default=None, ge=0),
    total_revenue: Optional[float] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> AccrualCompletenessReportFileResponse:
    """Compute accrual completeness estimator for a trial balance file."""
    log_secure_operation("accrual_completeness_upload", f"Accrual completeness check for file: {file.filename}")

    def _analyze(file_bytes: bytes, filename: str) -> dict[str, Any]:
        from accrual_completeness_engine import DEFAULT_THRESHOLD_PCT, run_accrual_completeness

        column_names, rows = parse_uploaded_file(file_bytes, filename, tool=TRIAL_BALANCE)
        report = run_accrual_completeness(
            column_names,
            rows,
            filename,
            prior_operating_expenses=prior_operating_expenses,
            threshold_pct=DEFAULT_THRESHOLD_PCT if threshold_pct is None else threshold_pct,
            total_revenue=total_revenue,
            threshold_source="default" if threshold_pct is None else "entered",
        )
        result = report.to_dict()
        result["reading_notes"] = trial_balance_notes(column_names, rows)
        del column_names, rows
        return result

    return await execute_file_tool(  # type: ignore[return-value]
        file,
        "accrual_completeness",
        _analyze,
        background_tasks,
        session_scope,
        engagement_id,
        current_user,
        "accrual_completeness_error",
    )
