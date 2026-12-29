"""
Shared Test Aggregator — Sprint 152

Parameterized composite score calculation used by all testing engines.
Replaces ~70-80 lines of near-identical scoring logic in each engine.

Supports two normalization modes:
- "max_possible": score = (weighted_flag_rates / max_severity_weights) * 100
  Used by JE, AP, Revenue, FA, Inventory, AR Aging
- "total_entries": score = (total_severity_weighted_flags / total_entries) * 100
  Used by Payroll

NOT used by: Three-Way Match (no composite score function)

Sprint 831 — severity floors. The flag-rate average let a population full of
HIGH-severity flags rate LOW, because a handful of HIGH rows is a tiny rate once
averaged across every test. The CEO approved the conservative position (decision
2, 2026-10-24): the score may never read lower than the most serious flags
support. After the base score, these floors apply:

- any row carrying a HIGH-severity flag            → at least 11 (Moderate)
- HIGH rows ≥ 1% of the population (and ≥ 2 rows)  → at least 26 (Elevated)
- HIGH rows ≥ 5% of the population (and ≥ 5 rows)  → at least 51 (High)

The composite score, its weights, the tier bands and these floors are Paciolus
conventions. No auditing standard prescribes a numeric risk score; the score is
a triage aid for the auditor's own risk assessment (ISA 315 / PCAOB AS 2110),
not a substitute for it. Every floor that raises a score is reported in
``score_basis`` so the reader can see why the score is what it is.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Optional

from shared.plurals import pick, singular
from shared.testing_enums import SEVERITY_WEIGHTS, RiskTier, score_to_risk_tier

# String-keyed severity weights for engines using string severities (Payroll)
_SEVERITY_WEIGHTS_STR: dict[str, float] = {s.value: w for s, w in SEVERITY_WEIGHTS.items()}


def _get_weight(severity_str: str) -> float:
    """Look up severity weight from string value."""
    return _SEVERITY_WEIGHTS_STR.get(severity_str, 1.0)


@dataclass
class CompositeScoreResult:
    """Result of composite score calculation."""

    score: float  # 0-100
    risk_tier: RiskTier
    tests_run: int
    total_entries: int
    total_flagged: int
    flag_rate: float
    flags_by_severity: dict[str, int] = field(default_factory=dict)
    top_findings: list[str] = field(default_factory=list)
    # Sprint 887 (OUT-17): the same flags with their test identifier, in the same order.
    top_flags: list[dict] = field(default_factory=list)
    # Sprint 831: plain-language reasons a floor raised the score (empty when
    # the base score stood on its own).
    score_basis: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 1),
            "risk_tier": self.risk_tier.value,
            "tests_run": self.tests_run,
            "total_entries": self.total_entries,
            "total_flagged": self.total_flagged,
            "flag_rate": round(self.flag_rate, 4),
            "flags_by_severity": self.flags_by_severity,
            "top_findings": self.top_findings,
            "top_flags": self.top_flags,
            "score_basis": self.score_basis,
        }


# Sprint 831 severity floors (Paciolus convention — see module docstring).
FLOOR_MODERATE = 11.0
FLOOR_ELEVATED = 26.0
FLOOR_HIGH = 51.0
_ELEVATED_HIGH_SHARE = 0.01
_ELEVATED_MIN_ROWS = 2
_HIGH_HIGH_SHARE = 0.05
_HIGH_MIN_ROWS = 5
# Sprint 1088: the multi-flag multiplier's two figures, named for the methodology record.
MULTI_FLAG_MIN_FLAGS = 3
MULTI_FLAG_UPLIFT = 0.25


def _pair_flags_by_severity(fe: Any) -> Optional[dict[str, int]]:
    """The pair flags a grouped flagged entry stands for (Sprint 1003), else None."""
    details = getattr(fe, "details", None)
    if isinstance(details, dict):
        value = details.get("pair_flags_by_severity")
        if isinstance(value, dict):
            return value
    return None


def apply_score_floor(score: float, floor: float, reason: str, basis: list[str]) -> float:
    """Raise ``score`` to ``floor`` when it is lower, recording why in ``basis``."""
    if score < floor:
        basis.append(reason)
        return floor
    return score


def severity_floor(high_rows: int, total_entries: int, entity_label: str, score: float, basis: list[str]) -> float:
    """Apply the HIGH-severity floors to ``score``; reasons go to ``basis``."""
    if high_rows <= 0 or total_entries <= 0:
        return score
    share = high_rows / total_entries
    if high_rows >= _HIGH_MIN_ROWS and share >= _HIGH_HIGH_SHARE:
        return apply_score_floor(
            score,
            FLOOR_HIGH,
            f"Raised to High: {high_rows} {entity_label} ({share:.1%}) carry a HIGH-severity flag (5% or more).",
            basis,
        )
    if high_rows >= _ELEVATED_MIN_ROWS and share >= _ELEVATED_HIGH_SHARE:
        return apply_score_floor(
            score,
            FLOOR_ELEVATED,
            f"Raised to Elevated: {high_rows} {entity_label} ({share:.1%}) carry a HIGH-severity flag (1% or more).",
            basis,
        )
    return apply_score_floor(
        score,
        FLOOR_MODERATE,
        f"Raised to Moderate: {high_rows} {pick(high_rows, singular(entity_label), entity_label)} "
        f"{pick(high_rows, 'carries', 'carry')} a HIGH-severity flag.",
        basis,
    )


def calculate_composite_score(
    test_results: list[Any],
    total_entries: int,
    *,
    multi_flag_threshold: int = MULTI_FLAG_MIN_FLAGS,
    row_accessor: Optional[Callable] = None,
    severity_accessor: Optional[Callable] = None,
    test_severity_accessor: Optional[Callable] = None,
    normalization: str = "max_possible",
    top_n: int = 5,
    entity_label: str = "entries",
    severity_floors: bool = True,
) -> CompositeScoreResult:
    """Calculate composite diagnostic score from test results.

    Algorithm (canonical — used identically by 7 engines):
    0. Leave out results marked ``skipped`` (Sprint 1032): a test that did not
       run is not in the score, its multi-flag counts or the top findings
    1. Collect flagged entries, count by severity
    2. Track row→test count mapping for multi-flag detection
    3. Weighted base score via chosen normalization
    4. Multi-flag multiplier: 1.0 + (multi_flag_ratio * 0.25)
    5. Score capped at 100.0
    6. Top findings: sorted by flag_rate, "{test}: N entities flagged (X%)"

    Args:
        test_results: List of test result objects (domain-specific)
        total_entries: Total number of entries tested
        multi_flag_threshold: Min tests per entry for multi-flag multiplier (default 3)
        row_accessor: Extract row identifier from flagged entry. Default: fe.entry.row_number
        severity_accessor: Extract severity string from flagged entry. Default: fe.severity.value
        test_severity_accessor: Extract severity string from test result. Default: tr.severity.value
        normalization: "max_possible" or "total_entries"
        top_n: Max number of top findings to include
        entity_label: Label for entries in top_findings (e.g., "entries", "payments")
        severity_floors: Apply the Sprint 831 HIGH-severity floors (default on;
            off only to inspect the base arithmetic)

    Returns:
        CompositeScoreResult with score, risk tier, flags, and findings
    """
    if normalization not in ("max_possible", "total_entries"):
        raise ValueError(f"Unknown normalization: {normalization}")
    if row_accessor is None:
        row_accessor = lambda fe: fe.entry.row_number
    if severity_accessor is None:
        severity_accessor = lambda fe: fe.severity.value
    if test_severity_accessor is None:
        test_severity_accessor = lambda tr: tr.severity.value

    # Sprint 998: ``tests_run`` counts the tests that ran. A result marked
    # ``skipped`` (disabled, a needed column absent, population below the
    # test's minimum) is listed but not counted.
    # Sprint 1032 (owner decision 2026-12-23): it is not in the score either. A
    # test that did not run is no evidence of "no exceptions", so it is left
    # out of the base score's denominator, the multi-flag counts and the top
    # findings, as AR Aging already did. With no test that ran the score is 0
    # and the tier LOW, as for an empty population; the memo says no test ran.
    test_results = [tr for tr in test_results if not getattr(tr, "skipped", False)]
    tests_run = len(test_results)

    if total_entries == 0:
        return CompositeScoreResult(
            score=0.0,
            risk_tier=RiskTier.LOW,
            tests_run=tests_run,
            total_entries=0,
            total_flagged=0,
            flag_rate=0.0,
        )
    if tests_run == 0:
        return CompositeScoreResult(
            score=0.0,
            risk_tier=RiskTier.LOW,
            tests_run=0,
            total_entries=total_entries,
            total_flagged=0,
            flag_rate=0.0,
            flags_by_severity={"high": 0, "medium": 0, "low": 0},
        )

    # Collect flagged entry info
    entry_test_counts: dict[int, int] = {}
    all_flagged_rows: set[int] = set()
    high_rows: set[int] = set()
    flags_by_severity: dict[str, int] = {"high": 0, "medium": 0, "low": 0}

    for tr in test_results:
        # Sprint 1015 (10B): a list cut at its cap keeps a record of every flag
        # (``uncapped_flags``, never serialized). The distinct total, the flag
        # rate and the severity counts read those records, so they count the
        # whole flagged population. The score still reads the kept list: the
        # HIGH-severity floors (``high_rows``), the multi-flag multiplier
        # (``entry_test_counts``) and payroll's per-flag weights below.
        uncapped = getattr(tr, "uncapped_flags", None)
        for fe in tr.flagged_entries:
            row = row_accessor(fe)
            if uncapped is None:
                all_flagged_rows.add(row)
            # Sprint 1003: a pair test reports a row once with the flags its
            # pairs stand for (two per pair, one on each row), by severity.
            # Those are counted as the separate flags they were before, so the
            # severity counts and the multi-flag multiplier do not change.
            pair_flags = _pair_flags_by_severity(fe)
            if pair_flags is None:
                pair_flags = {severity_accessor(fe): 1}
            for sev_str, n in pair_flags.items():
                if n <= 0:
                    continue
                entry_test_counts[row] = entry_test_counts.get(row, 0) + n
                if uncapped is None:
                    flags_by_severity[sev_str] = flags_by_severity.get(sev_str, 0) + n
                if sev_str == "high":
                    high_rows.add(row)
        if uncapped is not None:
            for record in uncapped:
                all_flagged_rows.add(record.row)
                flags_by_severity[record.severity] = flags_by_severity.get(record.severity, 0) + 1

    # Base score calculation
    if normalization == "max_possible":
        # Standard: per-test flag_rate * severity weight, normalized by max possible
        weighted_sum = 0.0
        for tr in test_results:
            weight = _get_weight(test_severity_accessor(tr))
            weighted_sum += tr.flag_rate * weight

        max_possible = sum(_get_weight(test_severity_accessor(tr)) for tr in test_results)
        base_score = (weighted_sum / max_possible) * 100 if max_possible > 0 else 0.0
    elif normalization == "total_entries":
        # Payroll: individual flag weights / total entries
        weighted_sum = 0.0
        for tr in test_results:
            for fe in tr.flagged_entries:
                weighted_sum += _get_weight(severity_accessor(fe))
        base_score = (weighted_sum / total_entries) * 100 if total_entries > 0 else 0.0
    else:
        raise ValueError(f"Unknown normalization: {normalization}")

    # Multi-flag multiplier
    multi_flag_count = sum(1 for c in entry_test_counts.values() if c >= multi_flag_threshold)
    multi_flag_ratio = multi_flag_count / max(total_entries, 1)
    multiplier = 1.0 + (multi_flag_ratio * MULTI_FLAG_UPLIFT)

    score = min(base_score * multiplier, 100.0)
    score_basis: list[str] = []
    if severity_floors:
        score = severity_floor(len(high_rows), total_entries, entity_label, score, score_basis)

    # Top findings (sorted by flag_rate, descending)
    top_findings: list[str] = []
    top_flags: list[dict] = []
    for tr in sorted(test_results, key=lambda t: t.flag_rate, reverse=True):
        if tr.entries_flagged > 0:
            text = (
                f"{tr.test_name}: {tr.entries_flagged} "
                f"{pick(tr.entries_flagged, singular(entity_label), entity_label)} flagged ({tr.flag_rate:.1%})"
            )
            top_findings.append(text)
            top_flags.append({"test_key": tr.test_key, "text": text})

    total_flagged = len(all_flagged_rows)
    flag_rate = total_flagged / max(total_entries, 1)

    return CompositeScoreResult(
        score=score,
        risk_tier=score_to_risk_tier(score),
        tests_run=tests_run,
        total_entries=total_entries,
        total_flagged=total_flagged,
        flag_rate=flag_rate,
        flags_by_severity=flags_by_severity,
        top_findings=top_findings[:top_n],
        top_flags=top_flags[:top_n],
        score_basis=score_basis,
    )
