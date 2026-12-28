"""Sprint 1113 (pre-launch order 44, 44C): memo text names the settings the run used, as its record does."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

import pytest

import ap_testing_memo_generator as ap_memo
import ar_aging_memo_generator as ar_memo
import fixed_asset_testing_memo_generator as fa_memo
import inventory_testing_memo_generator as inv_memo
import je_testing_memo_generator as je_memo
import payroll_testing_memo_generator as payroll_memo
import revenue_testing_memo_generator as revenue_memo
import three_way_match_memo_generator as twm_memo
from ap_testing_engine import APPayment, APTestingConfig, run_ap_test_battery
from je_testing_engine import JETestingConfig, JournalEntry, run_test_battery
from multi_period_memo_generator import _build_results_summary_text
from shared.follow_up_procedures import get_follow_up_procedure
from shared.memo_run_values import fill_run_values, run_values, setting_words
from shared.methodology_record import build_methodology_record
from shared.methodology_specs import SPECS
from tests.helpers.methodology_outputs import pdf_text, squash

MEMOS = {
    "ap_testing": (ap_memo.AP_TEST_DESCRIPTIONS, ap_memo.generate_ap_testing_memo),
    "ar_aging": (ar_memo.AR_AGING_TEST_DESCRIPTIONS, ar_memo.generate_ar_aging_memo),
    "fixed_asset_testing": (fa_memo.FA_TEST_DESCRIPTIONS, fa_memo.generate_fixed_asset_testing_memo),
    "inventory_testing": (inv_memo.INV_TEST_DESCRIPTIONS, inv_memo.generate_inventory_testing_memo),
    "journal_entry_testing": (je_memo.TEST_DESCRIPTIONS, je_memo.generate_je_testing_memo),
    "payroll_testing": (payroll_memo.PAYROLL_TEST_DESCRIPTIONS, payroll_memo.generate_payroll_testing_memo),
    "revenue_testing": (revenue_memo.REVENUE_TEST_DESCRIPTIONS, revenue_memo.generate_revenue_testing_memo),
    "three_way_match": (twm_memo._TEST_DESCRIPTIONS, twm_memo.generate_three_way_match_memo),
}


def _names(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


def _changed(value: Any) -> Any:
    """A value no default has, in a form the memo has to print exactly."""
    if isinstance(value, (list, tuple)):
        return [7250.0, 12750.5]
    if isinstance(value, int):
        return value + 4
    return value + 0.035 if value < 1 else value + 1.25


def _run(tool: str, texts: dict[str, str]) -> dict[str, Any]:
    """A result whose every setting the texts name differs from its default, with the run's record."""
    spec = SPECS[tool]
    default = spec.config_cls()
    fields = {name for text in texts.values() for name in _names(text)}
    config = spec.config_cls(**{f: _changed(getattr(default, f)) for f in fields})
    return {
        "composite_score": {"score": 5.0, "risk_tier": "low", "total_entries": 1, "total_flagged": 0, "flag_rate": 0.0},
        "test_results": [
            {
                "test_name": key,
                "test_key": key,
                "test_tier": "structural",
                "entries_flagged": 0,
                "total_entries": 1,
                "flag_rate": 0.0,
                "severity": "low",
                "description": "",
                "flagged_entries": [],
            }
            for key in texts
        ],
        "data_quality": {"completeness_score": 100.0},
        "methodology": build_methodology_record(spec, config, []).to_dict(),
    }


@pytest.mark.parametrize("tool", sorted(MEMOS))
def test_the_memo_prints_the_values_of_its_record(tool):
    texts, generate = MEMOS[tool]
    named = {key: text for key, text in texts.items() if _names(text)}
    assert named, "no description of this memo names a setting"
    result = _run(tool, named)
    values = run_values(tool, result)
    printed = pdf_text(generate(result))
    for key, text in named.items():
        assert squash(fill_run_values(text, values)) in printed, key
        defaults = run_values(tool, {})
        assert squash(fill_run_values(text, defaults)) not in printed, f"{key} still prints its default"


