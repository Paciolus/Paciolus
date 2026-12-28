"""
Sprint 998 (pre-launch prompt 7, item 7A): a test that did not run is not
counted as run and clear.

T18 Unusual Account Combinations needs 300 distinct journal IDs. Below that it
returned "not run" with no ``skipped`` field, so the memo's proof summary,
the composite's ``tests_run`` and the proof panel counted it among the tests
run with no exceptions. These tests drive 299 and 300 distinct journal IDs
through the engine, the API and the memo, and check the other batteries'
not-run results carry the same flag.
"""

from __future__ import annotations

import io
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.audit.ap_testing.analysis import APTestingConfig, run_ap_testing  # noqa: E402
from services.audit.je_testing.analysis import JETestingConfig, run_je_testing  # noqa: E402
from services.audit.payroll_testing.analysis import PayrollTestingConfig, run_payroll_testing  # noqa: E402
from services.audit.revenue_testing.analysis import run_revenue_testing  # noqa: E402
from shared.memo_base import standard_proof_figures  # noqa: E402

T18 = "unusual_account_combinations"
MIN_IDS = JETestingConfig().unusual_combo_min_total_entries


def _base_day() -> date:
    return date(date.today().year - 1, 3, 2)


def _gl_rows(n_ids: int) -> tuple[list[dict], list[str]]:
    """n_ids balanced two-line journals, every one Cash / Revenue."""
    cols = ["Entry ID", "Date", "Account", "Description", "Debit", "Credit"]
    rows: list[dict] = []
    start = _base_day()
    for i in range(1, n_ids + 1):
        d = (start + timedelta(days=i % 20)).isoformat()
        amt = f"{100 + i * 13}.37"
        rows.append(
            {
                "Entry ID": f"JE{i}",
                "Date": d,
                "Account": "Cash",
                "Description": f"Receipt {i}",
                "Debit": amt,
                "Credit": "0",
            }
        )
        rows.append(
            {
                "Entry ID": f"JE{i}",
                "Date": d,
                "Account": "Revenue",
                "Description": f"Receipt {i}",
                "Debit": "0",
                "Credit": amt,
            }
        )
    return rows, cols


def _gl_csv(n_ids: int) -> bytes:
    rows, cols = _gl_rows(n_ids)
    lines = [",".join(cols)] + [",".join(r[c] for c in cols) for r in rows]
    return ("\n".join(lines) + "\n").encode()


def _t18(test_results: list[dict]) -> dict:
    return next(t for t in test_results if t["test_key"] == T18)


