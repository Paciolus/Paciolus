"""Sprint 1091 onward (pre-launch order 22): the methodology record of every tool.

``test_sprint1088_methodology_record.py`` holds the record's own rules, with journal entry testing
as the example. This file holds each tool's declaration to its engine, and each tool's outputs to
the record its analysis returned.
"""

from __future__ import annotations

import csv
import dataclasses
import inspect
import io
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

import standards_registry
from shared import methodology_record as mr
from shared.methodology_specs import SPECS
from tests.helpers.methodology_outputs import APPENDIX, assert_csv_prints, assert_pdf_prints, pdf_text
from tests.test_sprint1015_round_listing import ROUTES as ROUND_ROUTES
from tools_registry import TOOLS

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend" / "src"

# Standards tools_registry lists for a tool that its workpapers do not cite, with the reason they
# are left out of the record. The record adds no citation.
NOT_CITED: dict[str, set[str]] = {
    "trial_balance": {"ISA 315"},  # the diagnostic outputs do not cite it
    "ar_aging": {"AS 2310"},  # confirmations: no test, memo or CSV of the tool cites it
}


def _source(spec: mr.MethodologySpec) -> str:
    return "\n".join((BACKEND / p).read_text(encoding="utf-8") for p in spec.logic_sources)


# ─────────────────────────── Declarations ───────────────────────────


@pytest.mark.parametrize("tool", sorted(SPECS))
def test_every_config_field_is_declared_or_excluded_with_a_reason(tool):
    spec = SPECS[tool]
    fields = {f.name for f in dataclasses.fields(spec.config_cls)}
    declared = [s.field for s in spec.settings]
    assert len(declared) == len(set(declared))
    assert set(declared) | set(spec.excluded_fields) == fields
    assert not set(declared) & set(spec.excluded_fields)
    assert all(spec.excluded_fields.values())
    source = _source(spec)
    for name in declared:
        read = rf"\b{name}\b" if name in spec.run_inputs else rf"\.{name}\b"
        assert re.search(read, source), f"{tool}: no logic source reads {name}"
    assert spec.run_inputs <= set(declared)


@pytest.mark.parametrize("tool", sorted(SPECS))
def test_the_declaration_is_well_formed(tool):
    spec = SPECS[tool]
    record = mr.build_methodology_record(spec, spec.config_cls(), []).to_dict()
    keys = [p["key"] for p in record["parameters"]]
    assert len(keys) == len(set(keys))
    for p in record["parameters"]:
        known = p["test_key"] in spec.groups or mr.group_name(record, p["test_key"]) != p["test_key"]
        assert known, f"{p['key']}: unknown group {p['test_key']}"
        assert p["source"] == "default" and p["value"] == p["default"]
        assert len(mr.value_text(p["value"])) <= 2000 and len(p["name"]) <= 200
    registered = next(t for t in TOOLS if t.slug == tool)
    assert set(registered.standards) - NOT_CITED.get(tool, set()) <= set(spec.standards)
    for code, got in zip(spec.standards, record["standards"], strict=True):
        s = standards_registry.get(code)
        assert (got["title"], got["edition"], got["applicability"]) == (s.title, s.edition, s.revision_note)
    assert set(spec.enabled_by.values()) <= {s.field for s in spec.settings}


def test_version_prefixes_are_unique():
    assert len({s.prefix for s in SPECS.values()}) == len(SPECS)


