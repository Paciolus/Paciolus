"""
Sprint 994: the practice settings API saves what the settings screen sends.

The settings page and the tool settings drawer send weighted_materiality and
the four testing threshold sections (je / ap / payroll / three-way match) to
PUT /settings/practice. Before Sprint 994 the request model did not declare
them, so Pydantic dropped them, the route returned 200 and the screen said
"Settings saved successfully!" while nothing was stored.

These tests go through the real endpoint: save, read back with GET, then run
the analysis route and check the result discloses the saved value.
"""

from __future__ import annotations

import json

import httpx
import pytest

from tests.test_sprint_836_saved_thresholds import _ap_csv, _gl_csv, _payroll_csv, _twm_files


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.request(method, path, **kwargs)


async def _put(body: dict) -> httpx.Response:
    return await _request("PUT", "/settings/practice", json=body)


async def _get() -> httpx.Response:
    return await _request("GET", "/settings/practice")


def _message(response: httpx.Response) -> str:
    body = response.json()
    return body.get("message") or str(body.get("detail"))


# (settings field, value to save, route, files factory, expected settings_applied)
_TESTING_CASES = [
    (
        "je_testing_config",
        {"round_amount_threshold": 50000},
        "/audit/journal-entries",
        lambda: {"file": ("gl.csv", _gl_csv(), "text/csv")},
        {"round_amount_threshold": 50000.0},
    ),
    (
        "ap_testing_config",
        {"round_amount_threshold": 50000},
        "/audit/ap-payments",
        lambda: {"file": ("ap.csv", _ap_csv(), "text/csv")},
        {"round_amount_threshold": 50000.0},
    ),
    (
        "payroll_testing_config",
        {"round_amount_threshold": 50000},
        "/audit/payroll-testing",
        lambda: {"file": ("pr.csv", _payroll_csv(), "text/csv")},
        {"round_amount_threshold": 50000.0},
    ),
    (
        "three_way_match_config",
        {"date_window_days": 60},
        "/audit/three-way-match",
        _twm_files,
        {"date_window_days": 60},
    ),
]

_WEIGHTED = {
    "account_weights": {
        "asset": 1.0,
        "liability": 1.2,
        "equity": 2.0,
        "revenue": 1.3,
        "expense": 0.8,
        "unknown": 1.0,
    },
    "balance_sheet_weight": 1.1,
    "income_statement_weight": 0.9,
    "enabled": True,
}


@pytest.mark.usefixtures("bypass_csrf")
class TestSaveReloadRun:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("field", "value", "route", "files", "applied"),
        _TESTING_CASES,
        ids=[c[0] for c in _TESTING_CASES],
    )
    async def test_saved_through_the_endpoint_reloads_and_reaches_the_analysis(
        self, override_auth_verified, field, value, route, files, applied
    ):
        before = await _request("POST", route, files=files())
        assert before.status_code == 200, before.text
        assert before.json()["settings_applied"] == {}

        saved = await _put({field: value})
        assert saved.status_code == 200, saved.text
        assert saved.json()[field] == value

        reloaded = await _get()
        assert reloaded.status_code == 200, reloaded.text
        assert reloaded.json()[field] == value

        run = await _request("POST", route, files=files())
        assert run.status_code == 200, run.text
        assert run.json()["settings_applied"] == applied
        assert run.json()["settings_ignored"] == []

    @pytest.mark.asyncio
    async def test_weighted_materiality_is_saved_and_reloaded(self, override_auth_verified):
        # No analysis route applies weighted materiality today (see the
        # Sprint 994 report); this proves the save and the reload only.
        saved = await _put({"weighted_materiality": _WEIGHTED})
        assert saved.status_code == 200, saved.text
        assert saved.json()["weighted_materiality"] == _WEIGHTED

        reloaded = await _get()
        assert reloaded.json()["weighted_materiality"] == _WEIGHTED

    @pytest.mark.asyncio
    async def test_get_returns_the_five_fields_for_a_new_user(self, override_auth_verified):
        body = (await _get()).json()
        assert body["weighted_materiality"]["enabled"] is False
        for field in ("je_testing_config", "ap_testing_config", "payroll_testing_config", "three_way_match_config"):
            assert body[field] is None

    @pytest.mark.asyncio
    async def test_saving_one_section_keeps_the_others(self, override_auth_verified):
        assert (await _put({"je_testing_config": {"round_amount_threshold": 50000}})).status_code == 200
        assert (await _put({"ap_testing_config": {"round_amount_threshold": 7000}})).status_code == 200
        assert (await _put({"default_export_format": "excel"})).status_code == 200
        body = (await _get()).json()
        assert body["je_testing_config"] == {"round_amount_threshold": 50000}
        assert body["ap_testing_config"] == {"round_amount_threshold": 7000}
        assert body["default_export_format"] == "excel"


