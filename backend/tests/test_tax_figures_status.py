"""
Sprint 856 (793b): the tax-figures banner, and the council's hard date.

Four things are pinned here:

1. Each banner says what its engine's tables actually hold. If a table gains or
   loses a year, the banner test fails so the wording is revisited, not left
   stale.
2. The frontend copy (``frontend/src/content/tax-figures.ts``) matches the
   backend text verbatim, so the page and the export say the same thing.
3. Each covered tool's CSV export carries its banner as the first line (pinned
   in ``test_w2_reconciliation_routes.py`` / ``test_form_1099_routes.py``).
4. The council decision (no tool runs on unconfirmed 2026 figures), enforced per
   year since Sprint 912: ``AVAILABLE_TAX_YEARS`` may list a year from 2026 on
   only with a recorded practitioner confirmation for that year. The rule holds on
   every date, so it no longer turns CI red on 2026-12-16.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

import tax_figures_status as tfs
from form_1099_engine import THRESHOLDS_BY_TABLE_YEAR, FormType
from w2_reconciliation_engine import STATUTORY_LIMITS_BY_YEAR

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_COPY = REPO_ROOT / "frontend" / "src" / "content" / "tax-figures.ts"


# ---------------------------------------------------------------------------
# 1. Each banner is true of its engine
# ---------------------------------------------------------------------------


class TestBannerMatchesTables:
    def test_w2_banner_claims_2025_only_and_the_table_is_2025_only(self):
        assert sorted(STATUTORY_LIMITS_BY_YEAR) == [2025], (
            "W-2 statutory tables changed. Rewrite W2_TAX_FIGURES_BANNER (backend/tax_figures_status.py and "
            "frontend/src/content/tax-figures.ts) to match the years now tabulated, then update this test."
        )
        assert "tax year 2025 only" in tfs.W2_TAX_FIGURES_BANNER
        assert "refused" in tfs.W2_TAX_FIGURES_BANNER

    def test_1099_banner_claims_2025_only_and_only_2025_runs(self):
        """Sprint 912: the engine still holds the 2026 table, but the app runs 2025 only."""
        assert tfs.AVAILABLE_TAX_YEARS["form_1099"] == (2025,), (
            "Form 1099 years changed. Rewrite FORM_1099_TAX_FIGURES_BANNER (backend and frontend) and the "
            "Tax year 2025 only label, then update this test."
        )
        assert set(tfs.AVAILABLE_TAX_YEARS["form_1099"]) <= set(THRESHOLDS_BY_TABLE_YEAR)
        assert "tax year 2025 only" in tfs.FORM_1099_TAX_FIGURES_BANNER
        assert "$2,000" in tfs.FORM_1099_TAX_FIGURES_BANNER
        # The banner names the 2026 $2,000 thresholds as waiting; the table must still hold them.
        nec_2026 = next(i for i in THRESHOLDS_BY_TABLE_YEAR[2026] if i.form_type == FormType.NEC)
        assert nec_2026.amount == Decimal("2000")

    def test_w2_available_years_are_its_tables(self):
        assert tfs.AVAILABLE_TAX_YEARS["w2_reconciliation"] == tuple(sorted(STATUTORY_LIMITS_BY_YEAR))

    def test_scope_label_matches_available_years(self):
        for tool, years in tfs.AVAILABLE_TAX_YEARS.items():
            assert years == (2025,), f"{tool}: rewrite TAX_YEAR_SCOPE_LABEL (backend + tool-ledger.ts)"
        assert tfs.TAX_YEAR_SCOPE_LABEL == "Tax year 2025 only"

    def test_every_covered_tool_has_a_banner_and_a_confirmation_slot(self):
        assert (
            set(tfs.TAX_FIGURES_BANNERS)
            == set(tfs.PRACTITIONER_CONFIRMATIONS)
            == {
                "w2_reconciliation",
                "form_1099",
            }
        )
        for banner in tfs.TAX_FIGURES_BANNERS.values():
            assert banner.endswith("Verify before relying.")


# ---------------------------------------------------------------------------
# 2. Frontend copy matches
# ---------------------------------------------------------------------------


def _frontend_constant(name: str, path: Path = FRONTEND_COPY) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(rf"export const {name}\s*=\s*'([^']*)'", text)
    assert match, f"{name} not found as a single-quoted string in {path}"
    return match.group(1)


@pytest.mark.parametrize(
    "name, backend_text",
    [
        ("W2_TAX_FIGURES_BANNER", tfs.W2_TAX_FIGURES_BANNER),
        ("FORM_1099_TAX_FIGURES_BANNER", tfs.FORM_1099_TAX_FIGURES_BANNER),
    ],
)
def test_frontend_banner_matches_backend(name, backend_text):
    assert _frontend_constant(name) == backend_text


def test_frontend_scope_label_matches_backend_and_marks_exactly_the_covered_tools():
    """Sprint 912: the catalog label is the backend's, and the ledger flags the covered tools only."""
    ledger = REPO_ROOT / "frontend" / "src" / "content" / "tool-ledger.ts"
    assert _frontend_constant("TAX_YEAR_SCOPE_LABEL", ledger) == tfs.TAX_YEAR_SCOPE_LABEL
    text = ledger.read_text(encoding="utf-8")
    entries = text.split("\n  {")[1:]  # one chunk per TOOL_LEDGER entry
    flagged = {re.search(r"id: '(\w+)'", e).group(1) for e in entries if "taxYearScoped: true" in e}
    assert flagged == set(tfs.AVAILABLE_TAX_YEARS)


