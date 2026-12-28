"""Pre-launch order 46: the pre-flight defects the public samples showed (items 1 and 12)."""

from __future__ import annotations

import io

import pytest
from pypdf import PdfReader
from sqlalchemy import text

import generate_sample_reports as generator
import sample_report_data as data
from preflight_engine import run_preflight


@pytest.fixture(scope="module")
def run():
    with generator._product() as (client, clock):
        yield generator.Run(client, clock)


def _linked_preflight(run):
    return run.analyse("/audit/preflight", {"file": ("tb.csv", data.trial_balance_with_file_problems())})


@pytest.mark.parametrize(
    "tool", ["preflight", "population-profile", "expense-category-analytics", "accrual-completeness"]
)
def test_a_file_diagnostic_runs_with_an_engagement_linked(run, tool):
    """It answered 500: the recorder looked the diagnostic up among the engagement tools."""
    run.analyse(f"/audit/{tool}", {"file": ("tb.csv", data.trial_balance())})


def test_a_linked_preflight_is_in_the_activity_feed_of_its_engagement(run):
    from database import get_db
    from main import app

    _linked_preflight(run)
    db = app.dependency_overrides[get_db]()
    linked = "SELECT count(*) FROM tool_activities WHERE tool_name = 'preflight' AND engagement_id = :e"
    table = db.execute(text("SELECT name FROM sqlite_master WHERE name LIKE 'tool_activit%'")).scalar_one()
    assert db.execute(text(linked.replace("tool_activities", table)), {"e": run.engagement}).scalar_one() >= 1


def test_the_route_reports_the_unreadable_credit_and_the_blank_names(run):
    issues = {i["message"]: i for i in _linked_preflight(run)["issues"]}
    unreadable = next(i for i in issues.values() if i["category"] == "unreadable_amounts")
    assert unreadable["severity"] == "high"
    assert "CR" in unreadable["affected_items"][0]
    blank = next(i for i in issues.values() if i["category"] == "null_values")
    assert "'Account Name' is blank in 3 rows" in blank["message"]


def test_the_memo_uses_one_assessment_and_prints_the_balance_check(run):
    result = _linked_preflight(run)
    pdf = run.memo("/export/preflight-memo", result, "tb.csv", "Trial Balance")
    text_ = " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages).split())
    assert "Review Required" not in text_
    assert result["readiness_label"] in text_
    assert "Trial Balance Integrity Check" in text_
    assert "Readiness Score Breakdown" in text_
    assert "Balance verification, exception detection" in " ".join(c["downstream_use"] for c in result["columns"])


COLUMNS = ["Account Number", "Account Name", "Debit", "Credit"]


def _rows(*rows):
    return [dict(zip(COLUMNS, r, strict=True)) for r in rows]


BALANCED = (
    ("1000", "Cash", "2000", ""),
    ("2000", "Accounts Payable", "", "400"),
    ("3000", "Retained Earnings", "", "600"),
    ("4000", "Revenue", "", "1500"),
    ("5000", "Cost of Goods Sold", "500", ""),
)


def test_readable_amounts_raise_no_issue():
    report = run_preflight(COLUMNS, _rows(*BALANCED), "tb.csv")
    assert report.issues == []
    assert report.readiness_label == "Ready"


def test_a_file_with_a_high_severity_issue_is_not_ready():
    rows = _rows(*BALANCED)
    rows[0]["Credit"] = "0.00 CR"  # the totals still agree
    report = run_preflight(COLUMNS, rows, "tb.csv")
    assert [i.category for i in report.issues] == ["unreadable_amounts"]
    assert report.readiness_score >= 80
    assert report.readiness_label == "Review Recommended"
    completeness = next(c for c in report.score_breakdown if c.component == "null_values")
    assert completeness.score == 0


def test_a_dr_cr_indicator_column_is_not_an_unreadable_amount():
    columns = ["Account", "Balance", "Dr/Cr"]
    rows = [{"Account": "Cash", "Balance": "10", "Dr/Cr": "Dr"}, {"Account": "Revenue", "Balance": "10", "Dr/Cr": "Cr"}]
    report = run_preflight(columns, rows, "tb.csv")
    assert not [i for i in report.issues if i.category == "unreadable_amounts"]
