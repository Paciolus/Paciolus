"""
Shared single-file testing route factory.

Encapsulates the boilerplate shared by 6 single-file testing endpoints:
  validate_file_size → parse_uploaded_file → run_engine → cleanup →
  score extraction → record_run_on_delivery → to_dict

Used by: AP, Payroll, JE (main), Revenue, Fixed Asset, Inventory routes.
NOT used by: Three-Way Match (3-file), AR Aging (dual-file + config).

Also ``run_json_tool`` (Sprint 819 item 6): the enforce -> quota -> run ->
record sequence the six promoted JSON-body tools (SoD, intercompany, W-2,
Form 1099, book-to-tax, cash-flow projector) each repeated.
"""

import asyncio
import logging
from collections.abc import Callable
from typing import Any, Optional, TypeVar

logger = logging.getLogger(__name__)

from fastapi import BackgroundTasks, HTTPException, Response, UploadFile
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from database import SessionScope
from models import User, UserTier
from security_utils import log_secure_operation
from shared.entitlement_checks import check_upload_limit, get_effective_entitlements
from shared.error_messages import sanitize_error
from shared.helpers import parse_json_mapping
from shared.json_response_builder import prebuilt_json_response
from shared.metered_delivery import record_run_on_delivery, session_factory_for
from shared.tool_run_recorder import maybe_record_tool_run
from shared.upload_pipeline import (
    memory_cleanup,
    parse_uploaded_file,
    validate_file_size,
)


def enforce_tool_access(current_user: User, tool_name: str, db: object = None) -> None:
    """Check entitlement for tool access. Raises HTTPException(403) in hard mode.

    Shared by the factory function and individual non-factory routes.
    AUDIT-06 FIX 2: subscription-status-aware when db is provided.
    """
    if db is not None:
        entitlements = get_effective_entitlements(current_user, db)
    else:
        from shared.entitlements import get_entitlements

        entitlements = get_entitlements(UserTier(current_user.tier.value))
    if entitlements.tools_allowed and tool_name not in entitlements.tools_allowed:
        from config import ENTITLEMENT_ENFORCEMENT

        if ENTITLEMENT_ENFORCEMENT == "hard":
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "TIER_LIMIT_EXCEEDED",
                    "message": f"Tool '{tool_name}' is not available on your current plan.",
                    "resource": "tool_access",
                    "current_tier": current_user.tier.value,
                    "upgrade_url": "/pricing",
                },
            )
        else:
            logger.warning(
                "SOFT entitlement block: tool=%s, user=%d, tier=%s", tool_name, current_user.id, current_user.tier.value
            )


_R = TypeVar("_R")

# What a promoted tool maps to a sanitized 400 when its engine fails unexpectedly.
_JSON_TOOL_UNEXPECTED_ERRORS: tuple[type[Exception], ...] = (ValueError, ValidationError, ArithmeticError)


def run_json_tool(
    *,
    db: Session,
    current_user: User,
    tool_name: str,
    engagement_id: Optional[int],
    compute: Callable[[], _R],
    input_errors: tuple[type[Exception], ...] = (),
    unexpected_errors: tuple[type[Exception], ...] = _JSON_TOOL_UNEXPECTED_ERRORS,
    error_key: str = "",
    route_logger: Optional[logging.Logger] = None,
    failure_log: str = "",
    reraise_errors: tuple[type[Exception], ...] = (),
) -> _R:
    """Gate, run and record one JSON-body tool run (Sprint 819 item 6).

    1. ``enforce_tool_access`` then ``check_upload_limit`` (tier + quota).
    2. ``compute()`` — builds the engine config from the request and runs it.
    3. On failure, a FAILED ToolRun is recorded against ``engagement_id`` and:
       - ``input_errors`` (the engine's own input-error type) -> 400, ``str(e)``;
       - ``unexpected_errors`` -> logged with ``failure_log`` on ``route_logger``,
         then 400 with ``sanitize_error(e, "audit", error_key)``;
       - ``reraise_errors`` -> re-raised unchanged (SoD: its 400 comes from
         request validation, and KeyError/TypeError propagate as before).
       Anything else — including the ``HTTPException`` a request-decimal parse
       raises — propagates without recording, as it always has.
    4. On success, a COMPLETED ToolRun is recorded as the response starts, before the
       browser receives it (PR #183 review: a background task runs after the body is
       sent, so the Sprint 791 hooks' immediate refresh missed the row). Sprint 1044: it is
       queued with ``record_run_on_delivery``, so a run whose response fails or whose client
       has gone records nothing.
       ``composite_score`` and ``flagged_accounts`` are None by design: none of
       these engines produces a composite score, and their findings are not
       GL-account-level, so ``shared/account_extractors.py`` has no extractor.

    Each ``except`` is checked in the order above, so an engine input error that
    subclasses ``ValueError`` still gets its own message.
    """
    enforce_tool_access(current_user, tool_name, db)
    check_upload_limit(current_user, db)

    try:
        result = compute()
    except input_errors as e:
        maybe_record_tool_run(db, engagement_id, current_user.id, tool_name, False)
        raise HTTPException(status_code=400, detail=str(e))
    except unexpected_errors as e:
        (route_logger or logger).exception(failure_log)
        maybe_record_tool_run(db, engagement_id, current_user.id, tool_name, False)
        raise HTTPException(status_code=400, detail=sanitize_error(e, "audit", error_key))
    except reraise_errors:
        maybe_record_tool_run(db, engagement_id, current_user.id, tool_name, False)
        raise

    record_run_on_delivery(session_factory_for(db), engagement_id, current_user.id, tool_name)
    return result


