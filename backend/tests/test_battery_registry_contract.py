"""Order 23 (ROT-73) — each engine's battery matches the registry's declared battery.

``tools_registry.Tool.battery`` is what the pages' information cards, the test
counts and the "Up to N checks" note read. This runs every battery builder and
compares the keys, names and tiers it returns, in order, with the declaration —
including the optional-input cases: without the optional input, a test declared
``when_unavailable="skipped"`` keeps a skipped result slot and a test declared
``"omitted"`` is left out of the results.
"""

from __future__ import annotations

import pytest

import tools_registry
from services.audit.ap_testing.analysis import run_ap_test_battery
from services.audit.ar_aging.analysis import ARAgingConfig, run_ar_test_battery
from services.audit.fixed_asset_testing.analysis import run_fa_test_battery
from services.audit.inventory_testing.analysis import run_inv_test_battery
from services.audit.je_testing.analysis import run_test_battery
from services.audit.payroll_testing.analysis import (
    PayrollColumnDetectionResult,
    PayrollTestingConfig,
    run_payroll_test_battery,
)
from services.audit.revenue_testing.analysis import ContractEvidenceLevel, run_revenue_test_battery

_PAYROLL_FLAGS = ("has_term_dates", "has_check_numbers", "has_bank_accounts", "has_addresses", "has_tax_ids")


def _shape(results) -> list[tuple[str, str, str]]:
    return [(r.test_key, r.test_name, getattr(r.test_tier, "value", r.test_tier)) for r in results]


def _declared(slug: str, *, drop_omitted: bool = False) -> list[tuple[str, str, str]]:
    return [
        (t.key, t.name, t.tier)
        for t in tools_registry.get(slug).battery
        if not (drop_omitted and t.when_unavailable == "omitted")
    ]


def _requires_keys(slug: str) -> set[str]:
    return {t.key for t in tools_registry.get(slug).battery if t.requires}


def _payroll(**flags: bool):
    detection = PayrollColumnDetectionResult()
    for name in _PAYROLL_FLAGS:
        setattr(detection, name, flags.get(name, False))
    return run_payroll_test_battery([], PayrollTestingConfig(), detection)


# ── Registry self-consistency ────────────────────────────────────────────────


@pytest.mark.parametrize("tool", tools_registry.all_tools(), ids=lambda t: t.slug)
def test_test_count_equals_the_declared_battery(tool: tools_registry.Tool):
    if tool.test_count is None:
        assert tool.battery == (), f"{tool.slug} declares a battery but no test_count"
    else:
        assert len(tool.battery) == tool.test_count


@pytest.mark.parametrize("tool", tools_registry.all_tools(), ids=lambda t: t.slug)
def test_battery_entries_are_well_formed(tool: tools_registry.Tool):
    keys = [t.key for t in tool.battery]
    assert len(keys) == len(set(keys)), f"{tool.slug}: duplicate battery keys"
    for t in tool.battery:
        assert t.tier in {"structural", "statistical", "advanced", "contract"}, (tool.slug, t.key)
        assert t.when_unavailable in {"skipped", "omitted"}, (tool.slug, t.key)
        if t.when_unavailable == "omitted":
            assert t.requires, f"{tool.slug}.{t.key}: an omitted test must name the input it needs"


# ── Engines with every input present (or no optional input) ─────────────────


def test_journal_entry_battery():
    results, _ = run_test_battery([])
    assert _shape(results) == _declared("journal_entry_testing")


def test_fixed_asset_battery():
    assert _shape(run_fa_test_battery([])) == _declared("fixed_asset_testing")


@pytest.mark.parametrize("has_po_column", [False, True])
def test_ap_battery_with_and_without_po_column(has_po_column: bool):
    results = run_ap_test_battery([], has_po_column=has_po_column)
    assert _shape(results) == _declared("ap_testing")
    po = next(r for r in results if r.test_key == "invoice_without_po")
    if not has_po_column:
        assert po.skipped