@pytest.mark.usefixtures("bypass_csrf")
class TestRejectedAtSave:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("field", "value", "fragment"),
        [
            ("je_testing_config", {"round_amount_threshold": "lots"}, "round_amount_threshold"),
            ("je_testing_config", {"retired_threshold": 3}, "retired_threshold"),
            ("je_testing_config", {"single_user_volume_pct": 0}, "greater than 0"),
            ("je_testing_config", {"holiday_additional_dates": [1]}, "each run"),
            ("ap_testing_config", {"vendor_variation_threshold": 1.5}, "between 0 and 1"),
            ("payroll_testing_config", {"enable_benford": "yes"}, "true or false"),
            ("three_way_match_config", {"date_window_days": 400}, "between 0 and 365"),
            ("three_way_match_config", {"amount_tolerance": None}, "must be a number"),
        ],
    )
    async def test_a_value_the_engine_would_ignore_is_refused_with_a_clear_message(
        self, override_auth_verified, field, value, fragment
    ):
        response = await _put({field: value})
        assert response.status_code == 422, response.text
        assert fragment in _message(response)
        assert (await _get()).json()[field] is None, "nothing was stored"

    @pytest.mark.asyncio
    async def test_a_refused_section_stores_nothing_from_the_same_request(self, override_auth_verified):
        response = await _put(
            {
                "default_export_format": "excel",
                "je_testing_config": {"round_amount_threshold": 50000},
                "ap_testing_config": {"round_amount_threshold": -1},
            }
        )
        assert response.status_code == 422
        body = (await _get()).json()
        assert body["default_export_format"] == "pdf"
        assert body["je_testing_config"] is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "weighted",
        [
            {**_WEIGHTED, "balance_sheet_weight": 9.0},
            {**_WEIGHTED, "account_weights": {**_WEIGHTED["account_weights"], "equity": 0.01}},
            {**_WEIGHTED, "account_weights": {"goodwill": 1.0}},
            {**_WEIGHTED, "colour": "red"},
        ],
        ids=["statement-weight-out-of-range", "account-weight-out-of-range", "unknown-category", "unknown-key"],
    )
    async def test_invalid_weighted_materiality_is_refused(self, override_auth_verified, weighted):
        response = await _put({"weighted_materiality": weighted})
        assert response.status_code == 422, response.text
        assert "weighted materiality" in _message(response).lower()
        assert (await _get()).json()["weighted_materiality"]["enabled"] is False

    @pytest.mark.asyncio
    async def test_an_unknown_top_level_key_is_refused(self, override_auth_verified):
        response = await _put({"default_export_format": "excel", "jee_testing_config": {}})
        assert response.status_code == 422
        assert (await _get()).json()["default_export_format"] == "pdf"


