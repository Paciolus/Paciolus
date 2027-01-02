"""Account names the classifier read as the wrong category or left unknown (evaluation P1-2).

A battery of account names, with the category each must read as. A wrong or unknown category raises false abnormal
balances and leaves the account out of the totals.

A word naming the object an account is about ("equipment", "vehicle", "investment") must not outweigh the word
saying what the account is ("expense", "loan", "income", "gain"), as in "Equipment Loan", "Investment Income" and
"Gain/Loss on Sale of Equipment".
"""

from __future__ import annotations

import logging

import pytest

from account_classifier import create_classifier
from audit.pipeline import audit_trial_balance_streaming
from classification_rules import AccountCategory, is_contra_account

CLASSIFIER = create_classifier()
A, L, E, R, X, U = "asset", "liability", "equity", "revenue", "expense", "unknown"

# Names a single word would put in the wrong category.
WRONG_TYPE = [
    ("Owner's Investment", E),
    ("Owner Investment", E),
    ("Accumulated Other Comprehensive Income", E),
    ("Other Comprehensive Income", E),
    ("Provision for Income Taxes", X),
    ("Income Taxes", X),
    ("Income Tax Expense", X),
    ("Credit Card Fees", X),
    ("Vehicle Expense", X),
    ("Equipment Rental", X),
    ("Equipment Depreciation", X),
    ("Loan to Shareholder", A),
    ("Loans to Officers", A),
    ("Employee Loans", A),
    ("Allowance for Loan Losses", A),
    ("Provision for Loan Losses", X),
    ("Costs and Estimated Earnings in Excess of Billings", A),
    ("Billings in Excess of Costs and Estimated Earnings", L),
    ("Equipment Loan", L),
    ("Vehicle Loan", L),
    ("Investment Income", R),
    ("Gain on Sale of Equipment", R),
    ("Loss on Sale of Equipment", X),
    ("Unrealized Loss on Investments", X),
    ("Realized Gain on Investments", R),
    ("Property Tax", X),
    ("Accrued Property Taxes", L),
    ("Investment Advisory Fees", X),
    ("Loan Payable - Equipment", L),
]

# Names no single word classifies.
WAS_UNKNOWN = [
    ("Allowance for Credit Losses", A),
    ("Accumulated Depletion", A),
    ("Reserve for Obsolescence", A),
    ("Inventory Reserve", A),
    ("Deferred Tax Asset", A),
    ("Right-of-Use Asset", A),
    ("ROU Asset", A),
    ("Intangible Assets", A),
    ("Leasehold Improvements", A),
    ("Construction in Progress", A),
    ("Raw Materials", A),
    ("Work in Process", A),
    ("Finished Goods", A),
    ("Money Market Account", A),
    ("Lease Liability", L),
    ("Operating Lease Liability - Non-Current", L),
    ("Deferred Tax Liability", L),
    ("Payroll Liabilities", L),
    ("Customer Credits", L),
    ("Warranty Reserve", L),
    ("Pension Liability", L),
    ("Employee Withholdings", L),
    ("Asset Retirement Obligation", L),
    ("Members' Equity", E),
    ("Opening Balance Equity", E),
    ("Accumulated Deficit", E),
    ("Owner's Draw", E),
    ("Owner Withdrawals", E),
    ("Noncontrolling Interest", E),
    ("Net Assets Without Donor Restrictions", E),
    ("Net Assets With Donor Restrictions", E),
    ("Program Service Fees", R),
    ("Gain on Disposal", R),
    ("Merchant Fees", X),
    ("Accounting Fees", X),
    ("Membership Dues", X),
    ("Loss on Disposal", X),
    ("Purchases", X),
    ("Purchase Discounts", X),
    ("Payroll", X),
    ("Employee Benefits", X),
    ("Marketing", X),
    ("Meals and Entertainment", X),
    ("Travel and Entertainment", X),
    ("Depreciation", X),
    ("Amortization", X),
    ("Interest Paid", X),
    ("Subcontractors", X),
    ("Direct Labor", X),
    ("General and Administrative", X),
    ("Research and Development", X),
    ("Workers Compensation", X),
    ("Workers' Compensation Insurance", X),
    ("Training", X),
    ("Management and General", X),
    ("Fundraising", X),
]

