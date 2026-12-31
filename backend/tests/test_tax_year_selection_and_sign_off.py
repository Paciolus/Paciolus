"""The 2027 figures, awaiting sign-off, and the tax year a run applies.

The table: each 2027 figure is the one its source states, and nobody has signed
it off, so no route runs 2027. The page: the options it reads name the years a
run can use and the years that wait. The export: the chosen year is in its header.
"""

from __future__ import annotations

import csv
import io
import sys
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

import tax_figures_status as tfs
import tax_tables
from auth import require_current_user, require_verified_user
from database import get_db
from form_1099_engine import thresholds_for_year
from main import app
from models import User, UserTier

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import fetch_tax_tables as fetch  # noqa: E402  (path manipulation above)

W2_2027 = {
    "ss_wage_base": "192300",
    "ss_rate": "0.062",
    "medicare_rate": "0.0145",
    "additional_medicare_rate": "0.009",
    "additional_medicare_threshold": "200000",
    "hsa_self_only": "4500",
    "hsa_family": "9000",
    "hsa_catchup_55": "1000",
    "limit_401k_elective": "25500",
    "limit_401k_catchup_50": "8500",
    "limit_401k_catchup_60_63": "11750",
    "limit_simple_ira": "17500",
    "limit_simple_catchup_50": "4000",
    "limit_simple_catchup_60_63": "5250",
}
FORM_1099_2027 = {
    "1099-NEC box 1": "2100",
    "1099-MISC box 1": "2100",
    "1099-MISC box 2": "10",
    "1099-MISC box 3": "2100",
    "1099-MISC box 6": "2100",
    "1099-MISC box 10": "600",
    "1099-INT box 1": "10",
    "1099-INT box 1, trade or business": "2100",
}

SIGNED = tax_tables.SignOff(signed_off_by="A CPA", signed_off_on=date(2026, 12, 28), sources_final=True)


@pytest.fixture
def signed_2027(monkeypatch):
    table = replace(tax_tables.TABLES[2027], sign_offs={tool: SIGNED for tool in tax_tables.TOOLS})
    monkeypatch.setitem(tax_tables.TABLES, 2027, table)


@pytest.fixture
def unsigned_2027(monkeypatch):
    """2027 before the sign-off, whatever the table records today, after the grace date."""
    monkeypatch.setattr(tfs, "_today", lambda: tfs.UNSIGNED_GRACE_UNTIL + timedelta(days=1))
    table = replace(tax_tables.TABLES[2027], sign_offs={tool: tax_tables.SignOff() for tool in tax_tables.TOOLS})
    monkeypatch.setitem(tax_tables.TABLES, 2027, table)


