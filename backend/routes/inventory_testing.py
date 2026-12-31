"""
Paciolus API — Inventory Testing Routes
"""

import asyncio
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, Response, UploadFile

from auth import require_verified_user
from database import SessionScope, call_in_session, get_session_scope
from inventory_testing_engine import InventoryTestingConfig, run_inventory_testing
from models import User
from shared.engagement_lock import require_linkable_engagement
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.reference_date import resolve_reference_date
from shared.testing_response_schemas import InvTestingResponse
from shared.testing_route import run_single_file_testing

router = APIRouter(tags=["inventory_testing"])


@router.post(
    "/audit/inventory-testing", response_model=InvTestingResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_inventory(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    as_of_date: Optional[str] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> Response:
    """Run automated inventory register testing.

    IAS 2/ASC 330: Inventory assertions.
    ISA 540: Auditing accounting estimates (NRV indicators).
    """
    # Measure elapsed time to period end, not to the processing date.
    reference_date, reference_date_source = await asyncio.to_thread(
        call_in_session, session_scope, resolve_reference_date, as_of_date, engagement_id, current_user.id
    )
    config = InventoryTestingConfig(reference_date=reference_date, reference_date_source=reference_date_source)

    return await run_single_file_testing(
        file=file,
        column_mapping=column_mapping,
        engagement_id=engagement_id,
        current_user=current_user,
        session_scope=session_scope,
        background_tasks=background_tasks,
        tool_name="inventory_testing",
        mapping_key="inventory_testing",
        log_label="inventory",
        error_key="inventory_testing_error",
        response_model=InvTestingResponse,
        run_engine=lambda rows, cols, mapping, fn: run_inventory_testing(
            rows=rows,
            column_names=cols,
            config=config,
            column_mapping=mapping,
        ),
    )
