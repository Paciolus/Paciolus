"""
Worked trial balances from the uploaded file to the ratios and the statements.

Every expected figure is worked by hand from the example's own accounts, never taken from the output.
"""

from __future__ import annotations

import logging

import pytest

from audit.pipeline import audit_trial_balance_streaming
from financial_statement_builder import FinancialStatementBuilder


def _analyze(accounts: list[tuple[str, float, float]]) -> dict:
    """Upload (name, debit, credit) rows; the last row balances the trial balance."""
    assert sum(a[1] for a in accounts) == sum(a[2] for a in accounts), "the example must balance"
    rows = "".join(f"{name},{debit or ''},{credit or ''}\n" for name, debit, credit in accounts)
    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(("Account Name,Debit,Credit\n" + rows).encode(), "example.csv")
    finally:
        logging.disable(logging.NOTSET)


def _ratio(result: dict, name: str) -> float:
    return float(result["analytics"]["ratios"][name]["value"])


# Operating expenses: salaries 120,000 + R&D 80,000 + bad debt 7,000 + depreciation 50,000 + payroll tax 10,000
# = 267,000. Operating income = 1,000,000 - 600,000 - 267,000 = 133,000.
# Interest (18,000), interest income (5,000) and income tax (25,000) come after it.
OPERATING_EXAMPLE = [
    ("Cash", 300_000, 0),
    ("Sales Revenue", 0, 1_000_000),
    ("Cost of Goods Sold", 600_000, 0),
    ("Salaries and Wages", 120_000, 0),
    ("Research and Development", 80_000, 0),
    ("Bad Debt Expense", 7_000, 0),
    ("Depreciation Expense", 50_000, 0),
    ("Payroll Tax Expense", 10_000, 0),
    ("Interest Expense", 18_000, 0),
    ("Interest Income", 0, 5_000),
    ("Income Tax Expense", 25_000, 0),
    ("Common Stock", 0, 205_000),
]


class TestOperatingIncome:
    def test_every_operating_expense_is_in_the_margin_and_the_coverage(self):
        result = _analyze(OPERATING_EXAMPLE)
        assert _ratio(result, "operating_margin") == pytest.approx(13.3)  # 133,000 / 1,000,000
        assert _ratio(result, "interest_coverage") == pytest.approx(7.39)  # 133,000 / 18,000
        assert _ratio(result, "gross_margin") == pytest.approx(40.0)

    def test_the_statement_and_the_ratio_have_one_operating_income(self):
        grouping = _analyze(OPERATING_EXAMPLE)["lead_sheet_grouping"]
        statements = FinancialStatementBuilder(grouping, entity_name="Example").build()
        assert float(statements.operating_income) == pytest.approx(133_000)
        assert float(statements.gross_profit) == pytest.approx(400_000)


# Net income: 1,000,000 - 400,000 - 400,000 = 200,000.
SERVICE_COMPANY = [
    ("Cash", 700_000, 0),
    ("Subscription Revenue", 0, 1_000_000),
    ("Cost of Revenue", 400_000, 0),
    ("Salaries and Wages", 400_000, 0),
    ("Common Stock", 0, 500_000),
]


@pytest.mark.parametrize("name", ["Cost of Revenue", "Cost of Sales", "Cost of Services"])
def test_a_cost_named_after_the_revenue_it_belongs_to_is_a_cost(name):
    accounts = [(name if a[0] == "Cost of Revenue" else a[0], a[1], a[2]) for a in SERVICE_COMPANY]
    result = _analyze(accounts)
    assert _ratio(result, "gross_margin") == pytest.approx(60.0)  # 600,000 / 1,000,000
    assert _ratio(result, "net_profit_margin") == pytest.approx(20.0)


# Expenses: 200,000 + 100,000 + 50,000 + 30,000 + 20,000 = 400,000; net loss 100,000.
# Assets: cash 100,000 + intangibles 500,000 - amortization 100,000 = 500,000. No debt.
CHARGES_NAMED_AFTER_THE_BALANCE = [
    ("Cash", 100_000, 0),
    ("Intangible Assets", 500_000, 0),
    ("Accumulated Amortization", 0, 100_000),
    ("Common Stock", 0, 600_000),
    ("Service Revenue", 0, 300_000),
    ("Salaries and Wages", 200_000, 0),
    ("Amortization of Intangibles", 100_000, 0),
    ("Goodwill Impairment", 50_000, 0),
    ("Mortgage Interest", 30_000, 0),
    ("Interest on Loan", 20_000, 0),
]


def test_amortization_impairment_and_interest_are_costs_not_assets_or_debt():
    result = _analyze(CHARGES_NAMED_AFTER_THE_BALANCE)
    totals = result["analytics"]["category_totals"]
    assert float(totals["total_assets"]) == 500_000
    assert float(totals["total_liabilities"]) == 0
    assert float(totals["total_expenses"]) == 400_000

    statements = FinancialStatementBuilder(result["lead_sheet_grouping"], entity_name="Example").build()
    assert float(statements.net_income) == pytest.approx(-100_000)
    assert statements.is_balanced


def test_depreciation_inside_cost_of_sales_is_added_back_to_ebitda():
    """Operating income 500,000 - 300,000 - 40,000 - 90,000 - 20,000 = 50,000. EBITDA = 50,000 + 60,000 = 110,000."""
    result = _analyze(
        [
            ("Cash", 150_000, 0),
            ("Sales Revenue", 0, 500_000),
            ("Cost of Goods Sold", 300_000, 0),
            ("Cost of Goods Sold - Depreciation", 40_000, 0),
            ("Salaries and Wages", 90_000, 0),
            ("Depreciation Expense", 20_000, 0),
            ("Common Stock", 0, 100_000),
        ]
    )
    statements = FinancialStatementBuilder(result["lead_sheet_grouping"], entity_name="Example").build()
    assert float(statements.operating_income) == pytest.approx(50_000)
    assert float(statements.depreciation_amount) == pytest.approx(60_000)


def test_short_term_investments_are_not_cash():
    """Cash is 40,000; the 60,000 of short-term investments stays in current assets under its own heading."""
    result = _analyze([("Cash", 40_000, 0), ("Short-Term Investments", 60_000, 0), ("Common Stock", 0, 100_000)])
    sheets = {s["lead_sheet"]: s for s in result["lead_sheet_grouping"]["summaries"]}
    assert sheets["A"]["net_balance"] == pytest.approx(40_000)
    assert sheets["D"]["net_balance"] == pytest.approx(60_000)
