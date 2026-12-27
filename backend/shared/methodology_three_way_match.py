"""What three-way match records about its methodology (Sprint 1097)."""

from __future__ import annotations

import three_way_match_engine as twm
from shared.methodology_common import AMOUNT, DAYS, SHARE, SWITCH
from shared.methodology_record import FixedRuleSpec, MethodologySpec, constant, fixed, setting

MATCHING = "Matching"
VARIANCES = "Variances"
RISK = "Risk assessment"


def _rule(key: str, group: str, name: str, unit: str, attribute: str) -> FixedRuleSpec:
    return constant(key, group, name, unit, twm, attribute)


def _invoice_weights() -> str:
    return (
        f"vendor {twm.INVOICE_VENDOR_WEIGHT:g}; amount {twm.INVOICE_AMOUNT_WEIGHT:g}; date {twm.INVOICE_DATE_WEIGHT:g}"
    )


def _receipt_weights() -> str:
    return f"vendor {twm.RECEIPT_VENDOR_WEIGHT:g}; quantity {twm.RECEIPT_QUANTITY_WEIGHT:g}"


THREE_WAY_MATCH_METHODOLOGY = MethodologySpec(
    tool="three_way_match",
    prefix="TWM",
    config_cls=twm.ThreeWayMatchConfig,
    standards=("ISA 500", "AS 1105"),
    logic_sources=(
        "three_way_match_engine.py",
        "shared/fuzzy_match.py",
        "shared/monetary.py",
        "shared/parsing_helpers.py",
    ),
    groups=(MATCHING, VARIANCES, RISK),
    settings=(
        setting("enable_fuzzy_matching", MATCHING, "Match on vendor, amount and date when no PO number agrees", SWITCH),
        setting("fuzzy_vendor_threshold", MATCHING, "Vendor name similarity at least", SHARE),
        setting("fuzzy_composite_threshold", MATCHING, "Combined match score at least", "score (0 to 1)"),
        setting("amount_tolerance", VARIANCES, "Amount difference allowed", AMOUNT),
        setting("quantity_tolerance", VARIANCES, "Quantity difference allowed", "units"),
        setting("price_variance_threshold", VARIANCES, "Unit price difference allowed", SHARE),
        setting("date_window_days", VARIANCES, "Days between expected delivery and receipt allowed", DAYS),
    ),
    fixed_rules=(
        fixed("invoice_weights", MATCHING, "Combined score of an invoice: weights", "", _invoice_weights),
        fixed("receipt_weights", MATCHING, "Combined score of a receipt: weights", "", _receipt_weights),
        _rule("no_date_score", MATCHING, "Date score when a date is missing", "score (0 to 1)", "NO_DATE_SCORE"),
        _rule(
            "variance_high", VARIANCES, "Amount, quantity and price: high severity above", SHARE, "VARIANCE_HIGH_SHARE"
        ),
        _rule(
            "variance_medium",
            VARIANCES,
            "Amount, quantity and price: medium severity above",
            SHARE,
            "VARIANCE_MEDIUM_SHARE",
        ),
        _rule(
            "overbilled_high",
            VARIANCES,
            "Billed above received: high severity above, otherwise medium",
            SHARE,
            "OVERBILLED_HIGH_SHARE",
        ),
        _rule(
            "underbilled_medium",
            VARIANCES,
            "Billed below received: medium severity above, otherwise low",
            SHARE,
            "UNDERBILLED_MEDIUM_SHARE",
        ),
        _rule("date_high", VARIANCES, "Dates: high severity above", DAYS, "DATE_HIGH_DAYS"),
        _rule("date_medium", VARIANCES, "Dates: medium severity above", DAYS, "DATE_MEDIUM_DAYS"),
        _rule("partial_weight", RISK, "Weight of a partial match in the match rate", "", "PARTIAL_MATCH_WEIGHT"),
        _rule(
            "low_risk_rate",
            RISK,
            "Low: match rate at least, with no high or medium variance",
            SHARE,
            "LOW_RISK_MATCH_RATE",
        ),
        _rule("medium_risk_rate", RISK, "Medium: match rate at least", SHARE, "MEDIUM_RISK_MATCH_RATE"),
        _rule(
            "medium_risk_variances",
            RISK,
            "Medium: high and medium variances at most; high risk otherwise",
            "variances",
            "MEDIUM_RISK_MAX_VARIANCES",
        ),
    ),
)
