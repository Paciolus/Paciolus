"""What the 1099 vendor threshold review records about its methodology.

The thresholds follow the run's tax year and nothing in the request replaces them, so they are the
run's defaults. ``pinned`` puts every tabulated year in the version identifier.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from enum import Enum
from typing import Any

import form_1099_engine as f1099
from shared.methodology_common import AMOUNT
from shared.methodology_record import MethodologySpec, constant, fixed, setting
from tools_registry import BatteryTest

THRESHOLDS = "Reporting thresholds"
EXCLUSIONS = "Payments left out"
PAYEES = "Payees"


def _year_defaults(applied: f1099.Form1099Settings) -> f1099.Form1099Settings:
    if applied.tax_year is None:
        return f1099.Form1099Settings()
    # The figures a payer's choice selects are the defaults for that choice, so only the choice is a change.
    payer = next(
        (p for p, label in f1099.INTEREST_PAYER_LABELS.items() if label == applied.interest_payer),
        f1099.InterestPayer.TRADE_OR_BUSINESS,
    )
    figures = f1099.applied_settings(f1099.thresholds_for_year(applied.tax_year, payer))
    default_payer = f1099.INTEREST_PAYER_LABELS[f1099.InterestPayer.TRADE_OR_BUSINESS]
    return replace(figures, tax_year=None, interest_payer=default_payer)


def _every_year() -> dict[str, Any]:
    return {
        str(year): [
            [
                item.form_type.value,
                item.box,
                str(item.amount),
                *([item.interest_payer.value] if item.interest_payer else []),
            ]
            for item in items
        ]
        for year, items in sorted(f1099.THRESHOLDS_BY_TABLE_YEAR.items())
    }


def _names(members: Iterable[Enum]) -> str:
    return "; ".join(sorted(str(m.value).replace("_", " ") for m in members))


def _boxes() -> str:
    return "; ".join(
        f"{category.value.replace('_', ' ')}: {form.value} box {box}"
        for category, (form, box) in f1099.CATEGORY_TO_FORM_BOX.items()
    )


FORM_1099_METHODOLOGY = MethodologySpec(
    tool="form_1099",
    prefix="F1099",
    config_cls=f1099.Form1099Settings,
    standards=("IRC §6041", "IRC §6041A"),
    logic_sources=("form_1099_engine.py",),
    battery=(
        BatteryTest(f1099.NEC_STEP, "Payees against the 1099-NEC threshold", "structural"),
        BatteryTest(f1099.MISC_STEP, "Payees against each 1099-MISC box threshold", "structural"),
        BatteryTest(f1099.INT_STEP, "Payees against the 1099-INT threshold", "structural"),
        BatteryTest(f1099.DATA_QUALITY_STEP, "Vendor record completeness", "structural"),
    ),
    groups=(THRESHOLDS, EXCLUSIONS, PAYEES),
    default_for=_year_defaults,
    pinned=_every_year,
    run_inputs=frozenset({"tax_year", "table_year", *f1099.THRESHOLD_FIELDS}),
    settings=(
        setting("tax_year", THRESHOLDS, "Tax year", "year"),
        setting("table_year", THRESHOLDS, "Thresholds come from the table of", "year"),
        setting("nec_1", THRESHOLDS, "1099-NEC box 1, nonemployee compensation: from", AMOUNT),
        setting("misc_1", THRESHOLDS, "1099-MISC box 1, rents: from", AMOUNT),
        setting("misc_2", THRESHOLDS, "1099-MISC box 2, royalties: from", AMOUNT),
        setting("misc_3", THRESHOLDS, "1099-MISC box 3, other income: from", AMOUNT),
        setting("misc_6", THRESHOLDS, "1099-MISC box 6, medical and health care: from", AMOUNT),
        setting("misc_10", THRESHOLDS, "1099-MISC box 10, attorney gross proceeds: from", AMOUNT),
        setting("interest_payer", THRESHOLDS, "Interest is paid by"),
        setting("int_1", THRESHOLDS, "1099-INT box 1, interest: from", AMOUNT),
    ),
    fixed_rules=(
        constant(
            "review_floor",
            THRESHOLDS,
            "Payees below the threshold are listed for review from",
            AMOUNT,
            f1099,
            "LEGACY_GENERAL_THRESHOLD",
        ),
        fixed("form_box", THRESHOLDS, "Form and box of each payment category", "", _boxes),
        fixed(
            "processor_methods",
            EXCLUSIONS,
            "Payment methods the processor reports",
            "",
            lambda: _names(f1099.PROCESSOR_REPORTED_METHODS),
        ),
        fixed("exempt_payees", EXCLUSIONS, "Exempt payees", "", lambda: _names(f1099.EXEMPT_PAYEE_ENTITIES)),
        fixed(
            "corporation_exceptions",
            EXCLUSIONS,
            "Corporations and S corporations are exempt except for",
            "",
            lambda: _names(f1099.NON_EXEMPT_CORPORATION_CATEGORIES),
        ),
        fixed(
            "dated_payments",
            EXCLUSIONS,
            "Payments dated outside the tax year",
            "",
            lambda: "left out; undated payments are kept",
        ),
        constant("tin_digits", PAYEES, "A complete TIN has", "digits", f1099, "TIN_DIGITS"),
        fixed(
            "payee_key",
            PAYEES,
            "One payee is",
            "",
            lambda: "the vendor records that share a complete TIN, or one record",
        ),
    ),
)
