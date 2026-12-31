"""Tool-level anomaly detection integration tests.

Extends the Meridian framework from TB diagnostics to all 12 testing tools.
Each tool has a baseline factory + anomaly generators. Tests verify that
injecting a specific anomaly causes the target test to flag entries.

Coverage: 113 generators across 12 tools (TB covered in test_anomaly_detection.py).
"""

import pytest

# =============================================================================
# Helper: generic test runner for tools that follow the standard pattern
# =============================================================================


def _assert_counts_are_rows(label, result_dict):
    """Every test result — not only the one a generator targets — must count flagged *rows*. Counting flags,
    a JE row matched to three partners would count three times: 6 entries would report 18 flagged, a 300%
    flag rate in the customer's memo."""
    for tr in result_dict.get("test_results", []):
        total = tr.get("total_entries")
        if total is None:
            continue
        assert tr["entries_flagged"] <= total, (
            f"[{label}] {tr['test_key']}: {tr['entries_flagged']} flagged of {total} entries"
        )
        assert 0 <= tr["flag_rate"] <= 1, f"[{label}] {tr['test_key']}: flag_rate {tr['flag_rate']}"


def _run_tool_test(generator, factory_rows, engine_fn, *, factory_cols=None):
    """Run a single generator against a tool engine and verify detection."""
    rows = factory_rows() if callable(factory_rows) else factory_rows
    mutated_rows, records = generator.inject(rows, seed=42)
    cols = factory_cols() if callable(factory_cols) else list(dict.fromkeys(k for r in mutated_rows for k in r.keys()))
    result = engine_fn(mutated_rows, cols)

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    for record in records:
        target_key = record.expected_field
        test_result = next(
            (tr for tr in result_dict.get("test_results", []) if tr["test_key"] == target_key),
            None,
        )
        assert test_result is not None, (
            f"[{generator.name}] Test key '{target_key}' not found in results. "
            f"Available: {[tr['test_key'] for tr in result_dict.get('test_results', [])]}"
        )
        assert test_result["entries_flagged"] > 0, (
            f"[{generator.name}] Expected test '{target_key}' to flag entries "
            f"but got 0 flagged. Injected at: {record.injected_at}"
        )


# =============================================================================
# 1. JE Testing — 12 generators
# =============================================================================

from je_testing_engine import run_je_testing
from tests.anomaly_framework.fixtures.base_journal_entries import BaseJournalEntryFactory
from tests.anomaly_framework.generators.je_generators import JE_REGISTRY, JE_REGISTRY_SMALL


@pytest.mark.parametrize("generator", JE_REGISTRY_SMALL, ids=lambda g: g.name)
def test_je_anomaly_detected(generator):
    """Verify JE anomaly is detected with small-population baseline."""
    _run_tool_test(generator, BaseJournalEntryFactory.as_rows, run_je_testing)


@pytest.mark.parametrize("generator", [g for g in JE_REGISTRY if g.requires_large_population], ids=lambda g: g.name)
def test_je_anomaly_detected_large_pop(generator):
    """Verify JE anomaly is detected with augmented dataset."""
    _run_tool_test(generator, BaseJournalEntryFactory.as_rows, run_je_testing)


# =============================================================================
# 2. AP Testing — 13 generators
# =============================================================================

from ap_testing_engine import run_ap_testing
from tests.anomaly_framework.fixtures.base_ap_payments import BaseAPPaymentFactory
from tests.anomaly_framework.generators.ap_generators import AP_REGISTRY_SMALL


@pytest.mark.parametrize("generator", AP_REGISTRY_SMALL, ids=lambda g: g.name)
def test_ap_anomaly_detected(generator):
    """Verify AP anomaly is detected."""
    _run_tool_test(generator, BaseAPPaymentFactory.as_rows, run_ap_testing)


# =============================================================================
# 3. Revenue Testing — 16 generators
# =============================================================================

