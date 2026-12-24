"""Sprint 938: the financial statements follow the TB analysis's classification (evaluation P2-9).

``reports/tb-evaluation-2026-12-11.md`` P2-9: the diagnostic screen / PDF and the financial
statements disagreed on the same TB — two classifiers (``lead_sheet_mapping`` keywords vs the
analysis). On the evaluator's QuickBooks file (c03) the statements put Credit Card and Payroll
Liabilities under long-term liabilities and an unlabeled Loan Payable under current; on the
construction file (c12) total assets were $585,000 against $655,000 and Billings in Excess was
long-term. CEO decision 2026-12-11 (this sprint): the statements follow the analysis — its account
type, and its current / non-current rule (``ratio_engine.is_current``); keywords pick the line.
The two files below are the evaluator's synthetic test inputs.
"""

from __future__ import annotations

import json
import logging

import pytest

from audit.pipeline import audit_trial_balance_streaming
from classification_rules import AccountCategory
from financial_statement_builder import FinancialStatementBuilder
from lead_sheet_mapping import LeadSheet, group_by_lead_sheet
from pdf.sections.balance_sheet import unclassified_note
from ratio_engine import is_current
from shared.diagnostic_response_schemas import TrialBalanceResponse

_FILES = {
    "c03_qb.csv": """Account,Debit,Credit
Checking,25000,
Savings,10000,
Accounts Receivable (A/R),18000,
Undeposited Funds,2000,
Inventory Asset,15000,
Prepaid Insurance,1800,
Furniture and Equipment,30000,
Accumulated Depreciation,,9000
Accounts Payable (A/P),,12000
Credit Card,,3500
Payroll Liabilities,,2200
Sales Tax Payable,,1300
Loan Payable,,20000
Owner's Investment,,25000
Owner's Draw,12000,
Retained Earnings,,17500
Sales,,150000
Service Income,,20000
Cost of Goods Sold,80000,
Payroll Expenses,45000,
Merchant Account Fees,3200,
Dues and Subscriptions,1100,
Meals and Entertainment,2400,
Professional Fees,4000,
Advertising and Marketing,6500,
Depreciation,3000,
Interest Paid,1500,
""",
    "c12_construction.csv": """Account Number,Account Name,Debit,Credit
1000,Cash,150000,
1100,Contract Receivables,220000,
1150,Retainage Receivable,45000,
1200,Costs and Estimated Earnings in Excess of Billings,60000,
1500,Construction Equipment,300000,
1590,Accumulated Depreciation,,120000
2000,Accounts Payable,,130000
2050,Retainage Payable,,30000
2100,Billings in Excess of Costs and Estimated Earnings,,50000
2500,Equipment Loans,,100000
3000,Common Stock,,10000
3100,Retained Earnings,,254000
4000,Contract Revenue,,900000
5000,Job Costs - Materials,280000,
5100,Subcontractors,250000,
5200,Direct Labor,180000,
6000,General and Administrative,70000,
6100,Equipment Depreciation,30000,
6200,Interest Expense,9000,
""",
}


def _api(data: bytes, name: str = "tb.csv") -> dict:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(data, name, materiality_threshold=1000.0)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


def _statements(api: dict) -> dict:
    return FinancialStatementBuilder(api["lead_sheet_grouping"]).build().to_dict()


def _line(statements: dict, label: str) -> float:
    return float(next(i["amount"] for i in statements["balance_sheet"] if i["label"] == label))


def _sheet_of(api: dict, account_substring: str) -> str:
    for summary in api["lead_sheet_grouping"]["summaries"]:
        for account in summary["accounts"]:
            if account_substring in str(account.get("account") or account.get("name")):
                return summary["lead_sheet"]
    raise AssertionError(f"{account_substring} not on any lead sheet")


@pytest.mark.parametrize("fixture", ["c03_qb.csv", "c12_construction.csv"])
def test_statements_agree_with_the_diagnostics(fixture):
    api = _api(_FILES[fixture].encode(), fixture)
    fs = _statements(api)
    totals = api["analytics"]["category_totals"]
    assert float(fs["total_assets"]) == float(totals["total_assets"])
    assert float(fs["total_liabilities"]) == float(totals["total_liabilities"])
    assert _line(fs, "Total Current Assets") == float(totals["current_assets"])
    assert _line(fs, "Total Current Liabilities") == float(totals["current_liabilities"])
    assert float(fs["net_income"]) == float(totals["total_revenue"]) - float(totals["total_expenses"])
    assert fs["is_balanced"] is True


class TestQuickBooksFile:
    @pytest.fixture(scope="class")
    def api(self) -> dict:
        return _api(_FILES["c03_qb.csv"].encode(), "c03_qb.csv")

    @pytest.mark.parametrize("name", ["Credit Card", "Payroll Liabilities", "Sales Tax Payable"])
    def test_current_liabilities_are_current(self, api, name):
        assert _sheet_of(api, name) in ("G", "H")

    def test_an_unlabeled_loan_is_long_term_debt(self, api):
        assert _sheet_of(api, "Loan Payable") == "I"  # CEO 2026-12-11: non-current, disclosed

    def test_owners_investment_is_equity(self, api):
        assert _sheet_of(api, "Owner's Investment") == "K"  # was "Other Assets"

    def test_checking_is_cash(self, api):
        assert _sheet_of(api, "Checking") == "A"


