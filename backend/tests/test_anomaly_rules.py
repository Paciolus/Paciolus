"""TB anomaly rules on the exception list.

- A round amount above materiality never rates lower than one below it.
- Dividends / Distributions (debit-balance equity) are not flagged "should be Credit".
- "Allowance for Obsolete Inventory" is not a suspense account; QuickBooks's own holding accounts
  ("Ask My Accountant", "Uncategorized Income/Expense") are.
- A concentration share uses the same total the report prints, not an absolute-balance sum.
- "Loan from Officer", "Loans from Directors" and "Note Payable - Owner" are related party;
  "Management Fee Income - Affiliate" is not described as an intercompany payable.
- A material credit-balance asset scores once.
- An ordinary step of 100 in a chart of accounts is not a "gap".
- A round thousand in a cutoff-sensitive account does not rate "high".
"""

from __future__ import annotations

import json
import logging

import pytest

from audit.pipeline import audit_trial_balance_streaming
from classification_validator import check_number_gaps
from cutoff_risk_engine import _test_round_number
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.tb_diagnostic_constants import compute_tb_diagnostic_score


def _findings(csv: str, materiality: float = 1000.0) -> list[dict]:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(csv.encode(), "tb.csv", materiality_threshold=materiality)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())["abnormal_balances"]


def _of(findings: list[dict], name: str, anomaly_type: str | None = None) -> list[dict]:
    return [
        f
        for f in findings
        if name.lower() in f["account"].lower() and (anomaly_type is None or f["anomaly_type"] == anomaly_type)
    ]


# The evaluator's c01: Equipment 60,000 less accumulated depreciation 12,000; Sales 200,000
# less returns 3,000.
_C01 = """Account Number,Account Name,Debit,Credit
1000,Cash,50000,
1100,Accounts Receivable,30000,
1200,Inventory,20000,
1500,Equipment,60000,
1510,Accumulated Depreciation,,12000
2000,Accounts Payable,,25000
2100,Accrued Liabilities,,5000
2500,Notes Payable,,40000
3000,Common Stock,,30000
3100,Retained Earnings,,30000
4000,Sales Revenue,,200000
4100,Sales Returns,3000,
5000,Cost of Goods Sold,110000,
6000,Salaries,40000,
6100,Rent Expense,12000,
6200,Utilities,8000,
6300,Depreciation Expense,5000,
6400,Interest Expense,2000,
"""


class TestRoundingSeverity:
    def test_below_materiality_is_never_rated_above_the_same_amount_above_it(self):
        above = _of(_findings(_C01, materiality=1000), "Inventory", "rounding_anomaly")
        below = _of(_findings(_C01, materiality=25000), "Inventory", "rounding_anomaly")
        assert above[0]["severity"] == "low"
        assert below[0]["severity"] == "low"
        assert below[0]["materiality"] == "immaterial"


class TestEquityDistributions:
    @pytest.mark.parametrize(
        "name", ["Dividends", "Dividends Paid", "Distributions", "Member Distributions", "Shareholder Distributions"]
    )
    def test_a_debit_balance_is_normal(self, name):
        csv = f"Account Name,Account Type,Debit,Credit\nCash,Asset,50000,\nMember Capital,Equity,,80000\n{name},Equity,30000,\n"
        assert not _of(_findings(csv), name, "natural_balance_violation")

    def test_dividends_payable_is_still_a_liability_with_its_own_check(self):
        csv = "Account Name,Account Type,Debit,Credit\nCash,Asset,60000,\nCommon Stock,Equity,,50000\nDividends Payable,Liability,5000,\nRetained Earnings,Equity,,15000\n"
        assert _of(_findings(csv), "Dividends Payable", "natural_balance_violation")


class TestSuspense:
    @pytest.mark.parametrize(
        "name", ["Allowance for Obsolete Inventory", "Reserve for Disputed Receivables", "Provision for Write-off"]
    )
    def test_a_valuation_reserve_is_not_suspense(self, name):
        csv = f"Account Name,Account Type,Debit,Credit\nInventory,Asset,90000,\n{name},Asset,,8000\nCommon Stock,Equity,,82000\n"
        assert not _of(_findings(csv), name, "suspense_account")

    def test_an_obsolete_inventory_account_without_a_reserve_word_is_still_flagged(self):
        csv = "Account Name,Account Type,Debit,Credit\nInventory - OBSOLETE/WRITE-OFF,Asset,8000,\nCommon Stock,Equity,,8000\n"
        assert _of(_findings(csv), "OBSOLETE", "suspense_account")

    @pytest.mark.parametrize("name", ["Ask My Accountant", "Uncategorized Income", "Uncategorized Expense"])
    def test_quickbooks_holding_accounts_are_suspense(self, name):
        side = ",4000," if "Income" not in name else ",,4000"
        csv = f"Account Name,Debit,Credit\nCash,50000,\nCommon Stock,,50000\n{name}{side}\nRetained Earnings{',,4000' if side == ',4000,' else ',4000,'}\n"
        assert _of(_findings(csv), name, "suspense_account")


