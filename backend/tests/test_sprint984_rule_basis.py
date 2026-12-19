"""
Sprint 984 — each finding names its rule, the threshold it ran with and its source.

The app shows the Sources & Methodology catalog's rule beside each finding
(frontend `content/rule-refs.ts`); the backend reports the thresholds the run
actually used (`shared/rule_basis.py`). These tests pin:

* every TB rule name a finding can carry exists in the catalog;
* every JE parameter reads a config field that test's code actually reads, so a
  label cannot describe a setting the test ignores;
* the values come from the run's config (a changed setting changes the text);
* the API response keeps the new fields (response models drop unknown keys).
"""

from __future__ import annotations

import inspect
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from audit.pipeline import audit_trial_balance_streaming
from audit.rules.merger import _merge_anomalies
from services.audit.je_testing import analysis as je
from shared.diagnostic_response_schemas import AbnormalBalanceResponse
from shared.rule_basis import JE_TEST_PARAMETERS, TB_RULES, money, percent, rule_ref
from shared.testing_response_schemas import JETestResultResponse

_CATALOG = Path(__file__).resolve().parents[2] / "frontend" / "src" / "content" / "methodology-sources.ts"
_FINDING_RULES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "content" / "rule-refs.ts"


def _catalog_tests(tool_key: str) -> set[str]:
    text = _CATALOG.read_text(encoding="utf-8")
    start = text.index(f"toolKey: '{tool_key}'")
    nxt = text.find("toolKey: '", start + 1)
    block = text[start : nxt if nxt != -1 else len(text)]
    return {m.replace("\\'", "'") for m in re.findall(r"^\s*test:\s*'((?:[^'\\]|\\.)*)'", block, re.MULTILINE)}


# ─── TB ─────────────────────────────────────────────────────────


def test_every_tb_rule_is_in_the_catalog():
    missing = set(TB_RULES) - _catalog_tests("trial_balance")
    assert not missing, f"TB rules not in methodology-sources.ts: {missing}"


def test_rule_ref_refuses_unknown_names():
    with pytest.raises(ValueError):
        rule_ref("Made-up rule")


def _tb_csv() -> bytes:
    return (
        "Account Name,Account Type,Debit,Credit\n"
        "Cash,Asset,50000,\n"
        "Accounts Receivable,Asset,,7500\n"  # credit-balance asset
        "Suspense Account,Asset,12000,\n"
        "Revenue,Revenue,,54500\n"
    ).encode("utf-8")


def test_tb_findings_carry_their_rules_and_the_run_materiality():
    result = audit_trial_balance_streaming(_tb_csv(), "tb.csv", materiality_threshold=5000)
    by_account = {ab["account"]: ab for ab in result["abnormal_balances"]}

    ar = by_account["Accounts Receivable"]
    names = [r["rule"] for r in ar["rules"]]
    assert "Abnormal balance direction" in names
    direction = next(r for r in ar["rules"] if r["rule"] == "Abnormal balance direction")
    assert {"label": "Materiality threshold (this run)", "value": "$5,000"} in direction["parameters"]

    suspense = by_account["Suspense Account"]
    rule = next(r for r in suspense["rules"] if r["rule"] == "Suspense and clearing accounts")
    labels = {p["label"]: p["value"] for p in rule["parameters"]}
    assert labels["Keyword confidence needed"] == "0.60"
    assert labels["Materiality threshold (this run)"] == "$5,000"

    # Every rule on every row is a catalog rule, and the response model keeps them.
    for ab in result["abnormal_balances"]:
        assert ab.get("rules"), f"{ab['account']} names no rule"
        assert {r["rule"] for r in ab["rules"]} <= set(TB_RULES)
        validated = AbnormalBalanceResponse.model_validate(ab).model_dump()
        assert validated["rules"] == ab["rules"]


def test_merged_row_keeps_every_rule():
    base = {
        "account": "Clearing",
        "severity": "low",
        "rules": [rule_ref("Abnormal balance direction")],
    }
    suspense = {
        "account": "Clearing",
        "severity": "medium",
        "rules": [rule_ref("Suspense and clearing accounts")],
    }
    merged = _merge_anomalies([base], [suspense], [], [])
    assert [r["rule"] for r in merged[0]["rules"]] == [
        "Abnormal balance direction",
        "Suspense and clearing accounts",
    ]


def test_out_of_balance_row_names_its_rule():
    csv = b"Account Name,Debit,Credit\nCash,1000,\nRevenue,,900\n"
    result = audit_trial_balance_streaming(csv, "tb.csv")
    oob = next(ab for ab in result["abnormal_balances"] if ab["anomaly_type"] == "tb_out_of_balance")
    assert oob["rules"] == [
        {"rule": "Trial balance in balance", "parameters": [{"label": "Tolerance", "value": "$0.01"}]}
    ]