# A figure a setting decides, written as text. A fixed rule no setting changes is listed with its reason.
FIXED_FIGURES = {
    ("fixed_asset_testing", "over_depreciation"): "1%: a fixed rule",
    ("fixed_asset_testing", "depreciation_recalc"): "5% and 15%: fixed rules",
    ("payroll_testing", "PR-T3"): "the multiples are fixed; the minimum is the run's",
}


@pytest.mark.parametrize("tool", sorted(MEMOS))
def test_no_description_writes_a_setting_or_calls_it_a_default(tool):
    texts, _ = MEMOS[tool]
    for key, text in texts.items():
        assert not re.search(r"default|configur", text, re.I), (tool, key)
        if (tool, key) not in FIXED_FIGURES:
            assert not re.search(r"\$\d|\d%|\d+[- ]days?\b", text), (tool, key)


def test_a_result_without_a_record_uses_its_own_settings_then_the_defaults():
    twm = run_values("three_way_match", {"config": {"price_variance_threshold": 0.075}})
    assert (twm["price_variance_threshold"], twm["amount_tolerance"], twm["date_window_days"]) == (
        "7.5%",
        "$0.01",
        "30 days",
    )
    ap = run_values("ap_testing", {"settings_applied": {"approval_thresholds": [2500.0, 7500.0]}})
    assert ap["approval_thresholds"] == "$2,500, $7,500"
    assert ap["threshold_proximity_pct"] == "5%"


def test_values_read_exactly():
    assert setting_words(0.07, "share (0 to 1)") == "7%"
    assert setting_words(0.125, "share (0 to 1)") == "12.5%"
    assert setting_words(1, "days") == "1 day"
    assert setting_words(10000.0, "amount") == "$10,000"
    assert setting_words(Decimal("1234.5"), "amount") == "$1,234.50"
    assert setting_words(100.0, "") == "100"


def test_the_three_way_match_scope_is_not_rounded():
    result = {"summary": {}, "config": {"price_variance_threshold": 0.075, "date_window_days": 45}}
    text = pdf_text(twm_memo.generate_three_way_match_memo(result))
    assert re.search(r"PriceVarianceThreshold[.\s]*7\.5%", text)
    assert re.search(r"DateWindow[.\s]*45days", text)


def test_the_just_below_table_prints_the_limit_each_payment_was_compared_with():
    """It read a key the engine does not write and printed $10,000 for every payment."""
    config = APTestingConfig(approval_thresholds=[60000.0])
    payment = APPayment(
        vendor_name="Acme", amount=Decimal("59500"), invoice_number="1", payment_date="2026-03-03", row_number=1
    )
    results = [r for r in run_ap_test_battery([payment], config) if r.test_key == "just_below_threshold"]
    result = _run("ap_testing", {"just_below_threshold": ap_memo.AP_TEST_DESCRIPTIONS["just_below_threshold"]})
    result["test_results"] = [r.to_dict() for r in results]
    text = pdf_text(ap_memo.generate_ap_testing_memo(result))
    assert "$59,500.00$60,000.00$500.00" in text


def test_the_journal_entry_descriptions_the_memo_prints_are_not_rounded():
    entries = [
        JournalEntry(account="1000", debit=Decimal("5"), posting_date="2026-03-03", posted_by="a", row_number=i)
        for i in range(1, 4)
    ]
    config = JETestingConfig(single_user_volume_pct=0.125, frequency_anomaly_stddev=2.25)
    ran = run_test_battery(entries, config)
    descriptions = {r.test_key: r.description for r in (ran[0] if isinstance(ran, tuple) else ran)}
    assert ">12.5% of all entries" in descriptions["single_user_high_volume"]


def test_the_residual_follow_up_and_the_multi_period_summary_state_the_run():
    values = run_values("fixed_asset_testing", {"settings_applied": {"residual_max_pct": 0.2}})
    text = get_follow_up_procedure("fixed_asset_testing", "residual_value_anomalies", values=values)
    assert "exceeding 20% of cost" in text
    counts = dict.fromkeys(("material", "significant", "minor", "sign_change", "new", "closed", "dormant"), 0)
    thresholds = {"significant_variance_percent": 7.25, "significant_variance_amount": 500}
    assert "a change of 7.25% or" in _build_results_summary_text("low", 1.0, counts, thresholds)
