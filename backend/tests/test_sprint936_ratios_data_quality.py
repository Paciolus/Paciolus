"""Sprint 936: ratios on wrong-signed balances, data completeness, gross margin with no cost of sales,
and the debt basis in the going-concern working-capital indicator.

``reports/tb-evaluation-2026-12-11.md``:
- P2-4  credit Cash / AR, debit AP, credit COGS gave "DSO -6 days - Excellent collection efficiency",
        "DPO 943 days", "CCC -11,595 days", "gross margin 101.3%", "quick ratio -0.17", all calculable.
- P2-11 "Data Completeness 100%" beside "Unrecognized Account Types 4".
- P3    "100.0% - Strong gross margin" when no cost of sales was recognised.
- Sprint 933 follow-up: the working-capital indicator did not say loans without a term in the name
        are counted non-current.
"""

from __future__ import annotations

import json
import logging

import pytest

from audit.pipeline import audit_trial_balance_streaming
from going_concern_engine import compute_going_concern_profile
from population_profile_engine import compute_population_profile
from ratio_engine import CategoryTotals, RatioEngine
from shared.diagnostic_response_schemas import TrialBalanceResponse


def _api(csv: str, materiality: float = 1000.0) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(csv.encode(), "tb.csv", materiality_threshold=materiality)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


# The evaluator's c08: credit Cash -4,200, credit AR -1,500, debit AP 3,100, credit COGS -1,200.
_ABNORMAL = """Account Number,Account Name,Debit,Credit
1000,Cash,,4200
1100,Accounts Receivable,,1500
1200,Inventory,30000,
2000,Accounts Payable,3100,
3000,Common Stock,,20000
3100,Retained Earnings,,6000
4000,Sales Revenue,,90000
5000,Cost of Goods Sold,,1200
6000,Wages,99000,
6100,Rent,1000,
"""


class TestWrongSignedRatios:
    @pytest.fixture(scope="class")
    def ratios(self) -> dict:
        return _api(_ABNORMAL)["analytics"]["ratios"]

    @pytest.mark.parametrize(
        ("key", "named"),
        [
            ("dso", "accounts receivable is a net credit balance (-$1,500.00)"),
            ("receivables_turnover", "accounts receivable is a net credit balance"),
            ("dpo", "accounts payable is a net debit balance (-$3,100.00)"),
            ("dio", "cost of goods sold is a net credit balance (-$1,200.00)"),
            ("inventory_turnover", "cost of goods sold is a net credit balance"),
            ("gross_margin", "cost of goods sold is a net credit balance"),
            ("quick_ratio", "quick assets (current assets less inventory) is a negative total (-$5,700.00)"),
        ],
    )
    def test_withheld_and_the_component_named(self, ratios, key, named):
        result = ratios[key]
        assert result["is_calculable"] is False
        assert result["value"] is None
        assert result["display_value"] == "N/M"
        assert named in result["interpretation"]

    def test_the_cash_conversion_cycle_is_withheld_with_its_components(self, ratios):
        ccc = ratios["ccc"]
        assert ccc["display_value"] == "N/M"
        assert "Days Sales Outstanding" in ccc["interpretation"]

    def test_a_ratio_with_correct_signs_is_unchanged(self, ratios):
        assert ratios["current_ratio"]["is_calculable"] is True

    def test_ordinary_balances_still_calculate(self):
        totals = CategoryTotals(
            total_revenue=100000.0,
            cost_of_goods_sold=60000.0,
            accounts_receivable=12000.0,
            accounts_payable=8000.0,
            inventory=15000.0,
            current_assets=40000.0,
            current_liabilities=20000.0,
        )
        engine = RatioEngine(totals)
        for result in (
            engine.calculate_dso(),
            engine.calculate_dpo(),
            engine.calculate_dio(),
            engine.calculate_gross_margin(),
            engine.calculate_quick_ratio(),
            engine.calculate_ccc(),
        ):
            assert result.is_calculable is True, result.name


class TestGrossMarginWithoutCostOfSales:
    def test_not_a_strong_margin_by_construction(self):
        result = RatioEngine(CategoryTotals(total_revenue=50000.0)).calculate_gross_margin()
        assert result.is_calculable is False
        assert "no cost of goods sold identified" in result.interpretation


class TestDataCompleteness:
    def test_an_account_with_no_type_counts_as_incomplete(self):
        balances = {f"Account {i}": {"debit": 1000.0, "credit": 0.0} for i in range(4)}
        classes = {"Account 0": "asset", "Account 1": "expense", "Account 2": "unknown", "Account 3": "unknown"}
        quality = compute_population_profile(balances, classified_accounts=classes).data_quality
        # 4 accounts x 3 fields (name, balance, type), 2 types missing
        assert quality.completeness_score == pytest.approx(10 / 12 * 100)

    def test_without_classifications_the_score_is_unchanged(self):
        balances = {f"Account {i}": {"debit": 1000.0, "credit": 0.0} for i in range(4)}
        assert compute_population_profile(balances).data_quality.completeness_score == 100.0

    def test_the_analysis_reports_less_than_100_with_unclassified_accounts(self):
        api = _api("Account Name,Debit,Credit\nCash,5000,\nZorbex Holding,3000,\nQuuxle,,8000\n")
        assert api["data_quality"]["unrecognized_types"] >= 1
        assert api["data_quality"]["completeness_score"] < 100.0


class TestGoingConcernDebtBasis:
    _BASE = dict(
        total_assets=100000.0,
        total_liabilities=60000.0,
        total_equity=40000.0,
        current_assets=20000.0,
        current_liabilities=30000.0,
        total_revenue=80000.0,
        total_expenses=70000.0,
        materiality_threshold=1000.0,
    )

    def test_the_note_is_added_to_the_working_capital_indicator(self):
        note = "1 loan account ($40,000.00) carries no current or long-term label and is treated as non-current."
        report = compute_going_concern_profile(**self._BASE, current_basis_note=note)
        wc = next(i for i in report.indicators if i.indicator_name == "Working Capital Deficit")
        assert wc.description.endswith(note)
        others = [i for i in report.indicators if i.indicator_name != "Working Capital Deficit"]
        assert all(note not in i.description for i in others)

    def test_the_pipeline_passes_it_through(self):
        csv = (
            "Account Name,Debit,Credit\nCash,30000,\nAccounts Payable,,10000\nEquipment Loan,,40000\n"
            "Equipment,50000,\nCommon Stock,,20000\nSales,,60000\nWages,50000,\n"
        )
        api = _api(csv)
        note = api["analytics"]["debt_basis_note"]
        assert note
        wc = next(i for i in api["going_concern"]["indicators"] if i["indicator_name"] == "Working Capital Deficit")
        assert note in wc["description"]
