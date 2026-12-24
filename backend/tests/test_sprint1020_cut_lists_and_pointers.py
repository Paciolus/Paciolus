"""Sprint 1020 (pre-launch order 21, item 10F): other figures built from a capped
list or presented as complete.

- Detail-table truncation notes count the test's HIGH entries (JE/AP drill-down,
  revenue and payroll builders) and say "See CSV export for complete listing"
  only when the CSV holds every flag; fixed assets says how many it shows.
- The three-way match memo no longer points at a CSV variance list that does not
  exist.
- The preparer analyses say their figure is of the flags listed when a list was
  cut at its cap.
- The inventory memo states the severity counts instead of describing them.
- AP's duplicate-rate and monthly tables no longer print "Showing 20 of N
  flagged entries" under a handful of vendor or month rows.
"""

from __future__ import annotations

from tests.test_sprint1018_high_severity_detail import MEMOS, _flag, _pdf_text, _test


def _many_high(memo: str, n: int) -> str:
    generate, base, entry, (hkey, hname), _m, _t = MEMOS[memo]()
    flags = [_flag(entry(f"R{i}", i + 1), "high", hkey, hname) for i in range(n)]
    flags.append(_flag(entry("LOWX", 999), "low", hkey, hname))
    result = {**base, "test_results": [_test(hkey, hname, "high", flags)]}
    return _pdf_text(generate(result))


def test_je_and_ap_drill_down_count_high_entries():
    for memo in ("je", "ap"):
        text = _many_high(memo, 25)
        assert "(25 HIGH of 26 flagged)" in text, memo
        assert "Showing 20 of 25 HIGH entries. See CSV export for complete listing." in text, memo


def test_revenue_payroll_and_fixed_asset_tables_count_high_entries():
    for memo in ("revenue", "payroll", "fixed_assets"):
        text = _many_high(memo, 25)
        assert "Showing 20 of 25 HIGH entries. See CSV export for complete listing." in text, memo
        assert "of 26 flagged entries" not in text, memo


def test_no_note_when_the_table_holds_every_high_entry():
    for memo in MEMOS:
        assert "Showing " not in _many_high(memo, 20), memo


def test_a_cut_round_list_table_says_what_the_csv_holds():
    """JE T4 with 812 round amounts: the HIGH table's note names the CSV's 50."""
    from je_testing_memo_generator import generate_je_testing_memo
    from tests.sprint1015_round_data import round_test, run_tool

    result = run_tool("je", 812)
    t = round_test(result, "je")
    high = t["listing"]["by_severity"]["high"]
    text = _pdf_text(generate_je_testing_memo(result))
    assert f"Round Dollar Amounts ({high} HIGH of 812 flagged)" in text
    assert (
        f"Showing 20 of {high} HIGH entries. The CSV export lists 50 of 812 shown "
        "(the most severe, largest first within each severity)." in text
    )


def test_preparer_analysis_says_its_figure_is_of_the_flags_listed_when_a_list_is_cut():
    from je_testing_memo_generator import generate_je_testing_memo
    from tests.sprint1015_round_data import run_tool

    cut = _pdf_text(generate_je_testing_memo(run_tool("je", 812)))
    assert "flags listed in the CSV export (a list cut at its cap lists only part of its flags)" in cut
    uncut = _pdf_text(generate_je_testing_memo(run_tool("je", 40)))
    assert "flags listed in the CSV export" not in uncut
    assert "flagged entries (" in uncut


def test_three_way_match_no_longer_points_at_a_csv_variance_list():
    from tests.test_twm_memo import _make_twm_result
    from three_way_match_memo_generator import generate_three_way_match_memo

    result = _make_twm_result()
    template = result["variances"][0]
    result["variances"] = [
        {**template, "po_number": f"PO-{i}", "variance_amount": 100.0 + i, "severity": "high"} for i in range(18)
    ]
    text = _pdf_text(generate_three_way_match_memo(result))
    assert "+ 3 additional material variances, not listed here." in text
    assert "The match table on screen and the CSV export give each match's total variance." in text
    assert "see CSV export for full list" not in text


def test_inventory_note_states_the_counts():
    from inventory_testing_memo_generator import generate_inventory_testing_memo
    from tests.test_inventory_testing_memo import _make_inv_result

    result = _make_inv_result()
    for tr in result["test_results"]:
        tr["entries_flagged"] = max(tr.get("entries_flagged", 0), 1)
        tr["skipped"] = False
    result["composite_score"]["score"] = 12.0
    result["composite_score"]["flags_by_severity"] = {"high": 9, "medium": 3, "low": 1}
    text = _pdf_text(generate_inventory_testing_memo(result))
    assert "of the 13 flags, 9 are high, 3 medium and 1 low severity." in text
    assert "majority of flagged items are low-to-medium" not in text


def test_ap_rate_tables_carry_no_entry_truncation_note():
    from ap_testing_memo_generator import generate_ap_testing_memo
    from tests.test_ap_testing_memo import _make_ap_result

    result = _make_ap_result()
    result["duplicate_payment_summary"] = {
        "distinct_flagged_payments": 40,
        "recovery_value_total": 12345.0,
        "exact_duplicate_count": 30,
        "fuzzy_duplicate_count": 10,
        "vendor_rates": [
            {"vendor": f"V{i}", "duplicate_payments": 8, "total_payments": 20, "duplicate_rate": 0.4} for i in range(5)
        ],
        "monthly_trend": [{"month": f"2025-0{m}", "duplicate_payments": 4} for m in range(1, 10)],
    }
    text = _pdf_text(generate_ap_testing_memo(result))
    assert "Top 5 Vendors by Duplicate Payment Rate" in text
    assert "Duplicate Payments by Month" in text
    assert "Showing 20 of 40" not in text
