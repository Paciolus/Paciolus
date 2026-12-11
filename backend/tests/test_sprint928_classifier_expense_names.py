"""Sprint 928: common expense names, and the number range never overriding the name.

CEO decisions 2026-12-11 (the CEO is the accountant):
1. These common names are expenses — "I can't think of any reasons they would be anything besides expenses."
2. An account-number range must never override the account name; when they disagree the user is told, because the
   account may be misused or mislabelled. The range may still classify a name that gives no signal.

Found on production: "6200 Utilities" was unknown, so a balanced pre-closing TB failed the balance-sheet check by
exactly its $4,100 balance.
"""

from __future__ import annotations

import logging

import pytest

from account_classifier import create_classifier
from audit.pipeline import audit_trial_balance_streaming
from classification_rules import NUMBER_ONLY_CONFIDENCE
from classification_validator import (
    ClassificationIssueType,
    check_number_name_mismatch,
    run_classification_validation,
)

CLASSIFIER = create_classifier()

EXPENSES = [
    "Utilities",
    "6200 — Utilities",
    "Insurance",
    "Telephone",
    "Office Supplies",
    "Repairs and Maintenance",
    "Postage",
    "Travel",
    "Rent",
    "Freight",
    "Commissions",
    "Software",
    "Internet",
    "Electricity",
    "Fuel",
    "Contract Labor",
    "Bank Charges",
    "Bank Service Charges",
    "Bad Debt",
    "Bad Debts",
    "Sales Commissions",
]

# Forms of the same words that belong elsewhere — the new rules must not take them.
NOT_EXPENSES = [
    ("Accrued Utilities", "liability"),
    ("Prepaid Insurance", "asset"),
    ("Insurance Payable", "liability"),
    ("Rent Receivable", "asset"),
    ("Rental Income", "revenue"),
    ("Rent Income", "revenue"),
    ("Deferred Rent", "liability"),
    ("Commissions Payable", "liability"),
    ("Commission Income", "revenue"),
    ("Allowance for Bad Debts", "asset"),
    ("Allowance for Doubtful Accounts", "asset"),
    ("Bad Debt Recovery", "revenue"),
    ("Utility Deposit", "asset"),
    ("Travel Advances", "asset"),
    ("Accumulated Amortization - Software", "asset"),
    ("Fuel Inventory", "asset"),
    ("Supplies Inventory", "asset"),
    ("Current Portion of Long-Term Debt", "liability"),  # "rent" must not match inside "Current"
    ("Parent Company Payable", "liability"),
    ("Bank Loan", "liability"),
    ("Bank Overdraft", "liability"),
    ("Cash in Bank", "asset"),
    # Codex #419: compound expense phrases must not outweigh a balance-sheet qualifier.
    ("2100 Office Supplies Payable", "liability"),
    ("1300 Prepaid Office Supplies", "asset"),
    ("Accrued Repairs and Maintenance", "liability"),
    ("Sales Commissions Payable", "liability"),
    ("Accrued Expenses", "liability"),
    ("Prepaid Expenses", "asset"),
]


@pytest.mark.parametrize("name", EXPENSES)
def test_common_expense_names(name):
    assert CLASSIFIER.classify(name, 1000.0).category.value == "expense"


@pytest.mark.parametrize(("name", "expected"), NOT_EXPENSES)
def test_balance_sheet_and_income_forms_are_not_expenses(name, expected):
    assert CLASSIFIER.classify(name, 1000.0).category.value == expected


class TestNumberRangeNeverOverridesTheName:
    def test_the_name_wins_over_a_disagreeing_range(self):
        result = CLASSIFIER.classify("1450 Utilities", 1000.0)
        assert result.category.value == "expense"
        assert "ACCT#1450" not in result.matched_keywords

    def test_the_range_classifies_a_name_with_no_signal_for_review(self):
        for name, expected in (("1450 Misc", "asset"), ("6900 Misc", "expense"), ("4500 Miscellaneous", "revenue")):
            result = CLASSIFIER.classify(name, 1000.0)
            assert result.category.value == expected
            assert result.confidence == NUMBER_ONLY_CONFIDENCE
            assert result.requires_review is True

    def test_no_number_and_no_signal_stays_unknown(self):
        assert CLASSIFIER.classify("Miscellaneous", 1000.0).category.value == "unknown"

    def test_the_range_settles_a_name_that_points_two_ways(self):
        # "Sales" (revenue) and "Commissions" (expense); also a direct phrase rule.
        assert CLASSIFIER.classify("6100 Sales Commissions", 1000.0).category.value == "expense"

    def test_sprint_918_ambiguous_deposits_still_follow_the_range(self):
        result = CLASSIFIER.classify("2450 Deposits", -1000.0)
        assert result.category.value == "liability"
        assert result.requires_review is True