@pytest.mark.parametrize("has_subledger", [False, True])
def test_ar_battery_keeps_every_slot(has_subledger: bool):
    results = run_ar_test_battery([], [], ARAgingConfig(), has_subledger)
    assert _shape(results) == _declared("ar_aging")
    if not has_subledger:
        skipped = {r.test_key for r in results if r.skipped}
        assert _requires_keys("ar_aging") <= skipped


def test_ar_trial_balance_only_checks_are_the_four_the_page_names():
    """The AR page's TB-only wording reads the tests with no ``requires``."""
    tb_only = [t.key for t in tools_registry.get("ar_aging").battery if not t.requires]
    assert tb_only == ["ar_sign_anomalies", "missing_allowance", "allowance_adequacy", "dso_trend"]
    results = run_ar_test_battery([], [], ARAgingConfig(), False)
    for r in results:
        if r.test_key in tb_only:
            # They run without a sub-ledger; DSO trend may still skip for want of a prior-period DSO.
            assert r.skip_reason != "Requires sub-ledger file", r.test_key


@pytest.mark.parametrize("level", ["none", "full"])
def test_revenue_battery_keeps_every_slot(level: str):
    evidence = None if level == "none" else ContractEvidenceLevel(level="full", confidence_modifier=1.0)
    results = run_revenue_test_battery([], evidence=evidence)
    assert _shape(results) == _declared("revenue_testing")
    contract = [r for r in results if r.test_key in _requires_keys("revenue_testing")]
    if level == "none":
        assert all(r.skipped for r in contract)


def test_inventory_battery_and_lcm_without_selling_price():
    results = run_inv_test_battery([])
    assert _shape(results) == _declared("inventory_testing")
    lcm = next(r for r in results if r.test_key == "lcm_nrv_indicator")
    # Sprint 1032: the result carries the flag; the description no longer says "Test skipped".
    assert lcm.skipped is True
    assert lcm.description.startswith("No Selling Price / NRV column detected")


# ── Payroll omits tests whose column is missing ──────────────────────────────


def test_payroll_battery_with_every_optional_column():
    assert _shape(_payroll(**dict.fromkeys(_PAYROLL_FLAGS, True))) == _declared("payroll_testing")


def test_payroll_battery_with_no_optional_column():
    assert _shape(_payroll()) == _declared("payroll_testing", drop_omitted=True)


@pytest.mark.parametrize(
    ("flag", "key"),
    [
        ("has_term_dates", "PR-T4"),
        ("has_check_numbers", "PR-T5"),
        ("has_bank_accounts", "PR-T10"),
        ("has_addresses", "PR-T10"),
        ("has_tax_ids", "PR-T11"),
    ],
)
def test_payroll_each_optional_column_adds_its_test(flag: str, key: str):
    keys = [r.test_key for r in _payroll(**{flag: True})]
    assert key in keys
    omitted = {t.key for t in tools_registry.get("payroll_testing").battery if t.when_unavailable == "omitted"}
    assert set(keys) & omitted == {key}


# ── Every declared optional input really gates its test ─────────────────────


def _bare_results(slug: str):
    """Each engine's results on an upload with none of the optional inputs."""
    if slug == "journal_entry_testing":
        return run_test_battery([])[0]
    if slug == "ap_testing":
        return run_ap_test_battery([], has_po_column=False)
    if slug == "ar_aging":
        return run_ar_test_battery([], [], ARAgingConfig(), False)
    if slug == "revenue_testing":
        return run_revenue_test_battery([], evidence=None)
    if slug == "payroll_testing":
        return _payroll()
    raise AssertionError(slug)


@pytest.mark.parametrize(
    "slug", ["journal_entry_testing", "ap_testing", "ar_aging", "revenue_testing", "payroll_testing"]
)
def test_tests_declared_skipped_are_skipped_without_their_input(slug: str):
    by_key = {r.test_key: r for r in _bare_results(slug)}
    for t in tools_registry.get(slug).battery:
        if not t.requires:
            continue
        if t.when_unavailable == "omitted":
            assert t.key not in by_key, f"{slug}.{t.key} should be left out without the {t.requires}"
        else:
            assert by_key[t.key].skipped, f"{slug}.{t.key} should be skipped without the {t.requires}"