# ---------------------------------------------------------------------------
# 4. The council decision, per year (Sprint 912)
# ---------------------------------------------------------------------------


class TestPerYearRule:
    def test_2026_listed_without_confirmation_is_overdue(self, monkeypatch):
        monkeypatch.setattr(tfs, "PRACTITIONER_CONFIRMATIONS", {"w2_reconciliation": None, "form_1099": None})
        monkeypatch.setitem(tfs.AVAILABLE_TAX_YEARS, "form_1099", (2025, 2026))
        assert tfs.tools_overdue_for_confirmation(date(2026, 12, 1)) == ["form_1099"]
        assert tfs.tools_overdue_for_confirmation(date(2027, 1, 5)) == ["form_1099"]

    def test_2026_listed_with_confirmation_is_fine(self, monkeypatch):
        confirmation = tfs.PractitionerConfirmation(
            confirmed_by="Example CPA", confirmed_on=date.today(), tax_year=2026
        )
        monkeypatch.setattr(tfs, "PRACTITIONER_CONFIRMATIONS", {"w2_reconciliation": None, "form_1099": confirmation})
        monkeypatch.setitem(tfs.AVAILABLE_TAX_YEARS, "form_1099", (2025, 2026))
        assert tfs.tools_overdue_for_confirmation(date(2027, 1, 5)) == []

    def test_2025_only_is_never_overdue(self):
        for day in (date(2026, 12, 15), date(2026, 12, 16), date(2027, 6, 1)):
            assert tfs.tools_overdue_for_confirmation(day) == []

    def test_enforce_refuses_with_the_supported_years(self):
        from fastapi import HTTPException

        tfs.enforce_tax_year_available("form_1099", 2025)
        tfs.enforce_tax_year_available("book_to_tax", 2026)  # not covered: no-op
        with pytest.raises(HTTPException) as exc:
            tfs.enforce_tax_year_available("form_1099", 2026)
        assert exc.value.status_code == 400
        assert exc.value.detail["code"] == "TAX_YEAR_UNAVAILABLE"
        assert exc.value.detail["tax_years"] == [2025]

    def test_recorded_confirmations_are_for_2026(self):
        for tool, confirmation in tfs.PRACTITIONER_CONFIRMATIONS.items():
            if confirmation is not None:
                assert confirmation.tax_year == 2026, tool
                assert confirmation.confirmed_by.strip(), tool


def test_council_decision_no_tool_runs_unconfirmed_2026_figures():
    """Reads the real date, but since Sprint 912 the rule does not depend on it."""
    overdue = tfs.tools_overdue_for_confirmation(date.today())
    assert not overdue, (
        f"COUNCIL DECISION (2026-10-28, Sprint 856 item 5 / Sprint 793b): no tool may run 2026 figures that no "
        f"practitioner has confirmed. AVAILABLE_TAX_YEARS lists a 2026+ year without a confirmation for: "
        f"{', '.join(overdue)}. Record the practitioner's confirmation in PRACTITIONER_CONFIRMATIONS, or take "
        f"the year out of AVAILABLE_TAX_YEARS."
    )
