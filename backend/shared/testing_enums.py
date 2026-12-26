"""
Shared Testing Enums — Sprint 90

Extracted from JE/AP/Payroll testing engines.
All three engines had identical enum definitions; this is the single source of truth.

Used by:
- je_testing_engine.py
- ap_testing_engine.py
- payroll_testing_engine.py
- three_way_match_engine.py (Sprint 91+)
"""

import statistics
from decimal import Decimal
from enum import Enum


class RiskTier(str, Enum):
    """Composite risk tier for testing results (4-tier scale)."""

    LOW = "low"  # Score 0 through 10
    MODERATE = "moderate"  # Score above 10 through 25
    ELEVATED = "elevated"  # Score above 25 through 50
    HIGH = "high"  # Score above 50 through 100


class TestTier(str, Enum):
    """Test classification tier."""

    __test__ = False  # Prevent pytest collection warning

    STRUCTURAL = "structural"  # Tier 1: Basic structural checks
    STATISTICAL = "statistical"  # Tier 2: Statistical analysis
    ADVANCED = "advanced"  # Tier 3: Advanced patterns / fraud indicators
    CONTRACT = "contract"  # Tier 4: Standards-compliance checks (ASC 606 / IFRS 15)


class Severity(str, Enum):
    """Severity of a flagged entry."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


SEVERITY_WEIGHTS: dict[Severity, float] = {
    Severity.HIGH: 3.0,
    Severity.MEDIUM: 2.0,
    Severity.LOW: 1.0,
}


# Sprint 999 (pre-launch prompt 8, CHG-37): the one definition of the tier bands.
# Each band runs from above the previous upper bound through its own upper bound,
# so every score on the 0-100 scale falls in exactly one band. The tier lookup, the
# memo legend (shared.memo_base) and the frontend (frontend/src/content/
# risk-tiers.generated.ts, written by scripts/generate_risk_tiers_ts.py) all read
# it. The tier is assigned from the unrounded score. PACIOLUS CONVENTION.
RISK_TIER_BANDS: tuple[tuple[float, RiskTier, str], ...] = (
    (10, RiskTier.LOW, "Low"),
    (25, RiskTier.MODERATE, "Moderate"),
    (50, RiskTier.ELEVATED, "Elevated"),
    (100, RiskTier.HIGH, "High"),
)


def _bound(value: float) -> str:
    return f"{value:g}"


def risk_tier_band_ranges() -> list[tuple[RiskTier, str, str]]:
    """``(tier, label, range)`` per band, e.g. ``(MODERATE, "Moderate", "above 10 through 25")``."""
    rows: list[tuple[RiskTier, str, str]] = []
    lower: float | None = None
    for upper, tier, label in RISK_TIER_BANDS:
        span = f"0 through {_bound(upper)}" if lower is None else f"above {_bound(lower)} through {_bound(upper)}"
        rows.append((tier, label, span))
        lower = upper
    return rows


def risk_tier_scale_text(separator: str = ", ") -> str:
    """The bands as one line: ``Low: 0 through 10, Moderate: above 10 through 25, ...``."""
    return separator.join(f"{label}: {span}" for _, label, span in risk_tier_band_ranges())


def score_to_risk_tier(score: float) -> RiskTier:
    """Map a composite score (0-100) to a risk tier using ``RISK_TIER_BANDS``.

    Low 0 through 10 | Moderate above 10 through 25 | Elevated above 25 through 50 |
    High above 50 through 100. Used by all testing engines for consistent tier assignment.
    """
    for upper, tier, _label in RISK_TIER_BANDS[:-1]:
        if score <= upper:
            return tier
    return RISK_TIER_BANDS[-1][1]


# ---------------------------------------------------------------------------
# Tier taxonomy normalization (DASH-01 remediation, 2026-04-20)
# ---------------------------------------------------------------------------
#
# Historical tension: different report producers emit different tier
# vocabularies.  Tool-level ``MatchRiskLevel`` (three-way match) uses a
# 3-tier scale (low / medium / high) while the canonical dashboard scale
# ``RiskTier`` is 4-tier (low / moderate / elevated / high).  The engagement
# dashboard was silently mis-aligning — ``medium`` never matched any of the
# 4-tier branches, so three-way-match findings with ``medium`` tier never
# surfaced in the priority action list.
#
# ``normalize_risk_tier`` is the single consumer-side translation point.
# It should be called by any aggregator that ingests tier strings from
# heterogeneous report producers.

_CANONICAL_TIERS: frozenset[str] = frozenset({"low", "moderate", "elevated", "high"})

# Aliases from other producer taxonomies → canonical dashboard tier.
# "medium" is the three-way-match aliasing bug; other entries cover legacy
# spellings that have appeared in older report fixtures.
_TIER_ALIASES: dict[str, str] = {
    "medium": "moderate",
    "med": "moderate",
    "moderate risk": "moderate",
    "elevated risk": "elevated",
    "high risk": "high",
    "low risk": "low",
    "critical": "high",
    "none": "low",
    "minimal": "low",
}


def normalize_risk_tier(tier: object, *, default: str = "low") -> str:
    """Normalize a tier string into the canonical 4-tier dashboard taxonomy.

    Accepts lists/tuples by taking the first element, strings case-insensitively,
    and unknown values fall back to ``default`` (low, by default).  This keeps
    the dashboard defensive: a new producer introducing an unrecognised tier
    cannot silently widen the ``elevated`` priority list.
    """
    if isinstance(tier, (list, tuple)):
        tier = tier[0] if tier else default
    if tier is None:
        return default
    t = str(tier).strip().lower()
    if t in _CANONICAL_TIERS:
        return t
    if t in _TIER_ALIASES:
        return _TIER_ALIASES[t]
    return default


def leave_one_out_zscores(amounts: list[Decimal]) -> list[tuple[float, float, float]]:
    """(z, mean, stdev) for each amount against the *other* amounts in its group.

    Sprint 829: with the candidate inside its own mean and stdev, the largest
    z any item can reach in a group of n is (n−1)/√n — under 3.0 for n ≤ 10.
    Nine $101–$109 payments and one $1,000,000 payment to the same vendor were
    not flagged. Measuring each item against the rest removes that ceiling.

    Falls back to the inclusive statistics when the others have no spread (or
    there are fewer than three items): a zero leave-one-out stdev would make
    any difference at all infinitely unusual.
    """
    n = len(amounts)
    if n < 2:
        return [(0.0, float(a), 0.0) for a in amounts]
    inc_mean = statistics.mean(amounts)
    inc_stdev = statistics.stdev(amounts)
    total = sum(amounts, Decimal("0"))
    total_sq = sum((a * a for a in amounts), Decimal("0"))
    out: list[tuple[float, float, float]] = []
    for a in amounts:
        if n >= 3:
            m = (total - a) / (n - 1)
            var = (total_sq - a * a - (n - 1) * m * m) / (n - 2)
            sd = float(var) ** 0.5 if var > 0 else 0.0
            if sd > 0:
                out.append(((float(a) - float(m)) / sd, float(m), sd))
                continue
        sd_inc = float(inc_stdev)
        out.append((((float(a) - float(inc_mean)) / sd_inc) if sd_inc else 0.0, float(inc_mean), sd_inc))
    return out


# Sprint 1088: named so the methodology record reads the values this function applies.
ZSCORE_HIGH_ABOVE = 5
ZSCORE_MEDIUM_ABOVE = 4


def zscore_to_severity(z: float) -> Severity:
    """Map a z-score to severity level.

    Thresholds are intentionally conservative to reduce false positives in
    audit diagnostic contexts where over-flagging erodes practitioner trust.

    - z > 5: HIGH  (~0.00003% of normally distributed observations)
    - z > 4: MEDIUM (~0.003% of normally distributed observations)
    - otherwise: LOW

    These thresholds are higher than the conventional z > 3 "unusual" cutoff
    used in general statistics. The elevated floor accounts for the non-normal
    distributions typical in financial data (heavy tails, zero-inflation).
    For small populations (< 1,000 items), practitioners should consider that
    these thresholds may suppress audit-relevant outliers and supplement
    z-score analysis with manual review of the top N items by absolute value.

    Source: Paciolus convention (Sprint 837). No authority sets these
    z-score bands; an earlier attribution to Nigrini (2012) ch. 7 could not
    be confirmed and was removed.
    """
    if z > ZSCORE_HIGH_ABOVE:
        return Severity.HIGH
    elif z > ZSCORE_MEDIUM_ABOVE:
        return Severity.MEDIUM
    else:
        return Severity.LOW