def _other(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if value is None or isinstance(value, str):
        return f"{value}x"
    if isinstance(value, (list, tuple, set, frozenset)):
        return ("changed",)
    return value + 1


@pytest.mark.parametrize("tool", sorted(SPECS))
def test_the_version_follows_every_default_and_fixed_rule(tool):
    spec = SPECS[tool]
    version = mr.methodology_version(spec)
    assert mr.methodology_version(spec) == version
    default = spec.config_cls()
    for s in spec.settings:
        changed = dataclasses.replace(default)
        object.__setattr__(changed, s.field, _other(getattr(default, s.field)))
        assert mr.methodology_version(dataclasses.replace(spec, config_cls=lambda c=changed: c)) != version, s.field
    for i, r in enumerate(spec.fixed_rules):
        rules = list(spec.fixed_rules)
        rules[i] = dataclasses.replace(r, read=lambda v=r.read(): _other(mr._frozen_value(v)))
        assert mr.methodology_version(dataclasses.replace(spec, fixed_rules=tuple(rules))) != version, r.key


@pytest.mark.parametrize("tool", sorted(SPECS))
def test_a_withheld_list_is_never_in_the_record(tool):
    """Owner 2026-12-26: a workpaper must not tell a tested party which words or patterns to avoid."""
    spec = SPECS[tool]
    record = mr.build_methodology_record(spec, spec.config_cls(), []).to_dict()
    text = json.dumps(record["parameters"]).lower()
    lists = {r.key: r.read().split("; ") for r in spec.fixed_rules if r.shown}
    lists |= {s.field: getattr(spec.config_cls(), s.field) for s in spec.settings if s.withheld_as}
    for key, items in lists.items():
        p = next(p for p in record["parameters"] if p["key"] == key)
        assert p["value"].startswith(f"{len(items)} ")
        assert p["value"].endswith(f"the list is fixed by methodology version {record['methodology_version']}")
        if (tool, key) in EVERYDAY_NAMES:
            assert "; ".join(items).lower() not in text
            continue
        assert not [i for i in items if re.search(rf"\b{re.escape(i.lower())}\b", text)]


def test_a_list_of_trigger_words_in_an_engine_is_declared_withheld():
    """A new keyword or pattern list in an engine with a spec has to be withheld, not printed or missed."""
    withheld = {(tool, r.key) for tool, spec in SPECS.items() for r in spec.fixed_rules if r.shown}
    withheld |= {(tool, s.field) for tool, spec in SPECS.items() for s in spec.settings if s.withheld_as}
    assert withheld == {(t, k) for t, k in WITHHELD if t in SPECS}


WITHHELD = {
    ("journal_entry_testing", "keywords"),
    ("ap_testing", "keywords"),
    ("payroll_testing", "executive_titles"),
    ("ar_aging", "account_names"),
    ("ar_aging", "account_exclusions"),
    ("bank_reconciliation", "nsf_words"),
    ("bank_reconciliation", "entry_phrases"),
    ("fixed_asset_testing", "lease_words"),
    ("multi_period", "selling_words"),
    ("multi_period", "other_income_words"),
    ("sod_checker", "permissions"),
    ("intercompany_elimination", "phrases"),
    ("intercompany_elimination", "not_entities"),
    ("revenue_testing", "contra_keywords"),
    ("revenue_testing", "manual_entry_types"),
    ("revenue_testing", "over_time_methods"),
    ("trial_balance", "classifier_words"),
    ("trial_balance", "contra_words"),
    ("trial_balance", "suspense_words"),
    ("trial_balance", "suspense_shapes"),
    ("trial_balance", "rounding_names"),
    ("trial_balance", "related_party_words"),
    ("trial_balance", "related_party_patterns"),
    ("trial_balance", "related_party_exclusions"),
    ("trial_balance", "intercompany_words"),
    ("trial_balance", "equity_words"),
    ("trial_balance", "expense_words"),
    ("trial_balance", "accrual_words"),
    ("trial_balance", "lease_words"),
    ("trial_balance", "cutoff_words"),
    ("trial_balance", "lead_sheet_words"),
}

# Lists of everyday account names ("inventory", "interest"), some of which the record also uses as the
# name of a ratio, test or accrual type. The list itself must still not be printed.
EVERYDAY_NAMES = {
    ("trial_balance", key)
    for key in (
        "contra_words",
        "related_party_exclusions",
        "rounding_names",
        "expense_words",
        "accrual_words",
        "lease_words",
    )
}


# ─────────────────────────── Outputs ───────────────────────────


async def _post(path: str, **kwargs: Any) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(path, **kwargs)
    assert response.status_code == 200, response.text[:600]
    return response


def _csv_bytes(columns: list[str], rows: list[Any]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows([[r[c] for c in columns] if isinstance(r, dict) else r for r in rows])
    return out.getvalue().encode()


@dataclasses.dataclass
class Case:
    """One tool's analysis and exports as its page calls them."""

    analyse: Callable[[], Any]  # -> awaitable of the analysis result
    pdf: str = ""
    csv: str = ""
    page: str = ""  # the frontend file that sends the record back
    # The CSV route runs the engine again on posted inputs: ``csv_body`` builds them, and the file
    # always has a record (the page's, or its own when the page's no longer describes the run).
    csv_body: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _round_case(key: str, page: str) -> Case:
    path, columns, rows_fn, memo, csv_route = ROUND_ROUTES[key]

    async def analyse() -> dict[str, Any]:
        files = {"file": ("data.csv", _csv_bytes(columns, rows_fn(30)), "text/csv")}
        return (await _post(path, files=files)).json()

    return Case(analyse, memo, csv_route, page)


def _file_case(path: str, columns: list[str], rows: list[Any], pdf: str, csv_route: str, page: str) -> Case:
    async def analyse() -> dict[str, Any]:
        return (await _post(path, files={"file": ("data.csv", _csv_bytes(columns, rows), "text/csv")})).json()

    return Case(analyse, pdf, csv_route, page)


async def _ar_aging() -> dict[str, Any]:
    trial_balance = [
        ["Accounts Receivable", 100000],
        ["Allowance for Doubtful Accounts", -2000],
        ["Sales Revenue", -500000],
    ]
    invoices = [[f"Customer {i % 4}", f"INV-{i}", "2025-10-01", 4000 + i] for i in range(20)]
    files = {
        "tb_file": ("tb.csv", _csv_bytes(["Account Name", "Balance"], trial_balance), "text/csv"),
        "subledger_file": (
            "sl.csv",
            _csv_bytes(["Customer Name", "Invoice Number", "Due Date", "Amount"], invoices),
            "text/csv",
        ),
    }
    return (await _post("/audit/ar-aging", files=files, data={"as_of_date": "2025-12-31"})).json()


async def _three_way_match() -> dict[str, Any]:
    orders = [[f"PO-{i}", "Acme", 10, 5, 50, "2025-03-01"] for i in range(6)]
    invoices = [[f"INV-{i}", f"PO-{i}", "Acme", 10, 5, 80 if i == 2 else 50, "2025-03-05"] for i in range(5)]
    receipts = [[f"GRN-{i}", f"PO-{i}", "Acme", 10, "2025-03-04"] for i in range(5)]
    files = {
        "po_file": (
            "po.csv",
            _csv_bytes(["PO Number", "Vendor", "Quantity", "Unit Price", "Total Amount", "Order Date"], orders),
            "text/csv",
        ),
        "invoice_file": (
            "inv.csv",
            _csv_bytes(
                ["Invoice Number", "PO Number", "Vendor", "Quantity", "Unit Price", "Total Amount", "Invoice Date"],
                invoices,
            ),
            "text/csv",
        ),
        "receipt_file": (
            "rec.csv",
            _csv_bytes(["Receipt Number", "PO Number", "Vendor", "Quantity Received", "Receipt Date"], receipts),
            "text/csv",
        ),
    }
    return (await _post("/audit/three-way-match", files=files, data={"price_variance_threshold": "0.08"})).json()


async def _bank_reconciliation() -> dict[str, Any]:
    columns = ["Date", "Description", "Amount"]
    bank = [[f"2025-12-{i + 1:02d}", f"Payment {i}", -(100 + i)] for i in range(20)]
    ledger = bank[:15] + [["2025-08-01", "Check 77", -900], ["2025-12-30", "Receipt 9", 60000]]
    files = {
        "bank_file": ("bank.csv", _csv_bytes(columns, bank), "text/csv"),
        "ledger_file": ("ledger.csv", _csv_bytes(columns, ledger), "text/csv"),
    }
    result = (await _post("/audit/bank-reconciliation", files=files, data={"materiality": "60000"})).json()
    return {**result, "matches": result["summary"]["matches"]}


_MULTI_PERIOD_INPUT = {
    "prior_accounts": [
        {"account": "Cash", "debit": 5000, "credit": 0, "type": "asset"},
        {"account": "Sales", "debit": 0, "credit": 90000, "type": "revenue"},
    ],
    "current_accounts": [
        {"account": "Cash", "debit": 25000, "credit": 0, "type": "asset"},
        {"account": "Sales", "debit": 0, "credit": 120000, "type": "revenue"},
    ],
    "budget_accounts": [{"account": "Sales", "debit": 0, "credit": 100000, "type": "revenue"}],
    "materiality_threshold": 20000,
}


async def _multi_period() -> dict[str, Any]:
    return (await _post("/audit/compare-three-way", json=_MULTI_PERIOD_INPUT)).json()


async def _sample_design() -> dict[str, Any]:
    rows = [[f"INV-{i}", f"Customer {i}", 1000 + 37 * i] for i in range(60)]
    files = {"file": ("population.csv", _csv_bytes(["Item ID", "Description", "Amount"], rows), "text/csv")}
    data = {"tolerable_misstatement": "20000", "expected_misstatement": "1000", "stratification_threshold": "3000"}
    return (await _post("/audit/sampling/design", files=files, data=data)).json()


async def _sample_evaluation(design: dict[str, Any]) -> dict[str, Any]:
    rows = [
        [s["item_id"], s["recorded_amount"], float(s["recorded_amount"]) - (100 if i == 0 else 0)]
        for i, s in enumerate(design["selected_items"])
    ]
    columns = ["Item ID", "Recorded Amount", "Audited Amount"]
    data = {
        "tolerable_misstatement": "20000",
        "expected_misstatement": "1000",
        "population_value": str(design["population_value"]),
        "sample_size": str(design["actual_sample_size"]),
        "sampling_interval": str(design["sampling_interval"]),
    }
    files = {"file": ("sample.csv", _csv_bytes(columns, rows), "text/csv")}
    return (await _post("/audit/sampling/evaluate", files=files, data=data)).json()


def _json_case(path: str, export: str, body: dict[str, Any]) -> Case:
    """A tool that takes JSON: its page sends the inputs again for the CSV (createJsonAnalysisHook)."""

    async def analyse() -> dict[str, Any]:
        return (await _post(path, json=body)).json()

    return Case(analyse, csv=export, page="hooks/createJsonAnalysisHook.ts", csv_body=lambda _result: body)


async def _trial_balance() -> dict[str, Any]:
    from tests.helpers.methodology_outputs import TRIAL_BALANCE_ROWS

    files = {"file": ("tb.csv", _csv_bytes(["Account", "Debit", "Credit"], TRIAL_BALANCE_ROWS), "text/csv")}
    data = {"materiality_threshold": "750", "force_resubmit": "true"}
    return (await _post("/audit/trial-balance", files=files, data=data)).json()


CASES: dict[str, Case] = {
    # The page sends the whole analysis result to the PDF; every other output: test_sprint1107_*.
    "trial_balance": Case(_trial_balance, "/export/pdf", "/export/csv/trial-balance"),
    "journal_entry_testing": _round_case("je", "app/tools/journal-entry-testing/page.tsx"),
    "ap_testing": _round_case("ap", "app/tools/ap-testing/page.tsx"),
    "payroll_testing": _round_case("payroll", "app/tools/payroll-testing/page.tsx"),
    "revenue_testing": _round_case("revenue", "app/tools/revenue-testing/page.tsx"),
    "ar_aging": Case(_ar_aging, "/export/ar-aging-memo", "/export/csv/ar-aging", "app/tools/ar-aging/page.tsx"),
    "fixed_asset_testing": _file_case(
        "/audit/fixed-assets",
        ["Asset ID", "Description", "Cost", "Accumulated Depreciation", "Useful Life", "Acquisition Date"],
        [[f"FA-{i}", f"Machine {i}", 5000 + i, 6000 if i == 3 else 1000, 10, "2021-03-01"] for i in range(20)],
        "/export/fixed-asset-memo",
        "/export/csv/fixed-assets",
        "app/tools/fixed-assets/page.tsx",
    ),
    "inventory_testing": _file_case(
        "/audit/inventory-testing",
        ["Item ID", "Description", "Quantity", "Unit Cost", "Extended Value"],
        [[f"SKU-{i}", f"Part {i}", 10, 20 + i, 10 * (20 + i) + (5000 if i == 3 else 0)] for i in range(20)],
        "/export/inventory-memo",
        "/export/csv/inventory",
        "app/tools/inventory-testing/page.tsx",
    ),
    "bank_reconciliation": Case(
        _bank_reconciliation, "/export/bank-rec-memo", "/export/csv/bank-rec", "types/bankRec.ts"
    ),
    "multi_period": Case(
        _multi_period,
        "/export/multi-period-memo",
        "/export/csv/movements",
        "hooks/useMultiPeriodMemoExport.ts",
        csv_body=lambda _result: _MULTI_PERIOD_INPUT,
    ),
    "statistical_sampling": Case(
        _sample_design,
        "/export/sampling-design-memo",
        "/export/csv/sampling-selection",
        "app/tools/statistical-sampling/page.tsx",
    ),
    "sod_checker": _json_case(
        "/audit/sod/analyze",
        "/audit/sod/analyze.csv",
        {
            "user_assignments": [{"user_id": "u1", "user_name": "A. Clerk", "role_codes": ["AP"]}],
            "role_permissions": [{"role_code": "AP", "permissions": ["ap_invoice_create", "ap_payment_release"]}],
            "extra_rules": [{"code": "X-1", "title": "Custom", "severity": "low", "permissions_required": ["x"]}],
        },
    ),
    "intercompany_elimination": _json_case(
        "/audit/intercompany-elimination",
        "/audit/intercompany-elimination/export.csv",
        {
            "tolerance": "5.00",
            "entities": [
                {
                    "entity_id": "P",
                    "entity_name": "Parent",
                    "accounts": [{"account": "Due from Sub", "debit": "500"}, {"account": "Cash", "debit": "100"}],
                },
                {
                    "entity_id": "S",
                    "entity_name": "Sub",
                    "accounts": [{"account": "Due to Parent", "credit": "497"}],
                },
            ],
        },
    ),
    "w2_reconciliation": _json_case(
        "/audit/w2-reconciliation",
        "/audit/w2-reconciliation/export.csv",
        {
            "tax_year": 2026,
            "employees": [{"employee_id": "E1", "employee_name": "A. Clerk", "ss_wages": "50000"}],
            "statutory_limits": {"hsa_self_only_limit": "4000"},
        },
    ),
    "form_1099": _json_case(
        "/audit/form-1099",
        "/audit/form-1099/export.csv",
        {
            "tax_year": 2026,
            "vendors": [{"vendor_id": "V1", "vendor_name": "Payee", "tin": "12-3456789", "entity_type": "llc"}],
            "payments": [{"vendor_id": "V1", "amount": "2500.00"}],
        },
    ),
    "book_to_tax": _json_case(
        "/audit/book-to-tax",
        "/audit/book-to-tax/export.csv",
        {
            "tax_year": 2026,
            "book_pretax_income": "100000",
            "total_assets": "500000",
            "federal_tax_rate": "0.21",
            "state_tax_rate": "0.05",
            "adjustments": [{"label": "Fines", "amount": "1000", "difference_type": "permanent", "direction": "add"}],
        },
    ),
    "cash_flow_projector": _json_case(
        "/audit/cash-flow-projector",
        "/audit/cash-flow-projector/export.csv",
        {
            "opening_balance": "50000",
            "start_date": "2026-01-01",
            "ar_aging": {"current": "20000", "days_1_30": "5000"},
            "ap_aging": {"current": "10000"},
            "min_safe_cash": "10000",
        },
    ),
    # The page sends the whole analysis result to both exports.
    "three_way_match": Case(_three_way_match, "/export/three-way-match-memo", "/export/csv/three-way-match"),
}


def test_every_tool_with_a_record_has_an_output_case():
    assert set(CASES) == set(SPECS)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool", sorted(CASES))
async def test_every_output_prints_the_record_the_analysis_returned(tool):
    from shared.export_compact import build_export_specs, compact_request

    case = CASES[tool]
    result = await case.analyse()
    record = result["methodology"]
    assert record["tool"] == tool
    assert record["methodology_version"] == mr.methodology_version(SPECS[tool])
    assert len(record["parameters"]) == len(SPECS[tool].settings) + len(SPECS[tool].fixed_rules)
    body = {**{k: v for k, v in result.items() if k != "sampling_result"}, "filename": "data"}
    specs = build_export_specs()
    for route in filter(None, (case.pdf, case.csv)):
        if route == case.csv and case.csv_body:
            continue
        sent = [body] + ([compact_request(body, specs[route])] if route in specs else [])
        for payload in sent:
            content = (await _post(route, json=payload)).content
            if route == case.pdf:
                assert_pdf_prints(record, content)
            else:
                assert_csv_prints(record, content)
        without = {k: v for k, v in body.items() if k != "methodology"}
        content = (await _post(route, json=without)).content
        assert b"METHODOLOGY" not in content


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool", sorted(t for t, c in CASES.items() if c.csv_body))
async def test_a_csv_that_runs_the_engine_again_prints_the_record_that_describes_it(tool):
    case = CASES[tool]
    result = await case.analyse()
    record = result["methodology"]
    body = case.csv_body(result)
    assert_csv_prints(record, (await _post(case.csv, json={**body, "methodology": record})).content)

    # The page's record says something this run did not apply: the file prints its own run's record.
    stale = {**record, "run_at_utc": "2020-01-01T00:00:00Z", "methodology_version": "XX-r1-00000000"}
    printed = (await _post(case.csv, json={**body, "methodology": stale})).content.decode("utf-8-sig")
    assert record["methodology_version"] in printed
    assert "XX-r1-00000000" not in printed and "2020-01-01" not in printed
    # So does a request without a record.
    printed = (await _post(case.csv, json=body)).content.decode("utf-8-sig")
    assert record["methodology_version"] in printed


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_the_sampling_evaluation_memo_prints_the_record_of_each_step():
    design = await _sample_design()
    evaluation = await _sample_evaluation(design)
    status = {t["key"]: t["status"] for t in evaluation["methodology"]["tests"]}
    assert status == {"sample_design": "skipped", "sample_evaluation": "ran"}
    values = {p["key"]: p["value"] for p in evaluation["methodology"]["parameters"]}
    assert values["sampling_interval"] == float(design["sampling_interval"])
    assert values["sample_size"] == design["actual_sample_size"]
    memo = "/export/sampling-evaluation-memo"
    pdf = (await _post(memo, json=evaluation)).content
    assert pdf_text(pdf).count(APPENDIX) == 1
    assert_pdf_prints(evaluation["methodology"], pdf)
    both = (await _post(memo, json={**evaluation, "design_result": design})).content
    text = pdf_text(both)
    assert text.count(APPENDIX) == 2
    assert_pdf_prints(evaluation["methodology"], both)
    assert design["methodology"]["run_at_utc"] in text and "Everyitemselectedfrom3,000amountUser-set" in text


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_a_tax_years_own_figures_are_its_defaults():
    """A 2026 run at the 2026 figures is at its defaults, whatever year the engine tabulated first."""
    record = (await CASES["w2_reconciliation"].analyse())["methodology"]
    p = {q["key"]: q for q in record["parameters"]}
    assert {k for k, q in p.items() if q["source"] == "user_set"} == {"tax_year", "hsa_self_only_limit"}
    from w2_reconciliation_engine import STATUTORY_LIMITS_BY_YEAR as by_year

    assert p["ss_wage_base"]["value"] == float(by_year[2026].ss_wage_base) != float(by_year[2025].ss_wage_base)
    assert p["hsa_self_only_limit"]["value"] == 4000
    assert p["hsa_self_only_limit"]["default"] == float(by_year[2026].hsa_self_only)


@pytest.mark.parametrize("tool", ["form_1099", "w2_reconciliation"])
def test_the_version_follows_every_tax_years_figures(tool):
    spec = SPECS[tool]
    years = spec.pinned()
    assert set(years) == {"2025", "2026"} and all(years.values())
    for year in years:
        changed = {**years, year: "changed"}
        assert mr.methodology_version(dataclasses.replace(spec, pinned=lambda c=changed: c)) != mr.methodology_version(
            spec
        )


@pytest.mark.parametrize("tool", sorted(CASES))
def test_the_page_sends_the_record_back(tool):
    if CASES[tool].page:
        text = (FRONTEND / CASES[tool].page).read_text(encoding="utf-8")
        assert re.search(r"methodology: \w+(\??\.\w+)*\??\.methodology \?\? null", text)


# ─────────────────────────── Memo wording ───────────────────────────

# Memo generators whose introduction, reference line and applicability note come from the registry.
REGISTRY_MEMOS = {
    "ap_testing": "ap_testing_memo_generator",
    "payroll_testing": "payroll_testing_memo_generator",
    "revenue_testing": "revenue_testing_memo_generator",
    "ar_aging": "ar_aging_memo_generator",
    "fixed_asset_testing": "fixed_asset_testing_memo_generator",
    "inventory_testing": "inventory_testing_memo_generator",
}


@pytest.mark.parametrize("tool", sorted(REGISTRY_MEMOS))
def test_the_memo_configuration_names_standards_through_the_registry(tool):
    module = __import__(REGISTRY_MEMOS[tool])
    source = inspect.getsource(module)
    block = source[source.index("_CONFIG = TestingMemoConfig(") :]
    block = block[: block.index("\n)\n")]
    assert not re.search(r"(?<!\(')(?<!\(\")\b(?:ISA|AS) \d{3,4}\b(?!['\"]\))", block.replace("', '", "') ('"))