def _run(n_ids: int) -> dict:
    rows, cols = _gl_rows(n_ids)
    return run_je_testing(rows, cols).to_dict()


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    return " ".join(" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages).split())


# ─── engine ────────────────────────────────────────────────────────────────


class TestEngine:
    def test_minimum_is_300(self):
        assert MIN_IDS == 300

    def test_299_ids_is_skipped_with_its_reason(self):
        t = _t18(_run(MIN_IDS - 1)["test_results"])
        assert t["skipped"] is True
        assert "needs at least 300" in t["skip_reason"]
        assert "found 299" in t["skip_reason"]
        assert t["entries_flagged"] == 0

    def test_300_ids_runs(self):
        t = _t18(_run(MIN_IDS)["test_results"])
        assert t["skipped"] is False
        assert t["skip_reason"] is None

    def test_tests_run_counts_only_tests_that_ran(self):
        for n in (MIN_IDS - 1, MIN_IDS):
            result = _run(n)
            ran = [t for t in result["test_results"] if not t["skipped"]]
            assert result["composite_score"]["tests_run"] == len(ran)
        assert _run(MIN_IDS)["composite_score"]["tests_run"] == _run(MIN_IDS - 1)["composite_score"]["tests_run"] + 1

    def test_score_leaves_out_the_skipped_test(self):
        """Sprint 1032 (owner decision 2026-12-23): a skipped test is out of the
        score's denominator too, not only out of ``tests_run``."""
        from services.audit.je_testing.analysis import JETestingEngine
        from services.audit.je_testing.analysis import calculate_composite_score as je_score

        rows, cols = _gl_rows(MIN_IDS - 1)
        result = JETestingEngine(JETestingConfig()).run_pipeline(rows, cols, None)
        n = result.composite_score.total_entries
        ran_only = je_score([tr for tr in result.test_results if not tr.skipped], n)
        assert result.composite_score.score == ran_only.score
        as_before = je_score([_Unflagged(tr) for tr in result.test_results], n)
        assert as_before.tests_run == len(result.test_results)  # the old count
        assert result.composite_score.tests_run < len(result.test_results)

    def test_disabled_test_is_skipped(self):
        rows, cols = _gl_rows(MIN_IDS)
        result = run_je_testing(rows, cols, JETestingConfig(unusual_combo_enabled=False)).to_dict()
        t = _t18(result["test_results"])
        assert t["skipped"] is True and t["skip_reason"] == "Test disabled."


class _Unflagged:
    """A result as it was before Sprint 998: no ``skipped`` attribute."""

    def __init__(self, tr):
        self._tr = tr

    def __getattr__(self, name):
        if name == "skipped":
            raise AttributeError(name)
        return getattr(self._tr, name)


# ─── memo ──────────────────────────────────────────────────────────────────


class TestMemo:
    def test_proof_figures_exclude_the_skipped_test(self):
        below, at = _run(MIN_IDS - 1), _run(MIN_IDS)
        fb, fa = standard_proof_figures(below), standard_proof_figures(at)
        assert fa.tests_executed == fb.tests_executed + 1
        assert fa.tests_clear == fb.tests_clear + 1
        assert fb.tests_clear <= fb.tests_executed

    def test_memo_scope_summary_and_methodology_state_it(self):
        from je_testing_memo_generator import generate_je_testing_memo

        below = _run(MIN_IDS - 1)
        text = _pdf_text(generate_je_testing_memo(below, filename="gl.csv"))
        n_run = below["composite_score"]["tests_run"]
        n_skipped = sum(1 for t in below["test_results"] if t["skipped"])
        assert re.search(rf"Tests Applied[ .]*{n_run}\b", text), text[:600]
        assert f"{n_skipped} tests were not executed (Section II)" in text
        assert "Not run: Population too small: needs at least 300" in text

        at = _run(MIN_IDS)
        text_at = _pdf_text(generate_je_testing_memo(at, filename="gl.csv"))
        assert "Population too small" not in text_at
        n_skipped_at = sum(1 for t in at["test_results"] if t["skipped"])
        assert n_skipped_at == n_skipped - 1


# ─── API ───────────────────────────────────────────────────────────────────


async def _post(path: str, files: dict) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, files=files)


@pytest.mark.usefixtures("bypass_csrf")
class TestRoute:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("n_ids,skipped", [(MIN_IDS - 1, True), (MIN_IDS, False)])
    async def test_route_carries_the_flag(self, override_auth_verified, n_ids, skipped):
        response = await _post("/audit/journal-entries", {"file": ("gl.csv", _gl_csv(n_ids), "text/csv")})
        assert response.status_code == 200, response.text
        body = response.json()
        t = _t18(body["test_results"])
        assert t["skipped"] is skipped
        assert (t["skip_reason"] is not None) is skipped
        assert body["composite_score"]["tests_run"] == sum(1 for x in body["test_results"] if not x["skipped"])


# ─── other batteries ───────────────────────────────────────────────────────


