"""
Paciolus API — AR Aging Routes

Dual-file upload: TB (required) + optional AR sub-ledger.
Without a sub-ledger, the sub-ledger tests return skipped results; the test list
is declared in tools_registry.py.
"""

import asyncio
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from ar_aging_engine import ARAgingConfig, run_ar_aging
from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from security_utils import log_secure_operation
from shared.account_extractors import extract_ar_aging_accounts
from shared.engagement_lock import require_linkable_engagement
from shared.error_messages import sanitize_error
from shared.helpers import parse_json_mapping
from shared.metered_delivery import record_run_on_delivery
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.testing_response_schemas import ARAgingResponse
from shared.tool_run_recorder import record_failed_run
from shared.upload_pipeline import (
    memory_cleanup,
    parse_uploaded_file,
    read_upload,
)

router = APIRouter(tags=["ar_aging"])


@router.post("/audit/ar-aging", response_model=ARAgingResponse, dependencies=[Depends(require_linkable_engagement)])
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_ar_aging(
    request: Request,
    tb_file: UploadFile = File(...),
    subledger_file: Optional[UploadFile] = File(default=None),
    tb_column_mapping: Optional[str] = Form(default=None),
    sl_column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    as_of_date: Optional[str] = Form(default=None),
    prior_period_dso: Optional[float] = Form(default=None),
    days_in_period: Optional[int] = Form(default=None),
    beginning_ar_balance: Optional[float] = Form(default=None),
    collections_total: Optional[float] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> dict[str, Any]:
    """Run AR aging analysis on trial balance + optional sub-ledger.

    ISA 540: Auditing Accounting Estimates (allowance for doubtful accounts).
    ISA 500: Audit Evidence.
    """
    # The tier/quota gate and the run recording run in the thread
    # pool, each in a session of its own (``database.get_session_scope``).
    from shared.entitlement_checks import check_upload_limit
    from shared.testing_route import enforce_tool_access

    user_id = current_user.id

    def _gate() -> None:
        with session_scope() as db:
            enforce_tool_access(current_user, "ar_aging", db)
            # Count AR-aging uploads toward the monthly quota.
            check_upload_limit(current_user, db)

    await asyncio.to_thread(_gate)

    tb_mapping_dict = parse_json_mapping(tb_column_mapping, "ar_aging_tb", field="tb_column_mapping")
    sl_mapping_dict = parse_json_mapping(sl_column_mapping, "ar_aging_sl", field="sl_column_mapping")

    # Aging requires a deterministic reference date when sub-ledger detail is provided, otherwise bucket
    # assignments depend on the server clock and are not reproducible. TB-only analyses (4 tests) do not use
    # aging days, so they do not need one.
    if subledger_file is not None and subledger_file.filename and not as_of_date:
        raise HTTPException(
            status_code=400,
            detail=(
                "AR aging requires an explicit as_of_date when a sub-ledger file is "
                "provided.  Supply as_of_date in YYYY-MM-DD, MM/DD/YYYY, or DD/MM/YYYY "
                "format."
            ),
        )

    log_secure_operation(
        "ar_aging_upload", f"Processing AR aging: tb={tb_file.filename}, subledger={'yes' if subledger_file else 'no'}"
    )

    with memory_cleanup():
        try:
            # Read file bytes (async I/O)
            tb_bytes = await read_upload(tb_file, current_user, session_scope)
            tb_filename = tb_file.filename or ""

            sl_bytes: Optional[bytes] = None
            sl_filename: Optional[str] = None
            if subledger_file and subledger_file.filename:
                sl_bytes = await read_upload(subledger_file, current_user, session_scope)
                sl_filename = subledger_file.filename or ""

            # Build config from form params
            config = ARAgingConfig(
                prior_period_dso=prior_period_dso,
                days_in_period=days_in_period or 365,
                beginning_ar_balance=beginning_ar_balance,
                collections_total=collections_total,
                as_of_date=as_of_date,
            )

            def _analyze() -> Any:
                tb_columns, tb_rows = parse_uploaded_file(tb_bytes, tb_filename, tool="ar_aging", dr_cr_marks=True)

                sl_columns_local: Optional[list[str]] = None
                sl_rows_local: Optional[list[dict]] = None
                if sl_bytes is not None:
                    sl_columns_local, sl_rows_local = parse_uploaded_file(sl_bytes, sl_filename or "", tool="ar_aging")

                result = run_ar_aging(
                    tb_rows=tb_rows,
                    tb_columns=tb_columns,
                    sl_rows=sl_rows_local,
                    sl_columns=sl_columns_local,
                    config=config,
                    tb_column_mapping=tb_mapping_dict,
                    sl_column_mapping=sl_mapping_dict,
                )

                result_dict = result.to_dict()
                score = (
                    result.composite_score.score
                    if hasattr(result, "composite_score") and result.composite_score
                    else None
                )
                flagged = extract_ar_aging_accounts(result_dict)
                # Recorded when the response is sent (shared/metered_delivery.py).
                record_run_on_delivery(
                    session_scope,
                    engagement_id,
                    user_id,
                    "ar_aging",
                    score,
                    flagged,
                    # Distinct items the run flagged.
                    flag_count=(result_dict.get("composite_score") or {}).get("total_flagged"),
                )
                return result_dict

            return await asyncio.to_thread(_analyze)  # type: ignore[no-any-return]

        except (ValueError, KeyError, TypeError) as e:
            logger.exception("AR aging analysis failed")
            await asyncio.to_thread(record_failed_run, session_scope, engagement_id, user_id, "ar_aging")
            raise HTTPException(status_code=400, detail=sanitize_error(e, "analysis", "ar_aging_error"))
