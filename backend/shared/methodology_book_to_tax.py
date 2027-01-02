"""What book-to-tax reconciliation records about its methodology."""

from __future__ import annotations

import book_to_tax_engine as b2t
from shared.methodology_common import AMOUNT, SHARE
from shared.methodology_record import MethodologySpec, constant, fixed, setting
from tools_registry import BatteryTest

RATES = "Tax year and rates"
SCHEDULES = "Schedules"
CATALOG = "Standard differences"
DEFERRED = "Deferred tax"
PROVISION = "Provision"


def _catalog(kind: b2t.DifferenceType) -> str:
    verb = {
        b2t.AdjustmentDirection.ADD: "add",
        b2t.AdjustmentDirection.SUBTRACT: "subtract",
        None: "add or subtract, chosen by the user",
    }
    return "; ".join(
        f"{s.description}: {verb[s.typical_direction]}" for s in b2t.STANDARD_ADJUSTMENTS if s.difference_type == kind
    )


BOOK_TO_TAX_METHODOLOGY = MethodologySpec(
    tool="book_to_tax",
    prefix="BTT",
    config_cls=b2t.BookToTaxSettings,
    standards=("Form 1120 Schedule M-1", "Form 1120 Schedule M-3", "ASC 740"),
    logic_sources=("book_to_tax_engine.py",),
    battery=tuple(
        BatteryTest(key, name, "structural")
        for key, name in zip(
            b2t.STEPS,
            ("Schedule M-1 reconciliation", "Schedule M-3 columns", "Deferred tax rollforward", "Tax provision"),
            strict=True,
        )
    ),
    groups=(RATES, SCHEDULES, CATALOG, DEFERRED, PROVISION),
    run_inputs=frozenset({"tax_year"}),
    settings=(
        setting("tax_year", RATES, "Tax year", "year"),
        setting("federal_tax_rate", RATES, "Federal tax rate", SHARE),
        setting("state_tax_rate", RATES, "State tax rate", SHARE),
    ),
    fixed_rules=(
        constant(
            "m3_from", SCHEDULES, "Schedule M-3 applies from total assets of", AMOUNT, b2t, "M3_THRESHOLD_TOTAL_ASSETS"
        ),
        fixed(
            "m3_side",
            SCHEDULES,
            "Schedule M-3 side of a difference",
            "",
            lambda: "subtracted from income: income item; added to income: expense item",
        ),
        fixed(
            "permanent_catalog",
            CATALOG,
            "Permanent differences and their required direction",
            "",
            lambda: _catalog(b2t.DifferenceType.PERMANENT),
        ),
        fixed(
            "temporary_catalog",
            CATALOG,
            "Temporary differences and their usual direction",
            "",
            lambda: _catalog(b2t.DifferenceType.TEMPORARY),
        ),
        fixed(
            "deferred_movement",
            DEFERRED,
            "Movement for the year",
            "",
            lambda: (
                "net temporary differences x the combined rate, federal + state x (1 - federal); "
                "it reverses the opposite balance first"
            ),
        ),
        fixed(
            "current_tax",
            PROVISION,
            "Current tax",
            "",
            lambda: (
                "state: taxable income x state rate; federal: taxable income less the state tax, x federal rate; "
                "none in a loss year"
            ),
        ),
        fixed(
            "nol",
            PROVISION,
            "Net operating losses",
            "",
            lambda: "no carryforward, deferred tax asset or valuation allowance is computed",
        ),
    ),
)
