"""Sprint 931: going concern indicators are withheld when unclassified balances exceed materiality.

Found 2026-12-11 by the overnight evaluation (``reports/tb-evaluation-2026-12-11.md``, P1-1): accounts the classifier
leaves "unknown" are outside every category total. On a balanced nonprofit TB with a $40,000 surplus, six unclassified
accounts made the going-concern section state "Net loss of $180,000" and "Total equity is negative" as fact.

An unknown account could sit on any side, so no indicator is safe from it. Above materiality the profile is not
evaluated and says why; at or below materiality it is evaluated with a note naming what the totals leave out.
"""

from __future__ import annotations

import logging

import pytest
from pydantic import ValidationError

from audit.pipeline import audit_trial_balance_streaming
from going_concern_engine import compute_going_concern_profile
from pdf.sections.diagnostic import render_going_concern_indicators
from pdf.styles import create_classical_styles
from shared.schemas import GoingConcernInput

# A loss-making picture once unclassified revenue is dropped: assets 100k, liabilities 150k.
_DISTRESSED = dict(
    total_assets=100_000,
    total_liabilities=150_000,
    total_equity=-50_000,
    current_assets=20_000,
    current_liabilities=150_000,
    total_revenue=10_000,
    total_expenses=200_000,
)


class TestEngine:
    def test_unclassified_above_materiality_is_not_evaluated(self):
        report = compute_going_concern_profile(
            **_DISTRESSED, materiality_threshold=10_000, unclassified_count=6, unclassified_abs_balance=1_220_000
        )
        assert report.evaluated is False
        assert report.indicators == []
        assert report.indicators_triggered == 0
        assert report.indicators_checked == 0
        note = report.unclassified_note
        assert note.startswith("Going concern indicators were not evaluated: 6 accounts ($1,220,000.00")
        assert "more than materiality ($10,000.00)" in note
        assert "Net loss" not in report.narrative

    def test_no_materiality_set_and_any_unclassified_balance_is_not_evaluated(self):
        report = compute_going_concern_profile(**_DISTRESSED, unclassified_count=1, unclassified_abs_balance=5.0)
        assert report.evaluated is False
        assert "1 account ($5.00 in absolute balance) could not be classified and was left out" in (
            report.unclassified_note
        )
        assert "no materiality threshold was set" in report.unclassified_note

    def test_unclassified_within_materiality_is_evaluated_with_a_note(self):
        report = compute_going_concern_profile(
            **_DISTRESSED, materiality_threshold=10_000, unclassified_count=2, unclassified_abs_balance=10_000
        )
        assert report.evaluated is True
        assert report.indicators_triggered > 0
        assert "2 accounts ($10,000.00 in absolute balance)" in report.unclassified_note
        assert "within materiality ($10,000.00)" in report.unclassified_note
        assert report.unclassified_note in report.narrative

    def test_every_account_unclassified_is_not_evaluated(self):
        # Codex #422: all totals zero must not read as "no indicators".
        report = compute_going_concern_profile(
            total_assets=0,
            total_liabilities=0,
            total_equity=0,
            current_assets=0,
            current_liabilities=0,
            total_revenue=0,
            total_expenses=0,
            materiality_threshold=10_000,
            unclassified_count=2,
            unclassified_abs_balance=200_000,
        )
        assert report.evaluated is False
        assert report.unclassified_note.startswith("Going concern indicators were not evaluated: 2 accounts")

    def test_all_zero_and_nothing_unclassified_is_unchanged(self):
        report = compute_going_concern_profile(
            total_assets=0,
            total_liabilities=0,
            total_equity=0,
            current_assets=0,
            current_liabilities=0,
            total_revenue=0,
            total_expenses=0,
        )
        assert report.evaluated is True
        assert report.narrative == "No financial data available for going concern analysis."

    def test_no_unclassified_accounts_is_unchanged(self):
        report = compute_going_concern_profile(**_DISTRESSED, materiality_threshold=10_000)
        assert report.evaluated is True
        assert report.unclassified_note == ""
        assert report.indicators_checked == 4
        d = report.to_dict()
        assert d["evaluated"] is True and d["unclassified_note"] == ""


# A balanced TB: assets 100k = liabilities 10k + equity 60k + earnings 30k. "Zqxv Receipts" is revenue the classifier
# cannot place. Without it the TB reads as a 50k loss; with it, a 30k profit.
_HEADER = b"Account Name,Debit,Credit\n"
_BODY = (
    b"Cash,100000,\n"
    b"Accounts Payable,,10000\n"
    b"Common Stock,,60000\n"
    b"Sales Revenue,,20000\n"
    b"Salaries Expense,70000,\n"
    b"Zqxv Receipts,,80000\n"
)


