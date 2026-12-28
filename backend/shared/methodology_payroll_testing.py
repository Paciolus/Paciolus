"""What payroll testing records about its methodology (Sprint 1092)."""

from __future__ import annotations

from services.audit.payroll_testing import analysis as pr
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
from shared.methodology_record import MethodologySpec, constant, fixed, setting, withheld

ENTRIES = "entries"


def _own_cadence() -> str:
    share_of, share_in = pr.OWN_CADENCE_REGULAR_SHARE
    return f"{share_of} of every {share_in} of their intervals, at least"


PAYROLL_METHODOLOGY = MethodologySpec(
    tool="payroll_testing",
    prefix="PR",
    config_cls=pr.PayrollTestingConfig,
    standards=("ISA 240", "AS 2401", "ISA 500", "ACFE 2026", "Nigrini 2012"),
    logic_sources=(
        "shared/keyword_match.py",
        "services/audit/payroll_testing/analysis.py",
        "shared/benford.py",
        "shared/fuzzy_match.py",
        "shared/round_amounts.py",
        *SHARED_LOGIC,
    ),
    enabled_by={
        "PR-T4": "pay_after_term_enabled",
        "PR-T5": "check_number_gap_enabled",
        "PR-T7": "frequency_enabled",
        "PR-T8": "enable_benford",
        "PR-T9": "enable_ghost",
        "PR-T10": "enable_duplicates",
        "PR-T11": "enable_tax_id_duplicates",
    },
    excluded_fields={"duplicate_name_similarity": "no test reads it: names are compared exactly"},
    settings=(
        setting("round_amount_threshold", "PR-T3", "Minimum amount", AMOUNT),
        setting("round_amount_max_flags", "PR-T3", "Most flags listed", ENTRIES),
        setting("pay_after_term_enabled", "PR-T4", "Test switched on", SWITCH),
        setting("check_number_gap_enabled", "PR-T5", "Test switched on", SWITCH),
        setting("check_number_gap_min_size", "PR-T5", "Smallest step between numbers flagged", "numbers"),
        setting("unusual_pay_stddev", "PR-T6", "Flagged from", SD),
        setting("unusual_pay_min_entries", "PR-T6", "Minimum entries per department", ENTRIES),
        setting("frequency_enabled", "PR-T7", "Test switched on", SWITCH),
        setting(
            "frequency_deviation_threshold",
            "PR-T7",
            "Deviation from the expected interval allowed",
            "share of interval",
        ),
        setting("enable_benford", "PR-T8", "Test switched on", SWITCH),
        setting("benford_min_entries", "PR-T8", "Minimum population", ENTRIES),
        setting("benford_min_magnitude_range", "PR-T8", "Minimum range of amounts", "orders of magnitude"),
        setting("enable_ghost", "PR-T9", "Test switched on", SWITCH),
        setting("ghost_min_indicators", "PR-T9", "Flagged from", "indicators"),
        setting("enable_duplicates", "PR-T10", "Test switched on", SWITCH),
        setting("address_similarity_threshold", "PR-T10", "Address similarity at least", SHARE),
        setting("enable_tax_id_duplicates", "PR-T11", "Test switched on", SWITCH),
    ),
    fixed_rules=(
        constant("gross_to_net_tolerance", "PR-T13", "Difference allowed", AMOUNT, pr, "GROSS_TO_NET_TOLERANCE"),
        constant("gross_to_net_high", "PR-T13", "High severity above", AMOUNT, pr, "GROSS_TO_NET_HIGH_DIFFERENCE"),
        round_patterns("PR-T3", pr.ROUND_AMOUNT_PATTERNS_4TIER),
        constant("term_high", "PR-T4", "High severity above", DAYS, pr, "PAY_AFTER_TERM_HIGH_DAYS"),
        constant("term_medium", "PR-T4", "Medium severity above", DAYS, pr, "PAY_AFTER_TERM_MEDIUM_DAYS"),
        constant("check_gap_high", "PR-T5", "High severity above", "numbers", pr, "CHECK_GAP_HIGH"),
        constant("check_gap_medium", "PR-T5", "Medium severity above", "numbers", pr, "CHECK_GAP_MEDIUM"),
        *zscore_severity("PR-T6"),
        constant(
            "cadence_max_interval",
            "PR-T7",
            "Longest interval counted towards the usual interval",
            DAYS,
            pr,
            "CADENCE_MAX_INTERVAL_DAYS",
        ),
        constant(
            "frequency_min_dates", "PR-T7", "Minimum dated entries per employee", ENTRIES, pr, "FREQUENCY_MIN_PAY_DATES"
        ),
        fixed("own_cadence", "PR-T7", "Employee measured against a longer interval of their own", "", _own_cadence),
        constant(
            "frequency_medium",
            "PR-T7",
            "Medium severity when the interval is below",
            "share of expected interval",
            pr,
            "FREQUENCY_MEDIUM_SHARE",
        ),
        constant("benford_min_amount", "PR-T8", "Minimum amount", AMOUNT, pr, "BENFORD_MIN_AMOUNT"),
        *benford_bands("PR-T8"),
        constant(
            "single_entry_share",
            "PR-T9",
            "A single pay entry counts only when the share of employees with one is below",
            SHARE,
            pr,
            "SINGLE_ENTRY_UNUSUAL_SHARE",
        ),
        withheld(
            "executive_titles",
            "PR-T9",
            "Job titles in the HR file treated as senior management",
            "job-title words",
            lambda: [marker.strip() for marker in pr.HR_EXECUTIVE_MARKERS],
        ),
        constant("ghost_high", "PR-T9", "High severity from", "indicators", pr, "GHOST_HIGH_INDICATORS"),
        constant(
            "address_min_length",
            "PR-T10",
            "Addresses compared when longer than",
            "characters",
            pr,
            "ADDRESS_MIN_LENGTH",
        ),
        *scoring_rules(ENTRIES, basis="severity weights of the listed flags, divided by the entries tested, times 100"),
    ),
)