# ─── JE ─────────────────────────────────────────────────────────


def _je_functions() -> dict[str, str]:
    """test_key -> source of the function that emits it, plus helpers it calls."""
    module_funcs = {n: f for n, f in inspect.getmembers(je, inspect.isfunction) if f.__module__ == je.__name__}
    out: dict[str, str] = {}
    for name, fn in module_funcs.items():
        if not name.startswith("test_"):
            continue
        src = inspect.getsource(fn)
        keys = set(re.findall(r'test_key="(\w+)"', src))
        helpers = [inspect.getsource(module_funcs[h]) for h in module_funcs if h != name and f"{h}(" in src]
        for key in keys:
            out[key] = "\n".join([src, *helpers])
    return out


def test_je_parameter_table_covers_every_test():
    assert set(JE_TEST_PARAMETERS) == set(_je_functions())


def test_je_parameters_read_fields_the_test_reads():
    sources = _je_functions()
    for test_key, params in JE_TEST_PARAMETERS.items():
        used = set(re.findall(r"config\.(\w+)", sources[test_key]))
        for p in params:
            unread = set(p.attrs) - used
            assert not unread, f"{test_key} / {p.label!r}: the test does not read {unread}"


def _entries() -> list[je.JournalEntry]:
    start = date.today() - timedelta(days=60)
    rows = []
    for i in range(12):
        d = start + timedelta(days=i * 3)
        rows.append({"Date": d.isoformat(), "Account": "Cash", "Debit": 1000 + i, "Credit": 0, "Entry ID": f"E{i}"})
        rows.append({"Date": d.isoformat(), "Account": "Revenue", "Debit": 0, "Credit": 1000 + i, "Entry ID": f"E{i}"})
    detection = je.detect_gl_columns(list(rows[0].keys()))
    return je.parse_gl_entries(rows, detection)


def test_je_results_carry_the_runs_own_thresholds():
    config = je.JETestingConfig(round_amount_threshold=25000.0, weekend_large_amount_threshold=20000.0)
    results, _ = je.run_test_battery(_entries(), config)
    by_key = {tr.test_key: tr for tr in results}

    assert {"label": "Smallest amount checked", "value": "$25,000"} in by_key["round_amounts"].parameters
    assert by_key["weekend_postings"].parameters == [
        {"label": "Severity by amount", "value": "HIGH at $20,000, MEDIUM at $4,000"}
    ]
    assert by_key["unbalanced_entries"].parameters == [{"label": "Tolerance", "value": "$0.01"}]
    assert by_key["missing_fields"].parameters == []

    payload = by_key["round_amounts"].to_dict()
    assert JETestResultResponse.model_validate(payload).model_dump()["parameters"] == payload["parameters"]


def test_je_default_parameters_match_the_catalog_defaults():
    """The defaults the app reports are the ones the catalog prose states."""
    results, _ = je.run_test_battery(_entries(), je.JETestingConfig())
    by_key = {tr.test_key: {p["label"]: p["value"] for p in tr.parameters} for tr in results}
    assert by_key["single_user_high_volume"]["Share of lines flagged"] == "more than 25%"
    assert by_key["benford_law"]["Amounts needed"] == "300"
    assert by_key["after_hours_postings"]["Business hours"] == "06:00\u201318:00"
    assert by_key["just_below_threshold"]["Approval limits"] == "$5,000, $10,000, $25,000, $50,000, $100,000"
    assert by_key["month_end_clustering"]["Points above the typical month"] == "5"


def test_formatting():
    assert money(10000.0) == "$10,000"
    assert money(0.01) == "$0.01"
    assert percent(0.25) == "25%"
    assert percent(0.025) == "2.5%"


# ─── Frontend map ───────────────────────────────────────────────


def test_finding_rules_map_names_catalog_tests():
    """Every catalog name in rule-refs.ts exists for its tool."""
    text = _FINDING_RULES.read_text(encoding="utf-8")
    body = text[text.index("TEST_RULE_REFS") : text.index("export function methodologyRule")]
    tool = None
    checked = 0
    for line in body.splitlines():
        m = re.match(r"^  (\w+): \{$", line)
        if m:
            tool = m.group(1)
            continue
        if tool is None:
            continue
        for name in re.findall(r"'((?:[^'\\]|\\.)*)'", line.split(":", 1)[1] if ":" in line else line):
            name = name.replace("\\'", "'")
            assert name in _catalog_tests(tool), f"{tool}: {name!r} not in methodology-sources.ts"
            checked += 1
    assert checked >= 97