def _run(materiality: float) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(_HEADER + _BODY, "gc.csv", materiality_threshold=materiality)
    finally:
        logging.disable(logging.NOTSET)


class TestPipeline:
    def test_material_unclassified_revenue_withholds_the_indicators(self):
        result = _run(10_000)
        assert result["analytics"]["excluded_accounts"]["count"] == 1
        gc = result["going_concern"]
        assert gc["evaluated"] is False
        assert gc["indicators"] == []
        assert "1 account ($80,000.00 in absolute balance)" in gc["unclassified_note"]

    def test_immaterial_unclassified_balance_is_evaluated_with_a_note(self):
        gc = _run(100_000)["going_concern"]
        assert gc["evaluated"] is True
        assert gc["indicators_checked"] == 4
        assert "within materiality ($100,000.00)" in gc["unclassified_note"]


class TestExportAndPdf:
    def _profile(self, **kw) -> dict:
        report = compute_going_concern_profile(**_DISTRESSED, materiality_threshold=10_000, **kw)
        return report.to_dict()

    def test_not_evaluated_profile_round_trips_the_export_schema(self):
        profile = GoingConcernInput.model_validate(
            self._profile(unclassified_count=6, unclassified_abs_balance=1_220_000)
        )
        assert profile.evaluated is False
        assert profile.unclassified_note.startswith("Going concern indicators were not evaluated")

    def test_a_not_evaluated_profile_cannot_carry_indicators(self):
        bad = self._profile(unclassified_count=6, unclassified_abs_balance=1_220_000)
        bad["indicators"] = self._profile()["indicators"]
        bad["indicators_checked"] = len(bad["indicators"])
        bad["indicators_triggered"] = sum(1 for i in bad["indicators"] if i["triggered"])
        with pytest.raises(ValidationError, match="not evaluated"):
            GoingConcernInput.model_validate(bad)

    def test_profile_from_before_931_still_validates(self):
        legacy = self._profile()
        del legacy["evaluated"], legacy["unclassified_note"]
        assert GoingConcernInput.model_validate(legacy).evaluated is True

    @staticmethod
    def _pdf_text(gc: dict) -> str:
        story: list = []
        render_going_concern_indicators(story, create_classical_styles(), {"going_concern": gc})
        return " ".join(getattr(f, "text", "") for f in story)

    def test_pdf_prints_the_reason_not_the_indicators(self):
        text = self._pdf_text(self._profile(unclassified_count=6, unclassified_abs_balance=1_220_000))
        assert "Going concern indicators were not evaluated" in text
        assert "No going concern indicators identified" not in text
        assert "Indicators Triggered" not in text
        assert "Net Liability Position" not in text

    def test_pdf_prints_the_note_when_nothing_is_triggered(self):
        healthy = compute_going_concern_profile(
            total_assets=1_000_000,
            total_liabilities=400_000,
            total_equity=600_000,
            current_assets=300_000,
            current_liabilities=150_000,
            total_revenue=800_000,
            total_expenses=700_000,
            materiality_threshold=10_000,
            unclassified_count=1,
            unclassified_abs_balance=500,
        ).to_dict()
        text = self._pdf_text(healthy)
        assert "No going concern indicators identified" in text
        assert "within materiality ($10,000.00)" in text


class TestExcelKeyRatios:
    @staticmethod
    def _ratios_tab_text(result: dict) -> str:
        import io

        from openpyxl import load_workbook

        from excel_generator import generate_workpaper

        wb = load_workbook(io.BytesIO(generate_workpaper(result, "gc")))
        ws = wb["Key Ratios"]
        return " ".join(str(c.value) for r in ws.iter_rows() for c in r if c.value is not None)

    def test_key_ratios_tab_says_what_the_ratios_exclude(self):
        text = self._ratios_tab_text(_run(10_000))
        assert "1 unclassified account ($80,000.00 absolute balance) is excluded from these ratios" in text

    def test_key_ratios_tab_has_no_note_when_everything_is_classified(self):
        result = _run(10_000)
        result["analytics"]["excluded_accounts"] = {"count": 0, "total_abs_balance": 0.0}
        assert "excluded from these ratios" not in self._ratios_tab_text(result)

    def test_export_schema_types_the_excluded_accounts(self):
        from shared.schemas import AnalyticsInput

        parsed = AnalyticsInput.model_validate({"excluded_accounts": {"count": "2", "total_abs_balance": 12.5}})
        assert parsed.excluded_accounts is not None and parsed.excluded_accounts.count == 2