class TestConcentration:
    def test_shares_are_of_the_net_totals_the_report_states(self):
        findings = _findings(_C01)
        equipment = _of(findings, "Equipment", "asset_concentration")[0]
        assert equipment["concentration_percent"] == 40.5  # 60,000 / 148,000 (was 34.9%)
        assert equipment["category_total"] == 148000.0
        assert "$148,000, net of contra accounts" in equipment["issue"]

    def test_a_contra_account_is_never_a_concentration(self):
        findings = _findings(_C01)
        assert not [f for f in findings if "concentration" in f["anomaly_type"] and "Accumulated" in f["account"]]
        assert not [f for f in findings if "concentration" in f["anomaly_type"] and "Returns" in f["account"]]


class TestRelatedParty:
    @pytest.mark.parametrize(
        "name",
        [
            "Loan from Officer",
            "Loans from Directors",
            "Note Payable - Owner",
            "Loan to Shareholder",
            "Advances to Members",
            "Payable to Owner",
        ],
    )
    def test_a_borrowing_with_a_party_is_related_party(self, name):
        # A loan or advance *to* a party is a receivable (debit); one *from* a party, a payable.
        if name.lower().startswith(("loan to", "advances to")):
            csv = f"Account Name,Debit,Credit\nCash,100000,\n{name},15000,\nCommon Stock,,115000\n"
        else:
            csv = f"Account Name,Debit,Credit\nCash,100000,\n{name},,15000\nCommon Stock,,85000\n"
        assert _of(_findings(csv), name, "related_party")

    @pytest.mark.parametrize(
        "name", ["Officer Salaries", "Owner's Investment", "Partner Capital", "Notes Receivable - Trade"]
    )
    def test_a_party_or_instrument_word_alone_is_not(self, name):
        csv = f"Account Name,Debit,Credit\nCash,100000,\n{name},,15000\nCommon Stock,,85000\n"
        assert not _of(_findings(csv), name, "related_party")

    def test_income_from_an_affiliate_is_not_an_intercompany_payable(self):
        csv = (
            "Account Name,Debit,Credit\nCash,100000,\nIntercompany Receivable - Sub A,45000,\n"
            "Management Fee Income - Affiliate,,12000\nCommon Stock,,133000\n"
        )
        findings = _findings(csv)
        assert not _of(findings, "Management Fee Income", "intercompany_imbalance")
        assert _of(findings, "Management Fee Income", "related_party")  # still a related party


class TestScoreDecomposition:
    _MATERIAL_CREDIT_ASSET = {
        "account": "1500 — Owner's Investment",
        "type": "Asset",
        "anomaly_type": "natural_balance_violation",
        "materiality": "material",
        "amount": 25000.0,
    }

    def test_a_named_material_credit_asset_is_not_counted_again(self):
        score, factors = compute_tb_diagnostic_score(
            1, 0, 0.0, False, True, abnormal_balances=[self._MATERIAL_CREDIT_ASSET]
        )
        names = [name for name, _pts in factors]
        assert "Credit balance in asset account" not in names
        assert score == 8

    def test_an_immaterial_one_keeps_the_unnamed_line(self):
        immaterial = {**self._MATERIAL_CREDIT_ASSET, "materiality": "immaterial"}
        score, factors = compute_tb_diagnostic_score(0, 1, 0.0, False, True, abnormal_balances=[immaterial])
        assert ("Credit balance in asset account", 3) in factors


class TestNumberGaps:
    def test_an_ordinary_100_step_chart_has_no_gaps(self):
        names = [f"{n} Account {n}" for n in (1000, 1100, 1200, 1300, 1500, 1600, 1700)]
        accounts = {n: {"debit": 100.0, "credit": 0.0} for n in names}
        assert check_number_gaps(accounts, {n: "asset" for n in names}) == []

    def test_a_gap_well_beyond_the_chart_step_is_reported(self):
        names = [f"{n} Account {n}" for n in (1000, 1100, 1200, 1300, 1900, 2000)]
        accounts = {n: {"debit": 100.0, "credit": 0.0} for n in names}
        issues = check_number_gaps(accounts, {n: "asset" for n in names})
        assert [i.account_number for i in issues] == ["1900"]


class TestCutoffRoundNumber:
    def test_a_round_thousand_is_at_most_medium(self):
        assert _test_round_number("Accounts Payable", 100000.0, 10000.0).severity == "medium"
        assert _test_round_number("Accounts Payable", 15000.0, 10000.0).severity == "low"
