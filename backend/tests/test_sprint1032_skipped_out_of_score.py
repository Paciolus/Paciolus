"""
Sprint 1032 (pre-launch order 33, prompt 32): tests that did not run are left
out of the composite score for every testing tool, as AR Aging already did.

Sprint 998 marked every not-run path ``skipped`` and took those tests out of
``tests_run``, but the score still divided by every listed test's weight: a
test that never ran diluted the score exactly as a clear test does, which
lowers the score in the thin files where skips happen. The owner decided on
2026-12-23 that a test that did not run is not evidence of "no exceptions"
and stays out of the denominator.

Each thin-file case below builds a file in which some tests skip, and checks:

* the new score equals a calculation over only the tests that ran;
* it differs from the old calculation (every result in the denominator) —
  both are printed (``pytest -s``);
* the tier the new score gives.

Payroll divides by entries, not by test weights, and AR Aging already left
skipped tests out: both scores are unchanged.
"""

from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.test_aggregator import calculate_composite_score as shared_score  # noqa: E402
from shared.testing_enums import RiskTier, Severity, TestTier  # noqa: E402

YEAR = date.today().year - 1


class _NoSkipFlag:
    """A result seen as the old rule saw it: no ``skipped`` attribute, so the
    shared score counts it in the denominator."""

    def __init__(self, tr):
        self._tr = tr

    def __getattr__(self, name):
        if name == "skipped":
            raise AttributeError(name)
        return getattr(self._tr, name)


def _old(fn, results, n):
    return fn([_NoSkipFlag(r) for r in results], n)


def _ran(results):
    return [r for r in results if not r.skipped]


def _report(label, old, new, results):
    skipped = [r.test_key for r in results if r.skipped]
    print(
        f"\n{label}: {len(results)} tests listed, {len(results) - len(skipped)} ran "
        f"(skipped: {', '.join(skipped)}). old {old.score:.4f} {old.risk_tier.value} -> "
        f"new {new.score:.4f} {new.risk_tier.value}"
    )


# ─── fixtures ─────────────────────────────────────────────────────────────


def _je_rows() -> tuple[list[dict], list[str]]:
    """120 two-line journals (below T18's 300 IDs), dates with no time part.
    A handful of round amounts and weekend postings give the tests that run
    something to flag."""
    cols = ["Entry ID", "Date", "Account", "Description", "Debit", "Credit"]
    rows: list[dict] = []
    start = date(YEAR, 3, 2)
    for i in range(1, 121):
        d = (start + timedelta(days=i % 45)).isoformat()
        amt = f"{100 + i * 13}.37"
        for acct, dr, cr in (("Cash", amt, "0"), ("Revenue", "0", amt)):
            rows.append(
                {
                    "Entry ID": f"JE{i}",
                    "Date": d,
                    "Account": acct,
                    "Description": f"Receipt {i}",
                    "Debit": dr,
                    "Credit": cr,
                }
            )
    return rows, cols


def _je():
    from services.audit.je_testing.analysis import calculate_composite_score, run_je_testing

    rows, cols = _je_rows()
    return run_je_testing(rows, cols), calculate_composite_score


_VENDORS = [
    "Acme Supply",
    "Brightline Freight",
    "Cobalt Office",
    "Delta Janitorial",
    "Evergreen Utilities",
    "Foxglove Legal",
    "Granite Printing",
]


def _ap():
    """No PO column and no check numbers."""
    from services.audit.ap_testing.analysis import calculate_ap_composite_score, run_ap_testing

    cols = ["Vendor Name", "Invoice Number", "Invoice Date", "Payment Date", "Amount"]
    start = date(YEAR, 2, 1)
    rows = []
    for i in range(1, 61):
        amt = f"{200 + i * 17}.42"
        rows.append(
            {
                "Vendor Name": _VENDORS[i % len(_VENDORS)],
                "Invoice Number": f"INV-{i:04d}",
                "Invoice Date": (start + timedelta(days=i % 30)).isoformat(),
                "Payment Date": (start + timedelta(days=i % 30 + (-3 if i % 12 == 0 else 20))).isoformat(),
                "Amount": amt,
            }
        )
    return run_ap_testing(rows, cols), calculate_ap_composite_score


def _revenue():
    """No prior-period total and no contract columns."""
    from services.audit.revenue_testing.analysis import calculate_revenue_composite_score, run_revenue_testing

    day0 = date(YEAR, 1, 1)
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
    cols = ["Date", "Amount", "Account Name", "Description"]
    return run_revenue_testing(rows, cols), calculate_revenue_composite_score


