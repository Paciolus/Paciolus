"""
Paciolus API — Revenue Testing Routes
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, Response, UploadFile

from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from revenue_testing_engine import RevenueTestingConfig, run_revenue_testing
from shared.account_extractors import extract_revenue_accounts
from shared.engagement_lock import require_linkable_engagement
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.testing_response_schemas import RevenueTestingResponse
from shared.testing_route import run_single_file_testing

router = APIRouter(tags=["revenue_testing"])


@router.post(
    "/audit/revenue-testing", response_model=RevenueTestingResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_revenue(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    prior_period_total: Optional[float] = Form(default=None),
    period_start: Optional[str] = Form(default=None),
    period_end: Optional[str] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> Response:
    """Run automated revenue recognition testing on a revenue GL extract.

    ISA 240: Presumed fraud risk in revenue recognition.
    """
    config = RevenueTestingConfig(
        prior_period_total=prior_period_total,
        period_start=period_start,
        period_end=period_end,
    )

    return await run_single_file_testing(
        file=file,
        column_mapping=column_mapping,
        engagement_id=engagement_id,
        current_user=current_user,
        session_scope=session_scope,
        background_tasks=background_tasks,
        tool_name="revenue_testing",
        mapping_key="revenue_testing",
        log_label="revenue",
        error_key="revenue_testing_error",
        response_model=RevenueTestingResponse,
        run_engine=lambda rows, cols, mapping, fn: run_revenue_testing(
            rows=rows,
            column_names=cols,
            config=config,
            column_mapping=mapping,
        ),
        extract_accounts=extract_revenue_accounts,
    )
