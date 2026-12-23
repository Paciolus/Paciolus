"""
Paciolus API — Practice & Client Settings Routes
"""

import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from security_utils import log_secure_operation
from shared.db_unit_of_work import db_transaction

logger = logging.getLogger(__name__)
from auth import require_current_user
from client_manager import ClientManager
from database import get_db
from models import Client, User
from practice_settings import (
    AccountCategory,
    ClientSettings,
    MaterialityCalculator,
    MaterialityFormula,
    MaterialityFormulaType,
    PracticeSettings,
    WeightedMaterialityConfig,
    resolve_materiality_config,
)
from schemas.settings_schemas import (  # noqa: F401 — backward compat re-exports
    ClientSettingsInput,
    ClientSettingsResponse,
    MaterialityFormulaInput,
    MaterialityPreviewInput,
    MaterialityPreviewResponse,
    MaterialityResolveResponse,
    PracticeSettingsInput,
    PracticeSettingsResponse,
)
from shared.client_access import require_client
from shared.rate_limits import RATE_LIMIT_WRITE, limiter
from shared.saved_testing_config import (
    AP_SPEC,
    JE_SPEC,
    PAYROLL_SPEC,
    TWM_SPEC,
    SavedConfigSpec,
    apply_saved_config,
)

router = APIRouter(tags=["settings"])

# Sprint 994: the testing threshold sections the settings screen saves, and
# the name each refusal message uses.
_TESTING_SECTIONS: tuple[tuple[SavedConfigSpec, str], ...] = (
    (JE_SPEC, "Journal entry testing"),
    (AP_SPEC, "AP testing"),
    (PAYROLL_SPEC, "Payroll testing"),
    (TWM_SPEC, "Three-way match"),
)
_ACCOUNT_CATEGORIES = frozenset(c.value for c in AccountCategory)


def _refuse(message: str) -> HTTPException:
    # 422 with the message: the frontend shows a 422's message as is.
    return HTTPException(status_code=422, detail=message)


def _validated_testing_section(raw: dict[str, Any], spec: SavedConfigSpec, label: str) -> dict[str, Any]:
    """Refuse a section unless the analysis route would apply every value in it.

    Uses the same rules as ``load_saved_testing_config`` (the analysis routes),
    so a value saved here is never ignored at run time.
    """
    outcome = apply_saved_config(spec.config_cls(), raw, spec)
    if outcome.ignored:
        reasons = " ".join(f"{item['key']}: {item['reason']}" for item in outcome.ignored)
        raise _refuse(f"{label} settings were not saved. {reasons}")
    return raw


def _validated_weighted_materiality(raw: dict[str, Any]) -> WeightedMaterialityConfig:
    unknown = sorted(set(raw) - set(WeightedMaterialityConfig.model_fields))
    if unknown:
        raise _refuse(f"Weighted materiality was not saved. Not a setting: {', '.join(unknown)}.")
    weights = raw.get("account_weights")
    if isinstance(weights, dict):
        unknown_categories = sorted(str(k) for k in set(weights) - _ACCOUNT_CATEGORIES)
        if unknown_categories:
            raise _refuse(
                f"Weighted materiality was not saved. Not an account category: {', '.join(unknown_categories)}."
            )
    try:
        return WeightedMaterialityConfig.model_validate(raw, strict=True)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        msg = str(first["msg"]).removeprefix("Value error, ")
        raise _refuse(f"Weighted materiality was not saved. {where}: {msg}.") from None


def _practice_response(settings: PracticeSettings) -> PracticeSettingsResponse:
    return PracticeSettingsResponse(
        default_materiality=settings.default_materiality.to_dict(),
        show_immaterial_by_default=settings.show_immaterial_by_default,
        default_fiscal_year_end=settings.default_fiscal_year_end,
        theme_preference=settings.theme_preference,
        default_export_format=settings.default_export_format,
        auto_save_summaries=settings.auto_save_summaries,
        weighted_materiality=settings.weighted_materiality.to_dict(),
        je_testing_config=settings.je_testing_config,
        ap_testing_config=settings.ap_testing_config,
        payroll_testing_config=settings.payroll_testing_config,
        three_way_match_config=settings.three_way_match_config,
    )


@router.get("/settings/practice", response_model=PracticeSettingsResponse)
def get_practice_settings(
    current_user: User = Depends(require_current_user), db: Session = Depends(get_db)
) -> PracticeSettingsResponse:
    """Get the current user's practice settings."""
    log_secure_operation("get_practice_settings", f"User {current_user.id} fetching practice settings")

    settings = PracticeSettings.from_json(current_user.settings or "{}")

    return _practice_response(settings)