from revenue_testing_engine import run_revenue_testing
from tests.anomaly_framework.fixtures.base_revenue_entries import BaseRevenueEntryFactory
from tests.anomaly_framework.generators.revenue_generators import REVENUE_REGISTRY_SMALL

# The generator injects $60K of contras so the engine's 15% threshold fires.


@pytest.mark.parametrize("generator", REVENUE_REGISTRY_SMALL, ids=lambda g: g.name)
def test_revenue_anomaly_detected(generator):
    """Verify Revenue anomaly is detected."""
    _run_tool_test(generator, BaseRevenueEntryFactory.as_rows, run_revenue_testing)


# =============================================================================
# 4. Payroll Testing — 11 generators
# =============================================================================

from payroll_testing_engine import run_payroll_testing
from tests.anomaly_framework.fixtures.base_payroll_register import BasePayrollRegisterFactory
from tests.anomaly_framework.generators.payroll_generators import PAYROLL_REGISTRY_SMALL

# The target is PR-T12 (Duplicate Employee Names / ghost-employee scheme). PR-T2 is "Missing Critical
# Fields", which does not test name duplication.


@pytest.mark.parametrize("generator", PAYROLL_REGISTRY_SMALL, ids=lambda g: g.name)
def test_payroll_anomaly_detected(generator):
    """Verify Payroll anomaly is detected."""
    rows = BasePayrollRegisterFactory.as_rows()
    mutated_rows, records = generator.inject(rows, seed=42)
    cols = list(dict.fromkeys(k for r in mutated_rows for k in r.keys()))
    # Payroll engine takes (headers, rows) — reversed from other engines
    result = run_payroll_testing(cols, mutated_rows)

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    for record in records:
        target_key = record.expected_field
        test_result = next(
            (tr for tr in result_dict.get("test_results", []) if tr["test_key"] == target_key),
            None,
        )
        assert test_result is not None, (
            f"[{generator.name}] Test key '{target_key}' not found in results. "
            f"Available: {[tr['test_key'] for tr in result_dict.get('test_results', [])]}"
        )
        assert test_result["entries_flagged"] > 0, (
            f"[{generator.name}] Expected test '{target_key}' to flag entries "
            f"but got 0 flagged. Injected at: {record.injected_at}"
        )


# =============================================================================
# 5. AR Aging — 11 generators (dual-input: TB + sub-ledger)
# =============================================================================

from ar_aging_engine import run_ar_aging
from tests.anomaly_framework.fixtures.base_ar_aging import BaseARAgingFactory
from tests.anomaly_framework.generators.ar_generators import AR_REGISTRY_SMALL

# The target is ar_sl_negative_invoice. AR-01 (TB-level sign) and AR-01b (SL-level negative invoice) are
# distinct tests.


@pytest.mark.parametrize("generator", AR_REGISTRY_SMALL, ids=lambda g: g.name)
def test_ar_anomaly_detected(generator):
    """Verify AR Aging anomaly is detected."""
    tb_rows = BaseARAgingFactory.as_tb_rows()
    sl_rows = BaseARAgingFactory.as_sl_rows()
    tb_cols = BaseARAgingFactory.tb_column_names()
    sl_cols = BaseARAgingFactory.sl_column_names()

    mutated_tb, mutated_sl, records = generator.inject_tb(tb_rows, sl_rows, seed=42)
    result = run_ar_aging(mutated_tb, tb_cols, mutated_sl, sl_cols)

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    for record in records:
        target_key = record.expected_field
        test_result = next(
            (tr for tr in result_dict.get("test_results", []) if tr["test_key"] == target_key),
            None,
        )
        assert test_result is not None, (
            f"[{generator.name}] Test key '{target_key}' not found in results. "
            f"Available: {[tr['test_key'] for tr in result_dict.get('test_results', [])]}"
        )
        assert test_result["entries_flagged"] > 0, (
            f"[{generator.name}] Expected test '{target_key}' to flag entries "
            f"but got 0 flagged. Injected at: {record.injected_at}"
        )


