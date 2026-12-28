"""Sprint 1107 (pre-launch order 22): the trial balance record in every output built from the analysis."""

from __future__ import annotations

import io
from typing import Any

import pytest
from openpyxl import Workbook, load_workbook

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming
from shared import methodology_record as mr
from shared.methodology_specs import SPECS
from shared.methodology_trial_balance import COMBINED_SHEETS
from tests.helpers.methodology_outputs import (
    TRIAL_BALANCE_ROWS,
    assert_csv_prints,
    assert_pdf_prints,
    assert_workbook_prints,
    pdf_text,
)
from tests.test_methodology_rollout import FRONTEND, _csv_bytes, _post, _trial_balance

COLUMNS = ["Account", "Debit", "Credit"]


def _run(rows: list[Any] = TRIAL_BALANCE_ROWS, **kwargs: Any) -> dict[str, Any]:
    return audit_trial_balance_streaming(_csv_bytes(COLUMNS, rows), "tb.csv", **kwargs)


def _parameters(record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["key"]: p for p in record["parameters"]}


def _tests(record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {t["key"]: t for t in record["tests"]}


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_pdf_csv_and_workbook_of_one_analysis_print_identical_values():
    result = await _trial_balance()
    record = result["methodology"]
    body = {**result, "filename": "tb"}
    pdf = (await _post("/export/pdf", json=body)).content
    assert_pdf_prints(record, pdf)
    text = pdf_text(pdf)
    assert "attheendofthisreport" in text and "attheendofthismemo" not in text
    assert_workbook_prints(record, (await _post("/export/excel", json=body)).content)
    for route in ("/export/csv/trial-balance", "/export/csv/anomalies"):
        assert_csv_prints(record, (await _post(route, json=body)).content)

    statements = {"lead_sheet_grouping": result["lead_sheet_grouping"], "methodology": record}
    assert_pdf_prints(record, (await _post("/export/financial-statements?format=pdf", json=statements)).content)
    assert_workbook_prints(record, (await _post("/export/financial-statements?format=excel", json=statements)).content)

    sections = {
        "population_profile": ("population-profile-memo", "population-profile"),
        "expense_category_analytics": ("expense-category-memo", "expense-category-analytics"),
        "accrual_completeness": ("accrual-completeness-memo", "accrual-completeness"),
    }
    for source, (memo, table) in sections.items():
        sent = {**result[source], "methodology": record, "filename": "tb"}
        assert_pdf_prints(record, (await _post(f"/export/{memo}", json=sent)).content)
        assert_csv_prints(record, (await _post(f"/export/csv/{table}", json=sent)).content)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_a_request_without_a_record_prints_none():
    result = await _trial_balance()
    body = {k: v for k, v in result.items() if k != "methodology"} | {"filename": "tb"}
    text = pdf_text((await _post("/export/pdf", json=body)).content)
    assert "MethodologyRecord" not in text and "MethodologyVersion" not in text
    assert "Methodology" not in load_workbook(io.BytesIO((await _post("/export/excel", json=body)).content)).sheetnames


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_a_changed_threshold_is_user_set_and_the_rest_default():
    record = (await _trial_balance())["methodology"]
    p = _parameters(record)
    assert {k for k, q in p.items() if q["source"] == "user_set"} == {"materiality_threshold", "materiality_origin"}
    assert (p["materiality_threshold"]["value"], p["materiality_threshold"]["default"]) == (750, 500)
    assert p["materiality_origin"]["value"] == "Entered for this run"
    assert p["materiality_origin"]["default"] == "Paciolus default"


def test_the_page_default_and_no_threshold_are_both_defaults():
    for kwargs in ({}, {"materiality_threshold": 500.0, "materiality_origin": "software_default"}):
        record = _run(**kwargs)["methodology"]
        assert {q["source"] for q in record["parameters"]} == {"default"}
        assert record["methodology_version"] == mr.methodology_version(SPECS["trial_balance"])


def test_overrides_and_mapping_are_user_set():
    p = _parameters(
        _run(
            account_type_overrides={"1200 Suspense": "asset"},
            column_mapping={"account_column": "Account", "debit_column": "Debit", "credit_column": "Credit"},
        )["methodology"]
    )
    assert (p["account_type_overrides"]["value"], p["account_type_overrides"]["source"]) == (1, "user_set")
    assert (p["column_mapping"]["value"], p["column_mapping"]["source"]) == ("Set by the user", "user_set")


def test_steps_that_need_a_prior_period_are_unavailable():
    tests = _tests(_run()["methodology"])
    unavailable = {k for k, t in tests.items() if t["status"] == "unavailable"}
    assert unavailable == {
        "expense_change",
        "accrual_run_rate",
        "lease_trend",
        "cutoff_prior",
        "gc_revenue_decline",
        "gc_cash_flow",
        "gc_covenants",
    }
    assert all(tests[k]["reason"].startswith("Requires ") for k in unavailable)


def test_a_small_population_skips_benford_with_its_reason():
    rows = [["1000 Cash", 100, 0], ["4000 Sales Revenue", 0, 100]]
    result = _run(rows)
    test = _tests(result["methodology"])["benford"]
    assert test["status"] == "skipped"
    assert test["reason"] == result["population_profile"]["benford_analysis"]["precheck_message"]
    assert "minimum 10 required" in test["reason"]


def test_going_concern_withheld_for_unclassified_balances_is_skipped():
    result = _run([["Zzyzx", 5000, 0], ["4000 Sales Revenue", 0, 5000]], materiality_threshold=100.0)
    assert result["going_concern"]["evaluated"] is False
    tests = _tests(result["methodology"])
    for key in ("gc_net_liability", "gc_working_capital", "gc_net_loss", "gc_leverage"):
        assert tests[key]["status"] == "skipped" and "Unclassified balances" in tests[key]["reason"]


def test_a_combined_analysis_says_which_steps_did_not_run():
    book = Workbook()
    book.active.title = "One"
    for name, rows in (("One", TRIAL_BALANCE_ROWS[:7]), ("Two", TRIAL_BALANCE_ROWS[7:])):
        sheet = book["One"] if name == "One" else book.create_sheet(name)
        for row in [COLUMNS, *rows]:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    result = audit_trial_balance_multi_sheet(out.getvalue(), "tb.xlsx", ["One", "Two"])
    tests = _tests(result["methodology"])
    skipped = {k for k, t in tests.items() if t["reason"] == COMBINED_SHEETS}
    # Exactly the sections the combined result does not have.
    absent = {
        "expense_categories": "expense_category_analytics",
        "accrual_checklist": "accrual_completeness",
        "lease": "lease_diagnostic",
        "cutoff_round": "cutoff_risk",
    }
    assert all(section not in result for section in absent.values()) and "going_concern" not in result
    assert skipped == {*absent, "chart", "gc_net_liability", "gc_working_capital", "gc_net_loss", "gc_leverage"}
    p = _parameters(result["methodology"])
    assert (p["selected_sheets"]["value"], p["selected_sheets"]["source"]) == (2, "user_set")


def test_a_failed_analysis_has_no_record():
    result = _run([])
    assert result["status"] == "failed" and "methodology" not in result


def test_every_default_the_page_starts_at_moves_the_version():
    import dataclasses

    spec = SPECS["trial_balance"]
    changed = dataclasses.replace(spec, pinned=lambda: spec.pinned() + 1)
    assert mr.methodology_version(changed) != mr.methodology_version(spec)


def test_the_page_sends_the_record_with_every_export():
    exports = (FRONTEND / "hooks/useTrialBalanceExports.ts").read_text(encoding="utf-8")
    assert exports.count("methodology: auditResult?.methodology ?? null") == 2  # memo and CSV
    panel = (FRONTEND / "components/trialBalance/AuditResultsPanel.tsx").read_text(encoding="utf-8")
    assert "methodology={result.methodology}" in panel
    report = (FRONTEND / "components/export/DownloadReportButton.tsx").read_text(encoding="utf-8")
    assert "...auditResult" in report