@router.put("/settings/practice", response_model=PracticeSettingsResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def update_practice_settings(
    request: Request,
    settings_input: PracticeSettingsInput,
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> PracticeSettingsResponse:
    """Update the current user's practice settings."""
    log_secure_operation("update_practice_settings", f"User {current_user.id} updating practice settings")

    current_settings = PracticeSettings.from_json(current_user.settings or "{}")

    # Sprint 994: validate every methodology section before changing anything,
    # so a refused request stores nothing.
    weighted = (
        _validated_weighted_materiality(settings_input.weighted_materiality)
        if settings_input.weighted_materiality is not None
        else None
    )
    testing_sections: dict[str, dict[str, Any]] = {}
    for spec, label in _TESTING_SECTIONS:
        raw = getattr(settings_input, spec.settings_attr)
        if raw is not None:
            testing_sections[spec.settings_attr] = _validated_testing_section(raw, spec, label)

    if settings_input.default_materiality:
        formula_input = settings_input.default_materiality
        current_settings.default_materiality = MaterialityFormula(
            type=formula_input.type,
            value=formula_input.value,
            min_threshold=formula_input.min_threshold,
            max_threshold=formula_input.max_threshold,
        )

    if settings_input.show_immaterial_by_default is not None:
        current_settings.show_immaterial_by_default = settings_input.show_immaterial_by_default

    if settings_input.default_fiscal_year_end is not None:
        current_settings.default_fiscal_year_end = settings_input.default_fiscal_year_end

    if settings_input.theme_preference is not None:
        current_settings.theme_preference = settings_input.theme_preference

    if settings_input.default_export_format is not None:
        current_settings.default_export_format = settings_input.default_export_format

    if settings_input.auto_save_summaries is not None:
        current_settings.auto_save_summaries = settings_input.auto_save_summaries

    if weighted is not None:
        current_settings.weighted_materiality = weighted

    for attr, section in testing_sections.items():
        setattr(current_settings, attr, section)

    with db_transaction(
        db,
        log_label="db_practice_settings",
        log_message="Database error saving practice settings",
    ):
        current_user.settings = current_settings.to_json()

    log_secure_operation("practice_settings_updated", f"User {current_user.id} practice settings saved")

    return _practice_response(current_settings)


@router.get("/clients/{client_id}/settings", response_model=ClientSettingsResponse)
def get_client_settings(client: Client = Depends(require_client)) -> ClientSettingsResponse:
    """Get settings for a specific client."""
    settings = ClientSettings.from_json(client.settings or "{}")

    return ClientSettingsResponse(
        materiality_override=settings.materiality_override.to_dict() if settings.materiality_override else None,
        notes=settings.notes,
        industry_multiplier=settings.industry_multiplier,
        diagnostic_frequency=settings.diagnostic_frequency,
    )


@router.put("/clients/{client_id}/settings", response_model=ClientSettingsResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def update_client_settings(
    request: Request,
    settings_input: ClientSettingsInput,
    client: Client = Depends(require_client),
    db: Session = Depends(get_db),
) -> ClientSettingsResponse:
    """Update settings for a specific client."""
    log_secure_operation("update_client_settings", f"User {client.user_id} updating settings for client {client.id}")

    current_settings = ClientSettings.from_json(client.settings or "{}")

    if settings_input.materiality_override:
        formula_input = settings_input.materiality_override
        current_settings.materiality_override = MaterialityFormula(
            type=formula_input.type,
            value=formula_input.value,
            min_threshold=formula_input.min_threshold,
            max_threshold=formula_input.max_threshold,
        )
    elif settings_input.materiality_override is None and "materiality_override" in (
        settings_input.model_dump(exclude_unset=True) or {}
    ):
        current_settings.materiality_override = None

    if settings_input.notes is not None:
        current_settings.notes = settings_input.notes

    if settings_input.industry_multiplier is not None:
        current_settings.industry_multiplier = settings_input.industry_multiplier

    if settings_input.diagnostic_frequency is not None:
        current_settings.diagnostic_frequency = settings_input.diagnostic_frequency

    with db_transaction(
        db,
        log_label="db_client_settings",
        log_message="Database error saving client settings",
    ):
        client.settings = current_settings.to_json()

    log_secure_operation("client_settings_updated", f"Client {client.id} settings saved for user {client.user_id}")

    return ClientSettingsResponse(
        materiality_override=current_settings.materiality_override.to_dict()
        if current_settings.materiality_override
        else None,
        notes=current_settings.notes,
        industry_multiplier=current_settings.industry_multiplier,
        diagnostic_frequency=current_settings.diagnostic_frequency,
    )


@router.post("/settings/materiality/preview", response_model=MaterialityPreviewResponse)
@limiter.limit(RATE_LIMIT_WRITE)
def preview_materiality(
    request: Request, preview_input: MaterialityPreviewInput, current_user: User = Depends(require_current_user)
) -> dict:  # noqa: return type - FastAPI serializes via response_model
    """Preview a materiality calculation."""
    formula = MaterialityFormula(
        type=MaterialityFormulaType(preview_input.formula.type),
        value=preview_input.formula.value,
        min_threshold=preview_input.formula.min_threshold,
        max_threshold=preview_input.formula.max_threshold,
    )

    preview = MaterialityCalculator.preview(
        formula=formula,
        total_revenue=preview_input.total_revenue,
        total_assets=preview_input.total_assets,
        total_equity=preview_input.total_equity,
    )

    return preview


@router.get("/settings/materiality/resolve", response_model=MaterialityResolveResponse)
def resolve_materiality(
    client_id: Optional[int] = Query(default=None),
    session_threshold: Optional[float] = Query(default=None),
    current_user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Resolve the effective materiality configuration."""
    practice_settings = PracticeSettings.from_json(current_user.settings or "{}")

    client_settings = None
    if client_id:
        manager = ClientManager(db)
        client = manager.get_client(current_user.id, client_id)
        if client:
            client_settings = ClientSettings.from_json(client.settings or "{}")

    config = resolve_materiality_config(
        practice_settings=practice_settings, client_settings=client_settings, session_threshold=session_threshold
    )

    return {
        "formula": config.formula.to_dict(),
        "formula_display": config.formula.get_display_string(),
        "session_override": config.session_override,
        "source": "session"
        if config.session_override
        else ("client" if client_settings and client_settings.materiality_override else "practice"),
    }
