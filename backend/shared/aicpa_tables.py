"""
AICPA Audit Sampling Guide lookups.

A thin surface over `shared/audit_figure_registry.py`, which holds the published
figures with their provenance. Nothing here tabulates a number.

The published AICPA expansion factor is one-dimensional — it depends only on the
**risk of incorrect acceptance** (1.9 / 1.6 / 1.5 / 1.4 / 1.3 / 1.25 / 1.2
/ 1.15 / 1.0 for 1%…50%) — and it enters the sample-size formula in the
denominator, scaling expected misstatement:

    n = BV x RF / (TM - EM x EF)

A factor keyed by the expected/tolerable ratio, or one multiplied into the
reliability factor, is not the published method and gives oversized samples.

References
----------
AICPA Audit Sampling Guide (2019 edition; values unchanged in the 2023 revision).
ISA 530 / PCAOB AS 2315 govern the method.
"""

from __future__ import annotations

from shared.audit_figure_registry import expansion_factor as _registry_expansion_factor
from shared.audit_figure_registry import reliability_factor as _registry_reliability_factor

__all__ = ["expansion_factor", "reliability_factor"]


def expansion_factor(confidence_level: float) -> float:
    """
    Published expansion factor for expected misstatement.

    Depends on the risk of incorrect acceptance alone. Applied to **expected
    misstatement** in the denominator of the sample-size formula, not to the
    reliability factor.

    The expected/tolerable ratio is not a parameter because it is not an input to
    the published table.
    """
    return _registry_expansion_factor(confidence_level)


def reliability_factor(confidence_level: float, overstatements: int = 0) -> float:
    """Poisson reliability factor for monetary unit sampling."""
    return _registry_reliability_factor(confidence_level, overstatements)