def _fa_rows() -> tuple[list[dict], list[str]]:
    cols = ["Asset ID", "Description", "Cost", "Accumulated Depreciation", "Acquisition Date", "Useful Life"]
    rows = []
    for i in range(1, 41):
        cost = 5000 + i * 731
        accum = cost + 500 if i % 8 == 0 else cost * 0.4
        rows.append(
            {
                "Asset ID": f"FA-{i:03d}",
                "Description": f"Machine {i}",
                "Cost": f"{cost:.2f}",
                "Accumulated Depreciation": f"{accum:.2f}",
                "Acquisition Date": date(YEAR - 1 - i % 6, 1 + i % 12, 15).isoformat(),
                "Useful Life": "60" if i % 13 == 0 else str(5 + i % 6),
            }
        )
    return rows, cols


def _fa():
    """Duplicate-asset test disabled."""
    from services.audit.fixed_asset_testing.analysis import (
        FixedAssetTestingConfig,
        calculate_fa_composite_score,
        run_fixed_asset_testing,
    )

    rows, cols = _fa_rows()
    return (
        run_fixed_asset_testing(rows, cols, FixedAssetTestingConfig(duplicate_enabled=False)),
        calculate_fa_composite_score,
    )


def _inv():
    """No selling price column."""
    from services.audit.inventory_testing.analysis import calculate_inv_composite_score, run_inventory_testing

    cols = ["Item ID", "Description", "Quantity", "Unit Cost", "Extended Value", "Category"]
    rows = []
    for i in range(1, 41):
        qty = 10 + i * 3
        cost = 4 + (i % 7) * 1.5
        ext = qty * cost * (1.2 if i % 9 == 0 else 1)
        rows.append(
            {
                "Item ID": f"SKU-{i:03d}",
                "Description": f"Part {i}",
                "Quantity": str(qty),
                "Unit Cost": f"{cost:.2f}",
                "Extended Value": f"{ext:.2f}",
                "Category": ["Raw", "Finished", "Packaging", "Spares"][i % 4],
            }
        )
    return run_inventory_testing(rows, cols), calculate_inv_composite_score


def _as_dict(case):
    return lambda: case()[0].to_dict()


CASES = {
    "je": _as_dict(_je),
    "ap": _as_dict(_ap),
    "revenue": _as_dict(_revenue),
    "fa": _as_dict(_fa),
    "inv": _as_dict(_inv),
}


# ─── the shared rule ──────────────────────────────────────────────────────


class _R:
    """A minimal max_possible result."""

    def __init__(self, key, rate, sev, skipped=False):
        self.test_name = key
        self.test_key = key
        self.flag_rate = rate
        self.entries_flagged = 0
        self.severity = sev
        self.flagged_entries = []
        self.skipped = skipped


class TestSharedRule:
    def test_skipped_results_are_out_of_the_denominator(self):
        ran = [_R("a", 0.10, Severity.HIGH), _R("b", 0.0, Severity.LOW)]
        skipped = [_R("c", 0.0, Severity.HIGH, skipped=True), _R("d", 0.0, Severity.MEDIUM, skipped=True)]
        # By hand: (0.10 x 3 + 0 x 1) / (3 + 1) x 100 = 7.5.
        result = shared_score(ran + skipped, 100, severity_floors=False)
        assert result.score == pytest.approx(7.5)
        assert result.tests_run == 2
        # Old rule: (0.30) / (3 + 1 + 3 + 2) x 100 = 3.333...
        old = shared_score([_NoSkipFlag(r) for r in ran + skipped], 100, severity_floors=False)
        assert old.score == pytest.approx(100 * 0.30 / 9)

    def test_no_test_ran_scores_zero_low(self):
        results = [_R("a", 0.0, Severity.HIGH, skipped=True), _R("b", 0.0, Severity.LOW, skipped=True)]
        result = shared_score(results, 100)
        assert (result.score, result.risk_tier, result.tests_run) == (0.0, RiskTier.LOW, 0)
        assert result.top_findings == [] and result.score_basis == []

    def test_skipped_results_are_left_out_of_the_top_findings(self):
        a = _R("a", 0.2, Severity.MEDIUM)
        a.entries_flagged = 2
        ghost = _R("ghost", 0.9, Severity.HIGH, skipped=True)
        ghost.entries_flagged = 9  # cannot happen in a battery; proves the filter
        result = shared_score([a, ghost], 10, severity_floors=False)
        assert [f["test_key"] for f in result.top_flags] == ["a"]


# ─── thin files: scores that move ─────────────────────────────────────────