# =============================================================================
# 6. Fixed Asset Testing — 10 generators
# =============================================================================

from fixed_asset_testing_engine import run_fixed_asset_testing
from tests.anomaly_framework.fixtures.base_fixed_assets import BaseFixedAssetFactory
from tests.anomaly_framework.generators.fa_generators import FA_REGISTRY_SMALL

# The generator produces a (cost, description, acquisition_date)-identical row with distinct asset_id,
# matching the engine's dedup key.


@pytest.mark.parametrize("generator", FA_REGISTRY_SMALL, ids=lambda g: g.name)
def test_fa_anomaly_detected(generator):
    """Verify Fixed Asset anomaly is detected."""
    _run_tool_test(generator, BaseFixedAssetFactory.as_rows, run_fixed_asset_testing)


# =============================================================================
# 7. Inventory Testing — 9 generators
# =============================================================================

from inventory_testing_engine import run_inventory_testing
from tests.anomaly_framework.fixtures.base_inventory import BaseInventoryFactory
from tests.anomaly_framework.generators.inv_generators import INV_REGISTRY_SMALL

# Both INV xfails closed.
# * inv_missing_fields — generator now blanks Item ID AND Description (engine's
#   strict identifier definition).
# * inv_duplicate_items — generator keeps (description, unit_cost) identical
#   with distinct Item ID (matches engine dedup key).


@pytest.mark.parametrize("generator", INV_REGISTRY_SMALL, ids=lambda g: g.name)
def test_inv_anomaly_detected(generator):
    """Verify Inventory anomaly is detected."""
    _run_tool_test(generator, BaseInventoryFactory.as_rows, run_inventory_testing)


# =============================================================================
# 8. Bank Reconciliation — 4 generators (dual-input: bank + GL)
# =============================================================================

from bank_reconciliation import reconcile_bank_statement
from tests.anomaly_framework.fixtures.base_bank_rec import BaseBankRecFactory
from tests.anomaly_framework.generators.bank_rec_generators import BANK_REC_REGISTRY

_BANK_REC_FIELD_MAP = {
    "unmatched_bank": "bank_only_count",
    "unmatched_gl": "ledger_only_count",
    "amount_mismatches": "bank_only_count",
}

# The reconciliation has no test for a missing check number.
_NOT_TESTED_BY_BANK_REC = {"missing_check_number"}


def test_a_check_without_a_number_still_reconciles():
    """A check of 6,234.00: Amount -6,234.00 at the bank, a Credit in the ledger, the same day.

    Read with one sign convention the two agree, so nothing is left open.
    """
    (generator,) = [g for g in BANK_REC_REGISTRY if g.name == "missing_check_number"]
    bank_rows, gl_rows, _ = generator.inject(BaseBankRecFactory.as_bank_rows(), BaseBankRecFactory.as_gl_rows())
    summary = reconcile_bank_statement(
        bank_rows, gl_rows, BaseBankRecFactory.bank_column_names(), BaseBankRecFactory.gl_column_names()
    ).summary
    assert summary.matched_count == len(bank_rows)
    assert summary.bank_only_count == summary.ledger_only_count == 0


