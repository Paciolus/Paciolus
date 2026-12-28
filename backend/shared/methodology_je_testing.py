"""What journal entry testing records about its methodology (Sprint 1088).

One ``setting`` per ``JETestingConfig`` field the tests read, one ``fixed`` per cut-off no setting
changes. Every value is read from the config or constant the engine reads; nothing is typed here.
"""

from __future__ import annotations

from services.audit.je_testing import analysis as je
from shared import benford, test_aggregator, testing_enums
from shared.holiday_calendar import COMMONLY_WORKED_HOLIDAYS
from shared.methodology_record import SCORING_KEY, MethodologySpec, fixed, setting, withheld

AMOUNT = "amount"  # in the file's own currency
SHARE = "share (0 to 1)"
SD = "standard deviations"
DAYS = "days"
HOUR = "hour (0 to 23)"
SWITCH = "on/off"


def _round_patterns() -> str:
    return "; ".join(f"{sev.value} at multiples of {int(d)}" for d, _name, sev in je.ROUND_AMOUNT_PATTERNS)


def _keywords() -> list[str]:
    return [f"{word} {weight:g}" for word, weight, _phrase in je.SUSPICIOUS_KEYWORDS]


def _tier_bands() -> str:
    return testing_enums.risk_tier_scale_text("; ")


def _severity_weights() -> str:
    return "; ".join(f"{s.value} {w:g}" for s, w in testing_enums.SEVERITY_WEIGHTS.items())


def _reciprocal_severities() -> str:
    """The severity of each class of pair, asked of the engine's own classifier."""
    d = je.date
    cases = (
        ("same month", d(2025, 6, 2), d(2025, 6, 3)),
        ("first day of the next month", d(2025, 6, 30), d(2025, 7, 1)),
        ("other cross-month", d(2025, 6, 30), d(2025, 7, 2)),
    )
    return "; ".join(
        f"{label}: {je._categorize_reversal(a, b, False)[1].value}, "
        f"{je._categorize_reversal(a, b, True)[1].value} across accounts"
        for label, a, b in cases
    )