# Forms the name rules must not take, and names other rules already read right.
UNCHANGED = [
    ("Equipment", A),
    ("Vehicles", A),
    ("Office Equipment at Cost", A),
    ("Accumulated Depreciation - Equipment", A),
    ("Investments", A),
    ("Investment in Equity Securities", A),
    ("Equity Method Investment", A),
    # Capitalized assets and investments held, not owners' capital or an expense.
    ("Capital Improvements - Building", A),
    ("Capital Improvements - Equipment", A),
    ("Capital Improvements", A),
    ("Purchase of Equipment", A),
    ("Equity Investments", A),
    ("Equity Investment in Affiliate", A),
    ("Investments - Equity", A),
    ("Rental Property", A),
    ("Interest Receivable", A),
    ("Contributions Receivable", A),
    ("Loan Receivable", A),
    ("Due from Shareholder", A),
    ("Allowance for Doubtful Accounts", A),
    ("Prepaid Income Taxes", A),
    ("Credit Card", L),
    ("Credit Card Payable", L),
    ("Income Taxes Payable", L),
    ("Accrued Income Taxes", L),
    ("Payroll Tax Liability", L),
    ("Accrued Payroll", L),
    ("Interest Payable", L),
    ("Accrued Interest", L),
    ("Loan from Shareholder", L),
    ("Due to Shareholder", L),
    ("Bank Loan", L),
    ("Notes Payable", L),
    ("Equipment Notes Payable", L),
    ("Unearned Revenue", L),
    ("Common Stock", E),
    ("Retained Earnings", E),
    ("Capital Contributions", E),
    ("Treasury Stock", E),
    ("Partner Capital", E),
    ("Sales Revenue", R),
    ("Interest Income", R),
    ("Fee Income", R),
    ("Other Income", R),
    ("Unrealized Gain on Investments", R),
    ("Equity in Earnings of Affiliate", R),
    ("Contribution Revenue", R),
    ("Rent Expense", X),
    ("Professional Fees", X),
    ("General Liability Insurance", X),
    ("Charitable Contributions", X),
    ("Payroll Tax Expense", X),
    ("Bank Charges", X),
    ("Sales Commissions", X),
    ("Cost of Goods Sold", X),
]


@pytest.mark.parametrize(("name", "expected"), WRONG_TYPE + WAS_UNKNOWN + UNCHANGED)
def test_classification(name, expected):
    assert CLASSIFIER.classify(name, 0.0).category.value == expected


class TestAmbiguousNames:
    """Fees, contributions and donations: the chart's number range decides; review is flagged."""

    def test_fees_without_a_number_are_an_expense_for_review(self):
        result = CLASSIFIER.classify("Consulting Fees", 0.0)
        assert result.category == AccountCategory.EXPENSE
        assert result.requires_review is True

    def test_fees_in_the_revenue_range_are_revenue(self):
        assert CLASSIFIER.classify("4100 Consulting Fees", 0.0).category == AccountCategory.REVENUE

    @pytest.mark.parametrize("name", ["Contributions", "Donations"])
    def test_contributions_without_a_number_stay_unclassified(self, name):
        assert CLASSIFIER.classify(name, 0.0).category == AccountCategory.UNKNOWN

    @pytest.mark.parametrize(("name", "expected"), [("4200 Contributions", R), ("6800 Donations", X)])
    def test_contributions_follow_the_number_range(self, name, expected):
        result = CLASSIFIER.classify(name, 0.0)
        assert result.category.value == expected
        assert result.requires_review is True


class TestContraAccounts:
    @pytest.mark.parametrize("name", ["Owner's Draw", "Owner Withdrawals", "Partner Draws"])
    def test_draws_are_contra_equity(self, name):
        assert is_contra_account(name, AccountCategory.EQUITY)

    @pytest.mark.parametrize("name", ["Purchase Discounts", "Purchase Returns and Allowances"])
    def test_purchase_discounts_are_contra_expense(self, name):
        assert is_contra_account(name, AccountCategory.EXPENSE)

    def test_accumulated_depletion_is_contra_asset(self):
        assert is_contra_account("Accumulated Depletion", AccountCategory.ASSET)

    def test_an_ordinary_expense_is_not_contra(self):
        assert not is_contra_account("Purchases", AccountCategory.EXPENSE)