class TestOtherBatteries:
    def test_ap_missing_columns_and_disabled_are_skipped(self):
        cols = ["Vendor Name", "Amount", "Payment Date"]
        start = _base_day()
        rows = [
            {
                "Vendor Name": f"Vendor {i % 7}",
                "Amount": f"{100 + i * 17}.42",
                "Payment Date": (start + timedelta(days=i % 20)).isoformat(),
            }
            for i in range(1, 41)
        ]
        result = run_ap_testing(rows, cols, APTestingConfig(weekend_payment_enabled=False)).to_dict()
        by_key = {t["test_key"]: t for t in result["test_results"]}
        assert by_key["payment_before_invoice"]["skipped"] is True  # no invoice dates
        assert by_key["check_number_gaps"]["skipped"] is True
        assert by_key["invoice_without_po"]["skipped"] is True
        assert by_key["weekend_payments"]["skipped"] is True
        assert result["composite_score"]["tests_run"] == sum(1 for t in result["test_results"] if not t["skipped"])

    def test_payroll_missing_columns_and_disabled_are_skipped(self):
        cols = ["Employee ID", "Employee Name", "Department", "Pay Date", "Gross Pay"]
        day = _base_day().isoformat()
        rows = [
            {
                "Employee ID": f"E{i:03d}",
                "Employee Name": f"Employee Number{i}",
                "Department": f"Dept {i % 3}",
                "Pay Date": day,
                "Gross Pay": f"{3000 + i * 23}.18",
            }
            for i in range(1, 31)
        ]
        result = run_payroll_testing(cols, rows, PayrollTestingConfig()).to_dict()
        by_key = {t["test_key"]: t for t in result["test_results"]}
        # PR-T4/PR-T5 need term dates / check numbers; without those columns the
        # battery leaves them out of the list (it does not count them as run).
        assert "PR-T4" not in by_key and "PR-T5" not in by_key
        assert by_key["PR-T13"]["skipped"] is True  # no deductions / net pay to reconcile
        assert by_key["PR-T7"]["skipped"] is True  # one pay date: no intervals
        benford = next(t for t in result["test_results"] if "benford" in t["test_name"].lower())
        assert benford["skipped"] is True  # 30 amounts, below the Benford minimum
        assert result["composite_score"]["tests_run"] == sum(1 for t in result["test_results"] if not t["skipped"])

    def test_je_benford_below_minimum_is_skipped(self):
        t = next(t for t in _run(50)["test_results"] if t["test_key"] == "benford_law")
        assert t["skipped"] is True
        assert t["skip_reason"]

    def test_revenue_benford_and_trend_are_skipped(self):
        cols = ["Date", "Amount", "Account Name"]
        start = _base_day()
        rows = [
            {
                "Date": (start + timedelta(days=i % 25)).isoformat(),
                "Amount": f"{1000 + i * 37}.11",
                "Account Name": "Product Revenue",
            }
            for i in range(1, 41)
        ]
        result = run_revenue_testing(rows, cols).to_dict()
        by_key = {t["test_key"]: t for t in result["test_results"]}
        assert by_key["benford_law"]["skipped"] is True
        assert by_key["trend_variance"]["skipped"] is True
        assert result["composite_score"]["tests_run"] == sum(1 for t in result["test_results"] if not t["skipped"])

    def test_a_result_that_ran_never_carries_a_reason(self):
        from services.audit.je_testing.analysis import Severity, TestResult, TestTier

        tr = TestResult("x", "x", TestTier.STRUCTURAL, 0, 1, 0.0, Severity.LOW, "ran", skip_reason="stray")
        assert tr.skipped is False and tr.skip_reason is None
        tr = TestResult("x", "x", TestTier.STRUCTURAL, 0, 1, 0.0, Severity.LOW, "Test disabled.", skipped=True)
        assert tr.skip_reason == "Test disabled."


class TestRevenueScoreLeavesOutSkippedTests:
    """Sprint 1032: revenue's composite used to leave out only the contract
    tests skipped for missing contract columns (an internal marker kept that
    set after Sprint 998). It now leaves out every test that did not run."""

    def test_every_skipped_revenue_test_is_out_of_the_score(self):
        from services.audit.revenue_testing.analysis import TestTier
        from shared.test_aggregator import calculate_composite_score as shared_score

        day0 = date(date.today().year - 1, 1, 1)
        rows = [
            {
                "Date": (day0 + timedelta(days=(i * 5) % 360)).isoformat(),
                "Amount": f"{800 + (i * 37) % 900}.{i % 100:02d}",
                "Account Name": f"Sales {i % 5}",
                "Description": f"Inv {i}",
            }
            for i in range(1, 80)
        ]
        rows[3]["Amount"] = "-120.00"
        result = run_revenue_testing(rows, ["Date", "Amount", "Account Name", "Description"])
        res, n = result.test_results, result.composite_score.total_entries
        newly_skipped = {r.test_key for r in res if r.skipped and r.test_tier != TestTier.CONTRACT}
        assert {"trend_variance", "benford_law"} <= newly_skipped
        assert not hasattr(res[0], "excluded_from_score")

        ran = [r for r in res if not r.skipped]
        assert result.composite_score.score == shared_score([_Unflagged(r) for r in ran], n).score
        # The pre-1032 rule (drop only the contract-column skips) gave a lower score.
        as_before = [r for r in res if not (r.skipped and r.test_tier == TestTier.CONTRACT and r.total_entries == 0)]
        old = shared_score([_Unflagged(r) for r in as_before], n).score
        assert old < result.composite_score.score
        assert result.composite_score.tests_run == len(ran)