JE_METHODOLOGY = MethodologySpec(
    tool="journal_entry_testing",
    prefix="JE",
    config_cls=je.JETestingConfig,
    # ISA 240, AS 2401 and Nigrini are the tool's standards; the other two are the sources of the
    # month-end comparison (T8) and the holiday calendar (T19).
    standards=("AS 2401", "ISA 240", "Nigrini 2012", "Iglewicz & Hoaglin 1993", "5 U.S.C. §6103"),
    logic_sources=(
        "services/audit/je_testing/analysis.py",
        "shared/benford.py",
        "shared/holiday_calendar.py",
        "shared/monetary.py",
        "shared/parsing_helpers.py",
        "shared/round_amounts.py",
        "shared/test_aggregator.py",
        "shared/testing_enums.py",
    ),
    enabled_by={
        "weekend_postings": "weekend_posting_enabled",
        "after_hours_postings": "after_hours_enabled",
        "numbering_gaps": "numbering_gap_enabled",
        "backdated_entries": "backdate_enabled",
        "suspicious_keywords": "suspicious_keyword_enabled",
        "holiday_postings": "holiday_posting_enabled",
        "reciprocal_entries": "reciprocal_enabled",
        "just_below_threshold": "threshold_proximity_enabled",
        "account_frequency_anomaly": "frequency_anomaly_enabled",
        "description_length_anomaly": "desc_length_enabled",
        "unusual_account_combinations": "unusual_combo_enabled",
    },
    excluded_fields={
        "sampling_default_rate": "No test reads it; stratified sampling is a separate run with its own rate.",
    },
    settings=(
        setting("balance_tolerance", "unbalanced_entries", "Debit and credit difference allowed", AMOUNT),
        setting("round_amount_threshold", "round_amounts", "Minimum amount", AMOUNT),
        setting("round_amount_max_flags", "round_amounts", "Most flags listed", "entries"),
        setting("unusual_amount_stddev", "unusual_amounts", "Flagged above", SD),
        setting("unusual_amount_min_entries", "unusual_amounts", "Minimum entries per account", "entries"),
        setting("benford_min_entries", "benford_law", "Minimum population", "entries"),
        setting("benford_min_magnitude_range", "benford_law", "Minimum range of amounts", "orders of magnitude"),
        setting("benford_min_amount", "benford_law", "Minimum amount", AMOUNT),
        setting("weekend_posting_enabled", "weekend_postings", "Test switched on", SWITCH),
        setting("weekend_large_amount_threshold", "weekend_postings", "High severity from", AMOUNT),
        setting("month_end_days", "month_end_clustering", "Days counted as month-end", DAYS),
        setting("month_end_volume_multiplier", "month_end_clustering", "Flagged above", "times average daily volume"),
        setting(
            "month_end_baseline_min_months", "month_end_clustering", "Months needed for the client comparison", "months"
        ),
        setting(
            "month_end_outlier_modified_z",
            "month_end_clustering",
            "Client comparison: flagged from",
            "modified z-score",
        ),
        setting(
            "month_end_outlier_min_gap", "month_end_clustering", "Client comparison: minimum gap above median", SHARE
        ),
        setting("single_user_volume_pct", "single_user_high_volume", "Flagged above, of all entries", SHARE),
        setting("single_user_max_flags", "single_user_high_volume", "Most entries flagged per user", "entries"),
        setting("after_hours_enabled", "after_hours_postings", "Test switched on", SWITCH),
        setting("after_hours_start", "after_hours_postings", "Business hours end", HOUR),
        setting("after_hours_end", "after_hours_postings", "Business hours start", HOUR),
        setting("after_hours_large_threshold", "after_hours_postings", "High severity above", AMOUNT),
        setting("numbering_gap_enabled", "numbering_gaps", "Test switched on", SWITCH),
        setting("numbering_gap_min_size", "numbering_gaps", "Smallest step between numbers flagged", "numbers"),
        setting("backdate_enabled", "backdated_entries", "Test switched on", SWITCH),
        setting("backdate_days_threshold", "backdated_entries", "Flagged from", DAYS),
        setting("suspicious_keyword_enabled", "suspicious_keywords", "Test switched on", SWITCH),
        setting("suspicious_keyword_threshold", "suspicious_keywords", "Minimum keyword weight", "weight (0 to 1)"),
        setting("holiday_posting_enabled", "holiday_postings", "Test switched on", SWITCH),
        setting("holiday_large_amount_threshold", "holiday_postings", "High severity from", AMOUNT),
        setting("holiday_excluded_names", "holiday_postings", "Federal holidays left out", "holidays"),
        setting("holiday_additional_dates", "holiday_postings", "Client closure days added", "dates"),
        setting("reciprocal_enabled", "reciprocal_entries", "Test switched on", SWITCH),
        setting("reciprocal_days_window", "reciprocal_entries", "Most days between the two entries", DAYS),
        setting("reciprocal_min_amount", "reciprocal_entries", "Minimum amount", AMOUNT),
        setting("threshold_proximity_enabled", "just_below_threshold", "Test switched on", SWITCH),
        setting("threshold_proximity_pct", "just_below_threshold", "Distance below a limit that is flagged", SHARE),
        setting("approval_thresholds", "just_below_threshold", "Approval limits", AMOUNT),
        setting("frequency_anomaly_enabled", "account_frequency_anomaly", "Test switched on", SWITCH),
        setting("frequency_anomaly_stddev", "account_frequency_anomaly", "Flagged above", SD),
        setting("frequency_anomaly_min_periods", "account_frequency_anomaly", "Minimum months per account", "months"),
        setting("desc_length_enabled", "description_length_anomaly", "Test switched on", SWITCH),
        setting("desc_length_min_entries", "description_length_anomaly", "Minimum entries per account", "entries"),
        setting("desc_length_stddev", "description_length_anomaly", "Flagged below the mean by more than", SD),
        setting("unusual_combo_enabled", "unusual_account_combinations", "Test switched on", SWITCH),
        setting(
            "unusual_combo_max_frequency", "unusual_account_combinations", "Pairing is rare when seen at most", "times"
        ),
        setting(
            "unusual_combo_min_total_entries", "unusual_account_combinations", "Minimum population", "journal entries"
        ),
    ),
    fixed_rules=(
        fixed(
            "unbalanced_high",
            "unbalanced_entries",
            "High severity above",
            AMOUNT,
            lambda: je.UNBALANCED_HIGH_DIFFERENCE,
        ),
        fixed(
            "unbalanced_medium",
            "unbalanced_entries",
            "Medium severity above",
            AMOUNT,
            lambda: je.UNBALANCED_MEDIUM_DIFFERENCE,
        ),
        fixed("round_patterns", "round_amounts", "Severity by multiple", "", _round_patterns),
        fixed("unusual_high", "unusual_amounts", "High severity above", SD, lambda: testing_enums.ZSCORE_HIGH_ABOVE),
        fixed(
            "unusual_medium", "unusual_amounts", "Medium severity above", SD, lambda: testing_enums.ZSCORE_MEDIUM_ABOVE
        ),
        fixed(
            "benford_mad_close", "benford_law", "Close conformity below", "MAD", lambda: benford.BENFORD_MAD_CONFORMING
        ),
        fixed(
            "benford_mad_acceptable", "benford_law", "Acceptable below", "MAD", lambda: benford.BENFORD_MAD_ACCEPTABLE
        ),
        fixed(
            "benford_mad_marginal",
            "benford_law",
            "Marginally acceptable below; nonconforming from",
            "MAD",
            lambda: benford.BENFORD_MAD_MARGINALLY_ACCEPTABLE,
        ),
        fixed(
            "weekend_medium",
            "weekend_postings",
            "Medium severity from the high-severity amount divided by",
            "",
            lambda: je.LARGE_AMOUNT_MEDIUM_DIVISOR,
        ),
        fixed(
            "month_end_min_entries",
            "month_end_clustering",
            "Minimum entries for a month to be tested",
            "entries",
            lambda: je.MONTH_END_MIN_MONTH_ENTRIES,
        ),
        fixed(
            "month_end_severe",
            "month_end_clustering",
            "One severity higher above",
            "times average daily volume",
            lambda: je.MONTH_END_SEVERE_RATIO,
        ),
        fixed(
            "single_user_high",
            "single_user_high_volume",
            "High severity above",
            SHARE,
            lambda: je.SINGLE_USER_HIGH_SHARE,
        ),
        fixed(
            "after_hours_medium",
            "after_hours_postings",
            "Medium severity above",
            AMOUNT,
            lambda: je.AFTER_HOURS_MEDIUM_AMOUNT,
        ),
        fixed("numbering_gap_high", "numbering_gaps", "High severity above", "numbers", lambda: je.NUMBERING_GAP_HIGH),
        fixed(
            "numbering_gap_medium",
            "numbering_gaps",
            "Medium severity above",
            "numbers",
            lambda: je.NUMBERING_GAP_MEDIUM,
        ),
        fixed("backdate_high", "backdated_entries", "High severity above", DAYS, lambda: je.BACKDATE_HIGH_DAYS),
        fixed("backdate_medium", "backdated_entries", "Medium severity above", DAYS, lambda: je.BACKDATE_MEDIUM_DAYS),
        withheld("keywords", "suspicious_keywords", "Keywords and weights", "keywords with weights", _keywords),
        fixed(
            "keyword_high_weight",
            "suspicious_keywords",
            "High severity: weight at least",
            "weight (0 to 1)",
            lambda: je.KEYWORD_HIGH_CONFIDENCE,
        ),
        fixed(
            "keyword_high_amount",
            "suspicious_keywords",
            "High severity: and amount above",
            AMOUNT,
            lambda: je.KEYWORD_HIGH_AMOUNT,
        ),
        fixed(
            "keyword_medium_weight",
            "suspicious_keywords",
            "Medium severity: weight at least",
            "weight (0 to 1)",
            lambda: je.KEYWORD_MEDIUM_CONFIDENCE,
        ),
        fixed(
            "keyword_medium_amount",
            "suspicious_keywords",
            "Medium severity: or amount above",
            AMOUNT,
            lambda: je.KEYWORD_MEDIUM_AMOUNT,
        ),
        fixed(
            "holiday_medium",
            "holiday_postings",
            "Medium severity from the high-severity amount divided by",
            "",
            lambda: je.LARGE_AMOUNT_MEDIUM_DIVISOR,
        ),
        fixed(
            "holiday_commonly_worked",
            "holiday_postings",
            "Always low severity",
            "holidays",
            lambda: COMMONLY_WORKED_HOLIDAYS,
        ),
        fixed("reciprocal_severity", "reciprocal_entries", "Severity by timing", "", _reciprocal_severities),
        fixed(
            "threshold_high",
            "just_below_threshold",
            "High severity when the limit is at least",
            AMOUNT,
            lambda: je.THRESHOLD_HIGH_LIMIT,
        ),
        fixed(
            "split_max_pieces",
            "just_below_threshold",
            "Split entries: high severity with at most",
            "entries",
            lambda: je._SPLIT_MAX_PIECES,
        ),
        fixed(
            "split_min_share",
            "just_below_threshold",
            "Split entries: and each at least this share of the limit",
            SHARE,
            lambda: je._SPLIT_MIN_PIECE_SHARE,
        ),
        fixed(
            "frequency_high", "account_frequency_anomaly", "High severity above", SD, lambda: je.FREQUENCY_HIGH_ZSCORE
        ),
        fixed(
            "desc_length_min_mean",
            "description_length_anomaly",
            "Tested when the account's mean length is above",
            "characters",
            lambda: je.DESC_LENGTH_MIN_MEAN,
        ),
        fixed(
            "desc_length_short",
            "description_length_anomaly",
            "Short when below this share of the mean",
            SHARE,
            lambda: je.DESC_LENGTH_SHORT_SHARE,
        ),
        fixed(
            "unusual_combo_high_amount",
            "unusual_account_combinations",
            "High severity above",
            AMOUNT,
            lambda: je.UNUSUAL_COMBO_HIGH_AMOUNT,
        ),
        fixed(
            "unusual_combo_high_population",
            "unusual_account_combinations",
            "High severity only with at least",
            "journal entries",
            lambda: je._UNUSUAL_COMBO_HIGH_MIN_ENTRIES,
        ),
        fixed("severity_weights", SCORING_KEY, "Severity weights", "", _severity_weights),
        fixed("tier_bands", SCORING_KEY, "Diagnostic tiers, by score", "", _tier_bands),
        fixed(
            "multi_flag_min",
            SCORING_KEY,
            "Multiple flags: lines with at least",
            "flags",
            lambda: test_aggregator.MULTI_FLAG_MIN_FLAGS,
        ),
        fixed(
            "multi_flag_uplift",
            SCORING_KEY,
            "Multiple flags: score raised by their share of lines times",
            "",
            lambda: test_aggregator.MULTI_FLAG_UPLIFT,
        ),
        fixed(
            "floor_moderate",
            SCORING_KEY,
            "Lowest score with any high-severity line, any unbalanced entry or a nonconforming Benford result",
            "score",
            lambda: test_aggregator.FLOOR_MODERATE,
        ),
        fixed(
            "floor_elevated",
            SCORING_KEY,
            "Lowest score with an entry out of balance at high severity, or enough high-severity lines (next two rows)",
            "score",
            lambda: test_aggregator.FLOOR_ELEVATED,
        ),
        fixed(
            "floor_elevated_share",
            SCORING_KEY,
            "Elevated: share of lines at least",
            SHARE,
            lambda: test_aggregator._ELEVATED_HIGH_SHARE,
        ),
        fixed(
            "floor_elevated_rows",
            SCORING_KEY,
            "Elevated: and lines at least",
            "lines",
            lambda: test_aggregator._ELEVATED_MIN_ROWS,
        ),
        fixed(
            "floor_high",
            SCORING_KEY,
            "Lowest score with many high-severity lines (next two rows)",
            "score",
            lambda: test_aggregator.FLOOR_HIGH,
        ),
        fixed(
            "floor_high_share",
            SCORING_KEY,
            "High: share of lines at least",
            SHARE,
            lambda: test_aggregator._HIGH_HIGH_SHARE,
        ),
        fixed(
            "floor_high_rows", SCORING_KEY, "High: and lines at least", "lines", lambda: test_aggregator._HIGH_MIN_ROWS
        ),
    ),
)