@pytest.mark.parametrize(
    "generator", [g for g in BANK_REC_REGISTRY if g.name not in _NOT_TESTED_BY_BANK_REC], ids=lambda g: g.name
)
def test_bank_rec_anomaly_detected(generator):
    """Verify Bank Rec anomaly is detected via reconcile_bank_statement."""
    bank_rows = BaseBankRecFactory.as_bank_rows()
    gl_rows = BaseBankRecFactory.as_gl_rows()
    bank_cols = BaseBankRecFactory.bank_column_names()
    gl_cols = BaseBankRecFactory.gl_column_names()

    mutated_bank, mutated_gl, records = generator.inject(bank_rows, gl_rows, seed=42)
    result = reconcile_bank_statement(mutated_bank, mutated_gl, bank_cols, gl_cols)

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    summary = result_dict["summary"]
    rec_tests = result_dict.get("rec_tests", [])
    for record in records:
        target_key = record.expected_field
        summary_key = _BANK_REC_FIELD_MAP.get(target_key)
        detected = False
        if summary_key and summary.get(summary_key, 0) > 0:
            detected = True
        if not detected and rec_tests:
            detected = any(t.get("flagged_count", 0) > 0 for t in rec_tests)
        assert detected, (
            f"[{generator.name}] Expected detection for '{target_key}'. "
            f"Summary: {summary}. Rec tests: {[t['test_name'] for t in rec_tests]}"
        )


# =============================================================================
# 9. Three-Way Match — 4 generators (tri-input)
# =============================================================================

from tests.anomaly_framework.fixtures.base_three_way_match import BaseThreeWayMatchFactory
from tests.anomaly_framework.generators.twm_generators import TWM_REGISTRY
from three_way_match_engine import (
    detect_invoice_columns,
    detect_po_columns,
    detect_receipt_columns,
    parse_invoices,
    parse_purchase_orders,
    parse_receipts,
    run_three_way_match,
)


@pytest.mark.parametrize("generator", TWM_REGISTRY, ids=lambda g: g.name)
def test_twm_anomaly_detected(generator):
    """Verify Three-Way Match anomaly is detected via typed objects."""
    po_rows = BaseThreeWayMatchFactory.as_po_rows()
    inv_rows = BaseThreeWayMatchFactory.as_invoice_rows()
    rcpt_rows = BaseThreeWayMatchFactory.as_receipt_rows()
    po_cols = BaseThreeWayMatchFactory.po_column_names()
    inv_cols = BaseThreeWayMatchFactory.invoice_column_names()
    rcpt_cols = BaseThreeWayMatchFactory.receipt_column_names()

    mutated_po, mutated_inv, mutated_rcpt, records = generator.inject(po_rows, inv_rows, rcpt_rows, seed=42)

    pos = parse_purchase_orders(mutated_po, detect_po_columns(po_cols))
    invoices = parse_invoices(mutated_inv, detect_invoice_columns(inv_cols))
    receipts = parse_receipts(mutated_rcpt, detect_receipt_columns(rcpt_cols))
    result = run_three_way_match(pos, invoices, receipts)

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    for record in records:
        target_key = record.expected_field
        detected = False
        if target_key in ("unmatched_invoices", "missing_receipts"):
            detected = (
                len(result_dict.get("unmatched_invoices", [])) > 0 or len(result_dict.get("unmatched_receipts", [])) > 0
            )
        if target_key in ("quantity_variances", "price_variances"):
            detected = len(result_dict.get("variances", [])) > 0 or len(result_dict.get("partial_matches", [])) > 0
        if not detected:
            detected = (
                len(result_dict.get("variances", [])) > 0
                or len(result_dict.get("unmatched_pos", [])) > 0
                or len(result_dict.get("unmatched_invoices", [])) > 0
                or len(result_dict.get("unmatched_receipts", [])) > 0
                or len(result_dict.get("partial_matches", [])) > 0
            )
        assert detected, (
            f"[{generator.name}] Expected detection for '{target_key}'. "
            f"Variances: {len(result_dict.get('variances', []))}. "
            f"Unmatched: POs={len(result_dict.get('unmatched_pos', []))}, "
            f"Inv={len(result_dict.get('unmatched_invoices', []))}, "
            f"Rcpt={len(result_dict.get('unmatched_receipts', []))}"
        )


# =============================================================================
# 10. Multi-Period TB — 6 generators (dual-period input)
# =============================================================================

from multi_period_comparison import compare_trial_balances
from tests.anomaly_framework.fixtures.base_multi_period import BaseMultiPeriodFactory
from tests.anomaly_framework.generators.multi_period_generators import MULTI_PERIOD_REGISTRY

