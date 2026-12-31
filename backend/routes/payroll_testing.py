"""
Paciolus API — Payroll Testing Routes
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, Response, UploadFile

from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from payroll_testing_engine import run_payroll_testing
from shared.engagement_lock import require_linkable_engagement
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.saved_testing_config import PAYROLL_SPEC, load_saved_testing_config
from shared.testing_response_schemas import PayrollTestingResponse
from shared.testing_route import run_single_file_testing

router = APIRouter(tags=["payroll_testing"])


@router.post(
    "/audit/payroll-testing", response_model=PayrollTestingResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_payroll_testing(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> Response:
    """Run automated payroll & employee testing on a payroll register."""
    # The user's saved thresholds, reported back on the result.
    saved = load_saved_testing_config(current_user, PAYROLL_SPEC)
    return await run_single_file_testing(
        file=file,
        column_mapping=column_mapping,
        engagement_id=engagement_id,
        current_user=current_user,
        session_scope=session_scope,
        background_tasks=background_tasks,
        tool_name="payroll_testing",
        mapping_key="payroll_testing",
        log_label="payroll",
        error_key="payroll_testing_error",
        response_model=PayrollTestingResponse,
        run_engine=lambda rows, cols, mapping, fn: run_payroll_testing(
            headers=cols,
            rows=rows,
            config=saved.config,
            column_mapping=mapping,
            filename=fn,
        ),
        result_extras=saved.result_fields(),
    )
