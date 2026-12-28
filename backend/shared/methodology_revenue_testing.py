"""What revenue testing records about its methodology (Sprint 1093)."""

from __future__ import annotations

from services.audit.revenue_testing import analysis as rv
from shared.methodology_common import (
    AMOUNT,
    DAYS,
    SD,
    SHARE,
    SHARED_LOGIC,
    SWITCH,
    benford_bands,
    round_patterns,
    scoring_rules,
    zscore_severity,
)
from shared.methodology_record import FixedRuleSpec, MethodologySpec, constant, setting, withheld

ENTRIES = "entries"


def _entry_amounts(test_key: str) -> tuple[FixedRuleSpec, ...]:
    return (
        constant(f"{test_key}_high", test_key, "High severity above", AMOUNT, rv, "ENTRY_HIGH_AMOUNT"),
        constant(f"{test_key}_medium", test_key, "Medium severity above", AMOUNT, rv, "ENTRY_MEDIUM_AMOUNT"),
    )


REVENUE_METHODOLOGY = MethodologySpec(
    tool="revenue_testing",
    prefix="RV",
    config_cls=rv.RevenueTestingConfig,
    standards=("ISA 240", "ISA 500", "AS 2401", "ASC 606", "IFRS 15", "Nigrini 2012"),
    logic_sources=(
        "shared/keyword_match.py",
        "services/audit/revenue_testing/analysis.py",
        "shared/benford.py",
        "shared/round_amounts.py",
        *SHARED_LOGIC,
    ),
    enabled_by={
        "sign_anomalies": "sign_anomaly_enabled",
        "unclassified_entries": "unclassified_enabled",
        "duplicate_entries": "duplicate_enabled",
    },
    excluded_fields={"benford_chi_sq_threshold": "no test reads it: conformity follows the MAD bands"},
    settings=(
        setting("large_entry_threshold", "large_manual_entries", "Flagged from", AMOUNT),
        setting("year_end_days", "year_end_concentration", "Days before the period end examined", DAYS),
        setting("year_end_concentration_pct", "year_end_concentration", "Flagged above, of period revenue", SHARE),
        setting("round_amount_threshold", "round_revenue_amounts", "Minimum amount", AMOUNT),
        setting("round_amount_max_flags", "round_revenue_amounts", "Most flags listed", ENTRIES),
        setting("sign_anomaly_enabled", "sign_anomalies", "Test switched on", SWITCH),
        setting("unclassified_enabled", "unclassified_entries", "Test switched on", SWITCH),
        setting("zscore_threshold", "zscore_outliers", "Flagged from", SD),
        setting("zscore_min_entries", "zscore_outliers", "Minimum population", ENTRIES),
        setting("trend_variance_pct", "trend_variance", "Change flagged above", SHARE),
        setting("prior_period_total", "trend_variance", "Prior-period revenue total supplied", AMOUNT),
        setting("concentration_threshold_pct", "concentration_risk", "One account flagged above", SHARE),
        setting("cutoff_days", "cutoff_risk", "Window at the period boundary (also for Prior-Period Timing)", DAYS),
        setting("period_start", "cutoff_risk", "Period start supplied (read from the entry dates when not)"),
        setting("period_end", "cutoff_risk", "Period end supplied (read from the entry dates when not)"),
        setting("benford_min_entries", "benford_law", "Minimum population", ENTRIES),
        setting("benford_min_magnitude_range", "benford_law", "Minimum range of amounts", "orders of magnitude"),
        setting("benford_min_amount", "benford_law", "Minimum amount", AMOUNT),
        setting("duplicate_enabled", "duplicate_entries", "Test switched on", SWITCH),
        setting("contra_threshold_pct", "contra_revenue_anomalies", "Flagged above, of gross revenue", SHARE),
        setting(
            "contra_keywords",
            "contra_revenue_anomalies",
            "Words that mark revenue reductions (also for Revenue Sign Anomalies)",
            withheld_as="words",
        ),
        setting(
            "recognition_lead_days_high", "recognition_before_satisfaction", "High severity: days early above", DAYS
        ),
    ),
    fixed_rules=(
        constant(
            "large_entry_high",
            "large_manual_entries",
            "High severity above the flagged amount times",
            "",
            rv,
            "LARGE_ENTRY_HIGH_MULTIPLE",
        ),
        withheld(
            "manual_entry_types",
            "large_manual_entries",
            "Entry types read as posted by hand",
            "entry-type words",
            lambda: list(rv.MANUAL_ENTRY_TYPES),
        ),
        constant("year_end_high", "year_end_concentration", "High severity above", SHARE, rv, "YEAR_END_HIGH_SHARE"),
        round_patterns("round_revenue_amounts", rv.ROUND_AMOUNT_PATTERNS_4TIER),
        *_entry_amounts("sign_anomalies"),
        *zscore_severity("zscore_outliers"),
        constant("trend_high", "trend_variance", "High severity: change above", SHARE, rv, "TREND_HIGH_CHANGE"),
        constant(
            "concentration_high", "concentration_risk", "High severity above", SHARE, rv, "CONCENTRATION_HIGH_SHARE"
        ),
        *_entry_amounts("cutoff_risk"),
        *_entry_amounts("prior_period_timing"),
        *benford_bands("benford_law"),
        constant("duplicate_high", "duplicate_entries", "High severity above", AMOUNT, rv, "DUPLICATE_HIGH_AMOUNT"),
        constant("contra_high", "contra_revenue_anomalies", "High severity above", SHARE, rv, "CONTRA_HIGH_SHARE"),
        constant(
            "contract_fields_high",
            "contract_validity",
            "High severity from",
            "missing contract fields",
            rv,
            "CONTRACT_FIELDS_HIGH_COUNT",
        ),
        withheld(
            "over_time_methods",
            "recognition_before_satisfaction",
            "Recognition methods left out as recognized over a period",
            "method names",
            lambda: list(rv.OVER_TIME_METHODS),
        ),
        *scoring_rules(ENTRIES),
    ),
)