class TestNumberNameMismatchCheck:
    ACCOUNTS = {
        "1000 Cash": "asset",
        "1100 Accounts Receivable": "asset",
        "1450 Utilities": "expense",
        "1510 Accumulated Depreciation": "asset",
        "2000 Accounts Payable": "liability",
        "4000 Sales": "revenue",
        "6000 Rent": "expense",
        "6100 Insurance": "expense",
    }

    def _balances(self, names):
        return {n: {"debit": 100.0, "credit": 0.0} for n in names}

    def test_flags_the_disagreement(self):
        issues = check_number_name_mismatch(self._balances(self.ACCOUNTS), self.ACCOUNTS)
        assert [i.account_name for i in issues] == ["1450 Utilities"]
        issue = issues[0]
        assert issue.issue_type is ClassificationIssueType.NUMBER_NAME_MISMATCH
        assert issue.severity == "low"
        assert "1000–1999" in issue.description and "classified by its name (expense)" in issue.description

    def test_runs_in_the_validator(self):
        result = run_classification_validation(self._balances(self.ACCOUNTS), self.ACCOUNTS)
        assert result.issue_counts.get("number_name_mismatch") == 1

    def test_a_chart_on_another_numbering_scheme_is_not_flagged_account_by_account(self):
        # 5xxx revenue, 4xxx expenses: most accounts "disagree" — a different scheme, not mislabelling.
        other = {
            "5000 Sales": "revenue",
            "5100 Service Revenue": "revenue",
            "4000 Rent": "expense",
            "4100 Wages": "expense",
            "1000 Cash": "asset",
        }
        assert check_number_name_mismatch(self._balances(other), other) == []

    def test_unknown_unnumbered_and_out_of_range_accounts_are_skipped(self):
        accounts = {"Utilities": "expense", "1450 Misc": "unknown", "9100 Interest Income": "revenue"}
        assert check_number_name_mismatch(self._balances(accounts), accounts) == []


def test_the_check_file_now_passes_the_balance_sheet_check():
    """The production case: 19 accounts, balanced, pre-closing; "6200 Utilities" was unknown."""
    rows = [
        ("1000", "Cash - Operating", "48250", ""),
        ("1100", "Accounts Receivable", "31600", ""),
        ("1200", "Inventory", "22400", ""),
        ("1300", "Prepaid Expenses", "3150", ""),
        ("1500", "Equipment", "64000", ""),
        ("1510", "Accumulated Depreciation - Equipment", "", "18200"),
        ("2000", "Accounts Payable", "", "19850"),
        ("2100", "Accrued Liabilities", "", "6400"),
        ("2500", "Notes Payable", "", "40000"),
        ("3000", "Owner's Capital", "", "50000"),
        ("3100", "Retained Earnings", "", "23950"),
        ("4000", "Sales Revenue", "", "182500"),
        ("5000", "Cost of Goods Sold", "104300", ""),
        ("6000", "Salaries and Wages", "38700", ""),
        ("6100", "Rent Expense", "14400", ""),
        ("6200", "Utilities", "4100", ""),
        ("6300", "Meals Expense", "1250", ""),
        ("6400", "Depreciation Expense", "6400", ""),
        ("6500", "Interest Expense", "2350", ""),
    ]
    data = ("Account Number\tAccount Name\tDebit\tCredit\n" + "".join("\t".join(r) + "\n" for r in rows)).encode()
    logging.disable(logging.CRITICAL)
    try:
        result = audit_trial_balance_streaming(data, "check.txt", materiality_threshold=500.0)
    finally:
        logging.disable(logging.NOTSET)
    assert result["classification_summary"].get("unknown", 0) == 0
    assert result["balance_sheet_validation"]["is_balanced"] is True
    assert result["risk_summary"]["anomaly_types"].get("balance_sheet_imbalance", 0) == 0