def test_construction_billings_in_excess_is_current():
    api = _api(_FILES["c12_construction.csv"].encode(), "c12.csv")
    assert _sheet_of(api, "Billings in Excess") in ("G", "H")
    assert _sheet_of(api, "Equipment Loans") == "I"


class TestUnclassified:
    _CSV = (
        b"Account Name,Debit,Credit\nCash,30000,\nTaxes and Licenses,4000,\nZorbex Holding,1000,\nCommon Stock,,35000\n"
    )

    def test_unclassified_accounts_go_to_z_not_a_keyword_section(self):
        api = _api(self._CSV)
        assert _sheet_of(api, "Zorbex") == "Z"

    # Pre-launch order 29 (29B): one explicitly unclassified account and nothing else that
    # could move the balance. Without it the same TB balances (the control below), so the
    # imbalance asserted here can only come from that account. The old test skipped when
    # the statement balanced, which an unrelated offsetting error could also cause.
    _ONE_UNCLASSIFIED = b"Account Name,Debit,Credit\nCash,30000,\nZorbex Holding,1000,\nCommon Stock,,31000\n"
    _CONTROL = b"Account Name,Debit,Credit\nCash,30000,\nCommon Stock,,30000\n"

    def test_an_out_of_balance_statement_says_why(self):
        api = _api(self._ONE_UNCLASSIFIED)
        assert _sheet_of(api, "Zorbex") == "Z"
        fs = FinancialStatementBuilder(api["lead_sheet_grouping"]).build()
        assert fs.is_balanced is False
        assert fs.unclassified_count == 1
        assert fs.unclassified_net == 1000
        assert fs.total_assets == 30000
        assert fs.total_equity == 31000
        assert fs.balance_difference == -1000  # assets short by exactly the unclassified debit
        assert unclassified_note(fs) == (
            "1 unclassified account (net $1,000.00, lead sheet Z) is in no statement line, as in the "
            "diagnostic totals. Assign an account type to them and re-run the analysis."
        )

    def test_the_same_tb_without_the_unclassified_account_balances(self):
        fs = FinancialStatementBuilder(_api(self._CONTROL)["lead_sheet_grouping"]).build()
        assert fs.is_balanced is True
        assert fs.unclassified_count == 0
        assert unclassified_note(fs) == ""


class TestDefaultCallersUnchanged:
    def test_without_follow_classifier_the_keyword_rules_decide(self):
        accounts = [{"account": "Loan Payable", "debit": 0, "credit": 20000, "type": "liability"}]
        grouping = group_by_lead_sheet(accounts)
        assert grouping.summaries[0].lead_sheet == LeadSheet.G  # unchanged for multi-period etc.

    def test_with_it_the_shared_rule_decides(self):
        accounts = [{"account": "Loan Payable", "debit": 0, "credit": 20000, "type": "liability"}]
        grouping = group_by_lead_sheet(accounts, follow_classifier=True)
        assert grouping.summaries[0].lead_sheet == LeadSheet.I

    def test_a_supplied_subtype_wins(self):
        accounts = [{"account": "Loan Payable", "debit": 0, "credit": 20000, "type": "liability"}]
        grouping = group_by_lead_sheet(accounts, follow_classifier=True, subtypes={"Loan Payable": "Current Liability"})
        assert grouping.summaries[0].lead_sheet in (LeadSheet.G, LeadSheet.H)


class TestIsCurrent:
    @pytest.mark.parametrize(
        ("category", "name", "subtype", "expected"),
        [
            ("asset", "checking", "", True),
            ("asset", "furniture and equipment", "", False),
            ("asset", "allowance for doubtful accounts", "", True),
            ("asset", "equipment", "current asset", True),
            ("liability", "credit card", "", True),
            ("liability", "loan payable", "", False),
            ("liability", "current portion of loan payable", "", True),
            ("liability", "loan payable", "current liability", True),
            ("equity", "common stock", "", False),
        ],
    )
    def test_cases(self, category, name, subtype, expected):
        assert is_current(category, name, subtype) is expected

    def test_category_enum_values_are_accepted(self):
        assert is_current(AccountCategory.ASSET.value, "cash", "") is True


def test_multi_sheet_statements_keep_a_supplied_subtype():
    """Codex #430: a Loan Payable typed "Current Liability" stays current in the statements."""
    import io

    import pandas as pd

    from audit.pipeline import audit_trial_balance_multi_sheet

    sheet = pd.DataFrame(
        {
            "Account Name": ["Cash", "Loan Payable", "Common Stock"],
            "Account Type": ["Current Asset", "Current Liability", "Equity"],
            "Debit": [30000.0, 0, 0],
            "Credit": [0, 10000.0, 20000.0],
        }
    )
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sheet.to_excel(writer, sheet_name="A", index=False)
        sheet.to_excel(writer, sheet_name="B", index=False)
    logging.disable(logging.CRITICAL)
    try:
        result = audit_trial_balance_multi_sheet(
            file_bytes=output.getvalue(), filename="m.xlsx", selected_sheets=["A", "B"], materiality_threshold=0
        )
    finally:
        logging.disable(logging.NOTSET)
    assert float(result["category_totals"]["current_liabilities"]) == 20000.0
    fs = FinancialStatementBuilder(result["lead_sheet_grouping"]).build().to_dict()
    assert _line(fs, "Total Current Liabilities") == 20000.0