@pytest.mark.parametrize(
    "case,label,must_skip,tier",
    [
        (_je, "JE", {"unusual_account_combinations", "after_hours_postings"}, RiskTier.LOW),
        (_ap, "AP", {"invoice_without_po", "check_number_gaps"}, RiskTier.LOW),
        (_revenue, "Revenue", {"trend_variance", "contract_validity"}, RiskTier.LOW),
        (_fa, "Fixed assets", {"duplicate_assets"}, RiskTier.LOW),
        (_inv, "Inventory", {"lcm_nrv_indicator"}, RiskTier.LOW),
    ],
)
def test_thin_file_score_leaves_out_tests_that_did_not_run(case, label, must_skip, tier):
    result, score_fn = case()
    res, n = result.test_results, result.composite_score.total_entries
    assert must_skip <= {r.test_key for r in res if r.skipped}

    new = result.composite_score
    expected = score_fn(_ran(res), n)
    old = _old(score_fn, res, n)
    if label == "Revenue":
        # Revenue's old rule already left out the four contract tests skipped for
        # missing contract columns (built with total_entries=0); every other
        # not-run revenue test stayed in.
        contract_column_skip = lambda r: r.skipped and r.test_tier == TestTier.CONTRACT and r.total_entries == 0  # noqa: E731
        old = _old(score_fn, [r for r in res if not contract_column_skip(r)], n)
    _report(label, old, new, res)

    assert new.score == pytest.approx(expected.score)
    assert new.risk_tier == expected.risk_tier
    assert new.tests_run == len(_ran(res)) == expected.tests_run
    assert new.score != pytest.approx(old.score), "the skipped tests must have moved the score"
    assert new.score > old.score
    assert new.risk_tier == tier


# ─── scores that do not move ──────────────────────────────────────────────


def test_payroll_score_is_unchanged():
    """Payroll divides by entries: a skipped test has no flags and adds nothing."""
    from services.audit.payroll_testing.analysis import calculate_payroll_composite_score, run_payroll_testing

    cols = ["Employee ID", "Employee Name", "Department", "Pay Date", "Gross Pay"]
    day = date(YEAR, 3, 2).isoformat()
    rows = [
        {
            "Employee ID": f"E{i:03d}",
            "Employee Name": f"Employee Number{i}",
            "Department": f"Dept {i % 3}",
            "Pay Date": day,
            "Gross Pay": "25000.00" if i % 7 == 0 else f"{3000 + i * 23}.18",
        }
        for i in range(1, 31)
    ]
    rows[5]["Employee Name"] = rows[4]["Employee Name"]
    result = run_payroll_testing(cols, rows)
    res, n = result.test_results, result.composite_score.total_entries
    assert any(r.skipped for r in res)
    old = _old(calculate_payroll_composite_score, res, n)
    print(f"\nPayroll: old {old.score:.4f} -> new {result.composite_score.score:.4f}")
    assert result.composite_score.score == old.score
    assert result.composite_score.risk_tier == old.risk_tier


def test_ar_score_is_unchanged():
    """AR Aging already left skipped tests out; the shared rule agrees with it."""
    from services.audit.ar_aging.analysis import ARCompositeScore, calculate_ar_composite_score, run_ar_aging

    tb_cols = ["Account Name", "Account Number", "Debit", "Credit"]
    tb_rows = [
        {"Account Name": "Accounts Receivable - Trade", "Account Number": "1200", "Debit": "412345.67", "Credit": "0"},
        {"Account Name": "Allowance for Doubtful Accounts", "Account Number": "1210", "Debit": "0", "Credit": "300.00"},
        {"Account Name": "Sales Revenue", "Account Number": "4000", "Debit": "0", "Credit": "2500000.00"},
    ]
    result = run_ar_aging(tb_rows, tb_cols)  # TB only: the sub-ledger tests skip
    res = result.test_results
    assert any(r.skipped for r in res)
    composite: ARCompositeScore = result.composite_score
    again = calculate_ar_composite_score(res, composite.has_subledger)
    assert (again.score, again.risk_tier) == (composite.score, composite.risk_tier)
    # The shared score over every result (skipped included) now gives AR's number.
    active = [r for r in res if not r.skipped]
    total = max(sum(r.total_entries for r in active), 1)
    row = lambda fe: fe.entry.row_number if fe.entry.row_number > 0 else id(fe)  # noqa: E731
    via_shared = shared_score(res, total, multi_flag_threshold=2, row_accessor=row, entity_label="flagged")
    assert via_shared.score == pytest.approx(composite.score)


# ─── fixed assets and inventory carry the flag ────────────────────────────


