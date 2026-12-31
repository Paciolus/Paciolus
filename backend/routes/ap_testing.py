"""
Paciolus API — AP Testing Routes
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, Response, UploadFile

from ap_testing_engine import run_ap_testing
from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from shared.account_extractors import extract_ap_accounts
from shared.engagement_lock import require_linkable_engagement
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.saved_testing_config import AP_SPEC, load_saved_testing_config
from shared.testing_response_schemas import APTestingResponse
from shared.testing_route import run_single_file_testing

router = APIRouter(tags=["ap_testing"])


@router.post(
    "/audit/ap-payments", response_model=APTestingResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_ap_payments(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> Response:
    """Run automated AP payment testing on an accounts payable extract."""
    # The user's saved thresholds, reported back on the result.
    saved = load_saved_testing_config(current_user, AP_SPEC)
    return await run_single_file_testing(
        file=file,
        column_mapping=column_mapping,
        engagement_id=engagement_id,
        current_user=current_user,
        session_scope=session_scope,
        background_tasks=background_tasks,
        tool_name="ap_testing",
        mapping_key="ap_testing",
        log_label="AP",
        error_key="ap_testing_error",
        response_model=APTestingResponse,
        run_engine=lambda rows, cols, mapping, fn: run_ap_testing(
            rows=rows,
            column_names=cols,
            config=saved.config,
            column_mapping=mapping,
        ),
        extract_accounts=extract_ap_accounts,
        result_extras=saved.result_fields(),
    )
