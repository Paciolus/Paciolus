"""
Sprint 860 (CEO decision 2026-12-05): users can see where each statutory figure came from.

* ``GET /audit/w2-reconciliation/sources`` and ``GET /audit/form-1099/sources``
  return, for a tax year, each figure's label, value, citation, IRS document URL
  and the quoted sentence, plus the sign-off and the date the sources were read.
  Gated like the tools themselves.
* Each tool's CSV export ends with the same sources block, after the data;
  the first line is still the tax-figures banner.
"""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta

import httpx
import pytest

import tax_figures_status as tfs
import tax_tables
from auth import require_current_user, require_verified_user
from database import get_db
from main import app
from models import User, UserTier


def _user(db_session, tier: UserTier, email: str) -> User:
    user = User(
        email=email,
        name="Sources",
        hashed_password="$2b$12$fakehashvalue",
        tier=tier,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def professional_user(db_session):
    return _user(db_session, UserTier.PROFESSIONAL, "pro_sources@example.com")


@pytest.fixture
def free_user(db_session):
    return _user(db_session, UserTier.FREE, "free_sources@example.com")


def _override(user, db_session):
    app.dependency_overrides[require_current_user] = lambda: user
    app.dependency_overrides[require_verified_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session


async def _get(path: str, user, db_session) -> httpx.Response:
    _override(user, db_session)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.get(path)
    finally:
        app.dependency_overrides.clear()


async def _post(path: str, payload: dict, user, db_session) -> httpx.Response:
    _override(user, db_session)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.post(path, json=payload)
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# The endpoint
# ---------------------------------------------------------------------------


class TestSourcesEndpoint:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("year", [2025, 2026])
    async def test_w2_sources_list_every_figure_with_its_document_and_sentence(
        self, professional_user, db_session, year
    ):
        response = await _get(f"/audit/w2-reconciliation/sources?tax_year={year}", professional_user, db_session)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["tool"] == "w2_reconciliation"
        assert body["tax_year"] == body["figures_from_tax_year"] == year
        w2 = tax_tables.TABLES[year].w2
        assert w2 is not None
        assert {f["key"] for f in body["figures"]} == set(w2.figures())
        for row in body["figures"]:
            figure = w2.figures()[row["key"]]
            assert row["value"] == format(figure.value.normalize(), "f")
            assert row["source_url"] == figure.source_url
            assert row["excerpt"] == figure.excerpt
            assert row["display_value"] in row["excerpt"]
            assert row["label"]
        assert body["signed_off"] is True
        assert body["signed_off_by"] == "Collin McGee"
        assert body["signed_off_on"] == "2026-12-05"
        assert body["sources_read_on"] == {2025: "2026-12-05", 2026: "2026-11-24"}[year]
        assert body["sign_off_line"].startswith(f"Tax year {year} figures signed off by Collin McGee on 2026-12-05.")

    @pytest.mark.asyncio
    async def test_1099_sources_for_an_early_year_name_the_table_applied(self, professional_user, db_session):
        response = await _get("/audit/form-1099/sources?tax_year=2019", professional_user, db_session)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["tax_year"] == 2019
        assert body["figures_from_tax_year"] == 2025
        keys = [f["key"] for f in body["figures"]]
        assert keys[0] == "1099-NEC box 1"
        assert "1099-MISC box 10" in keys
        nec = body["figures"][0]
        assert nec["display_value"] == "$600"
        assert nec["source_url"] == "https://www.irs.gov/pub/irs-prior/i1099mec--2025.pdf"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("path", ["/audit/form-1099/sources", "/audit/w2-reconciliation/sources"])
    async def test_without_a_year_the_latest_year_a_run_can_use(self, professional_user, db_session, path, monkeypatch):
        monkeypatch.setattr(tfs, "_today", lambda: tfs.UNSIGNED_GRACE_UNTIL + timedelta(days=1))
        response = await _get(path, professional_user, db_session)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["built_in_years"] == [2025, 2026, 2027]
        signed = [y for y in body["built_in_years"] if tax_tables.is_signed_off(body["tool"], y)]
        assert body["tax_year"] == body["figures_from_tax_year"] == max(signed)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "path", ["/audit/form-1099/sources?tax_year=2028", "/audit/w2-reconciliation/sources?tax_year=2024"]
    )
    async def test_a_year_without_figures_is_not_available(self, professional_user, db_session, path):
        response = await _get(path, professional_user, db_session)
        assert response.status_code == 400, response.text
        assert response.json()["detail"]["code"] == "TAX_YEAR_NOT_AVAILABLE"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "path", ["/audit/form-1099/sources?tax_year=2025", "/audit/w2-reconciliation/sources?tax_year=2025"]
    )
    async def test_gated_like_the_tool(self, free_user, db_session, path):
        response = await _get(path, free_user, db_session)
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "TIER_LIMIT_EXCEEDED"

    @pytest.mark.asyncio
    async def test_requires_a_signed_in_user(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/audit/form-1099/sources?tax_year=2025")
        assert response.status_code == 401

    def test_published_in_the_openapi_schema(self):
        paths = app.openapi()["paths"]
        for path in ("/audit/w2-reconciliation/sources", "/audit/form-1099/sources"):
            schema = paths[path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
            assert schema["$ref"].endswith("/TaxFigureSourcesResponse")

    def test_an_unsigned_year_says_so(self, monkeypatch):
        monkeypatch.setitem(
            tax_tables.TABLES,
            2026,
            tax_tables.TaxYearTable(
                tax_year=2026,
                w2=tax_tables.TABLES[2026].w2,
                form_1099=tax_tables.TABLES[2026].form_1099,
                sources_read_on=date(2026, 11, 24),
            ),
        )
        sources = tfs.figure_sources("form_1099", 2026)
        assert sources["signed_off"] is False
        assert sources["signed_off_by"] is None
        assert sources["sign_off_line"] == (
            "Tax year 2026 figures are not yet signed off by a practitioner. Sources read 2026-11-24."
        )


# ---------------------------------------------------------------------------
# The CSV sources block
# ---------------------------------------------------------------------------


def _rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def _sources_block(rows: list[list[str]]) -> list[list[str]]:
    start = rows.index([tfs.SOURCES_SECTION_TITLE])
    end = rows.index(["METHODOLOGY"])  # Sprint 1103: the methodology record follows
    return rows[start + 1 : end - 1]


def _w2_payload(**extra) -> dict:
    return {
        "tax_year": 2025,
        "employees": [
            {
                "employee_id": "E001",
                "employee_name": "Alice",
                "federal_wages": "80000.00",
                "federal_withholding": "12000.00",
                "ss_wages": "80000.00",
                "ss_tax_withheld": "4960.00",
                "medicare_wages": "80000.00",
                "medicare_tax_withheld": "1160.00",
            }
        ],
        **extra,
    }


@pytest.mark.usefixtures("bypass_csrf")
class TestCsvSourcesBlock:
    @pytest.mark.asyncio
    async def test_1099_csv_ends_with_the_sources(self, professional_user, db_session):
        payload = {
            "tax_year": 2026,
            "vendors": [{"vendor_id": "V1", "vendor_name": "Payee", "tin": "12-3456789", "entity_type": "llc"}],
            "payments": [{"vendor_id": "V1", "amount": "2500.00"}],
        }
        response = await _post("/audit/form-1099/export.csv", payload, professional_user, db_session)
        assert response.status_code == 200, response.text
        rows = _rows(response.text)
        assert rows[0] == [tfs.FORM_1099_TAX_FIGURES_BANNER]
        block = _sources_block(rows)
        assert block[0] == ["Figure", "Value", "Citation", "Source URL", "Quoted sentence"]
        figures = block[1:-1]
        assert len(figures) == len(tax_tables.TABLES[2026].form_1099 or ())
        assert figures[0][:2] == ["1099-NEC box 1: Nonemployee compensation", "$2,000"]
        assert figures[0][3] == "https://www.irs.gov/instructions/i1099mec"
        assert block[-1] == [tfs.sign_off_line("form_1099", 2026)]

    @pytest.mark.asyncio
    async def test_w2_csv_ends_with_the_sources(self, professional_user, db_session):
        response = await _post("/audit/w2-reconciliation/export.csv", _w2_payload(), professional_user, db_session)
        assert response.status_code == 200, response.text
        rows = _rows(response.text)
        assert rows[0] == [tfs.W2_TAX_FIGURES_BANNER]
        figures = _sources_block(rows)[1:-1]
        assert ["Social Security wage base", "$176,100"] == figures[0][:2]
        assert figures[0][3] == "https://www.irs.gov/pub/irs-prior/p15--2025.pdf"
        assert len(figures) == len(tax_tables.TABLES[2025].w2.figures())  # type: ignore[union-attr]

    @pytest.mark.asyncio
    async def test_w2_figure_supplied_with_the_request_is_not_credited_to_the_irs(self, professional_user, db_session):
        payload = _w2_payload(statutory_limits={"ss_wage_base": "180000", "hsa_self_only_limit": "4500"})
        response = await _post("/audit/w2-reconciliation/export.csv", payload, professional_user, db_session)
        assert response.status_code == 200, response.text
        by_label = {row[0]: row for row in _sources_block(_rows(response.text))[1:-1]}
        assert by_label["Social Security wage base"][1:] == ["Supplied with the request", "", "", ""]
        assert by_label["HSA limit, self-only coverage"][1] == "Supplied with the request"
        assert by_label["Medicare tax rate (employee)"][1] == "1.45%"

    @pytest.mark.asyncio
    async def test_w2_full_override_uses_no_built_in_figures(self, professional_user, db_session):
        limits = {
            "ss_wage_base": "190000",
            "ss_rate": "0.062",
            "medicare_rate": "0.0145",
            "additional_medicare_rate": "0.009",
            "additional_medicare_threshold": "200000",
            "hsa_self_only_limit": "4500",
            "hsa_family_limit": "9000",
            "limit_401k_elective": "25000",
            "limit_401k_catchup_50": "8000",
            "limit_401k_catchup_60_63": "11250",
            "limit_simple_ira": "17500",
        }
        payload = _w2_payload(statutory_limits=limits)
        payload["tax_year"] = 2027
        response = await _post("/audit/w2-reconciliation/export.csv", payload, professional_user, db_session)
        assert response.status_code == 200, response.text
        block = _sources_block(_rows(response.text))
        assert block == [["No built-in figures were used: this run applied the figures supplied with the request."]]