# Each case names the account and the result.
# Values are worked from the base fixture by hand:
#   new_account     6700: prior 0, current 18,395.50, classed new
#   closed_account  1300: prior 41,350.00, current 0, classed closed
#   sign_change     1100: prior 78,412.00 debit -> 15,234.00 credit; change -93,646.00
#   large_increase  6100: prior 34,150.00 x 1.75 = 59,762.50; change 25,612.50, +75%
#   large_decrease  4100: prior 98,175.00 credit x 0.40 = 39,270.00; revenue down 60%
#   budget_variance 6000: actual 95,497.50 vs budget 70,000.00 -> adverse 25,497.50, 36.425%
_MP_EXPECTED = {
    "new_account": ("6700", "new_account", 0.0, 18395.50, 18395.50, None),
    "closed_account": ("1300", "closed_account", 41350.00, 0.0, -41350.00, None),
    "sign_change": ("1100", "sign_change", 78412.00, -15234.00, -93646.00, None),
    "large_increase": ("6100", "increase", 34150.00, 59762.50, 25612.50, 75.0),
    # movement_type None: see test_revenue_that_falls_is_labelled_a_decrease (CEO finding)
    # Raw debit-positive basis: 58,905 / 98,175 = +60%. The fixture names the account "4100", which the
    # classifier cannot place as revenue, so no credit-normal display flip happens here.
    "large_decrease": ("4100", None, -98175.00, -39270.00, 58905.00, 60.0),
}


def _movement(result_dict: dict, account: str) -> dict:
    matches = [m for m in result_dict["all_movements"] if m["account_name"] == account]
    assert len(matches) == 1, (account, [m["account_name"] for m in result_dict["all_movements"]])
    return matches[0]


def _budget_accounts(current: list[dict]) -> list[dict]:
    """The generator writes the budget beside each current account; put it on the account's normal side."""
    out = []
    for acct in current:
        if "budget" not in acct:
            continue
        debit_normal = (acct["debit"] - acct["credit"]) >= 0
        out.append(
            {
                "account": acct["account"],
                "type": acct["type"],
                "debit": acct["budget"] if debit_normal else 0.0,
                "credit": 0.0 if debit_normal else acct["budget"],
            }
        )
    return out


@pytest.mark.parametrize("generator", MULTI_PERIOD_REGISTRY, ids=lambda g: g.name)
def test_multi_period_anomaly_detected(generator):
    """Verify the injected movement is found on the right account with the right amounts."""
    from multi_period_comparison import compare_three_periods

    prior = BaseMultiPeriodFactory.as_prior_period()
    current = BaseMultiPeriodFactory.as_current_period()

    mutated_prior, mutated_current, records = generator.inject(prior, current, seed=42)
    assert records, generator.name

    if generator.name == "budget_variance":
        budget = _budget_accounts(mutated_current)
        assert budget, "the budget generator wrote no budget"
        result_dict = compare_three_periods(mutated_prior, mutated_current, budget).to_dict()
        variance = _movement(result_dict, "6000")["budget_variance"]
        assert variance is not None
        assert variance["budget_balance"] == 70000.00
        assert variance["variance_amount"] == 25497.50
        assert variance["variance_percent"] == pytest.approx(36.425, abs=0.001)
        # Direction is not asserted here: the base fixture names accounts by number ("6000"), which
        # the classifier cannot place, so it reads "neutral". The named case below asserts it.
        return

    result_dict = compare_trial_balances(mutated_prior, mutated_current).to_dict()
    _assert_counts_are_rows(generator.name, result_dict)
    account, movement_type, prior_bal, current_bal, change, pct = _MP_EXPECTED[generator.name]
    m = _movement(result_dict, account)
    if movement_type is not None:
        assert m["movement_type"] == movement_type
    assert m["prior_balance"] == prior_bal
    assert m["current_balance"] == current_bal
    assert m["change_amount"] == change
    if pct is not None:
        assert m["change_percent"] == pytest.approx(pct, abs=0.001)
    if generator.name == "new_account":
        assert "6700" in result_dict["new_accounts"]
    if generator.name == "closed_account":
        assert "1300" in result_dict["closed_accounts"]


