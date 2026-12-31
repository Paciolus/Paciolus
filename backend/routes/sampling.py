"""
Paciolus API — Statistical Sampling Routes

Two-phase workflow:
  POST /audit/sampling/design — Upload population, configure params, get selected sample
  POST /audit/sampling/evaluate — Upload completed sample, get projected misstatement + Pass/Fail
"""

import asyncio
import logging
import math
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from auth import require_verified_user
from database import SessionScope, get_session_scope
from models import User
from sampling_engine import InsufficientPopulationResult, SamplingConfig, design_sample, evaluate_sample
from shared.engagement_lock import require_linkable_engagement
from shared.error_messages import sanitize_error
from shared.helpers import parse_json_mapping
from shared.metered_delivery import record_run_on_delivery
from shared.monetary import quantize_monetary
from shared.rate_limits import RATE_LIMIT_AUDIT, limiter
from shared.testing_response_schemas import SamplingDesignResponse, SamplingEvaluationResponse
from shared.tool_run_recorder import maybe_record_tool_run
from shared.upload_pipeline import (
    memory_cleanup,
    read_upload,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["sampling"])


def _money(value: float) -> float:
    """An amount in the response: half-up to the cent.

    round() was half-to-even on an exact binary tie (2.125 -> 2.12); the
    workpaper rule is half-up (2.13). The engine computes from unrounded values.
    """
    return float(quantize_monetary(value))


def _run_design(
    file_bytes: bytes,
    filename: str,
    method: str,
    confidence_level: float,
    tolerable_misstatement: float,
    expected_misstatement: float,
    stratification_threshold: Optional[float],
    sample_size_override: Optional[int],
    column_mapping: Optional[dict[str, str]],
) -> dict:
    """CPU-bound: parse population, calculate, and select sample."""
    config = SamplingConfig(
        method=method,
        confidence_level=confidence_level,
        tolerable_misstatement=tolerable_misstatement,
        expected_misstatement=expected_misstatement,
        stratification_threshold=stratification_threshold,
        sample_size_override=sample_size_override,
    )

    result = design_sample(
        file_bytes=file_bytes,
        filename=filename,
        config=config,
        column_mapping=column_mapping,
    )

    # Handle insufficient population
    if isinstance(result, InsufficientPopulationResult):
        return {
            "status": result.status,
            "non_zero_count": result.non_zero_count,
            "minimum_required": result.minimum_required,
            "total_row_count": result.total_row_count,
            "message": result.message,
            "reading_notes": result.reading_notes,
        }

    # Convert to dict for JSON serialization
    selected_items = []
    for sel in result.selected_items:
        selected_items.append(
            {
                "row_index": sel.item.row_index,
                "item_id": sel.item.item_id,
                "description": sel.item.description[:200],
                "recorded_amount": _money(sel.item.recorded_amount),
                "stratum": sel.item.stratum,
                "selection_method": sel.selection_method,
                "interval_position": (_money(sel.interval_position) if sel.interval_position is not None else None),
            }
        )

    return {
        "method": result.method,
        "confidence_level": result.confidence_level,
        "confidence_factor": round(result.confidence_factor, 4),
        "tolerable_misstatement": _money(result.tolerable_misstatement),
        "expected_misstatement": _money(result.expected_misstatement),
        "population_size": result.population_size,
        "population_value": result.population_value,
        "sampling_interval": result.sampling_interval,
        "calculated_sample_size": result.calculated_sample_size,
        "actual_sample_size": result.actual_sample_size,
        "high_value_count": result.high_value_count,
        "high_value_total": result.high_value_total,
        "remainder_count": result.remainder_count,
        "remainder_sample_size": result.remainder_sample_size,
        "selected_items": selected_items,
        "random_start": result.random_start,
        "stratification_threshold": stratification_threshold if result.strata_summary else None,
        "strata_summary": result.strata_summary,
        "mus_negative_excluded_count": result.mus_negative_excluded_count,
        "mus_negative_excluded_value": result.mus_negative_excluded_value,
        "reading_notes": result.reading_notes,
        "methodology": result.methodology.to_dict() if result.methodology is not None else None,
    }


