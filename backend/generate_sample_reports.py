"""Build the published sample reports through the product's own path.

    python generate_sample_reports.py            # rewrite the PDFs
    python generate_sample_reports.py --images   # and the two website memo images

Each sample starts from a synthetic file (``sample_report_data.py``). The file is posted to the
route the tool's page posts it to, so it passes the same parser, column detection, engine and
response schema. The response goes back in the export request the page sends (the compact form
included), through the export input model and the memo generator. A sample therefore shows only
what a customer would see. Nothing is patched except the sign-in, the CSRF check, the rate limiter,
the clock and the random draw of the sampling tool, and the database is a new one in memory.

The output is repeatable: the clock is fixed (``RUN_DATE``), so the generation date, the reference
numbers and the methodology record's run time are too. The draw is seeded (``SAMPLING_SEED``). The record's application version is the real
one (``version.py``), so a version change is a reason to run this script.

Writes ``sample-reports/`` (21 PDFs), the five in ``frontend/public/samples/`` and, with
``--images``, two images in ``frontend/public/marketing/``. ``tests/test_sample_reports_current.py``
fails when a committed file is not what this script produces.

Built differently, because no page reaches the memo from an upload:

* 15, currency conversion: no page sends this memo. ``currency_engine.convert_trial_balance`` runs
  on the synthetic file and its result goes through the memo's route.
* 14, sampling evaluation: the audited amounts are invented, as an auditor would enter them.
* 20, flux expectations: the expectation texts are invented, as an auditor would type them.
* 16, pre-flight: its run is not linked to the engagement, because the route refuses a linked one.
* 21, anomaly summary: the runs are the ones the other samples made in one engagement. The
  follow-up items name flagged tests of those runs, as an auditor would capture them.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import random
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cached_property
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parent
REPO = BACKEND.parent
SAMPLES_DIR = REPO / "sample-reports"
PUBLIC_DIR = REPO / "frontend" / "public" / "samples"
IMAGES_DIR = REPO / "frontend" / "public" / "marketing"
IMAGE_RECORD = SAMPLES_DIR / "images.json"

CLIENT = "Example Company, Inc."
PERIOD = "FY 2025 (January 1 – December 31, 2025)"
PREPARED = "Preparer Name (sample)"
REVIEWED = "Reviewer Name (sample)"
WP_DATE = "2026-02-15"
YEAR_END_TEXT = "December 31, 2025"
AS_OF = "2025-12-31"
SOURCE_NOTE = "Exported from the example company's accounting system on Jan 15, 2026"
MATERIALITY = "50000"

# 9:00 UTC. Sample n runs n * 10 minutes later, so each has its own reference number.
RUN_DATE = datetime(2026, 2, 15, 9, 0, 0)

# The sampling tool draws its random start from the operating system; here the draw is fixed.
SAMPLING_SEED = 2025

Json = dict[str, Any]


class _FixedDraw:
    """The one function of ``secrets`` the sampling engine calls, from a seeded generator."""

    def __init__(self) -> None:
        self._rng = random.Random(SAMPLING_SEED)

    def randbelow(self, exclusive_upper_bound: int) -> int:
        return self._rng.randrange(exclusive_upper_bound)


# ─────────────────────────── The product, in this process ───────────────────────────


@contextmanager
def _product() -> Iterator[tuple[Any, Any]]:
    """The app with a signed-in user and an empty in-memory database; yields (client, clock)."""
    from fastapi.testclient import TestClient
    from freezegun import freeze_time
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    import sampling_engine
    import security_middleware
    from auth import require_current_user, require_verified_user
    from database import Base, get_db
    from main import app
    from model_registry import import_all_models
    from models import User, UserTier
    from shared.rate_limits import limiter

    import_all_models()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    overrides, csrf, limited = dict(app.dependency_overrides), security_middleware.validate_csrf_token, limiter.enabled
    draw = sampling_engine.secrets
    try:
        with freeze_time(RUN_DATE, real_asyncio=True) as clock, Session(engine, expire_on_commit=False) as db:
            user = User(
                email="sample@example.com",
                name="Sample User",
                hashed_password="unused",
                tier=UserTier.PROFESSIONAL,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.commit()
            for dependency in (require_current_user, require_verified_user):
                app.dependency_overrides[dependency] = lambda: user
            app.dependency_overrides[get_db] = lambda: db
            security_middleware.validate_csrf_token = lambda token, expected_user_id=None: True
            limiter.enabled = False
            setattr(sampling_engine, "secrets", _FixedDraw())
            yield TestClient(app), clock
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides)
        security_middleware.validate_csrf_token = csrf
        limiter.enabled = limited
        sampling_engine.secrets = draw
        engine.dispose()


class Run:
    """One pass over every sample. Analyses that several samples share run once."""

    def __init__(self, client: Any, clock: Any) -> None:
        self.client = client
        self.clock = clock
        self.tested: dict[str, Json] = {}  # the anomaly summary's source, by tool

    def at(self, sample: int, minute: int = 0) -> None:
        self.clock.move_to(RUN_DATE + timedelta(minutes=10 * sample + minute))

    def post(self, path: str, **kwargs: Any) -> Any:
        response = self.client.post(path, **kwargs)
        if response.status_code not in (200, 201):
            raise RuntimeError(f"{path}: {response.status_code} {response.text[:800]}")
        return response

    def analyse(self, path: str, tables: dict[str, tuple[str, Any]], **fields: Any) -> Json:
        """Upload the tables ({form field: (file name, table)}) and return the analysis."""
        from sample_report_data import csv_bytes

        files = {field: (name, csv_bytes(table), "text/csv") for field, (name, table) in tables.items()}
        data = {"engagement_id": str(self.engagement), **{k: str(v) for k, v in fields.items()}}
        result: Json = self.post(path, files=files, data=data).json()
        return result

    def export(self, path: str, body: Json) -> bytes:
        """Send the export as the browser does: only the fields the memo reads, compacted."""
        from shared.export_compact import build_export_specs, compact_request

        spec = build_export_specs().get(path)
        content: bytes = self.post(path, json=compact_request(body, spec) if spec else body).content
        return content

    def memo(self, path: str, result: Json, filename: str, title: str, note: str = SOURCE_NOTE, **extra: Any) -> bytes:
        cover = {
            "filename": filename,
            "client_name": CLIENT,
            "period_tested": PERIOD,
            "prepared_by": PREPARED,
            "reviewed_by": REVIEWED,
            "workpaper_date": WP_DATE,
            "source_document_title": title,
            "source_context_note": note,
            "engagement_id": self.engagement,
        }
        return self.export(path, {**result, **cover, **extra})

    # ─── Shared analyses ───

    @cached_property
    def engagement(self) -> int:
        """The client and its FY 2025 engagement, which every run is linked to."""
        client = self.post("/clients", json={"name": CLIENT, "industry": "manufacturing"}).json()
        body = {"client_id": client["id"], "period_start": "2025-01-01T00:00:00", "period_end": "2025-12-31T00:00:00"}
        return int(self.post("/engagements", json=body).json()["id"])

    def _trial_balance(self, name: str, table: Any, linked: bool = True) -> Json:
        fields = {"materiality_threshold": MATERIALITY, "materiality_origin": "entered"}
        if not linked:
            fields["engagement_id"] = ""
        return self.analyse("/audit/trial-balance", {"file": (name, table)}, **fields)

    @cached_property
    def trial_balance(self) -> Json:
        import sample_report_data as data

        self.at(1)
        return self._trial_balance("example_company_tb_fy2025.csv", data.trial_balance())

    @cached_property
    def sampling_design(self) -> Json:
        import sample_report_data as data

        self.at(13)
        return self.analyse(
            "/audit/sampling/design",
            {"file": ("example_company_ar_subledger.csv", data.sampling_population())},
            method="mus",
            confidence_level="0.95",
            tolerable_misstatement=MATERIALITY,
            expected_misstatement="5000",
            stratification_threshold="25000",
        )


# ─────────────────────────── The 21 samples ───────────────────────────


def _pick(result: Json, *names: str) -> Json:
    return {name: result.get(name) for name in names}


def trial_balance_diagnostic(run: Run) -> bytes:
    result = run.trial_balance
    run.at(1, 5)
    cover = {
        "client_name": CLIENT,
        "fiscal_year_end": YEAR_END_TEXT,
        "engagement_period": PERIOD,
        "prepared_by": PREPARED,
        "reviewed_by": REVIEWED,
        "workpaper_date": WP_DATE,
        "filename": "example_company_tb_fy2025.csv",
    }
    return run.export("/export/pdf", {**result, **cover})


def financial_statements(run: Run) -> bytes:
    result = run.trial_balance
    run.at(2, 5)
    body = {
        "lead_sheet_grouping": result["lead_sheet_grouping"],
        "methodology": result["methodology"],
        "filename": "example_company_tb_fy2025.csv",
        "entity_name": CLIENT,
        "period_end": YEAR_END_TEXT,
        "prepared_by": PREPARED,
        "reviewed_by": REVIEWED,
        "workpaper_date": WP_DATE,
    }
    return run.export("/export/financial-statements?format=pdf", body)


# The fields every testing page sends, and the ones each adds (its page.tsx).
_TESTING = ("composite_score", "test_results", "data_quality", "column_detection", "methodology")


def journal_entry_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(3)
    name = "example_company_gl_fy2025.csv"
    result = run.analyse("/audit/journal-entries", {"file": (name, data.general_ledger())})
    run.tested["journal_entry_testing"] = result
    run.at(3, 5)
    fields = (*_TESTING, "multi_currency_warning", "benford_result", "settings_applied", "settings_ignored")
    return run.memo("/export/je-testing-memo", _pick(result, *fields), name, "General Ledger Detail — FY2025 Export")


def ap_payment_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(4)
    stem = "example_company_ap_payments_fy2025"
    result = run.analyse("/audit/ap-payments", {"file": (f"{stem}.csv", data.ap_payments())})
    run.tested["ap_testing"] = result
    run.at(4, 5)
    fields = (*_TESTING, "settings_applied", "settings_ignored", "duplicate_payment_summary")
    return run.memo("/export/ap-testing-memo", _pick(result, *fields), stem, "AP Payment Register — FY2025 Export")


def payroll_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(5)
    stem = "example_company_payroll_fy2025"
    result = run.analyse("/audit/payroll-testing", {"file": (f"{stem}.csv", data.payroll_register())})
    run.tested["payroll_testing"] = result
    run.at(5, 5)
    fields = (*_TESTING, "settings_applied", "settings_ignored", "payroll_register_total", "department_summary",
              "headcount_rollforward")  # fmt: skip
    return run.memo("/export/payroll-testing-memo", _pick(result, *fields), stem, "Payroll Register — FY2025 Export")


def revenue_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(6)
    stem = "example_company_revenue_fy2025"
    result = run.analyse(
        "/audit/revenue-testing",
        {"file": (f"{stem}.csv", data.revenue_entries())},
        period_start="2025-01-01",
        period_end=AS_OF,
    )
    run.tested["revenue_testing"] = result
    run.at(6, 5)
    fields = (*_TESTING, "total_revenue", "amount_tested")
    return run.memo("/export/revenue-testing-memo", _pick(result, *fields), stem, "Revenue Ledger — FY2025 Export")


def ar_aging(run: Run) -> bytes:
    import sample_report_data as data

    run.at(7)
    stem = "example_company_tb_fy2025"
    result = run.analyse(
        "/audit/ar-aging",
        {
            "tb_file": (f"{stem}.csv", data.trial_balance()),
            "subledger_file": ("example_company_ar_subledger.csv", data.ar_subledger()),
        },
        as_of_date=AS_OF,
    )
    run.tested["ar_aging"] = result
    run.at(7, 5)
    fields = ("composite_score", "test_results", "data_quality", "tb_column_detection", "sl_column_detection",
              "ar_summary", "aging_schedule", "methodology")  # fmt: skip
    title = "Trial Balance and AR Sub-Ledger — December 31, 2025"
    return run.memo("/export/ar-aging-memo", _pick(result, *fields), stem, title)


def fixed_asset_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(8)
    stem = "example_company_fixed_assets_fy2025"
    result = run.analyse("/audit/fixed-assets", {"file": (f"{stem}.csv", data.fixed_assets())}, as_of_date=AS_OF)
    run.tested["fixed_asset_testing"] = result
    run.at(8, 5)
    return run.memo("/export/fixed-asset-memo", _pick(result, *_TESTING), stem, "Fixed Asset Register — FY2025 Export")


def inventory_testing(run: Run) -> bytes:
    import sample_report_data as data

    run.at(9)
    stem = "example_company_inventory_fy2025"
    result = run.analyse("/audit/inventory-testing", {"file": (f"{stem}.csv", data.inventory())}, as_of_date=AS_OF)
    run.tested["inventory_testing"] = result
    run.at(9, 5)
    return run.memo("/export/inventory-memo", _pick(result, *_TESTING), stem, "Inventory Listing — FY2025 Export")


def bank_reconciliation(run: Run) -> bytes:
    import sample_report_data as data

    run.at(10)
    stem = "example_company_bank_statement_dec2025"
    bank, ledger = data.bank_and_ledger()
    result = run.analyse(
        "/audit/bank-reconciliation",
        {"bank_file": (f"{stem}.csv", bank), "ledger_file": ("example_company_cash_ledger_dec2025.csv", ledger)},
        materiality=MATERIALITY,
    )
    run.at(10, 5)
    # types/bankRec.ts, bankRecExportBody: the memo request leaves the match list out.
    body = _pick(result, "bank_column_detection", "ledger_column_detection", "split_search", "rec_tests",
                 "outstanding_aging", "composite_score", "active_thresholds", "methodology")  # fmt: skip
    body["summary"] = {k: v for k, v in result["summary"].items() if k != "matches"}
    title = "Bank Statement and Cash Ledger — December 2025"
    note = "Statement for the operating account; ledger exported on Jan 15, 2026"
    return run.memo("/export/bank-rec-memo", body, stem, title, note, period_tested="December 2025")


def three_way_match(run: Run) -> bytes:
    import sample_report_data as data

    run.at(11)
    orders, invoices, receipts = data.purchase_documents()
    result = run.analyse(
        "/audit/three-way-match",
        {
            "po_file": ("example_company_purchase_orders_q4.csv", orders),
            "invoice_file": ("example_company_invoices_q4.csv", invoices),
            "receipt_file": ("example_company_receipts_q4.csv", receipts),
        },
    )
    run.at(11, 5)
    title = "Purchase Orders, Invoices and Receipts — Q4 2025"
    period = "Q4 2025 (October 1 – December 31, 2025)"
    name = "example_company_three_way_match_q4"
    return run.memo("/export/three-way-match-memo", result, name, title, period_tested=period)


def multi_period_comparison(run: Run) -> bytes:
    import sample_report_data as data

    def accounts(result: Json) -> list[Json]:  # hooks/useMultiPeriodComparison.ts, extractAccounts
        return [
            {**{k: a[k] for k in ("subtype",) if a.get(k)}, "account": a["account"], "debit": a["debit"] or 0,
             "credit": a["credit"] or 0, "type": a.get("type") or "unknown"}
            for a in result["all_accounts"]
        ]  # fmt: skip

    current = run.trial_balance
    run.at(12)
    prior = run._trial_balance("example_company_tb_fy2024.csv", data.trial_balance(1), linked=False)
    budget = run._trial_balance("example_company_budget_fy2025.csv", data.budget(), linked=False)
    result = run.post(
        "/audit/compare-three-way",
        json={
            "prior_accounts": accounts(prior),
            "current_accounts": accounts(current),
            "budget_accounts": accounts(budget),
            "prior_label": "FY 2024",
            "current_label": "FY 2025",
            "budget_label": "FY 2025 Budget",
            "materiality_threshold": float(MATERIALITY),
            "engagement_id": run.engagement,
        },
    ).json()
    run.at(12, 5)
    # hooks/useMultiPeriodMemoExport.ts
    body = _pick(result, "prior_label", "current_label", "budget_label", "total_accounts", "movements_by_type",
                 "movements_by_significance", "significant_movements", "dormant_accounts", "reclassified_accounts",
                 "reclassified_account_count", "active_thresholds", "methodology", "ratio_trends",
                 "period_balances")  # fmt: skip
    summary = ("lead_sheet", "lead_sheet_name", "account_count", "prior_total", "current_total", "net_change",
               "display_net_change")  # fmt: skip
    body["lead_sheet_summaries"] = [_pick(s, *summary) for s in result["lead_sheet_summaries"]]
    body["dormant_account_count"] = len(result["dormant_accounts"])
    title = "Trial Balances — FY 2024 and FY 2025, and FY 2025 Budget"
    return run.memo(
        "/export/multi-period-memo", body, "example_company_multi_period", title, period_tested="FY 2024 vs. FY 2025"
    )


_DESIGN = (
    "method", "confidence_level", "confidence_factor", "tolerable_misstatement", "expected_misstatement",
    "population_size", "population_value", "sampling_interval", "calculated_sample_size", "actual_sample_size",
    "high_value_count", "high_value_total", "remainder_count", "remainder_sample_size", "strata_summary",
    "stratification_threshold", "mus_negative_excluded_count", "mus_negative_excluded_value", "methodology",
)  # fmt: skip
_EVALUATION = (
    "method", "confidence_level", "tolerable_misstatement", "expected_misstatement", "population_value",
    "sample_size", "sample_value", "errors_found", "total_misstatement", "projected_misstatement",
    "basic_precision", "incremental_allowance", "upper_error_limit", "conclusion", "conclusion_detail", "errors",
    "taintings_ranked", "understatement_projected_misstatement", "understatement_basic_precision",
    "understatement_incremental_allowance", "understatement_upper_error_limit", "understatement_errors_found",
    "total_overstatement", "total_understatement", "stratification_threshold", "strata", "evaluated_count",
    "missing_audited_warning", "methodology",
)  # fmt: skip


def sampling_design(run: Run) -> bytes:
    result = run.sampling_design
    run.at(13, 5)
    body = {**_pick(result, *_DESIGN), "selected_items": result["selected_items"][:10]}
    return run.memo("/export/sampling-design-memo", body, "sampling_design", "AR Sub-Ledger — FY2025")


def sampling_evaluation(run: Run) -> bytes:
    import sample_report_data as data

    design = run.sampling_design
    run.at(14)
    result = run.analyse(
        "/audit/sampling/evaluate",
        {"file": ("example_company_confirmation_results.csv", data.sampling_results(design["selected_items"]))},
        method="mus",
        confidence_level="0.95",
        tolerable_misstatement=MATERIALITY,
        expected_misstatement="5000",
        population_value=design["population_value"],
        sample_size=design["actual_sample_size"],
        sampling_interval=design["sampling_interval"],
        stratification_threshold=design["stratification_threshold"],
        high_value_total=design["high_value_total"],
    )
    run.at(14, 5)
    body = {**_pick(result, *_EVALUATION), "design_result": _pick(design, *_DESIGN)}
    return run.memo("/export/sampling-evaluation-memo", body, "sampling_evaluation", "AR Confirmation Results — FY2025")


def currency_conversion(run: Run) -> bytes:
    import sample_report_data as data
    from currency_engine import CurrencyRateTable, convert_trial_balance, parse_rate_table

    run.at(15)
    columns, rows = data.currency_rates()
    rates = parse_rate_table([dict(zip(columns, r, strict=True)) for r in rows])
    columns, rows = data.currency_trial_balance()
    result = convert_trial_balance(
        [dict(zip(columns, r, strict=True)) for r in rows],
        CurrencyRateTable(rates=rates, uploaded_at=datetime.now(UTC), presentation_currency="USD"),
        amount_column="Amount",
        currency_column="Currency",
        account_number_column="Account Number",
        account_name_column="Account Name",
    ).to_dict()
    run.at(15, 5)
    return run.memo(
        "/export/currency-conversion-memo",
        json.loads(json.dumps(result, default=float)),
        "example_company_tb_multicurrency",
        "Multi-Currency Trial Balance — FY2025",
        "Invented closing rates as of Dec 31, 2025",
    )


def preflight_report(run: Run) -> bytes:
    import sample_report_data as data

    run.at(16)
    name = "example_company_tb_fy2025_first_export.csv"
    result = run.analyse(
        "/audit/preflight", {"file": (name, data.trial_balance_with_file_problems())}, engagement_id=""
    )
    run.at(16, 5)
    return run.memo("/export/preflight-memo", result, name, "Trial Balance — FY2025, First Export")


def _tb_section(run: Run, sample: int, key: str, path: str) -> bytes:
    """hooks/useTrialBalanceExports.ts: a section of the trial balance analysis, with its record."""
    result = run.trial_balance
    run.at(sample, 5)
    body = {**result[key], "methodology": result["methodology"]}
    title = "Trial Balance — FY2025"
    return run.memo(path, body, "example_company_tb_fy2025.csv", title, fiscal_year_end=YEAR_END_TEXT)


def population_profile(run: Run) -> bytes:
    return _tb_section(run, 17, "population_profile", "/export/population-profile-memo")


def expense_category(run: Run) -> bytes:
    return _tb_section(run, 18, "expense_category_analytics", "/export/expense-category-memo")


def accrual_completeness(run: Run) -> bytes:
    return _tb_section(run, 19, "accrual_completeness", "/export/accrual-completeness-memo")


# What the auditor would type beside each variance, by account number.
_EXPECTATIONS: dict[str, tuple[str, str]] = {
    "4000": (  # Product Sales
        "Up 8% to 12%: list prices rose 4% in January 2025 and order volume grew in every quarter.",
        "Within the expected range. Sales by product line were agreed to the monthly sales report.",
    ),
    "4200": (  # Maintenance Contract Revenue
        "Up about 20%: 14 new maintenance contracts were signed in the first half of the year.",
        "The increase is above the expectation. Two contracts billed in December are to be read for cut-off.",
    ),
    "5000": (  # Cost of Goods Sold - Materials
        "To move with product sales, up 8% to 12%.",
        "Slightly above the sales increase. Steel prices rose in the third quarter.",
    ),
    "6000": ("Up 5% to 8%: the annual increase and two new positions.", ""),
    "3200": (
        "Up by FY 2024 net income less dividends.",
        "Agreed to the closing entry for FY 2024.",
    ),  # Retained Earnings
}


def flux_expectations(run: Run) -> bytes:
    import sample_report_data as data

    run.at(20)
    name = "example_company_tb_fy2025.csv"
    result = run.analyse(
        "/audit/flux",
        {
            "current_file": (name, data.trial_balance()),
            "prior_file": ("example_company_tb_fy2024.csv", data.trial_balance(1)),
        },
        materiality=MATERIALITY,
    )
    run.at(20, 5)
    accounts = {item["account"] for item in result["flux"]["items"]}
    expectations = {
        account: {"auditor_expectation": expected, "auditor_explanation": explained}
        for account, (expected, explained) in _EXPECTATIONS.items()
        if account in accounts
    }
    body = {"flux": result["flux"], "expectations": expectations}
    title = "Trial Balances — FY 2024 and FY 2025"
    return run.memo("/export/flux-expectations-memo", body, name, title, period_tested="FY 2024 vs. FY 2025")


def anomaly_summary(run: Run) -> bytes:
    run.at(21)
    rank = {"high": 0, "medium": 1, "low": 2}
    for tool, result in run.tested.items():
        flagged = [t for t in result["test_results"] if t["entries_flagged"] and not t.get("skipped")]
        for test in sorted(flagged, key=lambda t: (rank[t["severity"]], t["entries_flagged"]))[:2]:
            count = test["entries_flagged"]
            body = {
                "description": f"{test['test_name']}: {count} {'item' if count == 1 else 'items'} flagged",
                "tool_source": tool,
                "severity": test["severity"],
            }
            run.post(f"/engagements/{run.engagement}/follow-up-items", json=body)
    run.at(21, 5)
    content: bytes = run.post(f"/engagements/{run.engagement}/export/anomaly-summary").content
    return content


@dataclass(frozen=True)
class Sample:
    filename: str
    build: Callable[[Run], bytes]
    public: str = ""  # its name in frontend/public/samples/


SAMPLES = (
    Sample("01_trial_balance_diagnostic.pdf", trial_balance_diagnostic, "paciolus-sample-trial-balance-diagnostic.pdf"),
    Sample("02_financial_statements.pdf", financial_statements),
    Sample("03_journal_entry_testing.pdf", journal_entry_testing, "paciolus-sample-je-testing-memo.pdf"),
    Sample("04_ap_payment_testing.pdf", ap_payment_testing, "paciolus-sample-ap-payment-testing.pdf"),
    Sample("05_payroll_testing.pdf", payroll_testing),
    Sample("06_revenue_testing.pdf", revenue_testing, "paciolus-sample-revenue-testing.pdf"),
    Sample("07_ar_aging_analysis.pdf", ar_aging),
    Sample("08_fixed_asset_testing.pdf", fixed_asset_testing),
    Sample("09_inventory_testing.pdf", inventory_testing),
    Sample("10_bank_reconciliation.pdf", bank_reconciliation, "paciolus-sample-bank-reconciliation.pdf"),
    Sample("11_three_way_match.pdf", three_way_match),
    Sample("12_multi_period_comparison.pdf", multi_period_comparison),
    Sample("13_sampling_design.pdf", sampling_design),
    Sample("14_sampling_evaluation.pdf", sampling_evaluation),
    Sample("15_currency_conversion.pdf", currency_conversion),
    Sample("16_preflight_report.pdf", preflight_report),
    Sample("17_population_profile.pdf", population_profile),
    Sample("18_expense_category.pdf", expense_category),
    Sample("19_accrual_completeness.pdf", accrual_completeness),
    Sample("20_flux_expectations.pdf", flux_expectations),
    Sample("21_anomaly_summary.pdf", anomaly_summary),
)


def build_samples() -> dict[str, bytes]:
    """Every sample's PDF, by file name. Writes nothing."""
    with _product() as (client, clock):
        run = Run(client, clock)
        return {sample.filename: sample.build(run) for sample in SAMPLES}