async def run_single_file_testing(
    *,
    file: UploadFile,
    column_mapping: Optional[str],
    engagement_id: Optional[int],
    current_user: User,
    session_scope: SessionScope,
    background_tasks: BackgroundTasks,
    tool_name: str,
    mapping_key: str,
    log_label: str,
    error_key: str,
    run_engine: Callable,
    response_model: type[BaseModel],
    extract_accounts: Optional[Callable[[dict], list[str]]] = None,
    result_extras: Optional[dict[str, Any]] = None,
) -> Response:
    """Run a single-file testing endpoint with standard boilerplate.

    Sprint 890 (15E step 4): only reading the upload awaits on the event loop. The tier and quota
    checks, the parse + engine + ``to_dict()`` serialization, and the run recording are explicit
    synchronous units run through the thread pool, each with a session it opens and closes.

    Args:
        file: Uploaded CSV/Excel file.
        column_mapping: Optional JSON string of column overrides.
        engagement_id: Optional engagement to record tool run against.
        current_user: Authenticated user.
        session_scope: Factory for a session per synchronous unit (``database.get_session_scope``).
        background_tasks: FastAPI BackgroundTasks for deferred work.
        tool_name: Tool identifier for tool run recording.
        mapping_key: Key for parse_json_mapping context.
        log_label: Label for secure operation log (e.g. "AP", "Payroll").
        error_key: Key for error sanitization context.
        run_engine: Callback(rows, column_names, column_mapping_dict, filename) -> result.
        response_model: The route's response model. Sprint 1009: the response is validated and
            encoded against it in the worker thread (``prebuilt_json_response``), not on the loop.
        extract_accounts: Optional callback to extract flagged account names from result dict.
        result_extras: Optional fields merged into the returned result (Sprint 836:
            ``settings_applied`` / ``settings_ignored``).
    """
    user_id = current_user.id

    def _gate() -> None:
        # Sprint 367: tool access; Sprint 678: every testing-tool upload counts against the quota.
        with session_scope() as db:
            enforce_tool_access(current_user, tool_name, db)
            check_upload_limit(current_user, db)

    await asyncio.to_thread(_gate)

    column_mapping_dict = parse_json_mapping(column_mapping, mapping_key)

    log_secure_operation(f"{mapping_key}_upload", f"Processing {log_label} file: {file.filename}")

    def _record_failure() -> None:
        with session_scope() as db:
            maybe_record_tool_run(db, engagement_id, user_id, tool_name, False)

    with memory_cleanup():
        try:
            file_bytes = await validate_file_size(file)
            filename = file.filename or ""

            def _process_and_record() -> dict:
                column_names, rows = parse_uploaded_file(file_bytes, filename, tool=tool_name)
                result = run_engine(rows, column_names, column_mapping_dict, filename)
                # Sprint 1009: the parsed rows, then the engine's objects, are released before
                # the response is built.
                del rows, column_names
                result_dict: dict[str, Any] = result.to_dict()
                score = (
                    result.composite_score.score
                    if hasattr(result, "composite_score") and result.composite_score
                    else None
                )
                del result
                flagged = extract_accounts(result_dict) if extract_accounts else None
                # Sprint 1044: recorded when the response is sent, not here (shared/metered_delivery.py).
                record_run_on_delivery(
                    session_scope,
                    engagement_id,
                    user_id,
                    tool_name,
                    score,
                    flagged,
                    filename,
                    result_dict.get("record_count"),
                    # Sprint 887 (OUT-20): distinct items the run flagged.
                    flag_count=(result_dict.get("composite_score") or {}).get("total_flagged"),
                )
                if result_extras:
                    result_dict.update(result_extras)
                return result_dict

            return await asyncio.to_thread(prebuilt_json_response, response_model, _process_and_record)

        except (ValueError, KeyError, TypeError, ArithmeticError) as e:
            # Sprint 814: the Sprint 713 treatment, which only ever reached
            # file_tool_scaffold. ArithmeticError covers decimal.InvalidOperation
            # from a malformed amount cell — a user-facing 400, so WARNING, not
            # a Sentry-paging ERROR.
            logger.warning("%s rejected [%s]", tool_name, type(e).__name__)  # Sprint 840 (S6): type only
            await asyncio.to_thread(_record_failure)
            raise HTTPException(status_code=400, detail=sanitize_error(e, "analysis", error_key))
