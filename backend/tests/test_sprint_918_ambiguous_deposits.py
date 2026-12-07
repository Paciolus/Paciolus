"""
Sprint 918 — "Deposits" alone does not outvote the account-number range.

Found in the Sprint 916 post-merge check on production (2026-12-06): with
``1450 Deposits`` (asset) and ``2450 Deposits`` (liability) kept apart by
Sprint 916, the liability was still classified an asset — the "deposit" keyword
(0.70) outweighed the 2000-2999 liability range (0.30) — so it was flagged as an
abnormal credit balance and the balance sheet netted it against 1450, showing
assets and liabilities each $5,000 short. "Deposits" names both a deposit paid
(asset) and a customer deposit received (liability); when it is the only name
match, the number range decides, at review confidence, and the lead sheet follows.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from account_classifier import AccountClassifier  # noqa: E402
from audit.pipeline import audit_trial_balance_streaming  # noqa: E402
from classification_rules import AMBIGUOUS_NUMBER_RANGE_CONFIDENCE, AccountCategory  # noqa: E402
from lead_sheet_mapping import LeadSheet, assign_lead_sheet  # noqa: E402


@pytest.mark.parametrize(
    ("name", "balance", "category", "sheet"),
    [
        # The number range decides for a bare "Deposits".
        ("2450 — Deposits", -5000.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("2450 Deposits", -5000.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("1450 — Deposits", 5000.0, AccountCategory.ASSET, LeadSheet.D),
        # No number: the keyword still decides, as before.
        ("Deposits", 5000.0, AccountCategory.ASSET, LeadSheet.D),
        # A qualified name is not ambiguous: the name decides even against the range.
        ("2450 Security Deposit", 100.0, AccountCategory.ASSET, LeadSheet.D),
        ("1500 Utility Deposit", 100.0, AccountCategory.ASSET, LeadSheet.D),
        ("2400 Customer Deposits", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("Customer Deposits", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("Deposits in Transit", 100.0, AccountCategory.ASSET, LeadSheet.D),
        # PR #395 review: a liability qualifier still wins over "security"/"utility deposit".
        ("2450 Security Deposits Payable", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("Security Deposits Payable", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("2450 Utility Deposits Payable", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("Tenant Security Deposits", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
        ("Security Deposits Held", -100.0, AccountCategory.LIABILITY, LeadSheet.H),
    ],
)
def test_deposit_classification_and_lead_sheet_agree(name, balance, category, sheet):
    result = AccountClassifier().classify(name, balance)
    assert result.category == category
    assert assign_lead_sheet(name, result.category).lead_sheet == sheet


def test_number_range_decision_is_flagged_for_review():
    result = AccountClassifier().classify("2450 — Deposits", -5000.0)
    assert result.confidence == AMBIGUOUS_NUMBER_RANGE_CONFIDENCE
    assert result.requires_review is True
    assert result.is_abnormal is False


def test_a_debit_on_a_liability_deposit_is_still_abnormal():
    """The range picks the category; the balance direction is still tested against it."""
    result = AccountClassifier().classify("2450 Deposits", 5000.0)
    assert result.category == AccountCategory.LIABILITY
    assert result.is_abnormal is True


def test_same_name_deposits_land_on_both_sides_of_the_balance_sheet():
    csv = (
        b"Account Number,Account Name,Debit,Credit\n"
        b"1000,Cash,50000,\n"
        b"1450,Deposits,5000,\n"
        b"2450,Deposits,,5000\n"
        b"3000,Retained Earnings,,50000\n"
    )
    result = audit_trial_balance_streaming(csv, "tb.csv")

    by_code = {key.split(" ")[0]: value for key, value in result["classified_accounts"].items()}
    assert by_code["1450"] == "asset"
    assert by_code["2450"] == "liability"
    flags_2450 = {a.get("anomaly_type") for a in result["abnormal_balances"] if a["account"].startswith("2450")}
    # A concentration observation may remain; an abnormal-balance flag must not.
    assert flags_2450 <= {"liability_concentration"}, flags_2450


# --- Sprint 918: the column-mapping step can name the account-name column too ---

_GENERIC = (
    b"Col A,Col B,Col C,Col D\n1000,Cash,50000,0\n2000,Accounts Payable,0,10000\n3000,Retained Earnings,0,40000\n"
)


def test_a_mapped_name_column_labels_code_keyed_accounts():
    mapping = {
        "account_column": "Col A",
        "account_name_column": "Col B",
        "debit_column": "Col C",
        "credit_column": "Col D",
    }
    result = audit_trial_balance_streaming(_GENERIC, "tb.csv", column_mapping=mapping)

    assert result["column_detection"]["account_column"] == "Col A"
    assert result["column_detection"]["account_name_column"] == "Col B"
    by_code = {key.split(" ")[0]: (key, value) for key, value in result["classified_accounts"].items()}
    assert by_code["1000"] == ("1000 \u2014 Cash", "asset")
    assert by_code["2000"][1] == "liability"
    assert by_code["3000"][1] == "equity"
    assert not any(a.get("anomaly_type") == "suspense_account" for a in result["abnormal_balances"])


def test_a_mapping_without_a_name_column_behaves_as_before():
    mapping = {"account_column": "Col A", "debit_column": "Col C", "credit_column": "Col D"}
    result = audit_trial_balance_streaming(_GENERIC, "tb.csv", column_mapping=mapping)
    assert result["column_detection"]["account_column"] == "Col A"
    assert result["balanced"] is True


def test_column_mapping_validates_the_name_column():
    from column_detector import ColumnMapping

    ok, errors = ColumnMapping.from_dict(
        {"account_column": "Col A", "account_name_column": "Nope", "debit_column": "Col C", "credit_column": "Col D"}
    ).is_valid(["Col A", "Col B", "Col C", "Col D"])
    assert not ok and any("Account name column" in e for e in errors)
    assert (
        ColumnMapping.from_dict(
            {"account_column": "Col A", "debit_column": "Col C", "credit_column": "Col D"}
        ).account_name_column
        == ""
    )