class TestFixedAssetsAndInventoryFlag:
    def test_fa_disabled_test_is_skipped_with_its_reason(self):
        result, _ = _fa()
        t = next(r for r in result.test_results if r.test_key == "duplicate_assets")
        assert t.skipped is True and t.skip_reason == "Test disabled."
        d = t.to_dict()
        assert d["skipped"] is True and d["skip_reason"] == "Test disabled."

    def test_fa_without_a_method_column_does_not_count_the_recalculation_as_run(self):
        result, _ = _fa()  # the register has no depreciation-method column
        t = next(r for r in result.test_results if r.test_key == "depreciation_recalc")
        assert t.skipped is True
        assert "method" in t.skip_reason

    def test_inv_without_selling_price_is_skipped(self):
        result, _ = _inv()
        t = next(r for r in result.test_results if r.test_key == "lcm_nrv_indicator")
        assert t.skipped is True
        assert "Selling Price" in t.skip_reason
        assert result.composite_score.tests_run == len(_ran(result.test_results))

    def test_inv_without_movement_dates_is_skipped(self):
        result, _ = _inv()
        t = next(r for r in result.test_results if r.test_key == "slow_moving")
        assert t.skipped is True

    def test_a_result_that_ran_never_carries_a_reason(self):
        from services.audit.fixed_asset_testing.analysis import FATestResult
        from services.audit.inventory_testing.analysis import InvTestResult

        for cls in (FATestResult, InvTestResult):
            tr = cls("x", "x", TestTier.STRUCTURAL, 0, 1, 0.0, Severity.LOW, "ran", skip_reason="stray")
            assert tr.skipped is False and tr.skip_reason is None
            tr = cls("x", "x", TestTier.STRUCTURAL, 0, 1, 0.0, Severity.LOW, "Test disabled.", skipped=True)
            assert tr.skip_reason == "Test disabled."

    def test_ran_results_in_both_batteries_are_not_skipped(self):
        for case in (_fa, _inv):
            result, _ = case()
            for r in result.test_results:
                assert (r.skip_reason is None) is (not r.skipped)


class TestMoreNotRunPaths:
    def test_fa_without_descriptions_does_not_count_the_lease_scan_as_run(self):
        from services.audit.fixed_asset_testing.analysis import run_fixed_asset_testing

        rows, cols = _fa_rows()
        cols = [c for c in cols if c != "Description"]
        rows = [{k: v for k, v in r.items() if k != "Description"} for r in rows]
        t = next(r for r in run_fixed_asset_testing(rows, cols).test_results if r.test_key == "lease_indicators")
        assert t.skipped is True and "descriptions" in t.skip_reason

    def test_fa_with_a_method_column_runs_the_recalculation(self):
        result = _fa_with_method()
        t = next(r for r in result.test_results if r.test_key == "depreciation_recalc")
        assert t.skipped is False

    def test_inv_without_extended_values_does_not_count_the_mismatch_test_as_run(self):
        from services.audit.inventory_testing.analysis import run_inventory_testing

        cols = ["Item ID", "Description", "Quantity", "Unit Cost"]
        rows = [
            {"Item ID": f"S{i}", "Description": f"P{i}", "Quantity": str(5 + i), "Unit Cost": "3.50"} for i in range(30)
        ]
        t = next(r for r in run_inventory_testing(rows, cols).test_results if r.test_key == "value_mismatch")
        assert t.skipped is True

    def test_inv_with_no_usable_selling_price_is_skipped(self):
        from services.audit.inventory_testing.analysis import run_inventory_testing

        cols = ["Item ID", "Description", "Quantity", "Unit Cost", "Selling Price"]
        rows = [
            {
                "Item ID": f"S{i}",
                "Description": f"P{i}",
                "Quantity": str(5 + i),
                "Unit Cost": "3.50",
                "Selling Price": "0",
            }
            for i in range(30)
        ]
        t = next(r for r in run_inventory_testing(rows, cols).test_results if r.test_key == "lcm_nrv_indicator")
        assert t.skipped is True and "selling price" in t.skip_reason


def _fa_with_method():
    from services.audit.fixed_asset_testing.analysis import run_fixed_asset_testing

    rows, cols = _fa_rows()
    for r in rows:
        r["Depreciation Method"] = "Straight-Line"
        r["Description"] = r["Description"] + (" (leased)" if r["Asset ID"].endswith("7") else "")
    return run_fixed_asset_testing(rows, cols + ["Depreciation Method"])


# ─── the memo says it ─────────────────────────────────────────────────────


