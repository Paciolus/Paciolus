"""What multi-period comparison records about its methodology (Sprint 1099)."""

from __future__ import annotations

import multi_period_comparison as mp
import ratio_engine
from shared import analytical_procedures_score as score
from shared.methodology_common import AMOUNT, SHARE, tier_bands
from shared.methodology_record import SCORING_KEY, FixedRuleSpec, MethodologySpec, constant, fixed, setting, withheld
from tools_registry import BatteryTest

SIGNIFICANCE = "Significance"
MATCHING = "Account matching"
TRENDS = "Ratio trends"


def _score(key: str, name: str, unit: str, attribute: str) -> FixedRuleSpec:
    return constant(key, SCORING_KEY, name, unit, score, attribute)


def _abbreviations() -> str:
    return "; ".join(f"{short} = {full}" for short, full in mp.ABBREVIATION_MAP.items())


MULTI_PERIOD_METHODOLOGY = MethodologySpec(
    tool="multi_period",
    prefix="MP",
    config_cls=mp.ComparisonSettings,
    standards=("ISA 520", "AS 2305"),
    logic_sources=(
        "multi_period_comparison.py",
        "lead_sheet_mapping.py",
        "shared/analytical_procedures_score.py",
        "shared/monetary.py",
        "shared/parsing_helpers.py",
    ),
    battery=(
        BatteryTest("prior", "Current period against prior period", "structural"),
        BatteryTest("budget", "Current period against budget", "structural", requires="a budget file"),
    ),
    groups=(SIGNIFICANCE, MATCHING, TRENDS),
    settings=(
        setting("materiality_threshold", SIGNIFICANCE, "Material: change at least", AMOUNT),
        setting("variance_amount", SIGNIFICANCE, "Significant: change at least", AMOUNT),
        setting("variance_percent", SIGNIFICANCE, "Significant: or change at least", "percent"),
        setting("de_minimis", SIGNIFICANCE, "Clearly trivial floor: a smaller change is minor", AMOUNT),
        setting("de_minimis_basis", SIGNIFICANCE, "Basis of the clearly trivial floor"),
    ),
    fixed_rules=(
        constant(
            "de_minimis_share",
            SIGNIFICANCE,
            "Clearly trivial floor when no engagement sets one: share of materiality",
            SHARE,
            mp,
            "DE_MINIMIS_FRACTION_OF_MATERIALITY",
        ),
        fixed(
            "always_significant",
            SIGNIFICANCE,
            "Significant at any amount from the floor up",
            "",
            lambda: "new accounts; closed accounts; balances that changed sign",
        ),
        constant("variance_formula", SIGNIFICANCE, "Percentage change", "", mp, "VARIANCE_FORMULA"),
        constant(
            "no_percentage_at", SIGNIFICANCE, "No percentage when the prior balance is at most", AMOUNT, mp, "NEAR_ZERO"
        ),
        constant("unchanged_below", SIGNIFICANCE, "Unchanged: change below", AMOUNT, mp, "UNCHANGED_BELOW"),
        constant(
            "period_balance_tolerance",
            SIGNIFICANCE,
            "A period is out of balance from a difference of",
            AMOUNT,
            mp,
            "PERIOD_BALANCE_TOLERANCE",
        ),
        constant("on_budget_below", "budget", "On budget: variance below", AMOUNT, mp, "ON_BUDGET_BELOW"),
        fixed("abbreviations", MATCHING, "Abbreviations read as their full name", "", _abbreviations),
        withheld(
            "selling_words",
            TRENDS,
            "Account names counted as selling effort",
            "keywords",
            lambda: list(mp.MARKETING_KEYWORDS),
        ),
        withheld(
            "other_income_words",
            TRENDS,
            "Account names left out of net sales",
            "keywords",
            lambda: list(ratio_engine.OTHER_INCOME_KEYWORDS),
        ),
        _score("points_material", "Each material movement", "points", "POINTS_MATERIAL_MOVEMENT"),
        _score("max_material", "Material movements, at most", "points", "MAX_MATERIAL_MOVEMENT"),
        _score("points_sign_change", "Each sign change", "points", "POINTS_SIGN_CHANGE"),
        _score("cash_share", "Cash increase counted above", "share of the prior balance", "CASH_INCREASE_SHARE"),
        _score("points_cash", "Cash increase", "points", "POINTS_CASH_INCREASE"),
        _score("points_cost_growth", "Cost of goods sold grew faster than net sales", "points", "POINTS_COST_GROWTH"),
        _score(
            "concentration_share",
            "One revenue account counted above",
            "share of net sales",
            "REVENUE_CONCENTRATION_SHARE",
        ),
        _score("points_concentration", "One large revenue account", "points", "POINTS_REVENUE_CONCENTRATION"),
        _score("high_growth_percent", "High change counted above", "percent", "HIGH_GROWTH_PERCENT"),
        _score("points_high_growth", "Each account with a high change", "points", "POINTS_HIGH_GROWTH"),
        _score("max_high_growth", "High changes, at most", "points", "MAX_HIGH_GROWTH"),
        _score("points_dormant", "Each dormant account, when there is no floor", "points", "POINTS_DORMANT"),
        _score("points_new_closed", "Each new or closed account", "points", "POINTS_NEW_CLOSED"),
        _score("max_new_closed", "New and closed accounts, at most", "points", "MAX_NEW_CLOSED"),
        _score("score_max", "Highest score", "points", "SCORE_MAX"),
        fixed("tier_bands", SCORING_KEY, "Diagnostic tiers, by score", "", tier_bands),
    ),
)
