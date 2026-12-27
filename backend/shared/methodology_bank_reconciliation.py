"""What bank reconciliation records about its methodology (Sprint 1098)."""

from __future__ import annotations

import bank_reconciliation as bank
from shared.methodology_common import AMOUNT, DAYS, tier_bands
from shared.methodology_record import SCORING_KEY, FixedRuleSpec, MethodologySpec, constant, fixed, setting, withheld
from tools_registry import BatteryTest

MATCHING = "Matching"
OUTSTANDING = "Outstanding items"
SUGGESTED = "Suggested entries"


def _rule(key: str, group: str, name: str, unit: str, attribute: str) -> FixedRuleSpec:
    return constant(key, group, name, unit, bank, attribute)


def _points(key: str, name: str) -> FixedRuleSpec:
    return fixed(f"points_{key}", SCORING_KEY, name, "points", lambda: bank.SCORE_POINTS[key])


BANK_RECONCILIATION_METHODOLOGY = MethodologySpec(
    tool="bank_reconciliation",
    prefix="BR",
    config_cls=bank.BankRecConfig,
    standards=("ISA 500", "ISA 240"),
    logic_sources=(
        "bank_reconciliation.py",
        "shared/monetary.py",
        "shared/parsing_helpers.py",
        "shared/testing_enums.py",
    ),
    battery=(
        BatteryTest("stale_deposits", "Stale Deposits", "structural"),
        BatteryTest("stale_checks", "Stale Checks", "structural"),
        BatteryTest("nsf_items", "NSF / Returned Items", "advanced"),
        BatteryTest("interbank_transfers", "Interbank Transfers", "advanced"),
        BatteryTest("high_value_transactions", "High Value Transactions", "structural"),
    ),
    groups=(MATCHING, OUTSTANDING, SUGGESTED),
    settings=(
        setting("amount_tolerance", MATCHING, "Amount difference allowed", AMOUNT),
        setting("date_tolerance_days", MATCHING, "Days between the two dates allowed", DAYS),
        setting(
            "split_match_max_candidates", MATCHING, "Split matching: ledger items searched for each bank item", "items"
        ),
        setting("interbank_transfer_threshold", "interbank_transfers", "Both sides at least", AMOUNT),
        setting("interbank_pair_tolerance", "interbank_transfers", "Difference between the two sides allowed", AMOUNT),
        setting("materiality", "high_value_transactions", "Flagged from (materiality)", AMOUNT),
        setting("performance_materiality", SCORING_KEY, "Performance materiality", AMOUNT),
    ),
    fixed_rules=(
        _rule("split_max_size", MATCHING, "Split matching: most ledger items combined", "items", "_MAX_SPLIT_SET_SIZE"),
        _rule("stale_deposit_days", "stale_deposits", "Flagged when outstanding more than", DAYS, "STALE_DEPOSIT_DAYS"),
        _rule("stale_deposit_high", "stale_deposits", "High severity above", DAYS, "STALE_DEPOSIT_HIGH_DAYS"),
        _rule("stale_check_days", "stale_checks", "Flagged when outstanding more than", DAYS, "STALE_CHECK_DAYS"),
        withheld(
            "nsf_words",
            "nsf_items",
            "Words searched for in descriptions",
            "word patterns",
            lambda: list(bank._NSF_WORDS),
        ),
        _rule("aging_first", OUTSTANDING, "First aging count: older than", DAYS, "AGING_FIRST_DAYS"),
        _rule("aging_second", OUTSTANDING, "Second aging count: older than", DAYS, "AGING_SECOND_DAYS"),
        withheld(
            "entry_phrases",
            SUGGESTED,
            "Bank descriptions that lead to a suggested entry",
            "phrases",
            lambda: [f"{phrase} {kind.value}" for phrases, kind, *_ in bank._JE_CLASSIFIERS for phrase in phrases],
        ),
        _rule(
            "difference_tolerance", SCORING_KEY, "Unexplained difference counted above", AMOUNT, "DIFFERENCE_TOLERANCE"
        ),
        _points("difference", "Unexplained difference"),
        _points("difference_above_performance_materiality", "And above performance materiality, a further"),
        _rule("outstanding_many", SCORING_KEY, "Many outstanding items: more than", "items", "OUTSTANDING_MANY_COUNT"),
        _points("outstanding_many", "Many outstanding items"),
        _rule("outstanding_some", SCORING_KEY, "Some outstanding items: more than", "items", "OUTSTANDING_SOME_COUNT"),
        _points("outstanding_some", "Some outstanding items"),
        _points("stale_deposits", "Any stale deposit"),
        _points("stale_checks", "Any stale check"),
        _points("nsf_items", "Any item found by the description search"),
        _points("interbank_transfers", "Any same-day transfer pair"),
        _points("high_value_transactions", "Any high-value transaction"),
        _rule("score_max", SCORING_KEY, "Highest score", "points", "SCORE_MAX"),
        fixed("tier_bands", SCORING_KEY, "Diagnostic tiers, by score", "", tier_bands),
    ),
)
