"""
Paciolus API — Audit Pipeline Routes (Trial Balance Analysis)
"""

import asyncio
import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import text
from sqlalchemy.orm import Session

from audit_engine import (
    DEFAULT_CHUNK_SIZE,
    audit_trial_balance_multi_sheet,
    audit_trial_balance_streaming,
)
from auth import require_verified_user
from database import get_db
from models import User
from security_utils import log_secure_operation
from shared.account_extractors import extract_tb_accounts
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.entitlement_checks import check_diagnostic_limit, enforce_format_access
from shared.error_messages import sanitize_error
from shared.exact_json import exact_numbers
from shared.helpers import (
    parse_json_list,
    parse_json_mapping,
)
from shared.materiality_resolver import resolve_materiality_basis
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.tb_post_processor import apply_currency_conversion, apply_section_density
from shared.tool_run_recorder import maybe_record_tool_run
from shared.upload_pipeline import (
    memory_cleanup,
    validate_upload_contents,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["audit"])


@router.post("/audit/trial-balance", response_model=TrialBalanceResponse)
@limiter.limit(RATE_LIMIT_AUDIT)
async def audit_trial_balance(
    request: Request,
    file: UploadFile = File(...),
    materiality_threshold: float = Form(default=0.0, ge=0.0),
    account_type_overrides: Optional[str] = Form(default=None),
    column_mapping: Optional[str] = Form(default=None),
    selected_sheets: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    # Sprint 886 (OUT-16): how the page set a positive threshold — "default",
    # "engagement" or "entered". Checked server-side; see resolve_materiality_basis.
    materiality_origin: Optional[Literal["default", "engagement", "entered"]] = Form(default=None),
    preflight_token: Optional[str] = Form(default=None),
    force_resubmit: bool = Form(default=False),
    current_user: User = Depends(check_diagnostic_limit),
    _verified: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> TrialBalanceResponse:
    """Analyze a trial balance file for balance validation using streaming processing."""

    # Check preflight cache — reuse file bytes from a prior preview/inspect call
    from shared.preflight_cache import preflight_cache

    # Sprint 840: one-time, owner-bound consumption.
    cached_entry = preflight_cache.take(preflight_token, current_user.id) if preflight_token else None

    # AUDIT-06 FIX 4: Dedup check — prevent rapid double-submissions

    # Read file bytes early for both dedup hash and analysis
    input_filename: str | None
    if cached_entry:
        raw_bytes = cached_entry.file_bytes
        input_filename = cached_entry.filename
    else:
        raw_bytes = await file.read()  # Sprint 892 (17A): read once; validated below without re-reading
        input_filename = file.filename

    # Sprint 678: tier-gate the upload by file format. Free tier is limited
    # to csv/xlsx/xls/tsv/txt; paid tiers accept ofx/qbo/iif/pdf/ods too.
    # Sprint 878 (AZ-04): checked against the input that is analysed - with a
    # preflight token that is the cached file, not the (placeholder) upload -
    # and against the caller's plan now, not the plan they had at preview.
    enforce_format_access(current_user, db, input_filename, file_bytes=raw_bytes)

    # Sprint 872: the key covers the request's settings as well as the bytes.
    # The TB page re-posts the same file when the auditor changes materiality,
    # confirms a column mapping or re-runs after account-type overrides; keyed
    # on bytes alone, every such re-run within 5 minutes answered 409. Only an
    # identical request is a duplicate. Same 16-hex digest, so the key's format
    # and length are unchanged.
    request_settings = json.dumps(
        [materiality_threshold, account_type_overrides, column_mapping, selected_sheets],
        separators=(",", ":"),
    ).encode()
    file_hash = hashlib.sha256(raw_bytes + b"\x00" + request_settings).hexdigest()[:16]
    dedup_key = f"{current_user.id}:{engagement_id or 0}:{file_hash}:trial_balance"
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=5)
    submitted_filename = file.filename or (cached_entry.filename if cached_entry else "(unknown)")

    # Sprint 671 Issue 15: When the client passes ``force_resubmit=true``
    # the dedup gate is bypassed entirely — the matched key is removed
    # before the insert so the gate cannot fire. The user-facing error
    # below also explicitly tells the client how to re-submit.
    if force_resubmit:
        db.execute(text("DELETE FROM upload_dedup WHERE dedup_key = :key"), {"key": dedup_key})
        db.commit()
        log_secure_operation(
            "audit_dedup_force_resubmit",
            f"User {current_user.id} bypassed dedup for {submitted_filename}",
        )

    # Attempt insert; on conflict check expiry
    result = db.execute(
        text(
            "INSERT INTO upload_dedup (dedup_key, created_at, expires_at) "
            "VALUES (:key, :now, :expires_at) "
            "ON CONFLICT (dedup_key) DO UPDATE "
            "SET created_at = :now, expires_at = :expires_at "
            "WHERE upload_dedup.expires_at < :now"
        ),
        {"key": dedup_key, "now": now, "expires_at": expires_at},
    )
    db.commit()

    if result.rowcount == 0:  # type: ignore[attr-defined]
        # Sprint 671 Issue 15: Name the matched filename and explicitly
        # tell the client how to override. The historic message ("please
        # wait for the current analysis to complete") was misleading —
        # it implied something was still in progress, which it usually
        # wasn't. The 5-minute expiry simply blocks rapid re-submission
        # of identical bytes. The override path is documented in the
        # error detail so a user inspecting the network response can act
        # on it without reading our docs.
        raise HTTPException(
            status_code=409,
            detail={
                "error": "duplicate_submission",
                "message": (
                    f"This file ('{submitted_filename}') matches a previous submission "
                    "within the last 5 minutes. The earlier upload is either still "
                    "processing or completed recently. To re-run the diagnostic on the "
                    "same file before the 5-minute window expires, re-submit with "
                    "force_resubmit=true."
                ),
                "filename": submitted_filename,
                "match_window_seconds": 300,
                "override": "force_resubmit=true",
            },
        )

    # Council 2026-12-15 C-08: the dedup row marks a request that ran. If this run
    # fails (400, 403, 500 or a busy-server 503), remove it, so retrying the same
    # request is not answered "you ran this file in the last 5 minutes".
    async def _run() -> dict[str, Any]:
        nonlocal materiality_threshold
        overrides_dict: Optional[dict[str, str]] = None
        if account_type_overrides:
            try:
                overrides_dict = json.loads(account_type_overrides)
                log_secure_operation("audit_overrides", f"Received {len(overrides_dict)} account type overrides")
            except json.JSONDecodeError:
                log_secure_operation("audit_overrides_error", "Invalid JSON in overrides, ignoring")

        column_mapping_dict = parse_json_mapping(column_mapping, "audit_column")
        selected_sheets_list = parse_json_list(
            selected_sheets, "audit_selected_sheets", field="selected_sheets", item_type=str
        )

        # Sprint 310: Resolve materiality from engagement cascade if not explicitly set
        # Sprint 886 (OUT-16): amount, purpose and real origin (was "manual" for any amount).
        materiality_basis = resolve_materiality_basis(
            materiality_threshold,
            engagement_id,
            current_user,
            db,
            claimed_origin=materiality_origin,
        )
        materiality_threshold = materiality_basis.amount
        materiality_source = materiality_basis.origin

        log_secure_operation(
            "audit_upload_streaming",
            f"Processing file: {file.filename} (threshold: ${materiality_threshold:,.2f}, source: {materiality_source}, chunk_size: {DEFAULT_CHUNK_SIZE})",
        )

        with memory_cleanup():
            try:
                if cached_entry:
                    # File bytes already validated during preview/inspect
                    file_bytes = cached_entry.file_bytes
                    filename = cached_entry.filename
                else:
                    file_bytes = await validate_upload_contents(file, raw_bytes)
                    filename = file.filename or ""

                def _analyze() -> dict[str, Any]:
                    if selected_sheets_list and len(selected_sheets_list) > 0:
                        result = audit_trial_balance_multi_sheet(
                            file_bytes=file_bytes,
                            filename=filename,
                            selected_sheets=selected_sheets_list,
                            materiality_threshold=materiality_threshold,
                            chunk_size=DEFAULT_CHUNK_SIZE,
                            account_type_overrides=overrides_dict,
                            column_mapping=column_mapping_dict,
                        )
                    else:
                        result = audit_trial_balance_streaming(
                            file_bytes=file_bytes,
                            filename=filename,
                            materiality_threshold=materiality_threshold,
                            chunk_size=DEFAULT_CHUNK_SIZE,
                            account_type_overrides=overrides_dict,
                            column_mapping=column_mapping_dict,
                        )

                    apply_section_density(result, materiality_threshold)

                    return result

                analysis_result: dict[str, Any] = await asyncio.to_thread(_analyze)

                # Sprint 258: Auto-convert if user has rate table in session
                apply_currency_conversion(analysis_result, current_user.id, db)

                # Sprint 310: Include materiality source in response
                analysis_result["materiality_source"] = materiality_source
                analysis_result["materiality_basis"] = materiality_basis.to_dict()

                # Sprint 884 (TQ-12): the lead-sheet grouping is a free-form dict in the
                # response model, where a Decimal would go out as a string; send its
                # amounts as exact JSON numbers instead.
                if analysis_result.get("lead_sheet_grouping") is not None:
                    analysis_result["lead_sheet_grouping"] = exact_numbers(analysis_result["lead_sheet_grouping"])

                flagged = extract_tb_accounts(analysis_result)
                tb_filename = file.filename or ""
                tb_record_count = analysis_result.get("record_count")
                tb_summary = {
                    "was_balanced": analysis_result.get("was_balanced"),
                    "anomaly_count": analysis_result.get("anomaly_count", 0),
                }
                maybe_record_tool_run(
                    db,
                    engagement_id,
                    current_user.id,
                    "trial_balance",
                    True,
                    None,
                    flagged,
                    tb_filename,
                    tb_record_count,
                    tb_summary,
                    consumes_upload=True,
                    # Sprint 887 (OUT-20): the analysis's flagged-account count.
                    flag_count=analysis_result.get("anomaly_count"),
                )

                return analysis_result

            except (ValueError, KeyError, TypeError) as e:
                # Sprint 713: these map to user-facing HTTP 400 (malformed upload),
                # so WARNING, not an ERROR event. Sprint 879 (DH-03): the message
                # quotes the upload, so only the type is logged.
                logger.warning("Trial balance analysis rejected [%s]", type(e).__name__)
                maybe_record_tool_run(db, engagement_id, current_user.id, "trial_balance", False)
                raise HTTPException(status_code=400, detail=sanitize_error(e, "upload", "audit_error"))

    try:
        return await _run()  # type: ignore[return-value]
    except Exception:
        _release_dedup_key(db, dedup_key, reserved_at=now)
        raise


def _release_dedup_key(db: Session, dedup_key: str, *, reserved_at: datetime) -> None:
    """Delete the dedup row of a run that failed. Never raises (the original error wins).

    Only the row this run wrote is removed: ``created_at`` must still be this run's
    timestamp. A ``force_resubmit=true`` request made while this run was going
    replaces the row, and that later run's reservation must stay.
    """
    try:
        db.rollback()
        db.execute(
            text("DELETE FROM upload_dedup WHERE dedup_key = :key AND created_at = :reserved_at"),
            {"key": dedup_key, "reserved_at": reserved_at},
        )
        db.commit()
    except Exception:  # noqa: BLE001
        logger.warning("Could not release the dedup key of a failed trial balance run")