class TestMultiPeriodHandWorkedCases:
    """Small inputs whose answers are worked by hand (brief 14B)."""

    def test_new_increase_and_sign_change(self):
        prior = [
            {"account": "Rent Expense", "type": "Expense", "debit": 100, "credit": 0},
            {"account": "Prepaid Asset", "type": "Asset", "debit": 100, "credit": 0},
        ]
        current = [
            {"account": "Rent Expense", "type": "Expense", "debit": 175, "credit": 0},
            {"account": "Prepaid Asset", "type": "Asset", "debit": 0, "credit": 20},
            {"account": "6700", "type": "Expense", "debit": 18395.50, "credit": 0},
        ]
        r = compare_trial_balances(prior, current).to_dict()
        rent = _movement(r, "Rent Expense")
        assert (rent["movement_type"], rent["change_amount"], rent["change_percent"]) == ("increase", 75.0, 75.0)
        asset = _movement(r, "Prepaid Asset")
        assert (asset["movement_type"], asset["current_balance"], asset["change_amount"]) == (
            "sign_change",
            -20.0,
            -120.0,
        )
        new = _movement(r, "6700")
        assert (new["movement_type"], new["prior_balance"], new["current_balance"]) == ("new_account", 0.0, 18395.50)

    # A credit-normal account's label must not follow the debit-positive net.
    def test_revenue_that_falls_is_labelled_a_decrease(self):
        prior = [{"account": "Consulting Revenue", "type": "Revenue", "debit": 0, "credit": 100}]
        current = [{"account": "Consulting Revenue", "type": "Revenue", "debit": 0, "credit": 40}]
        r = compare_trial_balances(prior, current).to_dict()
        m = _movement(r, "Consulting Revenue")
        assert m["display_change_percent"] == pytest.approx(-60.0)
        assert m["movement_type"] == "decrease"
        assert (r["movements_by_type"]["decrease"], r["movements_by_type"]["increase"]) == (1, 0)

    def test_liability_that_grows_is_an_increase_and_expense_is_unchanged(self):
        prior = [
            {"account": "Accounts Payable", "type": "Liability", "debit": 0, "credit": 100},
            {"account": "Rent Expense", "type": "Expense", "debit": 100, "credit": 0},
        ]
        current = [
            {"account": "Accounts Payable", "type": "Liability", "debit": 0, "credit": 250},
            {"account": "Rent Expense", "type": "Expense", "debit": 40, "credit": 0},
        ]
        r = compare_trial_balances(prior, current).to_dict()
        ap = _movement(r, "Accounts Payable")
        assert (ap["movement_type"], ap["display_change_percent"]) == ("increase", pytest.approx(150.0))
        rent = _movement(r, "Rent Expense")
        assert (rent["movement_type"], rent["display_change_percent"]) == ("decrease", pytest.approx(-60.0))

    def test_budget_variance_uses_the_budget(self):
        from multi_period_comparison import compare_three_periods

        prior = [{"account": "Rent Expense", "type": "Expense", "debit": 100, "credit": 0}]
        current = [{"account": "Rent Expense", "type": "Expense", "debit": 175, "credit": 0}]
        budget = [{"account": "Rent Expense", "type": "Expense", "debit": 100, "credit": 0}]
        r = compare_three_periods(prior, current, budget).to_dict()
        v = _movement(r, "Rent Expense")["budget_variance"]
        assert (v["variance_amount"], v["variance_percent"], v["variance_direction"]) == (75.0, 75.0, "unfavorable")


# =============================================================================
# 11. Statistical Sampling — 5 generators
# =============================================================================