@pytest.fixture
def client_as_professional(db_session):
    user = User(
        email="pro_ty2027@example.com",
        name="Tax Year",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.PROFESSIONAL,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    app.dependency_overrides[require_verified_user] = lambda: user
    app.dependency_overrides[require_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    yield
    app.dependency_overrides.clear()


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.request(method, path, **kwargs)


def _payload(path: str, year: int) -> dict:
    if "form-1099" in path:
        return {
            "tax_year": year,
            "vendors": [{"vendor_id": "V1", "vendor_name": "Payee", "tin": "12-3456789", "entity_type": "llc"}],
            "payments": [{"vendor_id": "V1", "amount": "2050.00"}],
        }
    if "book-to-tax" in path:
        return {
            "tax_year": year,
            "book_pretax_income": "100000",
            "total_assets": "500000",
            "federal_tax_rate": "0.21",
        }
    return {
        "tax_year": year,
        "employees": [{"employee_id": "E1", "employee_name": "Alice", "ss_wages": "190000", "federal_wages": "190000"}],
    }


class TestTable:
    def test_every_2027_figure(self):
        table = tax_tables.TABLES[2027]
        assert {k: format(f.value, "f") for k, f in table.w2.figures().items()} == W2_2027  # type: ignore[union-attr]
        assert {i.key: format(i.amount.value, "f") for i in table.form_1099 or ()} == FORM_1099_2027

    def test_2027_carries_every_figure_2026_does(self):
        for tool in tax_tables.TOOLS:
            assert [r[0] for r in tax_tables.figure_rows(tool, 2027)] == [
                r[0] for r in tax_tables.figure_rows(tool, 2026)
            ]

    def test_yearly_figures_cite_documents_that_stay_on_2027(self):
        for tool in tax_tables.TOOLS:
            for key, _, figure in tax_tables.figure_rows(tool, 2027):
                if fetch.needs_versioned_source(key, 2027):
                    assert fetch.is_versioned(figure.source_url, 2027), key

    def test_the_1099_notice_states_the_years_threshold(self):
        (notice,) = thresholds_for_year(2027).notices
        assert "payments made in 2027" in notice
        assert "$2,100" in notice


class TestFetcher:
    """The passages are the wording of the 2027 documents, read 2026-12-28."""

    THRESHOLD = (
        ".52 Payment Reporting Threshold. For payments made in calendar year 2027, the reporting threshold for "
        "payments described in § 6041(a) is $2,100. .53 Persons"
    )
    P15 = (
        "For example, you must file Form 1099 -NEC, Nonemployee Compensation, to report payments of $2,000 or more "
        "made in 2026 ($2,100 or more for payments made in 2027) to persons not treated as employees."
    )
    MEC = (
        "Enter nonemployee compensation (NEC) of $2,000 or more. At least $2,000 in: Rents ( box 1 ); Other income "
        "payments ( box 3 ); Medical and health care payments ( box 6 )."
    )
    NOTICE = (
        "The limitation under section 414(v)(2)(E)(i) for catch-up contributions to an applicable employer plan other "
        "than a plan described in section 401(k)(11) or section 408(p) that applies for individuals who attain 2 age "
        "60, 61, 62, or 63 in 2027 increases from $11,250 to $11,750."
    )
    HSA = (
        "For calendar year 2027, the annual limitation on deductions under section 223(b)(2)(A) for an individual "
        "with self-only coverage under a high deductible health plan is $4,500."
    )

    def _read(self, texts: dict[str, str]) -> dict:
        sources = {doc: f"https://example.test/{doc}" for doc in texts}
        return {f["key"]: f["value"] for f in fetch.run(2027, sources, texts=texts)["figures"]}

    def test_the_indexed_threshold_is_not_read_from_the_instructions(self):
        values = self._read({"threshold": self.THRESHOLD, "p15_nec": self.P15, "i1099mec": self.MEC})
        for key in ("1099-NEC box 1", "1099-MISC box 1", "1099-MISC box 3", "1099-MISC box 6"):
            assert values[key] == "2100", key

    def test_with_only_the_instructions_the_indexed_threshold_is_missing_not_2000(self):
        values = self._read({"i1099mec": self.MEC})
        assert values["1099-NEC box 1"] is None
        assert values["1099-MISC box 1"] is None

    def test_reads_the_wording_of_the_2027_notice_and_hsa_procedure(self):
        values = self._read({"notice": self.NOTICE, "hsa": self.HSA})
        assert values["limit_401k_catchup_60_63"] == "11750"
        assert values["hsa_self_only"] == "4500"

    def test_every_2027_document_is_configured(self):
        sources = fetch.KNOWN_SOURCES[2027]
        always = {"p969", "i1099mec", "i1099int"}
        for key in fetch.KEYS:
            assert any(sources.get(s.document) or s.document in always for s in fetch.specs_for(key, 2027)), key


@pytest.mark.usefixtures("bypass_csrf", "client_as_professional")
class TestRuns:
    PATHS = [
        "/audit/w2-reconciliation",
        "/audit/w2-reconciliation/export.csv",
        "/audit/form-1099",
        "/audit/form-1099/export.csv",
    ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", PATHS)
    async def test_2027_is_refused_until_it_is_signed_off(self, unsigned_2027, path):
        response = await _request("POST", path, json=_payload(path, 2027))
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "TAX_YEAR_NOT_SIGNED_OFF"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", PATHS)
    async def test_2027_runs_once_signed_off(self, signed_2027, path):
        response = await _request("POST", path, json=_payload(path, 2027))
        assert response.status_code == 200, response.text

    @pytest.mark.asyncio
    async def test_a_signed_2027_applies_2100(self, signed_2027):
        response = await _request("POST", "/audit/form-1099", json=_payload("form-1099", 2027))
        body = response.json()
        assert body["candidates"] == []
        assert len(body["below_threshold_payees"]) == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("year", [2025, 2026])
    @pytest.mark.parametrize("tool", ["w2-reconciliation", "form-1099", "book-to-tax"])
    async def test_the_export_header_names_the_chosen_year(self, tool, year):
        path = f"/audit/{tool}/export.csv"
        response = await _request("POST", path, json=_payload(path, year))
        assert response.status_code == 200, response.text
        rows = list(csv.reader(io.StringIO(response.text)))
        assert [f"Tax year {year}"] in rows[:3]


class TestOptions:
    @pytest.mark.asyncio
    async def test_w2_options(self, unsigned_2027):
        body = (await _request("GET", "/audit/w2-reconciliation/supported-years")).json()
        assert body["tax_years"] == [2025, 2026]
        assert body["awaiting_sign_off"] == [2027]
        assert body["earlier_years"] == []
        assert body["figures_for_earlier_years"] is None

    @pytest.mark.asyncio
    async def test_1099_options_offer_earlier_years_on_the_2025_table(self, unsigned_2027):
        body = (await _request("GET", "/audit/form-1099/supported-years")).json()
        assert body["tax_years"] == [2025, 2026]
        assert body["awaiting_sign_off"] == [2027]
        assert body["earlier_years"] == [2022, 2023, 2024]
        assert body["figures_for_earlier_years"] == 2025
        assert all(tfs.table_year_for("form_1099", y) == 2025 for y in body["earlier_years"])

    @pytest.mark.parametrize("tool", tax_tables.TOOLS)
    def test_sign_off_moves_2027_into_the_years_to_run(self, signed_2027, tool):
        options = tfs.tax_year_options(tool)
        assert options["tax_years"] == [2025, 2026, 2027]
        assert options["awaiting_sign_off"] == []
        assert tfs.figure_sources(tool)["tax_year"] == 2027

    @pytest.mark.parametrize("tool", tax_tables.TOOLS)
    def test_the_sources_default_is_never_an_unsigned_year(self, unsigned_2027, tool):
        sources = tfs.figure_sources(tool)
        assert sources["tax_year"] == 2026
        assert sources["signed_off"] is True


def test_the_social_security_maximum_for_2027():
    w2 = tax_tables.TABLES[2027].w2
    assert w2 is not None
    assert (w2.ss_wage_base.value * w2.ss_rate.value).quantize(Decimal("0.01")) == Decimal("11922.60")
