"""Sprint 933: inventory stages and name-only current items land in the current buckets (evaluation P1-3 remainder).

The current-asset / current-liability split reads account names when the file gives no subtype. Names without a
current keyword fell out of the buckets: "Raw Materials", "Work in Process" and "Finished Goods" were neither current
assets nor inventory (current ratio understated, quick ratio overstated); "Payroll Liabilities", "Employee
Withholdings", "Customer Credits", "Sales Tax" and a bank overdraft were non-current. Tested on
``extract_category_totals`` with explicit categories, so the result does not depend on the classifier.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from ratio_engine import extract_category_totals


def _totals(rows: dict[str, tuple[str, float]]):
    balances = {
        name: {"debit": amount if amount > 0 else 0.0, "credit": -amount if amount < 0 else 0.0}
        for name, (_category, amount) in rows.items()
    }
    return extract_category_totals(balances, {name: category for name, (category, _a) in rows.items()})


def test_inventory_stages_and_obsolescence_reserve_are_current_inventory():
    totals = _totals(
        {
            "Checking": ("asset", 10_000),
            "Raw Materials": ("asset", 4_000),
            "Work in Process": ("asset", 3_000),
            "Finished Goods": ("asset", 8_000),
            "Reserve for Obsolescence": ("asset", -1_000),
            "Equipment": ("asset", 20_000),
        }
    )
    assert totals.inventory == Decimal("14000")
    assert totals.current_assets == Decimal("24000")


@pytest.mark.parametrize(
    "name",
    [
        "Employee Advances",
        "Travel Advance",
        "Costs and Estimated Earnings in Excess of Billings",
        "Merchandise Inventory",
    ],
)
def test_name_only_current_assets(name):
    totals = _totals({name: ("asset", 5_000), "Land": ("asset", 50_000)})
    assert totals.current_assets == Decimal("5000")


@pytest.mark.parametrize(
    "name",
    [
        "Payroll Liabilities",
        "Employee Withholdings",
        "Customer Credits",
        "Sales Tax",
        "Bank Overdraft",
        "Billings in Excess of Costs and Estimated Earnings",
        "Gift Card Liability",
    ],
)
def test_name_only_current_liabilities(name):
    totals = _totals({name: ("liability", -5_000)})
    assert totals.current_liabilities == Decimal("5000")


@pytest.mark.parametrize(
    "name",
    ["Pension Liability", "Asset Retirement Obligation", "Deferred Tax Liability", "Mortgage", "Bonds Payable"],
)
def test_long_term_by_nature_stays_non_current(name):
    totals = _totals({name: ("liability", -5_000)})
    assert totals.total_liabilities == Decimal("5000")
    assert totals.current_liabilities == Decimal("0")


def test_current_portion_still_current():
    totals = _totals({"Current Portion of Pension Liability": ("liability", -2_000)})
    assert totals.current_liabilities == Decimal("2000")


@pytest.mark.parametrize("name", ["Customer Advances", "Advances from Customers"])
def test_customer_advances_are_a_current_liability_not_an_asset(name):
    # "advance" is an asset-side keyword; the liability form is due within the year.
    totals = _totals({name: ("liability", -3_000)})
    assert totals.current_liabilities == Decimal("3000")
    assert totals.current_assets == Decimal("0")


# --- Unlabeled debt (CEO decision 2026-12-11): non-current, disclosed ------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["Notes Payable", "Loan Payable", "Equipment Loan", "SBA Loan", "Shareholder Loan", "Lease Liability", "Bank Loan"],
)
def test_unlabeled_debt_is_non_current(name):
    # Before: "Notes Payable" / "Loan Payable" were current ("payable") while "Equipment Loan" was not.
    totals = _totals({name: ("liability", -50_000)})
    assert totals.total_liabilities == Decimal("50000")
    assert totals.current_liabilities == Decimal("0")


@pytest.mark.parametrize(
    "name",
    [
        "Current Portion of Long-Term Debt",
        "Notes Payable - Current",
        "Short-term Loan",
        "Line of Credit",
        "Accrued Interest on Notes Payable",
        "Lease Liability - Current",
        "Loan Payable due within one year",
    ],
)
def test_debt_named_current_stays_current(name):
    totals = _totals({name: ("liability", -10_000)})
    assert totals.current_liabilities == Decimal("10000")


def test_a_supplied_subtype_still_decides():
    from ratio_engine import extract_category_totals, summarize_unlabeled_debt

    balances = {"Notes Payable": {"debit": 0.0, "credit": 25_000.0}}
    classes = {"Notes Payable": "liability"}
    subtypes = {"Notes Payable": "Current Liability"}
    assert extract_category_totals(balances, classes, subtypes).current_liabilities == Decimal("25000")
    assert summarize_unlabeled_debt(balances, classes, subtypes)["count"] == 0


def test_disclosure_names_count_and_balance():
    from ratio_engine import debt_basis_disclosure, summarize_unlabeled_debt

    balances = {
        "Notes Payable": {"debit": 0.0, "credit": 100_000.0},
        "Equipment Loan": {"debit": 0.0, "credit": 50_000.0},
        "Mortgage": {"debit": 0.0, "credit": 200_000.0},  # long-term by nature, not "unlabeled"
        "Notes Payable - Current": {"debit": 0.0, "credit": 10_000.0},
    }
    summary = summarize_unlabeled_debt(balances, dict.fromkeys(balances, "liability"))
    assert summary == {"count": 2, "total_balance": 150000.0}
    note = debt_basis_disclosure(summary)
    assert note.startswith("2 loan, note or lease accounts ($150,000.00) carry no current or long-term label")
    assert debt_basis_disclosure({"count": 0, "total_balance": 0.0}) is None


def _pipeline(csv: str) -> dict:
    import logging

    from audit.pipeline import audit_trial_balance_streaming

    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(csv.encode(), "debt.csv", materiality_threshold=1000.0)
    finally:
        logging.disable(logging.NOTSET)


def test_pipeline_reports_the_debt_basis_and_excel_prints_it():
    import io

    from openpyxl import load_workbook

    from excel_generator import generate_workpaper

    result = _pipeline(
        "Account Name,Debit,Credit\nChecking,80000,\nAccounts Payable,,20000\nNotes Payable,,40000\nCommon Stock,,20000\n"
    )
    analytics = result["analytics"]
    assert analytics["unlabeled_debt"] == {"count": 1, "total_balance": 40000.0}
    assert "treated as non-current" in analytics["debt_basis_note"]
    assert float(result["category_totals"]["current_liabilities"]) == 20000.0  # AP only

    ws = load_workbook(io.BytesIO(generate_workpaper(result, "debt")))["Key Ratios"]
    text = " ".join(str(c.value) for r in ws.iter_rows() for c in r if c.value is not None)
    assert "1 loan, note or lease account ($40,000.00) carries no current or long-term label" in text


@pytest.mark.parametrize(
    "name", ["Pension Liability - Current", "Short-term Pension Liability", "Mortgage - Current", "Short Term ARO"]
)
def test_an_explicit_current_label_beats_the_long_term_by_nature_default(name):
    # Codex #424: "pension" made these non-current; the name says they are current.
    totals = _totals({name.replace("ARO", "Asset Retirement Obligation"): ("liability", -1_000)})
    assert totals.current_liabilities == Decimal("1000")


@pytest.mark.parametrize("name", ["Deferred Tax Liability - Current", "Non-current Pension Liability"])
def test_deferred_tax_and_non_current_labels_stay_non_current(name):
    totals = _totals({name: ("liability", -1_000)})
    assert totals.current_liabilities == Decimal("0")
