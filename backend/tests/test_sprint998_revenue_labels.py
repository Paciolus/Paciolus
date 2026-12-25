"""
Sprint 998 (pre-launch prompt 7, item 7B): revenue memo headings describe the
period and grouping the analysis used.

RT-02 tests the last 7 days before the applied period end (the configured
one, or the month-end of the last entry), but the memo heading said "December
Revenue Concentration" and the follow-up told the auditor to review December.
RT-08 groups by ledger account, but the memo said "Single-Customer
Concentration" and told the auditor to obtain the master contract "with this
customer". The result now carries the applied period end, window and
grouping, and the memo builds its headings from them.
"""

from __future__ import annotations

import io
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from revenue_testing_memo_generator import (  # noqa: E402
    concentration_grouping_label,
    generate_revenue_testing_memo,
    period_end_concentration_label,
)
from services.audit.revenue_testing.analysis import RevenueTestingConfig, run_revenue_testing  # noqa: E402
from shared.follow_up_procedures import PROCEDURES  # noqa: E402

COLS = ["Date", "Amount", "Account Name", "Description"]


def _june_year_end() -> date:
    return date(date.today().year - 1, 6, 30)


def _june_rows() -> list[dict]:
    """A July–June year: steady revenue, then a heavy last week of June."""
    end = _june_year_end()
    start = date(end.year - 1, 7, 1)
    rows: list[dict] = []
    d, i = start, 0
    while d <= end - timedelta(days=7):
        i += 1
        rows.append(
            {
                "Date": d.isoformat(),
                "Amount": f"{1000 + (i % 9) * 37}.15",
                "Account Name": f"Sales {i % 4}",
                "Description": f"Invoice {i}",
            }
        )
        d += timedelta(days=3)
    for k in range(7):
        rows.append(
            {
                "Date": (end - timedelta(days=k)).isoformat(),
                "Amount": f"{40000 + k * 101}.25",
                "Account Name": f"Sales {k % 4}",
                "Description": f"Invoice L{k}",
            }
        )
    return rows


def _one_account_many_customers() -> list[dict]:
    """1,000 customers, all posted to one revenue account (plus a small second one)."""
    day0 = date(date.today().year - 1, 1, 1)
    rows = [
        {
            "Date": (day0 + timedelta(days=i % 300)).isoformat(),
            "Amount": f"{500 + (i % 50) * 11}.40",
            "Account Name": "Product Revenue",
            "Description": f"Customer {i:04d}",
        }
        for i in range(1, 1001)
    ]
    rows += [
        {
            "Date": (day0 + timedelta(days=i)).isoformat(),
            "Amount": "250.00",
            "Account Name": "Service Revenue",
            "Description": f"Client {i}",
        }
        for i in range(1, 21)
    ]
    return rows


def _by_key(result: dict, key: str) -> dict:
    return next(t for t in result["test_results"] if t["test_key"] == key)


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    return " ".join(" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages).split())


# ─── engine: the result says what was applied ─────────────────────────────


class TestAnalysisBasis:
    def test_june_year_end_configured(self):
        end = _june_year_end()
        result = run_revenue_testing(_june_rows(), COLS, RevenueTestingConfig(period_end=end.isoformat())).to_dict()
        t = _by_key(result, "year_end_concentration")
        assert t["entries_flagged"] > 0
        assert t["analysis_basis"] == {
            "period_end": end.isoformat(),
            "period_end_source": "configured",
            "window_days": 7,
            "window_start": (end - timedelta(days=6)).isoformat(),
        }

    def test_period_end_inferred_from_the_last_entry(self):
        result = run_revenue_testing(_june_rows(), COLS).to_dict()
        basis = _by_key(result, "year_end_concentration")["analysis_basis"]
        assert basis["period_end"] == _june_year_end().isoformat()
        assert basis["period_end_source"] == "month_end_of_last_entry"

    def test_concentration_groups_by_account(self):
        result = run_revenue_testing(_one_account_many_customers(), COLS).to_dict()
        t = _by_key(result, "concentration_risk")
        assert t["analysis_basis"] == {"grouping": "account"}
        assert t["entries_flagged"] == 1000  # every line of the one account
        assert {fe["details"]["account"] for fe in t["flagged_entries"]} == {"product revenue"}

    def test_scores_and_flags_unchanged_by_the_basis(self):
        """The basis is descriptive: removing it leaves every other field equal."""
        result = run_revenue_testing(_june_rows(), COLS, RevenueTestingConfig(period_end=_june_year_end().isoformat()))
        d = result.to_dict()
        for tr in d["test_results"]:
            tr.pop("analysis_basis", None)
        assert all("analysis_basis" not in tr for tr in d["test_results"])
        assert d["composite_score"]["score"] == result.composite_score.to_dict()["score"]


# ─── memo headings and follow-up wording ──────────────────────────────────


class TestLabels:
    def test_period_end_label_uses_the_applied_end_and_window(self):
        assert (
            period_end_concentration_label({"period_end": "2025-06-30", "window_days": 7})
            == "Period-End Revenue Concentration (last 7 days to 2025-06-30)"
        )
        assert period_end_concentration_label(None) == "Period-End Revenue Concentration"
        assert period_end_concentration_label({"window_days": "7"}) == "Period-End Revenue Concentration"

    def test_grouping_label(self):
        assert (
            concentration_grouping_label({"grouping": "account"}) == "Account Concentration (largest revenue account)"
        )
        assert concentration_grouping_label(None) == "Account Concentration (largest revenue account)"

    def test_follow_ups_name_neither_december_nor_a_customer_contract(self):
        rev = PROCEDURES["revenue_testing"]
        for key in ("year_end_concentration", "concentration_risk"):
            for text in rev[key]:
                assert "December" not in text
                assert "this customer" not in text
                assert "single-customer" not in text.lower()
                assert "top customer" not in text


class TestMemo:
    def test_june_year_end_memo(self):
        end = _june_year_end()
        result = run_revenue_testing(_june_rows(), COLS, RevenueTestingConfig(period_end=end.isoformat())).to_dict()
        text = _pdf_text(generate_revenue_testing_memo(result, filename="rev.csv"))
        # The generation date and a standards effective-date note may still say
        # December; the heading and follow-up wording must not.
        assert "December Revenue" not in text
        assert "December revenue" not in text
        assert "material December" not in text
        assert f"Period-End Revenue Concentration (last 7 days to {end.isoformat()})" in text

    def test_one_account_many_customers_memo(self):
        result = run_revenue_testing(_one_account_many_customers(), COLS).to_dict()
        text = _pdf_text(generate_revenue_testing_memo(result, filename="rev.csv"))
        assert "Single-Customer" not in text
        assert "this customer" not in text
        assert "Account Concentration (largest revenue account)" in text


# ─── API ──────────────────────────────────────────────────────────────────


def _csv(rows: list[dict]) -> bytes:
    lines = [",".join(COLS)] + [",".join(r[c] for c in COLS) for r in rows]
    return ("\n".join(lines) + "\n").encode()


@pytest.mark.usefixtures("bypass_csrf")
class TestRoute:
    @pytest.mark.asyncio
    async def test_route_returns_the_basis(self, override_auth_verified):
        from main import app

        end = _june_year_end().isoformat()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/audit/revenue-testing",
                files={"file": ("rev.csv", _csv(_june_rows()), "text/csv")},
                data={"period_end": end},
            )
        assert response.status_code == 200, response.text
        body = response.json()
        assert _by_key(body, "year_end_concentration")["analysis_basis"]["period_end"] == end
        assert _by_key(body, "concentration_risk")["analysis_basis"] == {"grouping": "account"}