def _run_evaluation(
    file_bytes: bytes,
    filename: str,
    method: str,
    confidence_level: float,
    tolerable_misstatement: float,
    expected_misstatement: float,
    population_value: float,
    sample_size: int,
    sampling_interval: Optional[float],
    column_mapping: Optional[dict[str, str]],
    stratification_threshold: Optional[float] = None,
    high_value_total: Optional[float] = None,
) -> dict:
    """CPU-bound: parse completed sample and evaluate."""
    config = SamplingConfig(
        method=method,
        confidence_level=confidence_level,
        tolerable_misstatement=tolerable_misstatement,
        expected_misstatement=expected_misstatement,
        stratification_threshold=stratification_threshold,
    )

    result = evaluate_sample(
        file_bytes=file_bytes,
        filename=filename,
        config=config,
        population_value=population_value,
        sample_size=sample_size,
        sampling_interval=sampling_interval,
        column_mapping=column_mapping,
        high_value_total=high_value_total,
    )

    errors_list = []
    for err in result.errors:
        errors_list.append(
            {
                "row_index": err.row_index,
                "item_id": err.item_id,
                "recorded_amount": _money(err.recorded_amount),
                "audited_amount": _money(err.audited_amount),
                "misstatement": _money(err.misstatement),
                "tainting": round(err.tainting, 4),
                "stratum": err.stratum if result.strata else None,
            }
        )

    return {
        "method": result.method,
        "confidence_level": result.confidence_level,
        "tolerable_misstatement": _money(result.tolerable_misstatement),
        "expected_misstatement": _money(result.expected_misstatement),
        "population_value": _money(result.population_value),
        "sample_size": result.sample_size,
        "sample_value": _money(result.sample_value),
        "errors_found": result.errors_found,
        "total_misstatement": _money(result.total_misstatement),
        "projected_misstatement": _money(result.projected_misstatement),
        "basic_precision": _money(result.basic_precision),
        "incremental_allowance": _money(result.incremental_allowance),
        "upper_error_limit": _money(result.upper_error_limit),
        "conclusion": result.conclusion,
        "conclusion_detail": result.conclusion_detail,
        "errors": errors_list,
        "taintings_ranked": [round(t, 4) for t in result.taintings_ranked],
        "skipped_missing_audited": result.skipped_missing_audited,
        "evaluated_count": result.evaluated_count,
        "missing_audited_warning": result.missing_audited_warning,
        # Understatement side, evaluated separately.
        "overstatement_errors_found": result.overstatement_errors_found,
        "understatement_errors_found": result.understatement_errors_found,
        "total_overstatement": _money(result.total_overstatement),
        "total_understatement": _money(result.total_understatement),
        "understatement_projected_misstatement": _money(result.understatement_projected_misstatement),
        "understatement_basic_precision": _money(result.understatement_basic_precision),
        "understatement_incremental_allowance": _money(result.understatement_incremental_allowance),
        "understatement_upper_error_limit": _money(result.understatement_upper_error_limit),
        "understatement_taintings_ranked": [round(t, 4) for t in result.understatement_taintings_ranked],
        "stratification_threshold": result.stratification_threshold,
        "strata": result.strata,
        "reading_notes": result.reading_notes,
        "methodology": result.methodology.to_dict() if result.methodology is not None else None,
    }


def _require_finite(**values: Optional[float]) -> None:
    """Reject nan/inf form values.

    FastAPI accepts "nan" and "inf" for float fields. They either flowed into
    the result and broke JSON serialisation (a 500 after the handler returned)
    or silently became 0 — neither is an answer an auditor should get.
    """
    bad = [name for name, value in values.items() if value is not None and not math.isfinite(value)]
    if bad:
        raise HTTPException(status_code=422, detail=f"Must be a finite number: {', '.join(sorted(bad))}")