# Every key and value the settings screen sends today, defaults and presets
# (frontend/src/types/settings.ts). Unknown keys are refused, so each of these
# must be accepted.
_FRONTEND_JE = {
    "balance_tolerance": 0.01,
    "round_amount_threshold": 10000,
    "round_amount_max_flags": 50,
    "unusual_amount_stddev": 3.0,
    "unusual_amount_min_entries": 5,
    "benford_min_entries": 300,
    "weekend_posting_enabled": True,
    "weekend_large_amount_threshold": 10000,
    "month_end_days": 3,
    "month_end_volume_multiplier": 2.0,
    "single_user_volume_pct": 0.25,
    "single_user_max_flags": 20,
    "after_hours_enabled": True,
    "after_hours_start": 18,
    "after_hours_end": 6,
    "after_hours_large_threshold": 10000,
    "numbering_gap_enabled": True,
    "numbering_gap_min_size": 2,
    "backdate_enabled": True,
    "backdate_days_threshold": 30,
    "suspicious_keyword_enabled": True,
    "suspicious_keyword_threshold": 0.60,
}
_FRONTEND_AP = {
    "duplicate_tolerance": 0.01,
    "check_number_gap_enabled": True,
    "check_number_gap_min_size": 2,
    "round_amount_threshold": 10000,
    "payment_before_invoice_enabled": True,
    "duplicate_days_window": 30,
    "invoice_reuse_check": True,
    "unusual_amount_stddev": 3.0,
    "weekend_payment_enabled": True,
    "high_frequency_vendor_enabled": True,
    "vendor_variation_enabled": True,
    "threshold_proximity_enabled": True,
    "suspicious_keyword_enabled": True,
    "suspicious_keyword_threshold": 0.60,
}
_FRONTEND_PAYROLL = {
    "round_amount_threshold": 10000,
    "check_number_gap_enabled": True,
    "unusual_pay_stddev": 3.0,
    "frequency_enabled": True,
    "frequency_deviation_threshold": 0.50,
    "enable_benford": True,
    "benford_min_entries": 500,
    "enable_ghost": True,
    "ghost_min_indicators": 1,
    "enable_duplicates": True,
    "address_similarity_threshold": 0.90,
    "enable_tax_id_duplicates": True,
}
_FRONTEND_TWM = {
    "amount_tolerance": 0.01,
    "quantity_tolerance": 0.0,
    "date_window_days": 30,
    "fuzzy_vendor_threshold": 0.85,
    "price_variance_threshold": 0.05,
    "enable_fuzzy_matching": True,
    "fuzzy_composite_threshold": 0.70,
}
_PRESETS = {
    "je_testing_config": [
        {
            "round_amount_threshold": 5000,
            "unusual_amount_stddev": 2.5,
            "single_user_volume_pct": 0.15,
            "after_hours_large_threshold": 5000,
            "backdate_days_threshold": 14,
            "suspicious_keyword_threshold": 0.50,
        },
        {
            "round_amount_threshold": 25000,
            "unusual_amount_stddev": 3.5,
            "single_user_volume_pct": 0.40,
            "after_hours_large_threshold": 25000,
            "backdate_days_threshold": 60,
            "suspicious_keyword_threshold": 0.80,
            "numbering_gap_min_size": 5,
        },
    ],
    "ap_testing_config": [
        {
            "round_amount_threshold": 5000,
            "duplicate_days_window": 45,
            "unusual_amount_stddev": 2.5,
            "suspicious_keyword_threshold": 0.50,
        },
        {
            "round_amount_threshold": 25000,
            "duplicate_days_window": 14,
            "unusual_amount_stddev": 3.5,
            "suspicious_keyword_threshold": 0.80,
            "check_number_gap_min_size": 5,
        },
    ],
    "payroll_testing_config": [
        {
            "round_amount_threshold": 5000,
            "unusual_pay_stddev": 2.5,
            "benford_min_entries": 300,
            "address_similarity_threshold": 0.85,
            "frequency_deviation_threshold": 0.30,
        },
        {
            "round_amount_threshold": 25000,
            "unusual_pay_stddev": 3.5,
            "benford_min_entries": 1000,
            "ghost_min_indicators": 3,
            "address_similarity_threshold": 0.95,
            "frequency_deviation_threshold": 0.70,
        },
    ],
    "three_way_match_config": [
        {"date_window_days": 15, "fuzzy_vendor_threshold": 0.90, "price_variance_threshold": 0.01},
        {
            "amount_tolerance": 0.50,
            "quantity_tolerance": 0.05,
            "date_window_days": 60,
            "fuzzy_vendor_threshold": 0.75,
            "price_variance_threshold": 0.10,
        },
    ],
}


def _page_bodies() -> list[dict]:
    base = {
        "default_materiality": {"type": "fixed", "value": 500, "min_threshold": None, "max_threshold": None},
        "show_immaterial_by_default": False,
        "default_fiscal_year_end": "12-31",
        "auto_save_summaries": True,
        "default_export_format": "pdf",
        "weighted_materiality": {
            "account_weights": {
                "asset": 1.0,
                "liability": 1.2,
                "equity": 1.5,
                "revenue": 1.3,
                "expense": 0.8,
                "unknown": 1.0,
            },
            "balance_sheet_weight": 1.0,
            "income_statement_weight": 0.9,
            "enabled": False,
        },
        "je_testing_config": _FRONTEND_JE,
        "ap_testing_config": _FRONTEND_AP,
        "payroll_testing_config": _FRONTEND_PAYROLL,
        "three_way_match_config": _FRONTEND_TWM,
    }
    bodies = [base]
    for i in range(2):
        body = json.loads(json.dumps(base))
        for field, presets in _PRESETS.items():
            body[field] = {**body[field], **presets[i]}
        bodies.append(body)
    return bodies


@pytest.mark.usefixtures("bypass_csrf")
class TestEverythingTheScreenSendsIsAccepted:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("body", _page_bodies(), ids=["defaults", "conservative", "permissive"])
    async def test_the_settings_page_save(self, override_auth_verified, body):
        response = await _put(body)
        assert response.status_code == 200, response.text
        returned = response.json()
        for field in ("weighted_materiality", *_PRESETS):
            assert returned[field] == body[field]

    @pytest.mark.asyncio
    async def test_the_legacy_payroll_key_names_are_accepted(self, override_auth_verified):
        # Settings saved before Sprint 836 used these names; the loader maps them.
        response = await _put({"payroll_testing_config": {"check_gap_enabled": True, "benford_enabled": False}})
        assert response.status_code == 200, response.text

    @pytest.mark.asyncio
    async def test_theme_preference_is_still_accepted(self, override_auth_verified):
        response = await _put({"theme_preference": "oat_obsidian"})
        assert response.status_code == 200, response.text
