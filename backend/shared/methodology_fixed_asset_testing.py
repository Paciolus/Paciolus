"""What fixed asset testing records about its methodology (Sprint 1095)."""

from __future__ import annotations

from services.audit.fixed_asset_testing import analysis as fa
from shared.methodology_common import AMOUNT, SD, SHARE, SHARED_LOGIC, SWITCH, scoring_rules, zscore_severity
from shared.methodology_record import FixedRuleSpec, MethodologySpec, constant, setting, withheld

ASSETS = "assets"
YEARS = "years"


def _rule(key: str, test_key: str, name: str, unit: str, attribute: str) -> FixedRuleSpec:
    return constant(key, test_key, name, unit, fa, attribute)


FIXED_ASSET_METHODOLOGY = MethodologySpec(
    tool="fixed_asset_testing",
    prefix="FA",
    config_cls=fa.FixedAssetTestingConfig,
    standards=("ISA 500", "ISA 540", "AS 2501", "ASC 360", "ASC 360-10", "ASC 842", "IAS 16", "IFRS 16"),
    logic_sources=("services/audit/fixed_asset_testing/analysis.py", *SHARED_LOGIC),
    enabled_by={
        "fully_depreciated": "fully_depreciated_enabled",
        "missing_fields": "missing_fields_enabled",
        "negative_values": "negative_values_enabled",
        "over_depreciation": "over_depreciation_enabled",
        "duplicate_assets": "duplicate_enabled",
        "residual_value_anomalies": "residual_enabled",
    },
    settings=(
        setting("fully_depreciated_enabled", "fully_depreciated", "Test switched on", SWITCH),
        setting("missing_fields_enabled", "missing_fields", "Test switched on", SWITCH),
        setting("negative_values_enabled", "negative_values", "Test switched on", SWITCH),
        setting("over_depreciation_enabled", "over_depreciation", "Test switched on", SWITCH),
        setting("useful_life_min_years", "useful_life_outliers", "Flagged below", YEARS),
        setting("useful_life_max_years", "useful_life_outliers", "Flagged above", YEARS),
        setting("zscore_threshold", "cost_zscore_outliers", "Flagged from", SD),
        setting("zscore_min_entries", "cost_zscore_outliers", "Minimum population", ASSETS),
        setting("age_concentration_threshold_pct", "age_concentration", "One year of acquisition flagged above", SHARE),
        setting("reference_date", "depreciation_recalc", "As-of date supplied (the processing date is used when not)"),
        setting("reference_date_source", "depreciation_recalc", "Where the as-of date came from"),
        setting("duplicate_enabled", "duplicate_assets", "Test switched on", SWITCH),
        setting("residual_enabled", "residual_value_anomalies", "Test switched on", SWITCH),
        setting("residual_max_pct", "residual_value_anomalies", "Flagged above, of cost", SHARE),
    ),
    fixed_rules=(
        _rule(
            "fully_depreciated_high",
            "fully_depreciated",
            "High severity: cost above",
            AMOUNT,
            "FULLY_DEPRECIATED_HIGH_COST",
        ),
        _rule(
            "fully_depreciated_medium",
            "fully_depreciated",
            "Medium severity: cost above",
            AMOUNT,
            "FULLY_DEPRECIATED_MEDIUM_COST",
        ),
        _rule("missing_high", "missing_fields", "High severity from", "missing fields", "MISSING_FIELDS_HIGH_COUNT"),
        _rule("negative_high", "negative_values", "High severity above", AMOUNT, "NEGATIVE_VALUE_HIGH_AMOUNT"),
        _rule(
            "over_depreciation_min",
            "over_depreciation",
            "Flagged when the excess is above, of cost",
            SHARE,
            "OVER_DEPRECIATION_MIN_EXCESS",
        ),
        _rule(
            "over_depreciation_high",
            "over_depreciation",
            "High severity: excess above, of cost",
            SHARE,
            "OVER_DEPRECIATION_HIGH_EXCESS",
        ),
        _rule("useful_life_high", "useful_life_outliers", "High severity above", YEARS, "USEFUL_LIFE_HIGH_YEARS"),
        *zscore_severity("cost_zscore_outliers"),
        _rule("age_high", "age_concentration", "High severity above", SHARE, "AGE_CONCENTRATION_HIGH_SHARE"),
        _rule(
            "recalc_straight_line",
            "depreciation_recalc",
            "Difference allowed, straight-line",
            SHARE,
            "RECALC_STRAIGHT_LINE_TOLERANCE",
        ),
        _rule(
            "recalc_declining_balance",
            "depreciation_recalc",
            "Difference allowed, declining balance",
            SHARE,
            "RECALC_DECLINING_BALANCE_TOLERANCE",
        ),
        _rule(
            "recalc_max_life",
            "depreciation_recalc",
            "Not recalculated when older than the useful life times",
            "",
            "RECALC_MAX_LIFE_MULTIPLE",
        ),
        _rule("recalc_high", "depreciation_recalc", "High severity: difference above", SHARE, "RECALC_HIGH_VARIANCE"),
        _rule("duplicate_high", "duplicate_assets", "High severity: cost above", AMOUNT, "DUPLICATE_HIGH_COST"),
        _rule(
            "residual_high", "residual_value_anomalies", "High severity above, of cost", SHARE, "RESIDUAL_HIGH_SHARE"
        ),
        withheld(
            "lease_words", "lease_indicators", "Words searched for", "word patterns", lambda: list(fa._LEASE_WORDS)
        ),
        *scoring_rules(ASSETS),
    ),
)
