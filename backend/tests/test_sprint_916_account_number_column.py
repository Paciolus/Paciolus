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
    # Sprint 928 (CEO decision 2026-12-11): a name with no classifying signal takes
    # its number's range, so "1599 — ????-UNIDENTIFIED" is an asset with a credit
    # balance (a natural-balance flag) where the bare name stays unclassified. The
    # name rule this test guards — the symbolic/suspense flag — must hold either way.
    for flags in (coded, named):
        assert flags.pop("????-UNIDENTIFIED", set()) & {"suspense_account", "is_suspense_account"}
    assert coded == named
    assert "EUR-AR (Euro Receivables)" in coded
    assert not any("intercompany" in t for t in coded.get("Payable - Affiliate", set()))


# ─────────────────────────────────────────────────────────────────────
# Codex P1 on PR #392: consumers that read only ``account_column``
# ─────────────────────────────────────────────────────────────────────
# The standalone expense-category, accrual-completeness, population-profile and
# preflight tools (and the TB path's name-keyword engines) keyed and classified
# on the bare code once the code became the key: "6000" instead of "Salaries
# Expense". They now label each account "{code} — {name}" (the TB display) and
# classify on that, while keeping one entry per code.

_CODED_HEADER = ["Account Number", "Account Name", "Debit", "Credit"]
_CODED_ROWS = [
    ("1000", "Cash", "500000", ""),
    ("2100", "Accrued Liabilities", "", "12000"),
    ("2110", "Accrued Liabilities", "", "8000"),
    ("2400", "Deferred Revenue", "", "5000"),
    ("3000", "Retained Earnings", "", "150000"),
    ("4000", "Sales Revenue", "", "700000"),
    ("5000", "Cost of Goods Sold", "250000", ""),
    ("6000", "Salaries Expense", "90000", ""),
    ("6050", "Salaries Expense", "30000", ""),
    ("6100", "Depreciation Expense", "5000", ""),
]


def _rows(header: list[str], data: list[tuple[str, ...]]) -> list[dict]:
    return [dict(zip(header, r)) for r in data]


def _coded_rows() -> list[dict]:
    return _rows(_CODED_HEADER, _CODED_ROWS)


def _category_amounts(report) -> dict[str, float]:
    return {c["key"]: float(c["amount"]) for c in report.to_dict()["categories"]}


def test_expense_category_reads_the_name_on_a_code_keyed_file():
    from expense_category_engine import run_expense_category_analytics

    report = run_expense_category_analytics(_CODED_HEADER, _coded_rows(), "tb.csv")
    amounts = _category_amounts(report)
    # Both same-name payroll accounts are payroll; nothing lost by merging.
    assert amounts.get("payroll") == 120000.0, amounts
    assert amounts.get("cogs") == 250000.0, amounts
    assert amounts.get("depreciation_amortization") == 5000.0, amounts
    assert report.total_revenue == 700000.0

    # Same answer as the name-only layout.
    name_header = ["Account Name", "Debit", "Credit"]
    name_only = run_expense_category_analytics(name_header, _rows(name_header, [r[1:] for r in _CODED_ROWS]), "tb.csv")
    assert _category_amounts(name_only) == amounts


def test_accrual_completeness_reads_the_name_and_keeps_same_name_accounts_apart():
    from accrual_completeness_engine import run_accrual_completeness

    report = run_accrual_completeness(_CODED_HEADER, _coded_rows(), "tb.csv")
    accrual_names = sorted(a.account_name for a in report.accrual_accounts)
    assert accrual_names == ["2100 — Accrued Liabilities", "2110 — Accrued Liabilities"]
    assert float(report.total_accrued_balance) == 20000.0
    assert [a.account_name for a in report.deferred_revenue_accounts] == ["2400 — Deferred Revenue"]


def test_population_profile_labels_by_name_and_joins_classifications_on_any_key():
    from population_profile_engine import run_population_profile

    report = run_population_profile(_CODED_HEADER, _coded_rows(), "tb.csv")
    assert report.account_count == len(_CODED_ROWS)  # same-name accounts not merged
    top = {t.account for t in report.top_accounts}
    assert "4000 — Sales Revenue" in top
    assert {"6000 — Salaries Expense", "6050 — Salaries Expense"} <= top

    # classified_accounts keyed by the label, the code or the bare name all join.
    by_label = {"4000 — Sales Revenue": "revenue", "1000 — Cash": "asset"}
    by_code = {"4000": "revenue", "1000": "asset"}
    by_name = {"Sales Revenue": "revenue", "Cash": "asset"}
    ginis = []
    for classified in (by_label, by_code, by_name):
        r = run_population_profile(_CODED_HEADER, _coded_rows(), "tb.csv", classified_accounts=classified)
        cats = {t.account: t.category for t in r.top_accounts}
        assert cats["4000 — Sales Revenue"].lower() == "revenue", cats
        assert cats["1000 — Cash"].lower() == "asset", cats
        ginis.append(r.category_gini)
    assert ginis[0] == ginis[1] == ginis[2]


@pytest.mark.parametrize(
    ("header", "data"),
    [
        (["Account Number", "Debit", "Credit"], [("1000", "5", ""), ("4000", "", "5")]),
        (["Account Name", "Debit", "Credit"], [("Cash", "5", ""), ("Sales Revenue", "", "5")]),
    ],
)
def test_single_account_column_files_keep_their_keys(header, data):
    from population_profile_engine import run_population_profile

    report = run_population_profile(header, _rows(header, data), "tb.csv")
    assert {t.account for t in report.top_accounts} == {d[0] for d in data}


def test_preflight_classifies_and_checks_encoding_on_the_name():
    from preflight_engine import run_preflight

    data = _CODED_ROWS + [("6200", "Café Supplies", "1000", "")]
    report = run_preflight(_CODED_HEADER, _rows(_CODED_HEADER, data), "tb.csv")
    cc = report.category_completeness
    assert cc is not None
    # "5000 — Cost of Goods Sold" is seen as COGS: no false "Revenue but no COGS" gap.
    assert cc.cogs_gap is False
    assert cc.cogs_total == 250000.0
    assert cc.missing_categories == []
    # The non-ASCII name is reported, from the name column.
    assert [(a.value, a.column) for a in report.encoding_anomalies] == [("Café Supplies", "Account Name")]


def test_tb_path_name_keyword_engines_read_the_name():
    """The TB path keys on the code too; its expense, accrual, lease and cut-off
    engines get the "{code} — {name}" labels."""
    result = audit_trial_balance_streaming(_tb(",".join(_CODED_HEADER), _CODED_ROWS), "tb.csv")
    amounts = {c["key"]: float(c["amount"]) for c in result["expense_category_analytics"]["categories"]}
    assert amounts.get("payroll") == 120000.0, amounts
    accruals = sorted(a["account_name"] for a in result["accrual_completeness"]["accrual_accounts"])
    assert accruals == ["2100 — Accrued Liabilities", "2110 — Accrued Liabilities"]
