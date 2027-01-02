"""
Each finding names its rule and the thresholds it ran with.

The rule statement and its source live in one place, the Sources & Methodology
catalog (``frontend/src/content/methodology-sources.ts``, checked against
``standards_registry.py`` by ``tests/test_methodology_sources.py``). The app shows
that approved text beside each finding. What the catalog cannot know is the
threshold *this run* used: a saved setting or the materiality entered for the run
can differ from the defaults its prose states. This module reports those values,
read from the engine's own config or constants at run time, never retyped.

Two producers:

* ``TB_RULE`` names (``rule_ref``) — each trial-balance detector tags its finding
  with the catalog rule it applies and the parameters it used; the merger keeps
  every rule when it folds several findings for one account into one row.
* ``JE_TEST_PARAMETERS`` — for each Journal Entry Testing test, the config fields
  it reads, labelled. ``tests/test_rule_basis.py`` checks every listed
  attribute is read by that test's function, so a label cannot outlive the code.

Values are strings, formatted here, so the app and any later memo show the same
text. Nothing in a parameter comes from the uploaded file.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

# ═══════════════════════════════════════════════════════════════
# Formatting
# ═══════════════════════════════════════════════════════════════


def money(value: float | Decimal) -> str:
    """$10,000 for whole amounts, $0.01 / $12,500.50 otherwise."""
    d = Decimal(str(value))
    if d == d.to_integral_value():
        return f"${d:,.0f}"
    return f"${d:,.2f}"


def percent(value: float) -> str:
    """0.25 -> 25%; 0.025 -> 2.5%."""
    pct = Decimal(str(value)) * 100
    if pct == pct.to_integral_value():
        return f"{pct:.0f}%"
    return f"{pct.normalize():f}%"


def number(value: float | int) -> str:
    """3.0 -> 3; 2.5 -> 2.5; 300 -> 300."""
    d = Decimal(str(value))
    if d == d.to_integral_value():
        return f"{d:,.0f}"
    return f"{d.normalize():f}"


def param(label: str, value: str) -> dict[str, str]:
    return {"label": label, "value": value}


def materiality_param(materiality_threshold: float | Decimal) -> dict[str, str]:
    return param("Materiality threshold (this run)", money(materiality_threshold))


# ═══════════════════════════════════════════════════════════════
# Trial balance diagnostics
# ═══════════════════════════════════════════════════════════════

# Catalog `test` names (methodology-sources.ts, toolKey 'trial_balance') that a
# TB finding can name. The backend test checks each one exists in the catalog.
TB_RULES: tuple[str, ...] = (
    "Trial balance in balance",
    "Abnormal balance direction",
    "Round-number balances",
    "Suspense and clearing accounts",
    "Category concentration",
    "Revenue and expense concentration",
    "Related-party accounts",
    "Intercompany imbalance (single TB)",
    "Equity signals",
)


def rule_ref(rule: str, *parameters: dict[str, str]) -> dict[str, Any]:
    """One rule a TB finding applied, with the parameters it ran with."""
    if rule not in TB_RULES:
        raise ValueError(f"unknown TB rule: {rule!r}")
    return {"rule": rule, "parameters": list(parameters)}


def merge_rules(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Add ``source``'s rules to ``target`` (the merged row), skipping repeats."""
    rules = target.setdefault("rules", [])
    seen = {r["rule"] for r in rules}
    for r in source.get("rules", []):
        if r["rule"] not in seen:
            rules.append(r)
            seen.add(r["rule"])


# ═══════════════════════════════════════════════════════════════
# Journal Entry Testing
# ═══════════════════════════════════════════════════════════════


@dataclass(frozen=True)
class ConfigParam:
    """A labelled value computed from the run's config."""

    label: str
    attrs: tuple[str, ...]
    render: Callable[[Any], str]


def _hours(c: Any) -> str:
    return f"{c.after_hours_end:02d}:00\u2013{c.after_hours_start:02d}:00"


def _severity_by_amount(attr: str) -> Callable[[Any], str]:
    def render(c: Any) -> str:
        from services.audit.je_testing.analysis import LARGE_AMOUNT_MEDIUM_DIVISOR  # that module imports this one

        high = getattr(c, attr)
        return f"HIGH at {money(high)}, MEDIUM at {money(high / LARGE_AMOUNT_MEDIUM_DIVISOR)}"

    return render