# ─────────────────────────── The two memo images ───────────────────────────


@dataclass(frozen=True)
class MemoImage:
    name: str  # frontend/src/content/marketing-images.ts
    sample: str
    page: int
    size: tuple[int, int]


IMAGES = (
    MemoImage("f3-memo-p4", "01_trial_balance_diagnostic.pdf", 4, (1600, 2071)),
    MemoImage("je-memo-proof-summary", "03_journal_entry_testing.pdf", 2, (980, 1268)),
)


def page_digest(pdf: bytes, page: int) -> str:
    """What the page draws: a digest of its content stream."""
    from pypdf import PdfReader

    contents = PdfReader(io.BytesIO(pdf)).pages[page - 1].get_contents()
    return hashlib.sha256(contents.get_data() if contents is not None else b"").hexdigest()


def draw_image(image: MemoImage, pdf: bytes) -> dict[str, bytes]:
    """The page as PNG and WebP at the size the website uses."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(pdf)
    try:
        page = document[image.page - 1]
        width, height = image.size
        # Drawn at twice the size and reduced, so small text stays smooth.
        drawn = page.render(scale=2 * width / page.get_width()).to_pil().convert("RGB")
    finally:
        document.close()
    picture = drawn.resize(image.size)
    out = {}
    for extension, options in (("png", {"optimize": True}), ("webp", {"quality": 82, "method": 6})):
        buffer = io.BytesIO()
        picture.save(buffer, extension.upper(), **options)
        out[extension] = buffer.getvalue()
    return out


def write_images(samples: dict[str, bytes]) -> None:
    record = {}
    for image in IMAGES:
        files = draw_image(image, samples[image.sample])
        for extension, content in files.items():
            (IMAGES_DIR / f"{image.name}.{extension}").write_bytes(content)
        record[image.name] = {
            "sample": image.sample,
            "page": image.page,
            "page_sha256": page_digest(samples[image.sample], image.page),
            **{f"{ext}_sha256": hashlib.sha256(content).hexdigest() for ext, content in files.items()},
        }
        print(f"  {image.name}: page {image.page} of {image.sample}")
    IMAGE_RECORD.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the published sample reports.")
    parser.add_argument("--images", action="store_true", help="also redraw the two website memo images")
    parser.add_argument("--out", type=Path, help="write the 21 PDFs here instead, and nothing else")
    args = parser.parse_args()

    # This script never uses the developer's database, services or keys.
    os.environ.update(DATABASE_URL="sqlite://", ENV_MODE="development", SENTRY_DSN="", REDIS_URL="")
    os.environ.update(STRIPE_SECRET_KEY="", JWT_SECRET_KEY="sample-report-generator-not-a-secret-0000000000")
    sys.path.insert(0, str(BACKEND))
    samples = build_samples()

    target = args.out or SAMPLES_DIR
    target.mkdir(parents=True, exist_ok=True)
    for sample in SAMPLES:
        (target / sample.filename).write_bytes(samples[sample.filename])
        if sample.public and not args.out:
            (PUBLIC_DIR / sample.public).write_bytes(samples[sample.filename])
        print(f"  {sample.filename} ({len(samples[sample.filename]):,} bytes)")
    if args.images and not args.out:
        write_images(samples)


if __name__ == "__main__":
    main()
