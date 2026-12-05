"""
Sprint 916 — an "Account Number" column is the account key, not dropped.

Found by the Sprint 823 multi-period discovery pass (MP-2, 2026-12-05): with
the commonest export header pair, ``Account Number`` + ``Account Name``, the
detector gave the account (key) slot to "Account Name" (weight 1.0) and left
the number column unused. Two different accounts sharing a name — an asset
``1450 Deposits`` and a liability ``2450 Deposits`` — were summed into one
"Deposits" row before any tool saw them, with no warning. The shared TB
detector feeds every trial-balance tool.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from audit.pipeline import audit_trial_balance_streaming  # noqa: E402
from column_detector import detect_columns  # noqa: E402


@pytest.mark.parametrize(
    ("headers", "account", "name"),
    [
        (["Account Number", "Account Name", "Debit", "Credit"], "Account Number", "Account Name"),
        (["Account Name", "Account Number", "Debit", "Credit"], "Account Number", "Account Name"),
        (["Acct No.", "Acct Name", "Debit", "Credit"], "Acct No.", "Acct Name"),
        (["Account_No", "Account_Name", "Debit", "Credit"], "Account_No", "Account_Name"),
        (["Account Code", "Account Description", "Debit", "Credit"], "Account Code", "Account Description"),
        (["Account ID", "Account Title", "Debit", "Credit"], "Account ID", "Account Title"),
        (["Account", "Account Name", "Debit", "Credit"], "Account", "Account Name"),
        # Layouts that already worked stay the same.
        (["GL Code", "Account Description", "Debit", "Credit"], "GL Code", "Account Description"),
        (["Account", "Description", "Debit", "Credit"], "Account", "Description"),
    ],
)
def test_code_column_is_the_key_and_name_column_is_the_name(headers, account, name):
    result = detect_columns(headers)
    assert result.account_column == account
    assert result.account_name_column == name
    assert result.account_confidence >= 0.80


@pytest.mark.parametrize("header", ["Account Name", "Account Description", "Acct Name", "Account Title"])
def test_a_name_only_file_still_keys_on_the_name(header):
    """No code column: the name is the key, without a low-confidence note."""
    result = detect_columns([header, "Debit", "Credit"])
    assert result.account_column == header
    assert result.account_name_column is None
    assert result.account_confidence >= 0.80
    assert not any("low confidence" in note for note in result.detection_notes)


def test_same_name_accounts_with_different_numbers_stay_separate():
    csv = (
        b"Account Number,Account Name,Debit,Credit\n"
        b"1000,Cash,100000,\n"
        b"1450,Deposits,15000,\n"
        b"2450,Deposits,,60000\n"
        b"3000,Retained Earnings,,55000\n"
    )
    result = audit_trial_balance_streaming(csv, "tb.csv")

    assert result["column_detection"]["account_column"] == "Account Number"
    assert result["column_detection"]["account_name_column"] == "Account Name"

    deposits = sorted(key for key in result["classified_accounts"] if "Deposits" in key)
    assert len(deposits) == 2, deposits
    assert deposits[0].startswith("1450") and deposits[1].startswith("2450")

    assert result["balanced"] is True
    assert str(result["total_debits"]) == "115000.00"
    assert str(result["total_credits"]) == "115000.00"


def _tb(header: str, rows: list[tuple[str, str, str, str]]) -> bytes:
    lines = [header] + [",".join(r) for r in rows]
    return ("\n".join(lines) + "\n").encode()


_NAME_RULE_ROWS = [
    ("1010", "Cash - Operating Account", "100000", ""),
    ("1099", "EUR-AR (Euro Receivables)", "31450", ""),
    ("1599", "????-UNIDENTIFIED", "", "3500"),
    ("1850", "Intercompany Receivable - Affiliate", "250000", ""),
    ("2850", "Payable - Affiliate", "", "250000"),
    ("3000", "Retained Earnings", "", "127950"),
]


def _flags(result: dict) -> dict[str, set[str]]:
    """Map each flagged account's own name to the anomaly types it carries."""
    out: dict[str, set[str]] = {}
    for entry in result["abnormal_balances"]:
        name = entry["account"].split(" \u2014 ", 1)[-1]
        types = {entry.get("anomaly_type") or ""}
        types |= {k for k, v in entry.items() if k.startswith("is_") and v is True}
        out.setdefault(name, set()).update(types)
    return out


def test_name_rules_give_the_same_answer_with_or_without_a_code_column():
    """The FX-prefix, symbolic-name and intercompany checks read the account's own
    name, so keying on the number (Sprint 916) changes no finding. Before the
    fix, "1099 — EUR-AR …" lost its FX flag, "1599 — ????-UNIDENTIFIED" its
    symbolic flag, and the two affiliate balances (which offset) were each
    reported as unmatched intercompany."""
    code_keyed = audit_trial_balance_streaming(
        _tb("Account Number,Account Name,Debit,Credit", _NAME_RULE_ROWS), "coded.csv"
    )
    name_keyed = audit_trial_balance_streaming(
        _tb("Account Name,Debit,Credit", [r[1:] for r in _NAME_RULE_ROWS]), "named.csv"
    )
    assert code_keyed["column_detection"]["account_column"] == "Account Number"
    assert name_keyed["column_detection"]["account_column"] == "Account Name"

    coded, named = _flags(code_keyed), _flags(name_keyed)
    assert coded == named
    assert "EUR-AR (Euro Receivables)" in coded
    assert "????-UNIDENTIFIED" in coded
    assert not any("intercompany" in t for t in coded.get("Payable - Affiliate", set()))