from sampling_engine import SamplingConfig, design_sample
from tests.anomaly_framework.fixtures.base_sampling_population import BaseSamplingPopulationFactory
from tests.anomaly_framework.generators.sampling_generators import SAMPLING_REGISTRY


def _design(rows: list[dict]):
    import io

    import pandas as pd

    buf = io.BytesIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    config = SamplingConfig(confidence_level=0.95, tolerable_misstatement=50000.0, expected_misstatement=0.0)
    return design_sample(buf.getvalue(), "test_population.csv", config)


def _selected(result) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for s in result.selected_items:
        out.setdefault(s.item.item_id, []).append(s.item.recorded_amount)
    return out


@pytest.mark.parametrize("generator", SAMPLING_REGISTRY, ids=lambda g: g.name)
def test_sampling_anomaly_detected(generator):
    """Each injected item is selected, or left out, for a stated reason.

    MUS selects any item larger than the interval with certainty and can never select an item
    with no dollars (a zero) or a negative one.
    """
    rows = BaseSamplingPopulationFactory.as_rows()
    mutated_rows, records = generator.inject(rows, seed=42)
    result = _design(mutated_rows)
    selected = _selected(result)
    item_id = records[0].metadata["item_id"]
    interval = result.sampling_interval
    assert interval and interval > 0

    if generator.name in ("high_value_item", "extreme_outlier"):
        amount = records[0].metadata["amount"]
        assert amount > interval
        assert selected.get(item_id) == [amount], f"{item_id} must be selected at its recorded amount"
    elif generator.name in ("zero_amount_item", "negative_amount_item"):
        assert item_id not in selected
    elif generator.name == "duplicate_item_id":
        assert result.population_size == len(BaseSamplingPopulationFactory.as_rows()) + 1
    else:  # a new generator must state its expectation here
        raise AssertionError(f"no expectation for {generator.name}")


def test_mus_selects_big_at_its_amount_and_never_zero():
    """Hand-worked (brief 14B): BIG 275,000 + ten 100s + ten 200s + ZERO.

    Population value 278,000; interval = 50,000 / 3.0 (95%, no expected error) = 16,666.67.
    BIG spans many intervals and is selected once at 275,000; ZERO has no dollars to hit.
    """
    rows = [{"Item ID": "BIG", "Description": "big", "Recorded Amount": 275000.0}]
    rows += [
        {"Item ID": f"ORD-{i}", "Description": "o", "Recorded Amount": 100.0 if i % 2 else 200.0} for i in range(20)
    ]
    rows += [{"Item ID": "ZERO", "Description": "z", "Recorded Amount": 0.0}]
    result = _design(rows)
    assert result.population_value == 278000.0
    assert result.sampling_interval == pytest.approx(16666.67, abs=0.01)
    selected = _selected(result)
    assert selected["BIG"] == [275000.0]
    assert "ZERO" not in selected


# =============================================================================
# 12. Multi-Currency — 5 generators (dual-input: TB + rates)
# =============================================================================

from datetime import date as _date
from decimal import Decimal as _Decimal

from currency_engine import CurrencyRateTable, ExchangeRate, convert_trial_balance
from tests.anomaly_framework.fixtures.base_multi_currency import BaseMultiCurrencyFactory
from tests.anomaly_framework.generators.currency_generators import CURRENCY_REGISTRY


