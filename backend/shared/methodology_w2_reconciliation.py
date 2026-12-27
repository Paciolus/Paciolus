"""What W-2 / W-3 reconciliation records about its methodology (Sprint 1103).

The defaults of a run are its own tax year's figures, so a figure reads as user-set only when the
request replaced it. ``pinned`` puts every year's figures in the version identifier.
"""

from __future__ import annotations

from typing import Any

import w2_reconciliation_engine as w2
from shared.methodology_common import AMOUNT, SHARE
from shared.methodology_record import MethodologySpec, constant, fixed, setting
from tools_registry import BatteryTest

FIGURES = "Statutory figures"
COMPARISON = "Comparison"


def _figures(limits: Any) -> dict[str, str]:
    config = w2.W2ReconciliationConfig
    attributes = (*(source for _attr, source in config._STATUTORY_FIELDS), *config._OPTIONAL_STATUTORY_FIELDS)
    return {attribute: str(getattr(limits, attribute)) for attribute in attributes}


def _every_year() -> dict[str, Any]:
    """The figures only: rewording a source note leaves the methodology as it was."""
    return {str(year): _figures(limits) for year, limits in sorted(w2.STATUTORY_LIMITS_BY_YEAR.items())}


def _catch_up_ages() -> str:
    return "; ".join(
        f"{label}: {low} and over" if high is None else f"{label}: {low} to {high}"
        for _check, label, _citation, _field, low, high in w2.CATCH_UP_TIERS
    )


W2_METHODOLOGY = MethodologySpec(
    tool="w2_reconciliation",
    prefix="W2",
    config_cls=w2.W2Settings,
    standards=("IRC §6051", "Form W-2", "Form W-3", "Form 941"),
    logic_sources=("w2_reconciliation_engine.py",),
    battery=(
        BatteryTest(w2.LIMITS_STEP, "Wage base and contribution limits", "structural"),
        BatteryTest(w2.W2_DRAFT_STEP, "Draft W-2s against payroll", "structural", requires="draft W-2s"),
        BatteryTest(
            w2.FORM_941_STEP,
            "Forms 941 against payroll and the W-3",
            "structural",
            requires="one Form 941 for each quarter",
        ),
    ),
    groups=(COMPARISON, FIGURES),
    default_for=w2.year_defaults,
    pinned=_every_year,
    run_inputs=frozenset({"tax_year"}),
    settings=(
        setting("tax_year", COMPARISON, "Tax year", "year"),
        setting("tolerance", COMPARISON, "Difference allowed on each amount", AMOUNT),
        setting("statutory_year", FIGURES, "Figures not entered for this run come from the table of", "year"),
        setting("ss_wage_base", FIGURES, "Social Security wage base", AMOUNT),
        setting("ss_rate", FIGURES, "Social Security tax rate (employee)", SHARE),
        setting("medicare_rate", FIGURES, "Medicare tax rate (employee)", SHARE),
        setting("additional_medicare_rate", FIGURES, "Additional Medicare Tax rate", SHARE),
        setting("additional_medicare_threshold", FIGURES, "Additional Medicare Tax: wages above", AMOUNT),
        setting("hsa_self_only_limit", FIGURES, "HSA limit, self-only coverage", AMOUNT),
        setting("hsa_family_limit", FIGURES, "HSA limit, family coverage", AMOUNT),
        setting("hsa_catchup_55", FIGURES, "HSA age-55 catch-up", AMOUNT),
        setting("limit_401k_elective", FIGURES, "401(k) elective deferral limit", AMOUNT),
        setting("limit_401k_catchup_50", FIGURES, "401(k) age 50+ catch-up", AMOUNT),
        setting("limit_401k_catchup_60_63", FIGURES, "401(k) age 60-63 catch-up", AMOUNT),
        setting("limit_simple_ira", FIGURES, "SIMPLE IRA elective deferral limit", AMOUNT),
        setting("limit_simple_catchup_50", FIGURES, "SIMPLE IRA age 50+ catch-up", AMOUNT),
        setting("limit_simple_catchup_60_63", FIGURES, "SIMPLE IRA age 60-63 catch-up", AMOUNT),
    ),
    fixed_rules=(
        constant("high_above", COMPARISON, "High severity above", "times the tolerance", w2, "HIGH_ABOVE_TOLERANCES"),
        fixed(
            "limit_severity",
            COMPARISON,
            "Payroll above the wage base or a contribution limit",
            "",
            lambda: "high severity at any amount",
        ),
        fixed("catch_up_ages", FIGURES, "Ages of each catch-up", "", _catch_up_ages),
        constant(
            "first_60_63_year",
            FIGURES,
            "Age 60-63 catch-ups apply from tax year",
            "year",
            w2,
            "FIRST_YEAR_AGE_60_63_CATCHUP",
        ),
    ),
)