@router.post(
    "/audit/sampling/design", response_model=SamplingDesignResponse, dependencies=[Depends(require_linkable_engagement)]
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def sampling_design(
    request: Request,
    file: UploadFile = File(...),
    method: str = Form(default="mus"),
    confidence_level: float = Form(default=0.95),
    tolerable_misstatement: float = Form(default=0.0),
    expected_misstatement: float = Form(default=0.0),
    stratification_threshold: Optional[float] = Form(default=None),
    sample_size_override: Optional[int] = Form(default=None),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> dict[str, object]:
    """Design and select a statistical sample from an uploaded population.

    ISA 530 / PCAOB AS 2315: Statistical sampling for substantive tests.

    Phase 1 of 2: Upload population data + configure parameters.
    Returns selected sample items for the auditor to test.
    """
    # The tier/quota gate and the run recording run in the thread
    # pool, each in a session of its own (``database.get_session_scope``).
    from shared.entitlement_checks import check_upload_limit
    from shared.testing_route import enforce_tool_access

    user_id = current_user.id

    def _gate() -> None:
        with session_scope() as db:
            enforce_tool_access(current_user, "statistical_sampling", db)
            # Count sampling uploads toward the monthly quota.
            check_upload_limit(current_user, db)

    await asyncio.to_thread(_gate)

    _require_finite(
        confidence_level=confidence_level,
        tolerable_misstatement=tolerable_misstatement,
        expected_misstatement=expected_misstatement,
        stratification_threshold=stratification_threshold,
    )
    if method not in ("mus", "random"):
        raise HTTPException(status_code=422, detail="Method must be 'mus' or 'random'")
    if confidence_level < 0.50 or confidence_level > 0.99:
        raise HTTPException(status_code=422, detail="Confidence level must be between 0.50 and 0.99")

    file_bytes = await read_upload(file, current_user, session_scope)
    mapping = parse_json_mapping(column_mapping, "sampling_design_mapping")

    try:
        with memory_cleanup():
            result = await asyncio.to_thread(
                _run_design,
                file_bytes,
                file.filename or "population.csv",
                method,
                confidence_level,
                tolerable_misstatement,
                expected_misstatement,
                stratification_threshold,
                sample_size_override,
                mapping,
            )

        # Recorded when the response is sent (shared/metered_delivery.py).
        record_run_on_delivery(session_scope, engagement_id, user_id, "statistical_sampling")

        return result

    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=sanitize_error(e, "analysis", "sampling_design_validation", allow_passthrough=True),
        )
    except ArithmeticError as e:
        # A malformed amount in the uploaded sample raises
        # decimal.InvalidOperation, which would otherwise be an unhandled 500.
        # Not passthrough — the decimal module's message is not user copy.
        logger.warning("Sampling input rejected [%s]", type(e).__name__)  # Type only
        raise HTTPException(
            status_code=422,
            detail=sanitize_error(e, "analysis", "sampling_design_validation"),
        )
    except HTTPException:
        raise
    except (TypeError, KeyError, OSError) as e:
        logger.exception("Sampling design failed")
        raise HTTPException(
            status_code=500,
            detail=sanitize_error(e, "analysis", "sampling_design_error"),
        )


@router.post(
    "/audit/sampling/evaluate",
    response_model=SamplingEvaluationResponse,
    dependencies=[Depends(require_linkable_engagement)],
)
@limiter.limit(RATE_LIMIT_AUDIT)
async def sampling_evaluate(
    request: Request,
    file: UploadFile = File(...),
    method: str = Form(default="mus"),
    confidence_level: float = Form(default=0.95),
    tolerable_misstatement: float = Form(default=0.0),
    expected_misstatement: float = Form(default=0.0),
    population_value: float = Form(default=0.0),
    sample_size: int = Form(default=0),
    sampling_interval: Optional[float] = Form(default=None),
    stratification_threshold: Optional[float] = Form(default=None),
    high_value_total: Optional[float] = Form(default=None),
    column_mapping: Optional[str] = Form(default=None),
    engagement_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_verified_user),
    session_scope: SessionScope = Depends(get_session_scope),
) -> dict[str, object]:
    """Evaluate a completed sample and determine Pass/Fail.

    ISA 530 / PCAOB AS 2315: Sample evaluation using Stringer bound (MUS)
    or ratio estimation (random).

    Phase 2 of 2: Upload completed sample with audited amounts. For a stratified
    sample, also give the threshold and the recorded value of the population's
    items at or above it; only the items below it are projected.
    Returns projected misstatement, upper error limit, and conclusion.
    """
    # The run recording runs in the thread pool, in a session of its own.
    user_id = current_user.id
    _require_finite(
        confidence_level=confidence_level,
        tolerable_misstatement=tolerable_misstatement,
        expected_misstatement=expected_misstatement,
        population_value=population_value,
        sampling_interval=sampling_interval,
        stratification_threshold=stratification_threshold,
        high_value_total=high_value_total,
    )
    if method not in ("mus", "random"):
        raise HTTPException(status_code=422, detail="Method must be 'mus' or 'random'")
    if population_value <= 0:
        raise HTTPException(status_code=422, detail="Population value must be positive")
    if sample_size <= 0:
        raise HTTPException(status_code=422, detail="Sample size must be positive")

    file_bytes = await read_upload(file, current_user, session_scope)
    mapping = parse_json_mapping(column_mapping, "sampling_evaluate_mapping")

    try:
        with memory_cleanup():
            result = await asyncio.to_thread(
                _run_evaluation,
                file_bytes,
                file.filename or "sample.csv",
                method,
                confidence_level,
                tolerable_misstatement,
                expected_misstatement,
                population_value,
                sample_size,
                sampling_interval,
                mapping,
                stratification_threshold,
                high_value_total,
            )

        def _record() -> None:
            with session_scope() as db:
                maybe_record_tool_run(
                    db,
                    engagement_id,
                    user_id,
                    "statistical_sampling",
                    True,
                    None,
                )

        await asyncio.to_thread(_record)

        return result

    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=sanitize_error(e, "analysis", "sampling_evaluate_validation", allow_passthrough=True),
        )
    except ArithmeticError as e:
        # A malformed amount in the uploaded sample raises
        # decimal.InvalidOperation, which would otherwise be an unhandled 500.
        # Not passthrough — the decimal module's message is not user copy.
        logger.warning("Sampling input rejected [%s]", type(e).__name__)  # Type only
        raise HTTPException(
            status_code=422,
            detail=sanitize_error(e, "analysis", "sampling_evaluate_validation"),
        )
    except HTTPException:
        raise
    except (TypeError, KeyError, OSError) as e:
        logger.exception("Sampling evaluation failed")
        raise HTTPException(
            status_code=500,
            detail=sanitize_error(e, "analysis", "sampling_evaluate_error"),
        )
