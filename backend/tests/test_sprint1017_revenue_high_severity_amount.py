"""Sprint 1017 (pre-launch order 21, item 10C, decision 6; review CHG-32): the revenue
memo's "High-Risk Entries (HIGH severity)" amount sums entries by their own severity.

It used to sum every entry of the tests whose *test* severity was HIGH (their
MEDIUM and LOW entries included) and never the HIGH entries of MEDIUM or LOW
tests. The engine now computes ``high_severity_amount``: every entry whose own
severity is HIGH, across every test, each source row once, aggregate findings
left out, and HIGH round amounts beyond the list cap included.
"""

from __future__ import annotations

from decimal import Decimal

from services.audit.revenue_testing.analysis import (
    FlaggedRevenue,
    RevenueEntry,
    RevenueTestResult,
    high_severity_amount,
)
from shared.flag_listing import FlagRecord
from shared.testing_enums import Severity, TestTier
from tests.sprint1015_round_data import round_test, run_tool, run_tool_result


def _flag(row: int, amount: str, severity: Severity, **details) -> FlaggedRevenue:
    return FlaggedRevenue(
        entry=RevenueEntry(row_number=row, amount=Decimal(amount), account_name="Product Revenue"),
        test_name="t",
        test_key="t",
        test_tier=TestTier.STRUCTURAL,
        severity=severity,
        issue="x",
        details=details or None,
    )


def _result(severity: Severity, flags: list[FlaggedRevenue], **kw) -> RevenueTestResult:
    return RevenueTestResult(
        test_name="t",
        test_key="t",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flags),
        total_entries=100,
        flag_rate=len(flags) / 100,
        severity=severity,
        description="t",
        flagged_entries=flags,
        **kw,
    )


def test_a_high_entry_in_a_medium_test_counts():
    assert high_severity_amount([_result(Severity.MEDIUM, [_flag(3, "-700", Severity.HIGH)])]) == Decimal("700")


def test_a_medium_entry_in_a_high_test_does_not():
    results = [_result(Severity.HIGH, [_flag(3, "-700", Severity.MEDIUM), _flag(4, "-50", Severity.LOW)])]
    assert high_severity_amount(results) == 0


def test_one_row_flagged_high_by_two_tests_counts_once():
    results = [
        _result(Severity.HIGH, [_flag(3, "-700", Severity.HIGH)]),
        _result(Severity.LOW, [_flag(3, "-700", Severity.HIGH), _flag(5, "100", Severity.HIGH)]),
    ]
    assert high_severity_amount(results) == Decimal("800")


def test_a_high_trend_variance_aggregate_adds_nothing():
    aggregate = _flag(0, "5000000", Severity.HIGH, is_aggregate=True)
    aggregate.entry.account_name = "[Aggregate Revenue]"
    results = [_result(Severity.HIGH, [aggregate]), _result(Severity.MEDIUM, [_flag(9, "10", Severity.HIGH)])]
    assert high_severity_amount(results) == Decimal("10")


def test_records_of_a_cut_list_are_summed():
    kept = [_flag(i, "100000", Severity.HIGH) for i in range(1, 3)]
    records = [FlagRecord(i, "high", Decimal("100000")) for i in range(1, 5)] + [FlagRecord(9, "low", Decimal("1"))]
    results = [_result(Severity.LOW, kept, uncapped_flags=records)]
    assert high_severity_amount(results) == Decimal("400000")


def test_60_high_round_entries_all_count():
    """180 round amounts on the revenue file: 60 are HIGH (100,000 and 50,000), 10 beyond the cap of 50."""
    capped = run_tool_result("revenue", 180)
    t = round_test(capped.to_dict(), "revenue")
    assert t["listing"]["flagged"] == 180 and len(t["flagged_entries"]) == 50
    round_records = next(tr for tr in capped.test_results if tr.test_key == "round_revenue_amounts").uncapped_flags
    assert sum(1 for r in round_records if r.severity == "high") == 60
    uncapped = run_tool("revenue", 180, cap=10**9)
    assert capped.to_dict()["high_severity_amount"] == uncapped["high_severity_amount"]
    assert Decimal(str(uncapped["high_severity_amount"])) >= Decimal("4500000")


def test_the_figure_survives_the_api_response():
    from shared.testing_response_schemas import RevenueTestingResponse

    engine = run_tool("revenue", 60)
    api = RevenueTestingResponse.model_validate(engine).model_dump(mode="json")
    assert float(api["high_severity_amount"]) == float(engine["high_severity_amount"])
