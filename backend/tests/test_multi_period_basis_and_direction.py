"""Multi-period comparison figures against hand-computed answers.

The figures below are hand-computed for a fictional light manufacturer (FY2024 prior, FY2025 current, FY2025
budget). Every account is typed the way the trial balance tool types it — through the shared classifier — so
the tests exercise the same path the page uses.

- MP-1  memo Ratio Trends from every account, via the TB tool's ratio engine
- MP-3  three-way: budget-only accounts are kept
- MP-4  display (economic) basis on the response, CSV and memo
- MP-8  each period's balance check
- MP-9  budget over/under by direction; balance-sheet rows neutral
- MP-11 a labelled TOTAL row equal to the column sums is dropped at upload
- MP-13 composite score: de minimis, lead sheet A cash, variance/contra sign changes
- MP-14 an upload whose every amount reads zero is refused
- MP-15 de minimis floor on significance
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal

import pytest

from account_classifier import AccountClassifier
from audit.pipeline import audit_trial_balance_streaming
from multi_period_comparison import (
    DE_MINIMIS_BASIS_ENGAGEMENT,
    DE_MINIMIS_BASIS_MATERIALITY,
    SignificanceTier,
    classify_significance,
    compare_three_periods,
    compare_trial_balances,
    compute_period_ratio_inputs,
    export_movements_csv,
)
from multi_period_memo_generator import compute_apc_diagnostic_score, derive_score_inputs, generate_multi_period_memo
from ratio_engine import RatioEngine, extract_category_totals
from shared.diagnostic_response_schemas import MovementSummaryResponse, ThreeWayMovementSummaryResponse
from shared.intake_utils import detect_totals_row

_CLASSIFIER = AccountClassifier()


def _acct(name: str, balance: float, acct_type: str | None = None) -> dict:
    """A payload account (debit-positive balance) typed as the TB tool types it."""
    t = acct_type or _CLASSIFIER.classify(name).category.value
    return {
        "account": name,
        "debit": balance if balance > 0 else 0.0,
        "credit": -balance if balance < 0 else 0.0,
        "type": t,
    }


# (name, prior, current, budget) — the report's revenue, cost-of-sales, marketing and
# other-income rows, plus enough of the rest to exercise the traps it found
# ("Salaries - Sales" is not revenue, "Bank Service Charges" is not cash, ...).
ROWS: list[tuple[str, float | None, float | None, float | None]] = [
    ("Cash - Operating Account", 245_000.0, -18_500.0, 150_000.0),
    ("Petty Cash", 50.0, 500.0, 500.0),
    ("Cash - Payroll Account", 35_000.0, 41_250.0, 40_000.0),
    ("Raw Materials Inventory", 610_000.0, 655_000.0, 640_000.0),
    ("Accrued Payroll", -88_000.0, -94_500.0, -92_000.0),
    ("Sales Tax Payable", -17_400.0, -19_800.0, -18_000.0),
    ("Prepaid Software Subscriptions", 9_600.0, 14_400.0, 12_000.0),
    ("Equipment Note Payable", -210_000.0, -275_000.0, -250_000.0),
    ("Product Revenue", -8_200_000.0, -9_100_000.0, -9_500_000.0),
    ("Service Revenue", -640_000.0, -712_000.0, -700_000.0),
    ("Freight Revenue", -94_000.0, -101_000.0, -100_000.0),
    ("Sales Returns and Allowances", 118_000.0, 131_000.0, 125_000.0),
    ("Sales Discounts", 61_000.0, 70_500.0, 66_000.0),
    ("Interest Income", -14_200.0, -17_800.0, -15_000.0),
    ("Gain on Sale of Assets", 0.0, -12_500.0, 0.0),
    ("Cost of Goods Sold - Materials", 3_480_000.0, 3_910_000.0, 3_900_000.0),
    ("Cost of Goods Sold - Direct Labor", 1_260_000.0, 1_395_000.0, 1_380_000.0),
    ("Manufacturing Overhead Applied", 905_000.0, 990_000.0, 980_000.0),
    ("Freight In", 142_000.0, 161_000.0, 150_000.0),
    ("Purchase Price Variance", -8_200.0, 23_400.0, 0.0),
    ("Inventory Shrinkage", 21_000.0, 26_500.0, 22_000.0),
    ("Standard Cost Variance", 12_000.0, -4_100.0, 0.0),
    ("Salaries - Sales", 540_000.0, 602_000.0, 590_000.0),
    ("Legal Fees", 46_000.0, 118_000.0, 50_000.0),
    ("Advertising", 96_000.0, 121_000.0, 110_000.0),
    ("Trade Shows", 38_000.0, 44_000.0, 40_000.0),
    ("Website and Digital Marketing", 27_000.0, 33_500.0, 30_000.0),
    ("Software Subscriptions", 41_000.0, 56_000.0, 50_000.0),
    ("Bank Service Charges", 12.5, 187.5, 150.0),
    ("Sponsorships", None, None, 45_000.0),  # budget-only
]


def _period(index: int) -> list[dict]:
    return [_acct(name, vals[index]) for name, *vals in ROWS if vals[index] is not None]


PRIOR = _period(0)
CURRENT = _period(1)
BUDGET = _period(2)
MATERIALITY = 50_000.0


def _movement(summary_dict: dict, name: str) -> dict:
    return next(m for m in summary_dict["all_movements"] if m["account_name"] == name)


# =============================================================================
# Ratio trends — every account, the TB tool's engine
# =============================================================================


class TestRatioTrends:
    def test_hand_computed_figures(self):
        """Report: GPM 33.6% → 33.1%, net sales 8,755,000 / 9,711,500, COGS 5,811,800 / 6,501,800."""
        prior = compute_period_ratio_inputs(PRIOR)
        current = compute_period_ratio_inputs(CURRENT)
        assert prior["net_sales"] == pytest.approx(8_755_000.0)
        assert current["net_sales"] == pytest.approx(9_711_500.0)
        assert prior["cost_of_goods_sold"] == pytest.approx(5_811_800.0)
        assert current["cost_of_goods_sold"] == pytest.approx(6_501_800.0)
        assert prior["gross_margin_percent"] == 33.6
        assert current["gross_margin_percent"] == 33.1
        growth = (current["net_sales"] - prior["net_sales"]) / prior["net_sales"] * 100
        assert round(growth, 1) == 10.9
        assert prior["marketing_expense"] == pytest.approx(161_000.0)
        assert current["marketing_expense"] == pytest.approx(198_500.0)
        assert round((198_500 - 161_000) / 161_000 * 100, 1) == 23.3

    def test_comparison_response_carries_ratio_trends(self):
        result = compare_trial_balances(PRIOR, CURRENT, "FY2024", "FY2025", MATERIALITY).to_dict()
        validated = MovementSummaryResponse.model_validate(result).model_dump()
        assert validated["ratio_trends"]["prior"]["gross_margin_percent"] == 33.6
        assert validated["ratio_trends"]["current"]["gross_margin_percent"] == 33.1

    def test_memo_prints_hand_computed_ratios(self):
        from pypdf import PdfReader

        result = compare_trial_balances(PRIOR, CURRENT, "FY2024", "FY2025", MATERIALITY).to_dict()
        pdf = generate_multi_period_memo(result)
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
        assert "Gross Profit Margin 33.6% 33.1% -0.5pp" in text
        assert "Revenue Growth Rate (net sales)" in text and "10.9%" in text
        assert "Marketing expenditure increased 23.3%" in text
        assert "50.8%" not in text and "Cash as % of Total Assets" not in text


class TestSharedEngineCostOfSales:
    """These accounts belong in COGS, and interest income and gains stay out of the
    gross-margin base."""

    @pytest.mark.parametrize(
        "name",
        [
            "Freight In",
            "Manufacturing Overhead Applied",
            "Purchase Price Variance",
            "Inventory Shrinkage",
            "Standard Cost Variance",
            "Sponsorships",
        ],
    )
    def test_classified_as_expense(self, name):
        assert _CLASSIFIER.classify(name).category.value == "expense"

    @pytest.mark.parametrize("name", ["Inventory Reserve", "Raw Materials Inventory", "Freight Revenue"])
    def test_neighbours_unchanged(self, name):
        assert _CLASSIFIER.classify(name).category.value in ("asset", "revenue")

    def test_gross_margin_on_net_sales_with_full_cost_of_sales(self):
        balances = {
            a["account"]: {"debit": Decimal(str(a["debit"])), "credit": Decimal(str(a["credit"]))} for a in PRIOR
        }
        types = {a["account"]: a["type"] for a in PRIOR}
        totals = extract_category_totals(balances, types)
        assert totals.cost_of_goods_sold == Decimal("5811800")
        assert totals.other_income == Decimal("14200")
        assert totals.net_sales == Decimal("8755000")
        assert RatioEngine(totals).calculate_gross_margin().value == 33.6


# =============================================================================
# Budget-only accounts
# =============================================================================


class TestBudgetOnly:
    def test_budget_only_row_is_kept_and_totalled(self):
        three = compare_three_periods(PRIOR, CURRENT, BUDGET, materiality_threshold=MATERIALITY).to_dict()
        assert three["budget_only_accounts"] == ["Sponsorships"]
        assert three["movements_by_type"]["budget_only"] == 1
        row = _movement(three, "Sponsorships")
        assert row["movement_type"] == "budget_only"
        assert (row["prior_balance"], row["current_balance"]) == (0.0, 0.0)
        assert row["budget_variance"]["budget_balance"] == 45_000.0
        assert row["budget_variance"]["variance_amount"] == -45_000.0
        assert row["lead_sheet"] == "N"
        # Lead-sheet budget totals now foot to the uploaded budget.
        budget_net = sum(a["debit"] - a["credit"] for a in BUDGET)
        assert sum(ls["budget_total"] for ls in three["lead_sheet_summaries"]) == pytest.approx(budget_net)
        n_sheet = next(ls for ls in three["lead_sheet_summaries"] if ls["lead_sheet"] == "N")
        assert any(m["account_name"] == "Sponsorships" for m in n_sheet["movements"])
        ThreeWayMovementSummaryResponse.model_validate(three)

    def test_csv_lists_budget_only_row(self):
        three = compare_three_periods(PRIOR, CURRENT, BUDGET, materiality_threshold=MATERIALITY)
        rows = list(csv.reader(io.StringIO(export_movements_csv(three, include_budget=True, budget_data=True))))
        sponsorships = next(r for r in rows if r and r[0] == "Sponsorships")
        assert sponsorships[7] == "budget_only"
        assert sponsorships[9:13] == ["45000.00", "-45000.00", "-100.0%", "favorable"]


# =============================================================================
# Display (economic) basis everywhere
# =============================================================================


class TestDisplayBasis:
    def test_two_way_response_keeps_display_fields(self):
        result = compare_trial_balances(PRIOR, CURRENT, materiality_threshold=MATERIALITY).to_dict()
        dumped = MovementSummaryResponse.model_validate(result).model_dump(mode="json")
        revenue = _movement(dumped, "Product Revenue")
        assert revenue["movement_type"] == "increase"
        assert float(revenue["display_change_amount"]) == 900_000.0
        assert round(revenue["display_change_percent"], 1) == 11.0
        assert revenue["is_credit_normal"] is True

    def test_a_contra_account_that_grew_is_an_increase(self):
        # Returns 10 -> 20 Dr: +10, 100%. Accumulated depreciation 100 -> 150 Cr: +50, 50%.
        # Interest income 40 -> 60 Cr sits with other items: +20, 50%.
        def period(returns, depreciation, interest):
            return [
                {"account": "Sales Returns", "type": "revenue", "debit": returns, "credit": 0},
                {"account": "Accumulated Depreciation", "type": "asset", "debit": 0, "credit": depreciation},
                {"account": "Interest Income", "type": "revenue", "debit": 0, "credit": interest},
            ]

        result = compare_trial_balances(period(10, 100, 40), period(20, 150, 60)).to_dict()
        for name, amount, percent in (
            ("Sales Returns", 10.0, 100.0),
            ("Accumulated Depreciation", 50.0, 50.0),
            ("Interest Income", 20.0, 50.0),
        ):
            movement = _movement(result, name)
            assert movement["movement_type"] == "increase", name
            assert float(movement["display_change_amount"]) == amount, name
            assert movement["display_change_percent"] == percent, name

    def test_csv_change_columns_on_display_basis(self):
        summary = compare_trial_balances(PRIOR, CURRENT, materiality_threshold=MATERIALITY)
        rows = list(csv.reader(io.StringIO(export_movements_csv(summary))))
        revenue = next(r for r in rows if r and r[0] == "Product Revenue")
        assert revenue[3:8] == ["-8200000.00", "-9100000.00", "900000.00", "11.0%", "increase"]
        payroll = next(r for r in rows if r and r[0] == "Accrued Payroll")
        assert payroll[5:8] == ["6500.00", "7.4%", "increase"]

    def test_memo_table_on_display_basis(self):
        from pypdf import PdfReader

        result = compare_trial_balances(PRIOR, CURRENT, materiality_threshold=MATERIALITY).to_dict()
        text = "\n".join(
            p.extract_text() or "" for p in PdfReader(io.BytesIO(generate_multi_period_memo(result))).pages
        )
        assert "Product Revenue $8,200,000.00 Cr $9,100,000.00 Cr $900,000.00 +11.0% Increase" in text
        assert "Product Revenue (+11.0%)" in text


# =============================================================================
# Period balance check
# =============================================================================


class TestPeriodBalances:
    def test_out_of_balance_period_flagged(self):
        current = [*CURRENT, _acct("Unposted Difference", 47_250.0, "asset")]
        result = compare_trial_balances(PRIOR, current, "FY2024", "FY2025").to_dict()
        by_period = {pb["period"]: pb for pb in result["period_balances"]}
        assert by_period["current"]["balanced"] is False
        assert by_period["current"]["label"] == "FY2025"
        assert by_period["prior"]["balanced"] == (abs(sum(a["debit"] - a["credit"] for a in PRIOR)) < 0.01)

    def test_budget_imbalance_and_memo_scope(self):
        from pypdf import PdfReader

        budget = [*BUDGET, _acct("Plug", 12_500.0, "asset")]
        prior = [*PRIOR, _acct("Retained Earnings", -sum(a["debit"] - a["credit"] for a in PRIOR), "equity")]
        result = compare_three_periods(prior, CURRENT, budget, budget_label="Budget FY2025").to_dict()
        budget_pb = next(pb for pb in result["period_balances"] if pb["period"] == "budget")
        expected = sum(a["debit"] - a["credit"] for a in budget)
        assert budget_pb["difference"] == pytest.approx(expected)
        assert budget_pb["balanced"] is False
        text = "\n".join(
            p.extract_text() or "" for p in PdfReader(io.BytesIO(generate_multi_period_memo(result))).pages
        )
        assert "Budget FY2025 out of balance by" in text


# =============================================================================
# Over/under by direction; balance sheet neutral
# =============================================================================


class TestBudgetDirection:
    def test_revenue_below_budget_is_unfavorable_not_over(self):
        prior = [_acct("Product Revenue", -8_200_000.0), _acct("Legal Fees", 46_000.0), _acct("Cash", 1_000.0)]
        current = [_acct("Product Revenue", -9_100_000.0), _acct("Legal Fees", 118_000.0), _acct("Cash", 2_000.0)]
        budget = [_acct("Product Revenue", -9_500_000.0), _acct("Legal Fees", 50_000.0), _acct("Cash", 1_500.0)]
        result = compare_three_periods(prior, current, budget, materiality_threshold=MATERIALITY)
        revenue = next(m for m in result.all_movements if m["account_name"] == "Product Revenue")
        assert revenue["budget_variance"]["variance_direction"] == "unfavorable"
        # Revenue $400k under budget: "under" and unfavorable. Legal fees $68k over: "over", unfavorable.
        assert result.accounts_under_budget == 1
        assert result.accounts_over_budget == 1
        assert result.accounts_unfavorable == 2
        assert result.accounts_favorable == 0
        assert result.accounts_budget_neutral == 1  # Cash
        rev_sheet = next(ls for ls in result.lead_sheet_summaries if ls.lead_sheet_category == "Revenue")
        assert rev_sheet.budget_variance_direction == "unfavorable"


# =============================================================================
# MP-11 / MP-14: shared upload parser
# =============================================================================

_HEADER = "Account Number,Account Name,Debit,Credit"
_ROWS = ["1010,Cash,1000.00,", "4000,Revenue,,600.00", "2000,Accounts Payable,,400.00"]


def _upload(lines: list[str]) -> dict:
    data = ("\n".join([_HEADER, *lines]) + "\n").encode()
    return audit_trial_balance_streaming(data, "tb.csv")


class TestLabelledTotalsRow:
    def test_total_row_equal_to_sums_is_dropped_and_reported(self):
        result = _upload([*_ROWS, ',TOTAL,"1,000.00","1,000.00"'])
        assert result["total_debits"] == "1000.00"
        assert result["total_credits"] == "1000.00"
        assert all(a["account"].strip().upper() != "TOTAL" for a in result["all_accounts"])
        assert result["data_quality"]["totals_rows_excluded"] == 1
        assert result["data_quality"]["totals_row_labels"] == ["TOTAL"]

    @pytest.mark.parametrize("label", ["Grand Total", "Totals", "total:"])
    def test_other_total_labels(self, label):
        result = _upload([*_ROWS, f",{label},1000.00,1000.00"])
        assert result["total_debits"] == "1000.00"

    def test_total_row_not_equal_to_sums_is_kept(self):
        result = _upload([*_ROWS, ",TOTAL,250.00,"])
        assert result["total_debits"] == "1250.00"
        assert result["data_quality"]["totals_rows_excluded"] == 0

    def test_total_row_mid_file_is_kept(self):
        result = _upload([_ROWS[0], ",TOTAL,1000.00,1000.00", *_ROWS[1:], "1020,Petty Cash,0,", "1030,Bank,0,"])
        assert result["data_quality"]["totals_rows_excluded"] == 0

    def test_preflight_rule_agrees(self):
        columns = ["Account Number", "Account Name", "Debit", "Credit"]
        rows = [
            {"Account Number": "1010", "Account Name": "Cash", "Debit": "1000.00", "Credit": ""},
            {"Account Number": "4000", "Account Name": "Revenue", "Debit": "", "Credit": "600.00"},
            {"Account Number": "2000", "Account Name": "Accounts Payable", "Debit": "", "Credit": "400.00"},
            {"Account Number": "", "Account Name": "TOTAL", "Debit": "1,000.00", "Credit": "1,000.00"},
        ]
        assert detect_totals_row(rows, columns, "Debit", "Credit") == 3
        rows[3]["Debit"] = "999.00"
        assert detect_totals_row(rows, columns, "Debit", "Credit") is None


class TestAllAmountsZero:
    def test_european_format_refused_or_read_correctly(self):
        """1.234,50 is one thousand two hundred thirty-four and a half.

        A success must carry the right amounts; a failure must be the all-amounts-zero refusal. Skipping on
        success would let a wrong read (1.23, 1234.5 on one side only, 0) pass.
        """
        result = _upload(['1010,Cash,"1.234,50",', '4000,Revenue,,"1.234,50"'])
        if result["status"] == "success":
            assert result["total_debits"] == "1234.50"
            assert result["total_credits"] == "1234.50"
            amounts = {a["account"]: (a["debit"], a["credit"]) for a in result["all_accounts"]}
            assert amounts["1010 — Cash"] == (Decimal("1234.50"), Decimal("0"))
            assert amounts["4000 — Revenue"] == (Decimal("0"), Decimal("1234.50"))
            return
        assert result["status"] == "failed"
        assert result["failure_reason"] == "all_amounts_zero"
        assert "read as zero" in result["message"]

    def test_zero_amount_file_refused(self):
        result = _upload(["1010,Cash,0,0", "4000,Revenue,0,0"])
        assert result["status"] == "failed"
        assert result["failure_reason"] == "all_amounts_zero"

    def test_some_zero_rows_still_accepted(self):
        result = _upload([*_ROWS, "1020,Petty Cash,0,0"])
        assert result["status"] == "success"


# =============================================================================
# De minimis floor
# =============================================================================


class TestDeMinimis:
    def test_tiny_swings_are_minor_with_materiality(self):
        result = compare_trial_balances(PRIOR, CURRENT, materiality_threshold=MATERIALITY).to_dict()
        assert _movement(result, "Petty Cash")["significance"] == "minor"  # +$450, +900%
        assert _movement(result, "Bank Service Charges")["significance"] == "minor"  # +$175, +1,400%
        assert result["active_thresholds"]["de_minimis_amount"] == 2_500.0
        assert result["active_thresholds"]["de_minimis_basis"] == DE_MINIMIS_BASIS_MATERIALITY

    def test_new_account_under_floor_is_minor(self):
        result = compare_trial_balances(
            [_acct("Cash", 100_000.0)],
            [_acct("Cash", 100_000.0), _acct("Petty Cash - Branch", 300.0)],
            materiality_threshold=MATERIALITY,
        ).to_dict()
        assert _movement(result, "Petty Cash - Branch")["significance"] == "minor"

    def test_no_materiality_no_floor(self):
        result = compare_trial_balances(PRIOR, CURRENT).to_dict()
        assert _movement(result, "Petty Cash")["significance"] == "significant"
        assert result["active_thresholds"]["de_minimis_amount"] == 0.0

    def test_engagement_clearly_trivial_wins(self):
        result = compare_trial_balances(
            PRIOR, CURRENT, materiality_threshold=MATERIALITY, de_minimis=100.0, de_minimis_basis="x"
        ).to_dict()
        assert _movement(result, "Petty Cash")["significance"] == "significant"
        assert result["active_thresholds"]["de_minimis_basis"] == "x"

    def test_classify_significance_floor(self):
        assert classify_significance(450.0, 900.0, MATERIALITY, de_minimis=2_500.0) == SignificanceTier.MINOR
        assert classify_significance(2_500.0, 900.0, MATERIALITY, de_minimis=2_500.0) == SignificanceTier.SIGNIFICANT

    def test_route_resolves_engagement_clearly_trivial(self, monkeypatch):
        import engagement_manager
        from routes import multi_period as route

        class _Eng:
            materiality_amount = 40_000

        class _Mgr:
            def __init__(self, db):
                pass

            def get_engagement(self, user_id, engagement_id):
                return _Eng() if engagement_id == 7 else None

            def compute_materiality(self, eng):
                return {"trivial_threshold": 2_000.0}

        monkeypatch.setattr(engagement_manager, "EngagementManager", _Mgr)
        assert route._engagement_clearly_trivial(7, 1, None) == 2_000.0
        assert route._engagement_clearly_trivial(8, 1, None) is None
        assert route._engagement_clearly_trivial(None, 1, None) is None
        assert DE_MINIMIS_BASIS_ENGAGEMENT == "engagement_clearly_trivial"


# =============================================================================
# Composite score inputs
# =============================================================================


class TestCompositeScore:
    def _inputs(self) -> dict:
        result = compare_trial_balances(PRIOR, CURRENT, materiality_threshold=MATERIALITY).to_dict()
        return derive_score_inputs(
            result["significant_movements"],
            result["lead_sheet_summaries"],
            result["ratio_trends"],
            result["active_thresholds"],
            material_count=result["movements_by_significance"]["material"],
            dormant_count=len(result["dormant_accounts"]),
        )

    def test_variance_sign_changes_score_nothing(self):
        inputs = self._inputs()
        # Cash - Operating into overdraft counts; Purchase Price / Standard Cost Variance do not.
        assert inputs["sign_change_count"] == 1

    def test_cash_signal_uses_lead_sheet_a(self):
        # Petty Cash +900% does not score; cash as a whole fell.
        assert self._inputs()["cash_increase_pct"] < 0

    def test_ratio_inputs_from_engine(self):
        inputs = self._inputs()
        assert inputs["cogs_growth_vs_revenue"] is True  # 11.9% vs 10.9%
        assert inputs["single_account_revenue_pct"] == pytest.approx(9_100_000 / 9_711_500)

    def test_dormant_under_floor_scores_nothing(self):
        inputs = derive_score_inputs([], [], None, {"de_minimis_amount": 2_500.0}, material_count=0, dormant_count=3)
        assert inputs["dormant_count"] == 0
        assert compute_apc_diagnostic_score(**inputs) == 0
