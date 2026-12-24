"""Sprint 1018 (pre-launch order 21, item 10D, approved 2026-12-23): the memos'
"High Severity ... Detail" sections choose entries by their own severity.

Each memo (JE, AP, payroll, revenue, fixed assets) listed every entry of the
tests whose *test* severity was HIGH, MEDIUM and LOW entries included, and
never the HIGH entries of MEDIUM or LOW tests. The headings counted the kept
list. Now a test with at least one HIGH entry gets its table holding only its
HIGH entries, under a heading "N HIGH of M flagged"; aggregate findings stay
out; a memo with no HIGH entries prints no section.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from io import BytesIO
from typing import Any

import pytest

from shared.high_severity_detail import high_detail_tests, high_heading_counts, is_high_entry


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    return re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in PdfReader(BytesIO(pdf)).pages))


def _test(key: str, name: str, severity: str, flags: list[dict], tier: str = "structural") -> dict:
    return {
        "test_name": name,
        "test_key": key,
        "test_tier": tier,
        "entries_flagged": len(flags),
        "total_entries": 500,
        "flag_rate": len(flags) / 500,
        "severity": severity,
        "description": name,
        "flagged_entries": flags,
        "skipped": False,
    }


def _flag(entry: dict, severity: str, key: str, name: str, **details: Any) -> dict:
    return {
        "entry": entry,
        "severity": severity,
        "test_key": key,
        "test_name": name,
        "test_tier": "structural",
        "issue": f"{severity} flag",
        "confidence": 0.8,
        "details": details or {},
    }


# Per memo: generator, a base result, the entry with a marker, the two tests' keys and names, the section title.
# Markers are short (QXA...) so a narrow table column does not wrap them.
def _je() -> tuple[Callable, dict, Callable, tuple, tuple, str]:
    from je_testing_memo_generator import generate_je_testing_memo
    from tests.test_je_testing_memo import _make_je_result

    def entry(marker: str, row: int) -> dict:
        return {
            "entry_id": marker,
            "entry_date": "2025-03-01",
            "account": "Cash",
            "debit": 100000.0,
            "credit": 0.0,
            "description": "x",
            "row_number": row,
        }

    return (
        generate_je_testing_memo,
        _make_je_result(),
        entry,
        ("unbalanced_entries", "Unbalanced Entries"),
        ("weekend_postings", "Weekend Postings"),
        "High Severity Entry Detail",
    )


def _ap():
    from ap_testing_memo_generator import generate_ap_testing_memo
    from tests.test_ap_testing_memo import _make_ap_result

    def entry(marker: str, row: int) -> dict:
        return {
            "vendor_name": marker,
            "invoice_number": f"INV{row}",
            "invoice_date": "2025-03-01",
            "payment_date": "2025-03-02",
            "amount": 9990.0,
            "check_number": str(row),
            "row_number": row,
        }

    return (
        generate_ap_testing_memo,
        _make_ap_result(),
        entry,
        ("exact_duplicate_payments", "Exact Duplicate Payments"),
        ("just_below_threshold", "Just Below Threshold"),
        "High Severity Payment Detail",
    )


def _payroll():
    from payroll_testing_memo_generator import generate_payroll_testing_memo
    from tests.test_payroll_testing_memo import _make_payroll_result

    def entry(marker: str, row: int) -> dict:
        return {"employee_id": marker, "employee_name": f"Name {row}", "gross_pay": 5000.0, "_row_index": row}

    return (
        generate_payroll_testing_memo,
        _make_payroll_result(),
        entry,
        ("PR-T2", "Missing Critical Fields"),
        ("PR-T3", "Round Salary Amounts"),
        "High Severity Employee Detail",
    )


def _revenue():
    from revenue_testing_memo_generator import generate_revenue_testing_memo
    from tests.test_revenue_testing_memo import _make_revenue_result

    def entry(marker: str, row: int) -> dict:
        return {
            "reference": marker,
            "date": "2025-03-01",
            "amount": -1000.0,
            "account_name": "Product Revenue",
            "row_number": row,
        }

    return (
        generate_revenue_testing_memo,
        _make_revenue_result(),
        entry,
        ("large_manual_entries", "Large Manual Entries"),
        ("zscore_outliers", "Z-Score Outliers"),
        "High Severity Entry Detail",
    )


def _fixed_assets():
    from fixed_asset_testing_memo_generator import generate_fixed_asset_testing_memo
    from tests.test_fixed_asset_testing_memo import _make_fa_result

    def entry(marker: str, row: int) -> dict:
        return {"asset_id": marker, "description": "Truck", "cost": 50000.0, "row_number": row}

    return (
        generate_fixed_asset_testing_memo,
        _make_fa_result(),
        entry,
        ("fully_depreciated", "Fully Depreciated Assets"),
        ("useful_life_outliers", "Useful Life Outliers"),
        "High Severity Asset Detail",
    )


MEMOS = {"je": _je, "ap": _ap, "payroll": _payroll, "revenue": _revenue, "fixed_assets": _fixed_assets}


def _render(memo: str, tests: list[dict]) -> str:
    generate, base, _entry, _h, _m, _title = MEMOS[memo]()
    result = {**base, "test_results": tests}
    return _pdf_text(generate(result))


@pytest.mark.parametrize("memo", MEMOS)
def test_entries_are_chosen_by_their_own_severity(memo):
    _g, _b, entry, (hkey, hname), (mkey, mname), title = MEMOS[memo]()
    tests = [
        _test(
            hkey,
            hname,
            "high",
            [_flag(entry("QXA", 1), "high", hkey, hname), _flag(entry("QXB", 2), "low", hkey, hname)],
        ),
        _test(
            mkey,
            mname,
            "medium",
            [
                _flag(entry("QXC", 3), "high", mkey, mname),
                _flag(entry("QXD", 4), "medium", mkey, mname),
                _flag(entry("QXE", 5), "medium", mkey, mname),
            ],
        ),
    ]
    text = _render(memo, tests)
    assert title in text
    assert "QXA" in text
    assert "QXC" in text  # a HIGH entry of a MEDIUM test appears
    assert "QXB" not in text  # a LOW entry of a HIGH test does not
    assert "QXD" not in text and "QXE" not in text
    assert "(1 HIGH of 2 flagged)" in text
    assert "(1 HIGH of 3 flagged)" in text


@pytest.mark.parametrize("memo", MEMOS)
def test_no_high_entries_no_section(memo):
    _g, _b, entry, (hkey, hname), _m, title = MEMOS[memo]()
    tests = [_test(hkey, hname, "high", [_flag(entry("QXB", 1), "low", hkey, hname)])]
    text = _render(memo, tests)
    assert title not in text
    assert "QXB" not in text


def test_aggregate_findings_are_not_entries():
    aggregate = _flag({"account_name": "[Aggregate Revenue]", "row_number": 0}, "high", "k", "n", is_aggregate=True)
    assert not is_high_entry(aggregate)
    assert high_detail_tests([_test("trend_variance", "Trend", "high", [aggregate])]) == []


def test_heading_counts_a_cut_list_from_its_listing():
    flags = [_flag({"row_number": i}, "high", "round_amounts", "Round") for i in range(50)]
    tr = _test("round_amounts", "Round", "low", flags)
    tr["entries_flagged"] = 812
    tr["listing"] = {
        "shown": 50,
        "flagged": 812,
        "cap": 50,
        "selection": "x",
        "by_severity": {"high": 271, "medium": 0, "low": 541},
    }
    assert high_heading_counts(tr, flags) == "271 HIGH of 812 flagged"


def test_revenue_rt08_table_prints_when_an_account_is_above_70_percent():
    """Order 8 recorded that the RT-08 table never printed: RT-08's result severity is always MEDIUM."""
    from services.audit.revenue_testing.analysis import run_revenue_testing

    cols = ["Date", "Amount", "Account Name", "Description"]
    rows = [
        {"Date": f"2025-{m:02d}-1{d}", "Amount": "-1000.00", "Account Name": "Product Revenue", "Description": "s"}
        for m in range(1, 13)
        for d in range(5)
    ]
    rows += [{"Date": "2025-06-10", "Amount": "-500.00", "Account Name": "Service Revenue", "Description": "s"}]
    result = run_revenue_testing(rows, cols).to_dict()
    rt08 = next(t for t in result["test_results"] if t["test_key"] == "concentration_risk")
    assert rt08["severity"] == "medium" and rt08["entries_flagged"] > 0
    assert all(fe["severity"] == "high" for fe in rt08["flagged_entries"])

    from revenue_testing_memo_generator import generate_revenue_testing_memo

    text = _pdf_text(generate_revenue_testing_memo(result))
    assert "High Severity Entry Detail" in text
    n = rt08["entries_flagged"]
    assert f"Concentration Risk \u2014 Account Detail ({n} HIGH of {n} flagged)" in text
    assert "Revenue Account Total Revenue % of Total Revenue" in text