def _build_rate_table(rate_rows: list[dict]) -> tuple[CurrencyRateTable, list[dict]]:
    """Convert raw rate dicts into a CurrencyRateTable for the engine.

    ExchangeRate validates at construction (zero/negative
    rates, empty currency codes, identical from/to → all raise ValueError).
    To let the anomaly-injection tests drive the engine without short-
    circuiting at the fixture layer, we skip rows that fail validation and
    record them in the returned ``rejected`` list. This simulates what
    happens when the upload path's ``parse_rate_table`` rejects a row:
    downstream the affected currency has no rate, producing ``missing_rate``
    flags in ``convert_trial_balance``. That IS detection — just via the
    construction-time boundary rather than the use-time boundary.
    """
    rates: list[ExchangeRate] = []
    rejected: list[dict] = []
    for r in rate_rows:
        try:
            rates.append(
                ExchangeRate(
                    effective_date=_date.fromisoformat(r["Effective Date"]),
                    from_currency=r["From Currency"],
                    to_currency=r["To Currency"],
                    rate=_Decimal(str(r["Rate"])),
                )
            )
        except ValueError as exc:
            rejected.append({"row": r, "reason": str(exc)})
    return CurrencyRateTable(rates=rates, presentation_currency="USD"), rejected


@pytest.mark.parametrize("generator", CURRENCY_REGISTRY, ids=lambda g: g.name)
def test_currency_anomaly_detected(generator):
    """Verify Multi-Currency anomaly is detected via CurrencyRateTable.

    Detection can happen at either of two boundaries:
      * Construction-time rejection (ExchangeRate.__post_init__) —
        zero/negative rates never enter the table.
      * Use-time flagging (convert_trial_balance) — stale rates produce
        ``stale_rate`` flags via the cohort-based staleness check.
    The test accepts both detection mechanisms.
    """
    tb_rows = BaseMultiCurrencyFactory.as_tb_rows()
    rate_rows = BaseMultiCurrencyFactory.as_rate_rows()

    mutated_tb, mutated_rates, records = generator.inject(tb_rows, rate_rows, seed=42)
    rate_table, rejected_at_construction = _build_rate_table(mutated_rates)
    result = convert_trial_balance(mutated_tb, rate_table, amount_column="Debit")

    result_dict = result.to_dict()

    _assert_counts_are_rows(generator.name, result_dict)
    assert result_dict is not None, f"[{generator.name}] No result returned"
    for record in records:
        target_key = record.expected_field
        unconverted = result_dict.get("unconverted_items", [])
        unconverted_count = result_dict.get("unconverted_count", 0)
        # Detection succeeds if EITHER construction rejected
        # the malformed rate OR the engine flagged it at use time.
        detected = unconverted_count > 0 or len(unconverted) > 0 or len(rejected_at_construction) > 0
        assert detected, (
            f"[{generator.name}] Expected detection for '{target_key}'. "
            f"Unconverted count: {unconverted_count}, items: {unconverted}, "
            f"rejected_at_construction: {rejected_at_construction}"
        )


# =============================================================================
# 13–18. Config-shaped tools — SoD, intercompany, W-2/W-3, Form 1099,
# book-to-tax, cash flow projector
# =============================================================================

from tests.anomaly_framework.registry import CONFIG_TOOL_HARNESSES

_CONFIG_TOOL_CASES = [
    (harness, generator) for harness, generators in CONFIG_TOOL_HARNESSES.values() for generator in generators
]


@pytest.mark.parametrize(
    "harness, generator", _CONFIG_TOOL_CASES, ids=[f"{h.tool}-{g.name}" for h, g in _CONFIG_TOOL_CASES]
)
def test_config_tool_anomaly_detected(harness, generator):
    """Clean baseline reads clean; the injected departure is detected.

    The negative half matters as much as the positive one: a check that
    reports the condition on the clean baseline would pass the positive half
    against an engine that flags everything.
    """
    baseline = harness.baseline()
    assert not generator.detected(harness.run(baseline)), (
        f"[{generator.name}] reported on the clean baseline — the check is not specific to the injection"
    )
    mutated, records = generator.inject(baseline, seed=42)
    assert records and records[0].anomaly_type == generator.name
    assert generator.detected(harness.run(mutated)), (
        f"[{generator.name}] not detected. Injected at: {generator.injected_at}"
    )
    # inject() must not mutate the baseline it was given.
    assert not generator.detected(harness.run(baseline)), f"[{generator.name}] inject() mutated its input"