JE_TEST_PARAMETERS: dict[str, tuple[ConfigParam, ...]] = {
    "unbalanced_entries": (ConfigParam("Tolerance", ("balance_tolerance",), lambda c: money(c.balance_tolerance)),),
    "missing_fields": (),
    "duplicate_entries": (),
    "round_amounts": (
        ConfigParam("Smallest amount checked", ("round_amount_threshold",), lambda c: money(c.round_amount_threshold)),
        ConfigParam("Most lines listed", ("round_amount_max_flags",), lambda c: number(c.round_amount_max_flags)),
    ),
    "unusual_amounts": (
        ConfigParam(
            "Flagged above",
            ("unusual_amount_stddev",),
            lambda c: f"{number(c.unusual_amount_stddev)} standard deviations",
        ),
        ConfigParam(
            "Lines needed per account", ("unusual_amount_min_entries",), lambda c: number(c.unusual_amount_min_entries)
        ),
    ),
    "benford_law": (
        ConfigParam("Amounts needed", ("benford_min_entries",), lambda c: number(c.benford_min_entries)),
        ConfigParam("Smallest amount counted", ("benford_min_amount",), lambda c: money(c.benford_min_amount)),
        ConfigParam(
            "Orders of magnitude needed",
            ("benford_min_magnitude_range",),
            lambda c: number(c.benford_min_magnitude_range),
        ),
    ),
    "weekend_postings": (
        ConfigParam(
            "Severity by amount",
            ("weekend_large_amount_threshold",),
            _severity_by_amount("weekend_large_amount_threshold"),
        ),
    ),
    "month_end_clustering": (
        ConfigParam("Month-end window", ("month_end_days",), lambda c: f"last {number(c.month_end_days)} days"),
        ConfigParam(
            "Volume ratio flagged",
            ("month_end_volume_multiplier",),
            lambda c: f"more than {number(c.month_end_volume_multiplier)}\u00d7",
        ),
        ConfigParam(
            "Months needed for the comparison",
            ("month_end_baseline_min_months",),
            lambda c: number(c.month_end_baseline_min_months),
        ),
        ConfigParam(
            "Modified z-score cut-off",
            ("month_end_outlier_modified_z",),
            lambda c: number(c.month_end_outlier_modified_z),
        ),
        ConfigParam(
            "Points above the typical month",
            ("month_end_outlier_min_gap",),
            lambda c: number(Decimal(str(c.month_end_outlier_min_gap)) * 100),
        ),
    ),
    "single_user_high_volume": (
        ConfigParam(
            "Share of lines flagged",
            ("single_user_volume_pct",),
            lambda c: f"more than {percent(c.single_user_volume_pct)}",
        ),
        ConfigParam("Lines listed per user", ("single_user_max_flags",), lambda c: number(c.single_user_max_flags)),
    ),
    "after_hours_postings": (
        ConfigParam("Business hours", ("after_hours_start", "after_hours_end"), _hours),
        ConfigParam(
            "HIGH above",
            ("after_hours_large_threshold",),
            lambda c: money(c.after_hours_large_threshold),
        ),
    ),
    "numbering_gaps": (
        ConfigParam("Smallest gap flagged", ("numbering_gap_min_size",), lambda c: number(c.numbering_gap_min_size)),
    ),
    "backdated_entries": (
        ConfigParam(
            "Days between entry and posting date",
            ("backdate_days_threshold",),
            lambda c: f"{number(c.backdate_days_threshold)} or more",
        ),
    ),
    "suspicious_keywords": (
        ConfigParam(
            "Keyword confidence needed",
            ("suspicious_keyword_threshold",),
            lambda c: f"{c.suspicious_keyword_threshold:.2f}",
        ),
    ),
    "holiday_postings": (
        ConfigParam(
            "Severity by amount",
            ("holiday_large_amount_threshold",),
            _severity_by_amount("holiday_large_amount_threshold"),
        ),
    ),
    "reciprocal_entries": (
        ConfigParam(
            "Days apart", ("reciprocal_days_window",), lambda c: f"{number(c.reciprocal_days_window)} or fewer"
        ),
        ConfigParam("Smallest amount checked", ("reciprocal_min_amount",), lambda c: money(c.reciprocal_min_amount)),
    ),
    "just_below_threshold": (
        ConfigParam(
            "Approval limits",
            ("approval_thresholds",),
            lambda c: ", ".join(money(t) for t in c.approval_thresholds),
        ),
        ConfigParam(
            "Within",
            ("threshold_proximity_pct",),
            lambda c: f"{percent(c.threshold_proximity_pct)} below a limit",
        ),
    ),
    "account_frequency_anomaly": (
        ConfigParam(
            "Flagged above",
            ("frequency_anomaly_stddev",),
            lambda c: f"{number(c.frequency_anomaly_stddev)} standard deviations",
        ),
        ConfigParam(
            "Months needed per account",
            ("frequency_anomaly_min_periods",),
            lambda c: number(c.frequency_anomaly_min_periods),
        ),
    ),
    "description_length_anomaly": (
        ConfigParam(
            "Flagged below",
            ("desc_length_stddev",),
            lambda c: f"{number(c.desc_length_stddev)} standard deviations",
        ),
        ConfigParam(
            "Lines needed per account", ("desc_length_min_entries",), lambda c: number(c.desc_length_min_entries)
        ),
    ),
    "unusual_account_combinations": (
        ConfigParam(
            "Pairings seen",
            ("unusual_combo_max_frequency",),
            lambda c: f"{number(c.unusual_combo_max_frequency)} times or fewer",
        ),
        ConfigParam(
            "Journal entries needed",
            ("unusual_combo_min_total_entries",),
            lambda c: number(c.unusual_combo_min_total_entries),
        ),
    ),
}


def config_parameters(table: dict[str, tuple[ConfigParam, ...]], test_key: str, config: Any) -> list[dict[str, str]]:
    """The labelled parameters ``test_key`` ran with, read from ``config``."""
    return [param(p.label, p.render(config)) for p in table.get(test_key, ())]
