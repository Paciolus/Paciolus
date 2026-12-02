"""Sprint 898 / A-F5 (CEO 2026-11-30): ratios that need a 12-month period say so.

A trial balance is not always 12 months. DSO/DPO/DIO multiply by 365 and
ROA/ROE/turnovers set a period-to-date flow against a balance, so a 6-month TB
doubles DSO. Until a period-length input exists, each such ratio's
interpretation states the assumption; ratios of two balances or two flows do not.
"""

from __future__ import annotations

from decimal import Decimal

from industry_ratios import calculate_industry_ratios
from ratio_engine import PERIOD_BASIS_NOTE, PERIOD_SENSITIVE_RATIOS, CategoryTotals, RatioEngine


def _ratios() -> dict:
    totals = CategoryTotals(
        total_assets=Decimal("1000"),
        current_assets=Decimal("500"),
        current_liabilities=Decimal("200"),
        total_liabilities=Decimal("400"),
        total_equity=Decimal("600"),
        total_revenue=Decimal("1200"),
        cost_of_goods_sold=Decimal("600"),
        total_expenses=Decimal("1000"),
        accounts_receivable=Decimal("100"),
        inventory=Decimal("150"),
        accounts_payable=Decimal("80"),
    )
    return RatioEngine(totals).to_dict()


def test_period_sensitive_ratios_state_the_assumption():
    ratios = _ratios()
    for key in ("return_on_assets", "return_on_equity", "dso", "dpo", "dio", "ccc", "asset_turnover"):
        assert ratios[key]["is_calculable"], key
        assert ratios[key]["interpretation"].endswith(PERIOD_BASIS_NOTE), key
        assert ".." not in ratios[key]["interpretation"], key


def test_period_neutral_ratios_do_not():
    ratios = _ratios()
    for key in ("current_ratio", "quick_ratio", "debt_to_equity", "gross_margin", "equity_ratio"):
        assert key not in PERIOD_SENSITIVE_RATIOS
        assert PERIOD_BASIS_NOTE not in ratios[key]["interpretation"], key


def test_a_ratio_that_cannot_be_calculated_gets_no_note():
    ratios = RatioEngine(CategoryTotals()).to_dict()
    assert not ratios["dso"]["is_calculable"]
    assert PERIOD_BASIS_NOTE not in ratios["dso"]["interpretation"]


def test_industry_turnovers_state_it_too():
    ratios = calculate_industry_ratios(
        "manufacturing",
        {"total_assets": 1000.0, "inventory": 150.0, "cost_of_goods_sold": 600.0, "total_revenue": 1200.0},
    )["ratios"]
    for key in ("inventory_turnover", "days_inventory_outstanding", "asset_turnover"):
        assert ratios[key]["interpretation"].endswith(PERIOD_BASIS_NOTE), key
