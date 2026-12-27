"""What inventory testing records about its methodology (Sprint 1096)."""

from __future__ import annotations

from services.audit.inventory_testing import analysis as iv
from shared.methodology_common import AMOUNT, DAYS, SD, SHARE, SHARED_LOGIC, SWITCH, scoring_rules, zscore_severity
from shared.methodology_record import FixedRuleSpec, MethodologySpec, constant, setting

ITEMS = "items"


def _rule(key: str, test_key: str, name: str, unit: str, attribute: str) -> FixedRuleSpec:
    return constant(key, test_key, name, unit, iv, attribute)


INVENTORY_METHODOLOGY = MethodologySpec(
    tool="inventory_testing",
    prefix="IN",
    config_cls=iv.InventoryTestingConfig,
    standards=("ISA 500", "ISA 540", "AS 2501", "ASC 330", "ASC 330-10", "IAS 2"),
    logic_sources=("services/audit/inventory_testing/analysis.py", *SHARED_LOGIC),
    enabled_by={
        "missing_fields": "missing_fields_enabled",
        "negative_values": "negative_values_enabled",
        "value_mismatch": "value_mismatch_enabled",
        "duplicate_items": "duplicate_enabled",
        "zero_value_items": "zero_value_enabled",
    },
    settings=(
        setting("missing_fields_enabled", "missing_fields", "Test switched on", SWITCH),
        setting("negative_values_enabled", "negative_values", "Test switched on", SWITCH),
        setting("value_mismatch_enabled", "value_mismatch", "Test switched on", SWITCH),
        setting("value_mismatch_tolerance_pct", "value_mismatch", "Difference allowed, of the expected value", SHARE),
        setting("value_mismatch_tolerance_abs", "value_mismatch", "And never more than", AMOUNT),
        setting("cost_zscore_threshold", "unit_cost_outliers", "Flagged from", SD),
        setting("cost_zscore_min_entries", "unit_cost_outliers", "Minimum population", ITEMS),
        setting("qty_zscore_threshold", "quantity_outliers", "Flagged from", SD),
        setting("qty_zscore_min_entries", "quantity_outliers", "Minimum population", ITEMS),
        setting("slow_moving_days", "slow_moving", "Flagged when not moved for more than", DAYS),
        setting("reference_date", "slow_moving", "As-of date supplied (the processing date is used when not)"),
        setting("reference_date_source", "slow_moving", "Where the as-of date came from"),
        setting("category_concentration_threshold_pct", "category_concentration", "One category flagged above", SHARE),
        setting("duplicate_enabled", "duplicate_items", "Test switched on", SWITCH),
        setting("zero_value_enabled", "zero_value_items", "Test switched on", SWITCH),
    ),
    fixed_rules=(
        _rule("missing_high", "missing_fields", "High severity from", "missing fields", "MISSING_FIELDS_HIGH_COUNT"),
        _rule("negative_high", "negative_values", "High severity above", AMOUNT, "NEGATIVE_VALUE_HIGH_AMOUNT"),
        _rule(
            "mismatch_high", "value_mismatch", "High severity: difference above", AMOUNT, "VALUE_MISMATCH_HIGH_AMOUNT"
        ),
        _rule(
            "mismatch_medium",
            "value_mismatch",
            "Medium severity: difference above",
            AMOUNT,
            "VALUE_MISMATCH_MEDIUM_AMOUNT",
        ),
        *zscore_severity("unit_cost_outliers"),
        *zscore_severity("quantity_outliers"),
        _rule("slow_moving_high", "slow_moving", "High severity above", DAYS, "SLOW_MOVING_HIGH_DAYS"),
        _rule("slow_moving_medium", "slow_moving", "Medium severity above", DAYS, "SLOW_MOVING_MEDIUM_DAYS"),
        _rule("category_high", "category_concentration", "High severity above", SHARE, "CATEGORY_HIGH_SHARE"),
        _rule(
            "duplicate_high",
            "duplicate_items",
            "High severity: value of the group above",
            AMOUNT,
            "DUPLICATE_HIGH_AMOUNT",
        ),
        _rule(
            "zero_value_medium",
            "zero_value_items",
            "Medium severity: quantity above",
            "units",
            "ZERO_VALUE_MEDIUM_QUANTITY",
        ),
        _rule(
            "nrv_margin_floor",
            "lcm_nrv_indicator",
            "Flagged when the margin on the selling price is below",
            SHARE,
            "NRV_MARGIN_FLOOR",
        ),
        *scoring_rules(ITEMS),
    ),
)
