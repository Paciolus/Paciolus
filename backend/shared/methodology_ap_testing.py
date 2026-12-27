"""What AP payment testing records about its methodology (Sprint 1091)."""

from __future__ import annotations

from services.audit.ap_testing import analysis as ap
from shared.methodology_common import (
    AMOUNT,
    DAYS,
    SD,
    SHARE,
    SHARED_LOGIC,
    SWITCH,
    WEIGHT,
    round_patterns,
    scoring_rules,
    zscore_severity,
)
from shared.methodology_record import MethodologySpec, constant, setting, withheld

PAYMENTS = "payments"


def _keywords() -> list[str]:
    return [f"{word} {weight:g}" for word, weight, _phrase in ap.AP_SUSPICIOUS_KEYWORDS]


AP_METHODOLOGY = MethodologySpec(
    tool="ap_testing",
    prefix="AP",
    config_cls=ap.APTestingConfig,
    standards=("ISA 240", "ISA 500", "AS 2401", "ACFE 2026"),
    logic_sources=(
        "services/audit/ap_testing/analysis.py",
        "shared/fuzzy_match.py",
        "shared/round_amounts.py",
        *SHARED_LOGIC,
    ),
    enabled_by={
        "check_number_gaps": "check_number_gap_enabled",
        "payment_before_invoice": "payment_before_invoice_enabled",
        "invoice_number_reuse": "invoice_reuse_check",
        "weekend_payments": "weekend_payment_enabled",
        "high_frequency_vendors": "high_frequency_vendor_enabled",
        "vendor_name_variations": "vendor_variation_enabled",
        "just_below_threshold": "threshold_proximity_enabled",
        "suspicious_descriptions": "suspicious_keyword_enabled",
    },
    settings=(
        setting("check_number_gap_enabled", "check_number_gaps", "Test switched on", SWITCH),
        setting("check_number_gap_min_size", "check_number_gaps", "Smallest step between numbers flagged", "numbers"),
        setting(
            "round_amount_threshold", "round_dollar_amounts", "Minimum amount (also for Invoice Without PO)", AMOUNT
        ),
        setting("round_amount_max_flags", "round_dollar_amounts", "Most flags listed", PAYMENTS),
        setting("payment_before_invoice_enabled", "payment_before_invoice", "Test switched on", SWITCH),
        setting("duplicate_tolerance", "fuzzy_duplicate_payments", "Amount difference allowed", AMOUNT),
        setting("duplicate_days_window", "fuzzy_duplicate_payments", "Most days between the two payments", DAYS),
        setting("invoice_reuse_check", "invoice_number_reuse", "Test switched on", SWITCH),
        setting("unusual_amount_stddev", "unusual_payment_amounts", "Flagged from", SD),
        setting("unusual_amount_min_payments", "unusual_payment_amounts", "Minimum payments per vendor", PAYMENTS),
        setting("weekend_payment_enabled", "weekend_payments", "Test switched on", SWITCH),
        setting("weekend_large_amount_threshold", "weekend_payments", "High severity from", AMOUNT),
        setting("high_frequency_vendor_enabled", "high_frequency_vendors", "Test switched on", SWITCH),
        setting(
            "high_frequency_vendor_daily_threshold",
            "high_frequency_vendors",
            "Flagged from, one vendor on one day",
            PAYMENTS,
        ),
        setting("vendor_variation_enabled", "vendor_name_variations", "Test switched on", SWITCH),
        setting("vendor_variation_threshold", "vendor_name_variations", "Name similarity at least", SHARE),
        setting("threshold_proximity_enabled", "just_below_threshold", "Test switched on", SWITCH),
        setting("threshold_proximity_pct", "just_below_threshold", "Distance below a limit that is flagged", SHARE),
        setting("approval_thresholds", "just_below_threshold", "Approval limits", AMOUNT),
        setting("suspicious_keyword_enabled", "suspicious_descriptions", "Test switched on", SWITCH),
        setting("suspicious_keyword_threshold", "suspicious_descriptions", "Minimum keyword weight", WEIGHT),
    ),
    fixed_rules=(
        round_patterns("round_dollar_amounts", ap.AP_ROUND_AMOUNT_PATTERNS),
        constant("check_gap_high", "check_number_gaps", "High severity above", "numbers", ap, "CHECK_GAP_HIGH"),
        constant("check_gap_medium", "check_number_gaps", "Medium severity above", "numbers", ap, "CHECK_GAP_MEDIUM"),
        constant("early_high", "payment_before_invoice", "High severity above", DAYS, ap, "EARLY_PAYMENT_HIGH_DAYS"),
        constant(
            "early_medium", "payment_before_invoice", "Medium severity above", DAYS, ap, "EARLY_PAYMENT_MEDIUM_DAYS"
        ),
        constant(
            "no_po_high",
            "invoice_without_po",
            "High severity above the minimum amount times",
            "",
            ap,
            "NO_PO_HIGH_MULTIPLE",
        ),
        constant("fuzzy_high", "fuzzy_duplicate_payments", "High severity above", AMOUNT, ap, "FUZZY_HIGH_AMOUNT"),
        constant(
            "recurring_min",
            "fuzzy_duplicate_payments",
            "Left out as a recurring series: equal payments at least",
            PAYMENTS,
            ap,
            "_RECURRING_MIN_PAYMENTS",
        ),
        constant(
            "recurring_spacing",
            "fuzzy_duplicate_payments",
            "Left out as a recurring series: and each apart by at least",
            DAYS,
            ap,
            "_RECURRING_MIN_SPACING_DAYS",
        ),
        *zscore_severity("unusual_payment_amounts"),
        constant(
            "high_frequency_high",
            "high_frequency_vendors",
            "High severity from",
            PAYMENTS,
            ap,
            "HIGH_FREQUENCY_HIGH_COUNT",
        ),
        constant(
            "vendor_variation_high",
            "vendor_name_variations",
            "High severity when the two names' payments total above",
            AMOUNT,
            ap,
            "VENDOR_VARIATION_HIGH_AMOUNT",
        ),
        constant(
            "threshold_high",
            "just_below_threshold",
            "High severity when the limit is at least",
            AMOUNT,
            ap,
            "THRESHOLD_HIGH_LIMIT",
        ),
        withheld("keywords", "suspicious_descriptions", "Keywords and weights", "keywords with weights", _keywords),
        constant(
            "keyword_high_weight",
            "suspicious_descriptions",
            "High severity: weight at least",
            WEIGHT,
            ap,
            "KEYWORD_HIGH_WEIGHT",
        ),
        constant(
            "keyword_high_amount",
            "suspicious_descriptions",
            "High severity: and amount above",
            AMOUNT,
            ap,
            "KEYWORD_HIGH_AMOUNT",
        ),
        constant(
            "keyword_medium_weight",
            "suspicious_descriptions",
            "Medium severity: weight at least",
            WEIGHT,
            ap,
            "KEYWORD_MEDIUM_WEIGHT",
        ),
        *scoring_rules(PAYMENTS),
    ),
)