def _pdf_text(pdf: bytes) -> str:
    import io

    from pypdf import PdfReader

    return " ".join(" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages).split())


class TestMemo:
    def test_line_names_the_tests_and_counts(self):
        from shared.memo_base import score_coverage_line

        results = [
            {"test_name": "A", "skipped": False},
            {"test_name": "B", "skipped": True},
            {"test_name": "C", "skipped": True},
        ]
        assert score_coverage_line(results) == (
            "Not in the score: 2 tests did not run: B, C. The score covers the 1 test that ran."
        )
        assert score_coverage_line([{"test_name": "A"}, {"test_name": "B", "skipped": False}]) is None
        assert score_coverage_line([{"test_name": "A", "skipped": True}]) == (
            "Not in the score: 1 test did not run: A. No test ran, so the score of 0 does not mean no exceptions."
        )

    def test_fa_memo_with_skipped_tests_prints_the_line(self):
        from fixed_asset_testing_memo_generator import generate_fixed_asset_testing_memo

        result, _ = _fa()
        d = result.to_dict()
        text = _pdf_text(generate_fixed_asset_testing_memo(d, filename="fa.csv"))
        assert (
            "Not in the score: 2 tests did not run: Depreciation Recalculation, Duplicate Assets. "
            "The score covers the 9 tests that ran."
        ) in text
        assert "2 tests were not executed (Section II) and are not in the score." in text

    def test_memo_with_no_skipped_tests_prints_no_line(self):
        from fixed_asset_testing_memo_generator import generate_fixed_asset_testing_memo

        d = _fa_with_method().to_dict()
        assert not any(t["skipped"] for t in d["test_results"])
        text = _pdf_text(generate_fixed_asset_testing_memo(d, filename="fa.csv"))
        assert "Not in the score" not in text
        assert "not executed" not in text

    def test_inventory_memo_prints_the_line(self):
        from inventory_testing_memo_generator import generate_inventory_testing_memo

        result, _ = _inv()
        text = _pdf_text(generate_inventory_testing_memo(result.to_dict(), filename="inv.csv"))
        assert "Not in the score: 2 tests did not run: Slow-Moving Inventory, LCM / NRV Indicator." in text

    def test_ar_memo_scope_line_reads_like_the_others(self):
        from ar_aging_memo_generator import generate_ar_aging_memo
        from services.audit.ar_aging.analysis import run_ar_aging

        tb_cols = ["Account Name", "Account Number", "Debit", "Credit"]
        tb_rows = [
            {
                "Account Name": "Accounts Receivable - Trade",
                "Account Number": "1200",
                "Debit": "412345.67",
                "Credit": "0",
            },
            {
                "Account Name": "Allowance for Doubtful Accounts",
                "Account Number": "1210",
                "Debit": "0",
                "Credit": "300.00",
            },
            {"Account Name": "Sales Revenue", "Account Number": "4000", "Debit": "0", "Credit": "2500000.00"},
        ]
        import json

        # The export route receives the result as JSON (numbers as floats).
        d = json.loads(json.dumps(run_ar_aging(tb_rows, tb_cols).to_dict(), default=float))
        n = sum(1 for t in d["test_results"] if t["skipped"])
        text = _pdf_text(generate_ar_aging_memo(d, filename="tb.csv"))
        assert "require sub-ledger" not in text
        assert re.search(rf"Tests Not Executed[ .]*{n} \(Section II; not in the score\)", text), text[:900]
        assert f"Not in the score: {n} tests did not run:" in text


# ─── the published text says it ───────────────────────────────────────────

SENTENCE = "Tests that did not run are left out of the score."
CONTENT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "content"


def test_every_methodology_score_rule_says_it():
    text = (CONTENT / "methodology-sources.ts").read_text(encoding="utf-8")
    rules = re.findall(r"test: '(Composite score|Base score)',\s*rule: [`'](.*?)[`'],\n", text, flags=re.S)
    assert len([r for r in rules if r[0] == "Composite score"]) == 7
    for name, rule in rules:
        assert SENTENCE in rule, (name, rule[:120])
    assert "skipped tests are left out" not in text


@pytest.mark.parametrize(
    "guide",
    [
        "journal-entry-testing",
        "ap-testing",
        "payroll-testing",
        "revenue-testing",
        "ar-aging",
        "fixed-assets",
        "inventory-testing",
    ],
)
def test_every_testing_guide_says_it(guide):
    text = (CONTENT / "tool-guides" / f"{guide}.ts").read_text(encoding="utf-8")
    assert text.count(SENTENCE) == 2  # the glossary entry and "The composite score"
    assert "summarises all the tests" not in text