def _run(body: bytes) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(
            b"Account Name,Debit,Credit\n" + body, "p12.csv", materiality_threshold=500.0
        )
    finally:
        logging.disable(logging.NOTSET)


class TestPipeline:
    def test_owners_investment_is_equity_and_not_an_abnormal_balance(self):
        # The evaluation's c03_qb case: a normal equity credit was a high-severity "should be Debit" finding.
        result = _run(b"Checking,25000,\nOwner's Investment,,25000\n")
        abnormal = [a["account"] for a in result["abnormal_balances"]]
        assert "Owner's Investment" not in abnormal
        assert result["analytics"]["excluded_accounts"]["count"] == 0
        assert float(result["category_totals"]["total_equity"]) == 25000.0

    def test_contra_and_draw_accounts_are_in_the_totals_and_not_flagged(self):
        result = _run(
            b"Checking,30000,\n"
            b"Accounts Receivable,10000,\n"
            b"Allowance for Credit Losses,,1000\n"
            b"Members' Equity,,30000\n"
            b"Owner's Draw,5000,\n"
            b"Service Revenue,,20000\n"
            b"Purchases,8000,\n"
            b"Purchase Discounts,,2000\n"
        )
        assert result["analytics"]["excluded_accounts"]["count"] == 0
        abnormal = {a["account"] for a in result["abnormal_balances"]}
        assert not abnormal & {"Allowance for Credit Losses", "Owner's Draw", "Purchase Discounts"}
        assert result["balance_sheet_validation"]["is_balanced"] is True


class TestValidatorContraPatterns:
    @pytest.mark.parametrize(
        "name",
        [
            "Owner's Draw",
            "Owner Withdrawals",
            "Accumulated Deficit",
            "Allowance for Credit Losses",
            "Accumulated Depletion",
        ],
    )
    def test_validator_treats_new_contra_accounts_as_contra(self, name):
        from classification_validator import _is_contra_account

        assert _is_contra_account(name)


@pytest.mark.parametrize(
    "name",
    [
        "Accumulated Amortization - Software",
        "Accumulated Depreciation - Vehicle Equipment",
        "Accumulated Depreciation - Building Repairs and Improvements",
        "Accumulated Depletion - Mineral Rights",
        "Accumulated Impairment - Intangibles",
    ],
)
def test_accumulated_contra_phrases_outrank_expense_words(name):
    # "amortization" (0.70) + "software" (0.70) outweighed "accumulated amortization" (0.90) on the first draft.
    assert CLASSIFIER.classify(name, -1000.0).category == AccountCategory.ASSET


# The word for the charge ("cost of", "amortization", "impairment", "write-down", "interest") outranks the noun after
# it, and a balance that carries one of those words stays a balance.
CHARGES_AND_BALANCES = [
    ("Cost of Revenue", X),
    ("Costs of Revenue", X),
    ("Cost of Service Revenue", X),
    ("Amortization of Intangibles", X),
    ("Goodwill Impairment", X),
    ("Inventory Write-down", X),
    ("Amortization of Right-of-Use Asset", X),
    ("Mortgage Interest", X),
    ("Interest on Loan", X),
    ("Interest on Bonds Payable", X),
    ("Loan Fees", X),
    ("401(k) Match", X),
    ("Bonuses", X),
    ("Stock-Based Compensation", X),
    ("Equity-Based Compensation", X),
    ("Provision for Credit Losses", X),
    ("Officer Compensation", X),
    ("Guaranteed Payments to Partners", X),
    ("Foreign Exchange Loss", X),
    ("Penalties and Fines", X),
    ("Customer Relationships", A),
    ("Customer Lists", A),
    ("Accrued Revenue", A),
    ("Unbilled Revenue", A),
    ("Accrued Income", A),
    ("Capitalized Software", A),
    ("Advances to Suppliers", A),
    ("Accumulated Amortization", A),
    ("Interest Receivable", A),
    ("Interest Payable", L),
    ("Accrued Interest", L),
    ("Interest Income", R),
    ("Consulting Fees Earned", R),
    ("Accrued Income Taxes", L),
    ("Share Premium", E),
    ("Contributions", U),
    ("Donations", U),
]


@pytest.mark.parametrize(("name", "expected"), CHARGES_AND_BALANCES)
def test_the_charge_outranks_the_noun_that_follows(name, expected):
    assert CLASSIFIER.classify(name, 0).category.value == expected
