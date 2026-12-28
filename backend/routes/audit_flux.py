"""
Paciolus API — Audit Flux Routes (Period-over-Period Analysis)
"""

import asyncio
import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from security_utils import log_secure_operation
from services.audit.flux_service import run_flux_analysis
from shared.account_extractors import extract_flux_accounts
from shared.diagnostic_response_schemas import FluxAnalysisResponse
from shared.entitlement_checks import check_upload_limit, enforce_format_access
from shared.error_messages import sanitize_error
from shared.expectation_evaluation import (
    extract_flux_measurements,
    propose_expectation_actuals,
)
from shared.materiality_resolver import resolve_materiality
from shared.metered_delivery import consume_upload_on_delivery
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.testing_route import enforce_tool_access
from shared.tool_run_recorder import maybe_record_tool_run, record_failed_run
from shared.upload_pipeline import (
    memory_cleanup,
    validate_file_size,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["audit"])


@router.post("/audit/flux", response_model=FluxAnalysisResponse)
@limiter.limit(RATE_LIMIT_AUDIT)
async def flux_analysis(
    request: Request,
    current_file: UploadFile = File(...),
    prior_file: UploadFile = File(...),
    materiality: float = Form(0.0),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> dict[str, Any]:
    """Perform a Flux (Period-over-Period) Analysis."""
    # Sprint 986 (council C-04): the gates + materiality lookup, the run recording with the
    # expectation proposals, and the failure recording run in the thread pool, each in a session
    # of its own (``database.get_session_scope``).
    user_id = current_user.id

    def _gate_and_resolve() -> tuple[float, str]:
        with session_scope() as db:
            # Sprint 814: flux is the one Free-tier upload route that ran none of the
            # gates. Free may use the tool, but within its monthly quota and its
            # formats — without these a Free user could analyse PDF/OFX/QBO here.
            enforce_tool_access(current_user, "flux_analysis", db)
            check_upload_limit(current_user, db)
            enforce_format_access(current_user, db, current_file.filename)
            enforce_format_access(current_user, db, prior_file.filename)

            # Sprint 310: Resolve materiality from engagement cascade if not explicitly set
            return resolve_materiality(
                materiality,
                engagement_id,
                user_id,
                db,
            )

    materiality, _flux_mat_source = await asyncio.to_thread(_gate_and_resolve)
    log_secure_operation("flux_start", f"Starting Flux Analysis for user {current_user.id}")

    with memory_cleanup():
        try:
            content_curr = await validate_file_size(current_file)
            content_prior = await validate_file_size(prior_file)
            curr_filename = current_file.filename or ""
            prior_filename = prior_file.filename or ""

            flux_result, recon_result = await asyncio.to_thread(
                run_flux_analysis,
                content_curr,
                curr_filename,
                content_prior,
                prior_filename,
                materiality,
            )

            log_secure_operation("flux_complete", f"Flux analysis complete: {len(flux_result.items)} items")

            flux_dict = flux_result.to_dict()
            flagged = extract_flux_accounts({"items": flux_dict.get("items", [])})

            # Sprint 1044: the upload is counted when the response is sent (shared/metered_delivery.py).
            # The tool run itself is still written here: each proposed actual's capture token names it,
            # so it must exist before the response is built. A cancelled flux run therefore leaves its
            # workpaper-trail row but costs no upload.
            consume_upload_on_delivery(session_scope, user_id, "flux_analysis")

            def _record_and_propose() -> list[dict[str, Any]]:
                with session_scope() as db:
                    tool_run_id = maybe_record_tool_run(
                        db,
                        engagement_id,
                        user_id,
                        "flux_analysis",
                        True,
                        None,
                        flagged,
                    )

                    # Sprint 879b (DH-04): propose actuals for open ISA 520
                    # expectations; nothing is saved until the auditor captures them.
                    if engagement_id is None:
                        return []
                    return propose_expectation_actuals(
                        db,
                        user_id,
                        engagement_id,
                        extract_flux_measurements(flux_dict),
                        source="flux_analysis",
                        tool_run_id=tool_run_id,
                    )

            proposed_actuals = await asyncio.to_thread(_record_and_propose)

            return {
                "flux": flux_dict,
                "recon": recon_result.to_dict(),
                "proposed_actuals": proposed_actuals,
            }

        except (ValueError, KeyError, TypeError) as e:
            logger.exception("Flux analysis failed")
            await asyncio.to_thread(record_failed_run, session_scope, engagement_id, user_id, "flux_analysis")
            raise HTTPException(status_code=500, detail=sanitize_error(e, "analysis", "flux_error"))
