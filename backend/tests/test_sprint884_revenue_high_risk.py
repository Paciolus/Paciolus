"""Sprint 884 / 9F (review OUT-23): a transaction flagged by two HIGH tests counts once.

The revenue memo's "High-Risk Entries (HIGH severity)" figure added every
HIGH test's flagged amounts, so a transaction flagged by two tests was counted
twice — and the "% of total" beside it overstated revenue at risk.

CEO 2026-11-30: the figures come from the engine's ``total_revenue`` and
``amount_tested``; the share is of the amount tested, so it cannot pass 100%.
"""

from __future__ import annotations

from io import BytesIO

from revenue_testing_memo_generator import generate_revenue_testing_memo
from tests.test_revenue_testing_memo import _make_revenue_result


def _entry(row: int, amount: float, severity: str = "high") -> dict:
    return {
        "entry": {"date": "2025-12-31", "amount": amount, "account_name": "Product Revenue", "row_number": row},
        "severity": severity,
        "issue": "flagged",
        "details": {},
    }


def _test(key: str, entries: list[dict], severity: str = "high") -> dict:
    return {
        "test_name": key.replace("_", " ").title(),
        "test_key": key,
        "test_tier": "statistical",
        "entries_flagged": len(entries),
        "total_entries": 200,
        "flag_rate": len(entries) / 200,
        "severity": severity,
        "description": key,
        "flagged_entries": entries,
    }


def _pdf_text(pdf_bytes: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(pdf_bytes))
    return " ".join(" ".join((p.extract_text() or "") for p in reader.pages).split())


def _memo(test_results: list[dict], **totals: float) -> str:
    result = _make_revenue_result()
    result["test_results"] = test_results
    result.update({"total_revenue": 9_000.0, "amount_tested": 10_000.0} | totals)
    return _pdf_text(generate_revenue_testing_memo(result))


def test_a_transaction_flagged_by_two_high_tests_counts_once():
    text = _memo(
        [
            _test("cutoff_risk", [_entry(7, -1000.0), _entry(8, -500.0)]),
            _test("large_manual_entries", [_entry(7, -1000.0)]),
        ]
    )
    assert "High-Risk Entries (HIGH severity)" in text
    assert "$1,500.00 (15.0% of amount tested)" in text
    assert "$2,500.00" not in text


def test_distinct_transactions_across_tests_all_count():
    text = _memo(
        [
            _test("cutoff_risk", [_entry(7, -1000.0)]),
            _test("large_manual_entries", [_entry(9, -250.0)]),
        ]
    )
    assert "$1,250.00 (12.5% of amount tested)" in text


def test_a_high_entry_in_a_medium_test_counts():
    """Sprint 1017 (decision 6): each entry's own severity decides, not the test's.

    Replaces ``test_medium_severity_tests_are_not_counted``, which pinned the old
    selection by test severity (a HIGH round amount in a MEDIUM test was left out).
    """
    text = _memo(
        [
            _test("cutoff_risk", [_entry(7, -1000.0)]),
            _test("round_revenue_amounts", [_entry(9, -250.0)], severity="medium"),
        ]
    )
    assert "$1,250.00 (12.5% of amount tested)" in text


def test_a_medium_entry_in_a_high_test_does_not_count():
    text = _memo(
        [
            _test("large_manual_entries", [_entry(7, -1000.0), _entry(8, -400.0, severity="medium")]),
            _test("duplicate_entries", [_entry(9, -300.0, severity="low")]),
        ]
    )
    assert "$1,000.00 (10.0% of amount tested)" in text
    assert "$1,400.00" not in text


def test_the_engine_figure_is_printed_when_the_export_carries_it():
    text = _memo([_test("cutoff_risk", [_entry(7, -1000.0)])], high_severity_amount=2_000.0)
    assert "$2,000.00 (20.0% of amount tested)" in text


def test_an_aggregate_finding_adds_nothing():
    aggregate = {
        "entry": {"date": None, "amount": 9_000.0, "account_name": "[Aggregate Revenue]", "row_number": 0},
        "severity": "high",
        "issue": "Revenue changed 80%",
        "details": {"is_aggregate": True},
    }
    text = _memo([_test("cutoff_risk", [_entry(7, -1000.0)]), _test("revenue_trend_variance", [aggregate])])
    assert "$1,000.00 (10.0% of amount tested)" in text


def test_the_share_cannot_pass_100_percent():
    """The sample that printed 144.1%: flagged amounts above the revenue figure a test detail carried."""
    entries = [_entry(i, -1000.0) for i in range(1, 11)]
    text = _memo([_test("cutoff_risk", entries)], total_revenue=6_000.0, amount_tested=10_000.0)
    assert "$10,000.00 (100.0% of amount tested)" in text
    assert "Gross Revenue (Period)" in text


def test_without_engine_totals_the_section_is_omitted():
    """An export from an older client carries no totals: no figure rather than a guessed denominator."""
    result = _make_revenue_result()
    result.pop("total_revenue", None)
    result.pop("amount_tested", None)
    result["test_results"] = [_test("cutoff_risk", [_entry(7, -1000.0)])]
    result["test_results"][0]["flagged_entries"][0]["details"] = {"total_revenue": 500.0}
    text = _pdf_text(generate_revenue_testing_memo(result))
    assert "Revenue Quality Indicators" not in text


def test_engine_totals_survive_the_api_response():
    """PR #361 review: RevenueTestingResponse (extra="ignore") dropped both totals, so every
    export from the page reached the memo without them and the section was always omitted."""
    from services.audit.revenue_testing.analysis import run_revenue_testing
    from shared.testing_response_schemas import RevenueTestingResponse

    cols = ["Date", "Account", "Description", "Amount"]
    rows = [
        {"Date": f"2025-0{m}-15", "Account": "4000 Revenue", "Description": "Sale", "Amount": 1000 * m}
        for m in range(1, 10)
    ]
    engine = run_revenue_testing(rows, cols).to_dict()
    assert engine["total_revenue"] is not None

    api = RevenueTestingResponse.model_validate(engine).model_dump(mode="json")
    assert api["total_revenue"] is not None
    assert api["amount_tested"] is not None
    assert float(api["total_revenue"]) == float(engine["total_revenue"])
