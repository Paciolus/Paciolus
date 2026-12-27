"""Units and scoring rules several tools' methodology specs share (Sprint 1091)."""

from __future__ import annotations

from collections.abc import Sequence

from shared import benford, test_aggregator, testing_enums
from shared.methodology_record import SCORING_KEY, FixedRuleSpec, constant, fixed
from shared.testing_enums import Severity

AMOUNT = "amount"  # in the file's own currency
SHARE = "share (0 to 1)"
SD = "standard deviations"
DAYS = "days"
SWITCH = "on/off"
WEIGHT = "weight (0 to 1)"


def tier_bands() -> str:
    return testing_enums.risk_tier_scale_text("; ")


def severity_weights() -> str:
    return "; ".join(f"{s.value} {w:g}" for s, w in testing_enums.SEVERITY_WEIGHTS.items())


def round_patterns(test_key: str, patterns: Sequence[tuple[float, str, Severity]]) -> FixedRuleSpec:
    """The multiples ``round_amounts.match_round_amount`` looks for, with the severity of each."""
    return fixed(
        "round_patterns",
        test_key,
        "Severity by multiple",
        "",
        lambda: "; ".join(f"{severity.value} at multiples of {int(d)}" for d, _name, severity in patterns),
    )


def zscore_severity(test_key: str) -> tuple[FixedRuleSpec, ...]:
    """The severity cut-offs of ``testing_enums.zscore_to_severity``, for a test that calls it."""
    return (
        constant(f"{test_key}_high", test_key, "High severity above", SD, testing_enums, "ZSCORE_HIGH_ABOVE"),
        constant(f"{test_key}_medium", test_key, "Medium severity above", SD, testing_enums, "ZSCORE_MEDIUM_ABOVE"),
    )


def benford_bands(test_key: str) -> tuple[FixedRuleSpec, ...]:
    return (
        constant("benford_mad_close", test_key, "Close conformity below", "MAD", benford, "BENFORD_MAD_CONFORMING"),
        constant("benford_mad_acceptable", test_key, "Acceptable below", "MAD", benford, "BENFORD_MAD_ACCEPTABLE"),
        constant(
            "benford_mad_marginal",
            test_key,
            "Marginally acceptable below; nonconforming from",
            "MAD",
            benford,
            "BENFORD_MAD_MARGINALLY_ACCEPTABLE",
        ),
    )


def scoring_rules(rows: str, *, multi_flag: FixedRuleSpec | None = None, basis: str = "") -> tuple[FixedRuleSpec, ...]:
    """The rules of ``test_aggregator.calculate_composite_score`` as it scores a tool.

    ``rows`` names what one tested row is. ``multi_flag`` replaces the shared minimum for a tool that
    passes its own. ``basis`` states the base score when a tool does not use the average flag rate.
    """
    a = test_aggregator
    return (
        fixed(
            "score_basis",
            SCORING_KEY,
            "Base score",
            "",
            lambda: basis or "average flag rate of the tests that ran, weighted by test severity, times 100",
        ),
        fixed("severity_weights", SCORING_KEY, "Severity weights", "", severity_weights),
        fixed("tier_bands", SCORING_KEY, "Diagnostic tiers, by score", "", tier_bands),
        multi_flag
        or constant(
            "multi_flag_min", SCORING_KEY, f"Multiple flags: {rows} with at least", "flags", a, "MULTI_FLAG_MIN_FLAGS"
        ),
        constant(
            "multi_flag_uplift",
            SCORING_KEY,
            f"Multiple flags: score raised by their share of {rows} times",
            "",
            a,
            "MULTI_FLAG_UPLIFT",
        ),
        constant(
            "floor_moderate", SCORING_KEY, f"Lowest score with any high-severity {rows}", "score", a, "FLOOR_MODERATE"
        ),
        constant(
            "floor_elevated",
            SCORING_KEY,
            f"Lowest score with enough high-severity {rows} (next two rows)",
            "score",
            a,
            "FLOOR_ELEVATED",
        ),
        constant(
            "floor_elevated_share", SCORING_KEY, f"Elevated: share of {rows} at least", SHARE, a, "_ELEVATED_HIGH_SHARE"
        ),
        constant("floor_elevated_rows", SCORING_KEY, f"Elevated: and {rows} at least", rows, a, "_ELEVATED_MIN_ROWS"),
        constant(
            "floor_high",
            SCORING_KEY,
            f"Lowest score with many high-severity {rows} (next two rows)",
            "score",
            a,
            "FLOOR_HIGH",
        ),
        constant("floor_high_share", SCORING_KEY, f"High: share of {rows} at least", SHARE, a, "_HIGH_HIGH_SHARE"),
        constant("floor_high_rows", SCORING_KEY, f"High: and {rows} at least", rows, a, "_HIGH_MIN_ROWS"),
    )


SHARED_LOGIC = (
    "shared/monetary.py",
    "shared/parsing_helpers.py",
    "shared/test_aggregator.py",
    "shared/testing_enums.py",
)
