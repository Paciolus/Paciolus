"""
Financial ratio calculations and analysis using standard accounting formulas.

IFRS/GAAP Compatibility Notes:
-----------------------------
These ratios are calculated using standard formulas applicable under both US GAAP
and IFRS. However, the underlying account classifications may differ between
frameworks, particularly for:

- Inventory valuation (LIFO permitted under US GAAP, prohibited under IFRS)
- Asset revaluations (permitted under IFRS, prohibited under US GAAP)
- Lease accounting (converged post-2019, but presentation differences remain)
- R&D capitalization (IFRS permits development cost capitalization)
- Provision recognition thresholds (IFRS has lower threshold)

See docs/STANDARDS.md for detailed framework comparison.
"""

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Optional

import standards_registry
from security_utils import log_secure_operation
from shared.keyword_match import any_word_in
from shared.monetary import BALANCE_TOLERANCE, quantize_monetary

# =============================================================================
# Threshold Constants
# =============================================================================

DAYS_IN_YEAR = 365

# Sprint 898 / A-F5 (CEO 2026-11-30): a trial balance is not always 12 months.
# Ratios that set a period-to-date flow (revenue, COGS, net income) against a
# balance read as if the period were a year; a 6-month TB doubles DSO. Until a
# period-length input exists, those ratios say so.
PERIOD_BASIS_NOTE = "Assumes the trial balance covers 12 months; not annualized."
PERIOD_SENSITIVE_RATIOS = frozenset(
    {
        "return_on_assets",
        "return_on_equity",
        "dso",
        "dpo",
        "dio",
        "ccc",
        "asset_turnover",
        "inventory_turnover",
        "receivables_turnover",
        # industry ratios (industry_ratios.py)
        "days_inventory_outstanding",
        "gmroi",
        "revenue_per_employee",
    }
)


def with_period_basis_note(key: str, result: "RatioResult") -> "RatioResult":
    """Append ``PERIOD_BASIS_NOTE`` to a calculated period-sensitive ratio's interpretation."""
    if key not in PERIOD_SENSITIVE_RATIOS or not result.is_calculable:
        return result
    return dataclasses.replace(
        result, interpretation=f"{result.interpretation}. {PERIOD_BASIS_NOTE}".replace("..", ".")
    )


# Current Ratio thresholds
CURRENT_RATIO_STRONG = 2.0
CURRENT_RATIO_ADEQUATE = 1.0
CURRENT_RATIO_WARNING = 0.5

# Quick Ratio thresholds
QUICK_RATIO_STRONG = 1.0
QUICK_RATIO_WARNING = 0.5

# Debt-to-Equity thresholds
DTE_CONSERVATIVE = 0.5
DTE_BALANCED = 1.0
DTE_MODERATE = 2.0

# Gross Margin thresholds (%)
GROSS_MARGIN_STRONG = 50
GROSS_MARGIN_MODERATE = 30
GROSS_MARGIN_LOW = 15

# Net Profit Margin thresholds (%)
NET_MARGIN_STRONG = 20
NET_MARGIN_MODERATE = 10
NET_MARGIN_LOW = 5

# Operating Margin thresholds (%)
OP_MARGIN_STRONG = 25
OP_MARGIN_MODERATE = 15
OP_MARGIN_ADEQUATE = 10
OP_MARGIN_LOW = 5

# ROA thresholds (%)
ROA_STRONG = 15
ROA_MODERATE = 10
ROA_ADEQUATE = 5

# ROE thresholds (%)
ROE_STRONG = 20
ROE_MODERATE = 15
ROE_ADEQUATE = 10

# DSO thresholds (days)
DSO_EXCELLENT = 30
DSO_GOOD = 45
DSO_MODERATE = 60
DSO_POOR = 90

# Interest Coverage Ratio thresholds (Sprint 624)
INTEREST_COVERAGE_ADEQUATE = Decimal("3.0")
INTEREST_COVERAGE_WATCH = Decimal("1.5")

# DPO thresholds (industry-generic)
DPO_EXCELLENT = 30
DPO_MODERATE = 60
DPO_EXTENDED = 90

# DIO thresholds (industry-generic)
DIO_EXCELLENT = 30
DIO_MODERATE = 60
DIO_EXTENDED = 90

# CCC threshold — negative CCC below this signals aggressive financing
CCC_NEGATIVE_THRESHOLD = -30
CCC_SHORT = 30
CCC_MODERATE = 60
CCC_EXTENDED = 90

# Equity Ratio thresholds
EQUITY_RATIO_STRONG = 0.5
EQUITY_RATIO_MODERATE = 0.3

# Long-Term Debt Ratio thresholds (lower is better)
LT_DEBT_CONSERVATIVE = 0.2
LT_DEBT_MODERATE = 0.4

# Asset Turnover thresholds (higher is better)
ASSET_TURNOVER_STRONG = 2.0
ASSET_TURNOVER_ADEQUATE = 1.0

# Inventory Turnover thresholds (times/year, higher is better)
INV_TURNOVER_STRONG = 8.0
INV_TURNOVER_ADEQUATE = 4.0

# Receivables Turnover thresholds (times/year, higher is better)
REC_TURNOVER_STRONG = 12.0
REC_TURNOVER_ADEQUATE = 6.0

# Momentum classification thresholds (percentage points)
MOMENTUM_ACCELERATION = 2.0
MOMENTUM_CHANGE = 1.0

# Confidence scoring stddev thresholds
STDDEV_HIGH_CONFIDENCE = 5
STDDEV_MEDIUM_CONFIDENCE = 10
STDDEV_LOW_CONFIDENCE = 20


class TrendDirection(str, Enum):
    """Direction of change for variance calculations."""

    POSITIVE = "positive"  # Favorable change
    NEGATIVE = "negative"  # Unfavorable change
    NEUTRAL = "neutral"  # No significant change


# Sprint 886 (OUT-09): the unit of each ratio's ``value``, matching its
# ``display_value``: "ratio" (2.25), "percent" (value 40.0 = 40.0%),
# "times" (3.10x) and "days" (45 days).
RATIO_UNITS: dict[str, str] = {
    "current_ratio": "ratio",
    "quick_ratio": "ratio",
    "debt_to_equity": "ratio",
    "gross_margin": "percent",
    "net_profit_margin": "percent",
    "operating_margin": "percent",
    "interest_coverage": "times",
    "return_on_assets": "percent",
    "return_on_equity": "percent",
    "dso": "days",
    "dpo": "days",
    "dio": "days",
    "ccc": "days",
    "equity_ratio": "ratio",
    "long_term_debt_ratio": "ratio",
    "asset_turnover": "times",
    "inventory_turnover": "times",
    "receivables_turnover": "times",
}


@dataclass
class RatioResult:
    """Result of a ratio calculation with interpretation."""

    name: str
    value: Optional[float]
    display_value: str
    is_calculable: bool
    interpretation: str
    threshold_status: str  # "above_threshold", "at_threshold", "below_threshold", "neutral"

    def __post_init__(self) -> None:
        """Coerce Decimal ratio values to float (ratios are dimensionless statistics)."""
        if self.value is not None and not isinstance(self.value, float):
            object.__setattr__(self, "value", float(self.value))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "display_value": self.display_value,
            "is_calculable": self.is_calculable,
            "interpretation": self.interpretation,
            "threshold_status": self.threshold_status,
        }


@dataclass
class VarianceResult:
    """Result of a variance calculation between two diagnostic runs."""

    metric_name: str
    current_value: float
    previous_value: float
    change_amount: float
    change_percent: float
    direction: TrendDirection
    display_text: str

    def __post_init__(self) -> None:
        """Coerce any Decimal values to float (variances are display-only statistics)."""
        for f in ("current_value", "previous_value", "change_amount", "change_percent"):
            val = getattr(self, f)
            if not isinstance(val, float):
                object.__setattr__(self, f, float(val))

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "current_value": self.current_value,
            "previous_value": self.previous_value,
            "change_amount": self.change_amount,
            "change_percent": self.change_percent,
            "direction": self.direction.value,
            "display_text": self.display_text,
        }


@dataclass
class CategoryTotals:
    """Aggregate totals by account category — Decimal for monetary precision."""

    total_assets: Decimal = Decimal("0")
    current_assets: Decimal = Decimal("0")
    inventory: Decimal = Decimal("0")
    accounts_receivable: Decimal = Decimal("0")  # Sprint 53: For DSO calculation
    accounts_payable: Decimal = Decimal("0")  # Sprint 293: For DPO calculation
    total_liabilities: Decimal = Decimal("0")
    current_liabilities: Decimal = Decimal("0")
    total_equity: Decimal = Decimal("0")
    total_revenue: Decimal = Decimal("0")
    cost_of_goods_sold: Decimal = Decimal("0")
    total_expenses: Decimal = Decimal("0")
    operating_expenses: Decimal = Decimal("0")  # Sprint 26: For Operating Profit Margin
    interest_expense: Decimal = Decimal("0")  # Sprint 624: For Interest Coverage Ratio
    # Sprint 917 (MP-1): the part of total_revenue that is not sales (interest
    # income, gains). Gross margin uses ``net_sales`` = total_revenue - other_income.
    other_income: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        """Coerce any float/int/str inputs to Decimal for monetary precision."""
        for f in (
            "total_assets",
            "current_assets",
            "inventory",
            "accounts_receivable",
            "accounts_payable",
            "total_liabilities",
            "current_liabilities",
            "total_equity",
            "total_revenue",
            "cost_of_goods_sold",
            "total_expenses",
            "operating_expenses",
            "interest_expense",
            "other_income",
        ):
            val = getattr(self, f)
            if not isinstance(val, Decimal):
                object.__setattr__(self, f, Decimal(str(val)))

    def to_dict(self) -> dict[str, str]:
        return {
            "total_assets": str(quantize_monetary(self.total_assets)),
            "current_assets": str(quantize_monetary(self.current_assets)),
            "inventory": str(quantize_monetary(self.inventory)),
            "accounts_receivable": str(quantize_monetary(self.accounts_receivable)),
            "accounts_payable": str(quantize_monetary(self.accounts_payable)),
            "total_liabilities": str(quantize_monetary(self.total_liabilities)),
            "current_liabilities": str(quantize_monetary(self.current_liabilities)),
            "total_equity": str(quantize_monetary(self.total_equity)),
            "total_revenue": str(quantize_monetary(self.total_revenue)),
            "cost_of_goods_sold": str(quantize_monetary(self.cost_of_goods_sold)),
            "total_expenses": str(quantize_monetary(self.total_expenses)),
            "operating_expenses": str(quantize_monetary(self.operating_expenses)),
            "interest_expense": str(quantize_monetary(self.interest_expense)),
            "other_income": str(quantize_monetary(self.other_income)),
        }

    @property
    def net_sales(self) -> Decimal:
        """Sprint 917: revenue less non-sales income (interest, gains) — the gross-margin base."""
        return self.total_revenue - self.other_income

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CategoryTotals":
        def _to_decimal(v: Any) -> Decimal:
            """Convert string or numeric value to Decimal (handles to_dict str output)."""
            if v is None:
                return Decimal("0")
            return Decimal(str(v))

        return cls(
            total_assets=_to_decimal(data.get("total_assets", 0)),
            current_assets=_to_decimal(data.get("current_assets", 0)),
            inventory=_to_decimal(data.get("inventory", 0)),
            accounts_receivable=_to_decimal(data.get("accounts_receivable", 0)),
            accounts_payable=_to_decimal(data.get("accounts_payable", 0)),
            total_liabilities=_to_decimal(data.get("total_liabilities", 0)),
            current_liabilities=_to_decimal(data.get("current_liabilities", 0)),
            total_equity=_to_decimal(data.get("total_equity", 0)),
            total_revenue=_to_decimal(data.get("total_revenue", 0)),
            cost_of_goods_sold=_to_decimal(data.get("cost_of_goods_sold", 0)),
            total_expenses=_to_decimal(data.get("total_expenses", 0)),
            operating_expenses=_to_decimal(data.get("operating_expenses", 0)),
            interest_expense=_to_decimal(data.get("interest_expense", 0)),
            other_income=_to_decimal(data.get("other_income", 0)),
        )


# ─────────────────────────────────────────────────────────────────────
# Equity basis for ratios (Sprint 832 — CEO-approved methodology change)
# ─────────────────────────────────────────────────────────────────────
#
# Basis (general accounting principle): closing entries transfer the period's
# net income (revenue less expenses) to retained earnings. Until they are
# posted, a trial balance still carries that profit or loss in its revenue and
# expense accounts, so the equity accounts alone exclude it. A balance sheet
# prepared at the same date presents equity *including* the period's result
# (equity presentation: FASB ASC 505, Equity; IAS 1, Presentation of Financial
# Statements). Every equity-based ratio is therefore computed on equity plus
# any current-period earnings that have not yet been closed.
#
# `CategoryTotals.total_equity` keeps its meaning — the sum of the equity
# accounts as they stand — because it is also a public API input and is
# persisted on diagnostic summaries. The adjustment is derived here, at ratio
# time, and `audit.classification.validate_balance_sheet_equation` uses the
# same function, so the accounting-equation check and the ratios cannot
# disagree about what equity is.
#
# PACIOLUS CONVENTION (idempotency): the totals carry no flag saying whether
# the books are closed, so the rule infers it:
#   1. Current-period earnings = total_revenue − total_expenses, the same sign
#      convention as `validate_balance_sheet_equation` (both totals are carried
#      as positive natural-balance amounts by `extract_category_totals`). On a
#      closed trial balance both are zero, so the adjustment is zero.
#   2. If the totals already satisfy Assets = Liabilities + Equity *without*
#      the earnings (within BALANCE_TOLERANCE), the earnings are already inside
#      equity — e.g. a caller supplied closed balance-sheet equity alongside
#      income-statement figures — and the adjustment is zero. Adding them again
#      would double count.
#   3. Otherwise the earnings are treated as unclosed and added. This is the
#      shape a trial balance produces: an unclosed TB satisfies
#      A = L + E + (R − X), and one with unclassified accounts satisfies
#      neither identity, in which case the TB reading (unclosed) is assumed.


def unclosed_earnings_adjustment(
    total_assets: Decimal | float,
    total_liabilities: Decimal | float,
    total_equity: Decimal | float,
    current_period_earnings: Decimal | float,
) -> Decimal:
    """Current-period earnings not yet closed into equity (see the block above).

    Scalar form so surfaces that do not hold a ``CategoryTotals`` (the
    financial-statements PDF) apply the identical rule.
    """
    earnings = Decimal(str(current_period_earnings))
    if earnings == 0:
        return Decimal("0")
    gap_without_earnings = Decimal(str(total_assets)) - Decimal(str(total_liabilities)) - Decimal(str(total_equity))
    if abs(gap_without_earnings) < BALANCE_TOLERANCE:
        # Already closed into equity (Paciolus convention, rule 2).
        return Decimal("0")
    return earnings


def unclosed_current_period_earnings(totals: CategoryTotals) -> Decimal:
    """Revenue less expenses still open on the TB, i.e. not yet in equity."""
    return unclosed_earnings_adjustment(
        totals.total_assets,
        totals.total_liabilities,
        totals.total_equity,
        totals.total_revenue - totals.total_expenses,
    )


def effective_equity(totals: CategoryTotals) -> Decimal:
    """Equity on a balance-sheet basis: equity accounts + unclosed earnings."""
    return totals.total_equity + unclosed_current_period_earnings(totals)


def equity_basis_disclosure(adjustment: Decimal | float) -> Optional[str]:
    """One-line disclosure shown wherever equity-based ratios are shown.

    ``None`` when there is nothing to disclose (closed books). The frontend
    renders the same sentence in ``KeyMetricsSection``.
    """
    amount = Decimal(str(adjustment))
    if amount == 0:
        return None
    sign = "-" if amount < 0 else ""
    return (
        f"Equity includes {sign}${abs(amount):,.2f} of unclosed current-period earnings "
        "(revenue less expenses not yet closed to retained earnings); equity-based ratios "
        "use equity on the basis a balance sheet presents it (ASC 505 / IAS 1). "
        f"IAS 1: {standards_registry.get('IAS 1').revision_note}"
    )


@dataclass
class DupontDecomposition:
    """Three-component DuPont decomposition of Return on Equity."""

    net_profit_margin: float
    asset_turnover: float
    equity_multiplier: float
    decomposed_roe: float
    verification_matches: bool
    prior_period_deltas: Optional[dict[str, float]] = None

    def to_dict(self) -> dict[str, Any]:
        # Sprint 829 (round 2, T6): float at the boundary. round(Decimal) is a
        # Decimal, which the TB response's `analytics: dict[str, Any]` serialises
        # as a JSON *string* — and the frontend's formatDupont calls
        # value.toFixed(4) on it, throwing a TypeError for every TB with DuPont.
        result: dict[str, Any] = {
            "net_profit_margin": float(round(self.net_profit_margin, 4)),
            "asset_turnover": float(round(self.asset_turnover, 4)),
            "equity_multiplier": float(round(self.equity_multiplier, 4)),
            "decomposed_roe": float(round(self.decomposed_roe, 4)),
            "verification_matches": self.verification_matches,
        }
        if self.prior_period_deltas is not None:
            result["prior_period_deltas"] = {k: float(round(v, 4)) for k, v in self.prior_period_deltas.items()}
        return result


class RatioEngine:
    """Calculates standard financial ratios from category totals.

    Sprint 681: optional ``prior_period_totals`` enables average-balance
    denominators for ROA / ROE (the textbook formula is
    ``net_income / ((beginning + ending) / 2)``, not
    ``net_income / ending``). When prior-period data is not supplied,
    the ratio falls back to the ending-balance formula and attaches a
    disclosure note to the interpretation. Downstream DSO / DPO / DIO /
    CCC plumbing through routes is follow-up work.
    """

    def __init__(
        self,
        category_totals: CategoryTotals,
        prior_period_totals: Optional[CategoryTotals] = None,
    ):
        self.totals = category_totals
        self.prior_totals = prior_period_totals
        # Sprint 832: every equity-based ratio (debt-to-equity, return on
        # equity, equity ratio, DuPont equity multiplier) reads these two
        # attributes, never `totals.total_equity` directly. See
        # `unclosed_earnings_adjustment` for the basis and the convention.
        self.unclosed_earnings = unclosed_current_period_earnings(category_totals)
        self.equity = category_totals.total_equity + self.unclosed_earnings
        log_secure_operation(
            "ratio_engine_init", f"Initializing ratio calculations with totals: {category_totals.to_dict()}"
        )

    def _average_effective_equity(self) -> tuple[Decimal, bool]:
        """``_average_balance`` for equity, on the effective-equity basis.

        Both ends of the average carry their own unclosed earnings: an
        unclosed prior-period TB is adjusted the same way, a closed one is not.
        """
        if self.prior_totals is None:
            return self.equity, False
        beginning = effective_equity(self.prior_totals)
        if beginning == 0:
            return self.equity, False
        return (beginning + self.equity) / 2, True

    def _average_balance(self, field_name: str) -> tuple[Decimal, bool]:
        """Return ``(denominator, used_average)`` for a balance-sheet field.

        Uses ``(beginning + ending) / 2`` when prior-period totals are
        supplied; otherwise returns the ending value with ``used_average=False``
        so the caller can attach the right disclosure.
        """
        ending = getattr(self.totals, field_name)
        if self.prior_totals is None:
            return ending, False
        beginning = getattr(self.prior_totals, field_name, None)
        if beginning is None or beginning == 0:
            # Partial prior data — fall back to ending, same as no-prior.
            return ending, False
        return (beginning + ending) / 2, True

    # Evaluation P2-4: a component with the wrong sign (credit-balance receivables, a debit-balance
    # payable, credit cost of sales) produced "DSO -6 days - Excellent collection efficiency",
    # "DPO 943 days" (two negatives) and "gross margin 101.3%", all marked calculable. Such a ratio
    # describes a misposting, not the business: it is withheld and the component named.
    _SIGN_LABELS: dict[str, tuple[str, str]] = {
        "accounts_receivable": ("accounts receivable", "a net credit balance"),
        "accounts_payable": ("accounts payable", "a net debit balance"),
        "cost_of_goods_sold": ("cost of goods sold", "a net credit balance"),
        "inventory": ("inventory", "a net credit balance"),
        "total_revenue": ("revenue", "a net debit balance"),
        "net_sales": ("net sales", "a net debit balance"),
        "current_assets": ("current assets", "a negative total"),
        "quick_assets": ("quick assets (current assets less inventory)", "a negative total"),
    }

    def _wrong_sign(self, name: str, **components: Any) -> "RatioResult | None":
        bad = []
        for key, value in components.items():
            if value is not None and value < 0:
                label, condition = self._SIGN_LABELS[key]
                amount = abs(float(value))
                bad.append(f"{label} is {condition} (-${amount:,.2f})")
        if not bad:
            return None
        return RatioResult(
            name=name,
            value=None,
            display_value="N/M",
            is_calculable=False,
            interpretation=("Not meaningful: " + "; ".join(bad) + ". Review the accounts flagged in the anomaly list."),
            threshold_status="neutral",
        )

    def calculate_current_ratio(self) -> RatioResult:
        """
        Current Ratio = Current Assets / Current Liabilities.

        Measures short-term liquidity - ability to pay obligations due within one year.

        IFRS/GAAP Note:
        - Both frameworks require current/non-current classification
        - IFRS allows liquidity-based presentation as alternative
        - Operating cycle definition is consistent across standards
        - Threshold: Generally, ratio >= 1.0 indicates adequate liquidity
        """
        wrong = self._wrong_sign("Current Ratio", current_assets=self.totals.current_assets)
        if wrong:
            return wrong
        if self.totals.current_liabilities == 0:
            return RatioResult(
                name="Current Ratio",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No current liabilities identified",
                threshold_status="neutral",
            )

        ratio = self.totals.current_assets / self.totals.current_liabilities

        # Interpretation thresholds (standard financial analysis)
        if ratio >= CURRENT_RATIO_STRONG:
            health = "above_threshold"
            interpretation = "Strong liquidity position"
        elif ratio >= CURRENT_RATIO_ADEQUATE:
            health = "above_threshold"
            interpretation = "Adequate liquidity to cover short-term obligations"
        elif ratio >= CURRENT_RATIO_WARNING:
            health = "at_threshold"
            interpretation = "May have difficulty covering short-term obligations"
        else:
            health = "below_threshold"
            interpretation = "Potential liquidity risk"

        return RatioResult(
            name="Current Ratio",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_quick_ratio(self) -> RatioResult:
        """
        Quick Ratio = (Current Assets - Inventory) / Current Liabilities.

        Also known as the "Acid Test" ratio. More conservative than current ratio
        as it excludes inventory which may not be quickly convertible to cash.

        IFRS/GAAP Note:
        - LIFO inventory (US GAAP only) may understate inventory, inflating this ratio
        - IFRS prohibits LIFO, requiring FIFO or weighted average
        - When comparing LIFO companies to IFRS, consider LIFO reserve adjustment
        - Threshold: Generally, ratio >= 1.0 indicates strong liquidity
        """
        wrong = self._wrong_sign("Quick Ratio", quick_assets=self.totals.current_assets - self.totals.inventory)
        if wrong:
            return wrong
        if self.totals.current_liabilities == 0:
            return RatioResult(
                name="Quick Ratio",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No current liabilities identified",
                threshold_status="neutral",
            )

        quick_assets = self.totals.current_assets - self.totals.inventory
        ratio = quick_assets / self.totals.current_liabilities

        # Interpretation thresholds
        if ratio >= QUICK_RATIO_STRONG:
            health = "above_threshold"
            interpretation = "Strong quick liquidity position"
        elif ratio >= QUICK_RATIO_WARNING:
            health = "at_threshold"
            interpretation = "Moderate liquidity without inventory liquidation"
        else:
            health = "below_threshold"
            interpretation = "May need to liquidate inventory to cover obligations"

        return RatioResult(
            name="Quick Ratio",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_debt_to_equity(self) -> RatioResult:
        """
        Debt-to-Equity = Total Liabilities / Total Equity.

        Measures financial leverage and long-term solvency. Higher ratios indicate
        greater reliance on debt financing.

        IFRS/GAAP Note:
        - Redeemable preferred stock may be liability (IFRS) vs equity (US GAAP)
        - Compound instruments split differently between frameworks
        - Asset revaluations (IFRS only) increase equity, reducing this ratio
        - Industry norms vary significantly (utilities vs tech)
        - Threshold: Generally, ratio <= 2.0 is considered manageable

        Sprint 832: Total Equity is effective equity — the equity accounts plus
        unclosed current-period earnings (``self.equity``).
        """
        if self.equity == 0:
            return RatioResult(
                name="Debt-to-Equity",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No equity identified",
                threshold_status="neutral",
            )

        # Sprint 806 (finding A-6): sign guard ahead of the threshold ladder.
        # With negative equity the ratio is negative, and a negative number
        # satisfies `ratio <= DTE_CONSERVATIVE` trivially — so an entity with
        # balance-sheet insolvency was reported as "Conservative leverage
        # position" with `threshold_status: "above_threshold"`, which the
        # frontend renders in sage (the positive colour). Measured at assets
        # $500k / liabilities $700k / equity −$200k: debt_to_equity −3.5,
        # "Conservative leverage position", in green.
        #
        # Liabilities exceeding assets is a going-concern indicator under
        # ISA 570. `return_on_equity` and `interest_coverage` already guard the
        # sign; this ratio and `equity_ratio` did not.
        ratio = self.totals.total_liabilities / self.equity

        if self.equity < 0:
            return RatioResult(
                # `float(...)` unlike the neighbouring calls below, which pass a
                # Decimal into a field declared `float | None`. That mismatch is
                # the "Decimal/float boundary" the mypy baseline names, and there
                # are 16 instances of it in this file. Sprint 806 is not the
                # place to migrate them, but it is not the place to add two more
                # either.
                name="Debt-to-Equity",
                value=float(round(ratio, 2)),
                display_value=f"{ratio:.2f}",
                is_calculable=True,
                interpretation=(
                    "Negative equity: liabilities exceed assets (balance-sheet insolvency). "
                    "The ratio is not meaningful as a leverage measure and is a going-concern "
                    "indicator under ISA 570."
                ),
                threshold_status="below_threshold",
            )

        # Interpretation (varies by industry, using general guidelines)
        if ratio <= DTE_CONSERVATIVE:
            health = "above_threshold"
            interpretation = "Conservative leverage position"
        elif ratio <= DTE_BALANCED:
            health = "above_threshold"
            interpretation = "Balanced debt and equity financing"
        elif ratio <= DTE_MODERATE:
            health = "at_threshold"
            interpretation = "Moderately leveraged"
        else:
            health = "below_threshold"
            interpretation = "High financial leverage"

        return RatioResult(
            name="Debt-to-Equity",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_gross_margin(self) -> RatioResult:
        """
        Gross Margin = (Revenue - COGS) / Revenue × 100%.

        Measures profitability before operating expenses. Indicates pricing power
        and production efficiency.

        IFRS/GAAP Note:
        - Revenue recognition largely converged (ASC 606 / IFRS 15) since 2018
        - COGS composition generally consistent across frameworks
        - Freight-out costs may be in COGS (IFRS) or operating expenses (US GAAP)
        - LIFO vs FIFO inventory affects COGS differently
        - Threshold: Industry-dependent; generally >= 30% is healthy
        """
        wrong = self._wrong_sign(
            "Gross Margin", net_sales=self.totals.net_sales, cost_of_goods_sold=self.totals.cost_of_goods_sold
        )
        if wrong:
            return wrong
        if self.totals.cost_of_goods_sold == 0 and self.totals.net_sales > 0:
            # Evaluation P3: "100.0% - Strong gross margin" when no cost of sales was recognised
            # (construction "Job Costs", a nonprofit) — 100% by construction, not a finding.
            return RatioResult(
                name="Gross Margin",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation=(
                    "Cannot calculate: no cost of goods sold identified (a service business, or cost "
                    "accounts the analysis did not recognise)"
                ),
                threshold_status="neutral",
            )
        # Sprint 917 (MP-1): on net sales — interest income and gains are not sales.
        net_sales = self.totals.net_sales
        if net_sales == 0:
            return RatioResult(
                name="Gross Margin",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No revenue identified",
                threshold_status="neutral",
            )

        gross_profit = net_sales - self.totals.cost_of_goods_sold
        margin = (gross_profit / net_sales) * 100

        # Interpretation (varies significantly by industry)
        if margin >= GROSS_MARGIN_STRONG:
            health = "above_threshold"
            interpretation = "Strong gross margin"
        elif margin >= GROSS_MARGIN_MODERATE:
            health = "above_threshold"
            interpretation = "Healthy gross margin"
        elif margin >= GROSS_MARGIN_LOW:
            health = "at_threshold"
            interpretation = "Moderate gross margin"
        else:
            health = "below_threshold"
            interpretation = "Low gross margin - review pricing/costs"

        return RatioResult(
            name="Gross Margin",
            value=round(margin, 1),
            display_value=f"{margin:.1f}%",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_net_profit_margin(self) -> RatioResult:
        """
        Net Profit Margin = (Revenue - Total Expenses) / Revenue × 100%.

        Measures bottom-line profitability after all expenses including interest
        and taxes. The ultimate measure of operational efficiency.

        IFRS/GAAP Note:
        - Extraordinary items prohibited under both frameworks (post-2015)
        - R&D capitalization (IFRS) can shift costs between periods
        - Interest classification may differ (operating vs financing)
        - Tax provisions may differ due to recognition thresholds
        - Threshold: Industry-dependent; generally >= 10% is healthy
        """
        if self.totals.total_revenue == 0:
            return RatioResult(
                name="Net Profit Margin",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No revenue identified",
                threshold_status="neutral",
            )

        net_income = self.totals.total_revenue - self.totals.total_expenses
        margin = (net_income / self.totals.total_revenue) * 100

        # Interpretation thresholds (industry-generic)
        if margin >= NET_MARGIN_STRONG:
            health = "above_threshold"
            interpretation = "Excellent profitability"
        elif margin >= NET_MARGIN_MODERATE:
            health = "above_threshold"
            interpretation = "Healthy net profit margin"
        elif margin >= NET_MARGIN_LOW:
            health = "at_threshold"
            interpretation = "Moderate profitability - monitor expenses"
        elif margin >= 0:
            health = "at_threshold"
            interpretation = "Low profitability - cost control needed"
        else:
            health = "below_threshold"
            interpretation = "Operating at a loss"

        return RatioResult(
            name="Net Profit Margin",
            value=round(margin, 1),
            display_value=f"{margin:.1f}%",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_operating_margin(self) -> RatioResult:
        """
        Operating Margin = (Revenue - COGS - Operating Expenses) / Revenue × 100%.

        Measures profitability from core operations before interest and taxes.
        Also known as EBIT margin when interest/taxes are excluded.

        IFRS/GAAP Note:
        - Neither framework requires a specific "operating profit" line item
        - R&D costs expensed (US GAAP) vs potentially capitalized (IFRS)
        - Lease expense presentation differs: single expense (US GAAP operating)
          vs depreciation + interest (IFRS 16 for most leases)
        - Foreign exchange treatment may differ in operating vs non-operating
        - Threshold: Industry-dependent; generally >= 15% indicates efficiency
        """
        if self.totals.total_revenue == 0:
            return RatioResult(
                name="Operating Margin",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No revenue identified",
                threshold_status="neutral",
            )

        # Use operating_expenses if available, otherwise derive from total_expenses - COGS.
        # Sprint 492: Guard against malformed totals where derivation produces
        # economically invalid results (negative opex or no expense data).
        if self.totals.operating_expenses > 0:
            operating_exp = self.totals.operating_expenses
        else:
            derived = self.totals.total_expenses - self.totals.cost_of_goods_sold
            if derived < 0 or self.totals.total_expenses == 0:
                # total_expenses < COGS (malformed) or no expense data at all:
                # cannot reliably derive operating expenses.
                return RatioResult(
                    name="Operating Margin",
                    value=None,
                    display_value="N/A",
                    is_calculable=False,
                    interpretation=(
                        "Cannot calculate: Unable to derive operating expenses "
                        "(total expenses absent or less than COGS)"
                    ),
                    threshold_status="neutral",
                )
            operating_exp = derived

        operating_income = self.totals.total_revenue - self.totals.cost_of_goods_sold - operating_exp
        margin = (operating_income / self.totals.total_revenue) * 100

        # Interpretation thresholds (industry-generic)
        if margin >= OP_MARGIN_STRONG:
            health = "above_threshold"
            interpretation = "Excellent operating efficiency"
        elif margin >= OP_MARGIN_MODERATE:
            health = "above_threshold"
            interpretation = "Strong operating margin"
        elif margin >= OP_MARGIN_ADEQUATE:
            health = "above_threshold"
            interpretation = "Adequate operating margin"
        elif margin >= OP_MARGIN_LOW:
            health = "at_threshold"
            interpretation = "Thin operating margin - review costs"
        elif margin >= 0:
            health = "at_threshold"
            interpretation = "Minimal operating profit"
        else:
            health = "below_threshold"
            interpretation = "Operating loss - immediate attention needed"

        return RatioResult(
            name="Operating Margin",
            value=round(margin, 1),
            display_value=f"{margin:.1f}%",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_interest_coverage(self) -> RatioResult:
        """
        Interest Coverage Ratio = EBIT / Interest Expense.

        Measures the ability of a company to service its debt obligations from
        operating earnings. EBIT is derived from totals as
        (Revenue − COGS − Operating Expenses); interest expense is extracted
        separately during category aggregation (Sprint 624).

        IFRS/GAAP Note:
        - IFRS 16 reclassifies most operating lease expense into interest +
          depreciation, increasing interest expense vs. US GAAP operating lease
          treatment. Cross-framework comparisons should normalize for this.
        - Capitalized interest (US GAAP and IFRS) is excluded from this ratio.
        - Threshold guidance (industry-generic): >= 3.0x adequate, 1.5x-3.0x
          watch, < 1.5x elevated risk.
        """
        if self.totals.interest_expense <= 0:
            return RatioResult(
                name="Interest Coverage",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="No interest-bearing debt detected",
                threshold_status="neutral",
            )

        # Derive operating expenses the same way calculate_operating_margin does.
        # Sprint 681: track whether we used the derived path — when we did,
        # the derived value (total_expenses - COGS) includes interest
        # expense (and other non-operating items) because total_expenses
        # is everything classified as "expense", while the direct
        # operating_expenses field is populated by extract_category_totals
        # with interest already excluded via NON_OPERATING_KEYWORDS.
        used_derived_path = False
        if self.totals.operating_expenses > 0:
            operating_exp = self.totals.operating_expenses
        else:
            derived = self.totals.total_expenses - self.totals.cost_of_goods_sold
            if derived < 0 or self.totals.total_expenses == 0:
                return RatioResult(
                    name="Interest Coverage",
                    value=None,
                    display_value="N/A",
                    is_calculable=False,
                    interpretation=(
                        "Cannot calculate: Unable to derive operating expenses "
                        "(total expenses absent or less than COGS)"
                    ),
                    threshold_status="neutral",
                )
            operating_exp = derived
            used_derived_path = True

        # Sprint 681: when we derived operating_exp from total_expenses,
        # it nests interest expense (because total_expenses captures all
        # "expense"-categorised accounts including interest). Subtract
        # interest_expense to get true operating-expenses-excluding-interest,
        # so EBIT doesn't double-count interest as both an operating cost
        # AND the denominator. When operating_exp was populated directly
        # (via extract_category_totals or explicit caller), interest is
        # already excluded and no adjustment is needed.
        opex_for_ebit = operating_exp
        if used_derived_path and operating_exp >= self.totals.interest_expense:
            opex_for_ebit = operating_exp - self.totals.interest_expense

        ebit = self.totals.total_revenue - self.totals.cost_of_goods_sold - opex_for_ebit
        coverage = ebit / self.totals.interest_expense

        if ebit < 0:
            health = "below_threshold"
            interpretation = "Operating loss — earnings do not cover interest"
        elif coverage >= INTEREST_COVERAGE_ADEQUATE:
            health = "above_threshold"
            interpretation = "Adequate cushion to service interest obligations"
        elif coverage >= INTEREST_COVERAGE_WATCH:
            health = "at_threshold"
            interpretation = "Watch — limited margin above interest obligations"
        else:
            health = "below_threshold"
            interpretation = "Elevated solvency risk — earnings barely cover interest"

        return RatioResult(
            name="Interest Coverage",
            value=round(float(coverage), 2),
            display_value=f"{coverage:.2f}x",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_return_on_assets(self) -> RatioResult:
        """
        Return on Assets (ROA) = Net Income / Total Assets × 100%.

        Measures how efficiently a company uses its assets to generate profit.
        Key indicator of management effectiveness in deploying capital.

        IFRS/GAAP Note:
        - Asset revaluations (IFRS permitted) inflate asset base, reducing ROA
        - Impairment reversals (IFRS permitted) can increase asset values
        - R&D capitalization (IFRS) increases assets vs expensing (US GAAP)
        - Right-of-use assets (both frameworks post-2019) inflate total assets
        - Historical cost (US GAAP) provides more consistent trend analysis
        - Threshold: Industry-dependent; generally >= 5% is adequate
        """
        if self.totals.total_assets == 0:
            return RatioResult(
                name="Return on Assets",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No assets identified",
                threshold_status="neutral",
            )

        # Net Income = Revenue - Total Expenses
        net_income = self.totals.total_revenue - self.totals.total_expenses
        # Sprint 681: prefer average total assets when prior period is
        # available (textbook ROA formula). Falls back to ending balance
        # with a disclosure note when prior data is absent.
        assets_denom, used_average = self._average_balance("total_assets")
        if assets_denom == 0:
            return RatioResult(
                name="Return on Assets",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: Average total assets is zero",
                threshold_status="neutral",
            )
        roa = (net_income / assets_denom) * 100

        # Interpretation thresholds (industry-generic)
        if roa >= ROA_STRONG:
            health = "above_threshold"
            interpretation = "Excellent asset utilization"
        elif roa >= ROA_MODERATE:
            health = "above_threshold"
            interpretation = "Strong return on assets"
        elif roa >= ROA_ADEQUATE:
            health = "above_threshold"
            interpretation = "Adequate asset efficiency"
        elif roa >= 0:
            health = "at_threshold"
            interpretation = "Low asset efficiency - review asset utilization"
        else:
            health = "below_threshold"
            interpretation = "Negative ROA - assets generating losses"

        if not used_average:
            interpretation += (
                " — computed using ending total assets; supply prior-period "
                "totals for the textbook average-balance formula."
            )

        return RatioResult(
            name="Return on Assets",
            value=round(roa, 1),
            display_value=f"{roa:.1f}%",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_return_on_equity(self) -> RatioResult:
        """
        Return on Equity (ROE) = Net Income / Total Equity × 100%.

        Measures profitability relative to shareholders' equity. Key metric for
        investors evaluating management effectiveness and shareholder value creation.

        IFRS/GAAP Note:
        - Revaluation surplus (IFRS) in equity may inflate denominator
        - OCI reclassification (recycling) rules differ between frameworks
        - Actuarial gains/losses: recycled (US GAAP) vs not recycled (IFRS)
        - Preferred stock classification affects equity composition
        - Treasury stock treatment is consistent (contra-equity)
        - Threshold: Generally >= 15% indicates strong shareholder returns

        Sprint 832: the denominator is effective equity (equity accounts plus
        unclosed current-period earnings); on an unclosed TB the equity
        accounts alone exclude the very earnings in the numerator.
        """
        if self.equity == 0:
            return RatioResult(
                name="Return on Equity",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No equity identified",
                threshold_status="neutral",
            )

        # Net Income = Revenue - Total Expenses
        net_income = self.totals.total_revenue - self.totals.total_expenses
        # Sprint 681: prefer average equity when prior period available.
        # Negative-equity edge case handled below by checking the sign
        # of ending effective equity (technical insolvency); using
        # the average doesn't change that qualitative flag.
        equity_denom, used_average_equity = self._average_effective_equity()
        if equity_denom == 0:
            return RatioResult(
                name="Return on Equity",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: Average equity is zero",
                threshold_status="neutral",
            )
        roe = (net_income / equity_denom) * 100

        # Negative equity (ending, or the average used as the denominator):
        # the ratio's sign no longer tells profit from loss. Sprint 898 (A-F9):
        # a profitable entity with negative equity has a *negative* ROE and fell
        # through to "Negative ROE - equity generating losses" — the opposite of
        # what happened. Describe the facts and say the ratio is not meaningful.
        if self.equity < 0 or equity_denom < 0:
            if net_income > 0:
                outcome = "net income on negative equity"
            elif net_income < 0:
                outcome = "net loss on negative equity"
            else:
                outcome = "break-even on negative equity"
            return RatioResult(
                name="Return on Equity",
                value=round(roe, 1),
                display_value=f"{roe:.1f}%",
                is_calculable=True,
                interpretation=(
                    f"Not meaningful: {outcome}. With equity below zero the ratio's sign does not "
                    "show whether the entity earned a return."
                ),
                threshold_status="below_threshold",
            )

        # Interpretation thresholds (industry-generic)
        if roe >= ROE_STRONG:
            health = "above_threshold"
            interpretation = "Excellent return for shareholders"
        elif roe >= ROE_MODERATE:
            health = "above_threshold"
            interpretation = "Strong return on equity"
        elif roe >= ROE_ADEQUATE:
            health = "above_threshold"
            interpretation = "Adequate shareholder returns"
        elif roe >= 0:
            health = "at_threshold"
            interpretation = "Below-average returns - review profitability"
        else:
            health = "below_threshold"
            interpretation = "Negative ROE - equity generating losses"

        if not used_average_equity:
            interpretation += (
                " — computed using ending equity; supply prior-period totals for the textbook average-balance formula."
            )

        return RatioResult(
            name="Return on Equity",
            value=round(roe, 1),
            display_value=f"{roe:.1f}%",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_dso(self) -> RatioResult:
        """
        Days Sales Outstanding (DSO) = (Accounts Receivable / Revenue) × 365.

        Measures the average number of days to collect payment after a sale.
        Lower DSO indicates faster collection and better cash flow management.

        Sprint 53 - Phase IV: Activity/Efficiency Ratio

        IFRS/GAAP Note:
        - Revenue recognition timing affects calculation (IFRS 15 / ASC 606)
        - Use average receivables for more accuracy if multiple periods available
        - Allowance for doubtful accounts should use net receivables
        - Consider seasonality when interpreting results
        - Industry benchmarks vary significantly (30-90 days typical)
        """
        wrong = self._wrong_sign(
            "Days Sales Outstanding",
            total_revenue=self.totals.total_revenue,
            accounts_receivable=self.totals.accounts_receivable,
        )
        if wrong:
            return wrong
        if self.totals.total_revenue == 0:
            return RatioResult(
                name="Days Sales Outstanding",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No revenue identified",
                threshold_status="neutral",
            )

        # Sprint 492 note: AR=0 yields DSO=0 (numerator is zero → 0 days).
        # The reciprocal metric receivables_turnover returns N/A when AR=0
        # because AR is in the denominator there (Revenue/AR → division by zero).
        # Both are mathematically correct for their respective formulas.
        if self.totals.accounts_receivable == 0:
            return RatioResult(
                name="Days Sales Outstanding",
                value=0.0,
                display_value="0 days",
                is_calculable=True,
                interpretation="No accounts receivable - cash basis or fully collected",
                threshold_status="above_threshold",
            )

        dso = (self.totals.accounts_receivable / self.totals.total_revenue) * DAYS_IN_YEAR

        # Interpretation thresholds (industry-generic)
        if dso <= DSO_EXCELLENT:
            health = "above_threshold"
            interpretation = "Excellent collection efficiency"
        elif dso <= DSO_GOOD:
            health = "above_threshold"
            interpretation = "Good collection performance"
        elif dso <= DSO_MODERATE:
            health = "at_threshold"
            interpretation = "Average collection - monitor aging"
        elif dso <= DSO_POOR:
            health = "at_threshold"
            interpretation = "Slow collections - review credit policies"
        else:
            health = "below_threshold"
            interpretation = "Extended collection period - cash flow risk"

        return RatioResult(
            name="Days Sales Outstanding",
            value=round(dso, 1),
            display_value=f"{dso:.0f} days",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_dpo(self) -> RatioResult:
        """
        Days Payable Outstanding (DPO) = (Accounts Payable / COGS) × 365.

        Measures the average number of days to pay suppliers.
        Higher DPO indicates slower payment, preserving cash.

        Sprint 293 - Phase XL: Cash Conversion Cycle
        """
        wrong = self._wrong_sign(
            "Days Payable Outstanding",
            cost_of_goods_sold=self.totals.cost_of_goods_sold,
            accounts_payable=self.totals.accounts_payable,
        )
        if wrong:
            return wrong
        if self.totals.cost_of_goods_sold == 0:
            return RatioResult(
                name="Days Payable Outstanding",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No cost of goods sold identified",
                threshold_status="neutral",
            )

        if self.totals.accounts_payable == 0:
            return RatioResult(
                name="Days Payable Outstanding",
                value=0.0,
                display_value="0 days",
                is_calculable=True,
                interpretation="No accounts payable identified",
                threshold_status="neutral",
            )

        dpo = (self.totals.accounts_payable / self.totals.cost_of_goods_sold) * DAYS_IN_YEAR

        if dpo <= DPO_EXCELLENT:
            health = "above_threshold"
            interpretation = "Rapid payment cycle"
        elif dpo <= DPO_MODERATE:
            health = "above_threshold"
            interpretation = "Standard payment cycle"
        elif dpo <= DPO_EXTENDED:
            health = "at_threshold"
            interpretation = "Extended payment cycle"
        else:
            health = "below_threshold"
            interpretation = "Significantly extended payment cycle"

        return RatioResult(
            name="Days Payable Outstanding",
            value=round(dpo, 1),
            display_value=f"{dpo:.0f} days",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_dio(self) -> RatioResult:
        """
        Days Inventory Outstanding (DIO) = (Inventory / COGS) × 365.

        Measures the average number of days inventory is held before sale.
        Lower DIO indicates faster inventory turnover.

        Sprint 293 - Phase XL: Cash Conversion Cycle
        """
        wrong = self._wrong_sign(
            "Days Inventory Outstanding",
            cost_of_goods_sold=self.totals.cost_of_goods_sold,
            inventory=self.totals.inventory,
        )
        if wrong:
            return wrong
        if self.totals.cost_of_goods_sold == 0:
            return RatioResult(
                name="Days Inventory Outstanding",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No cost of goods sold identified",
                threshold_status="neutral",
            )

        # Sprint 492 note: Inventory=0 yields DIO=0 (numerator is zero → 0 days).
        # The reciprocal metric inventory_turnover returns N/A when inventory=0
        # because inventory is in the denominator there (COGS/Inv → division by zero).
        # Both are mathematically correct for their respective formulas.
        if self.totals.inventory == 0:
            return RatioResult(
                name="Days Inventory Outstanding",
                value=0.0,
                display_value="0 days",
                is_calculable=True,
                interpretation="No inventory identified",
                threshold_status="neutral",
            )

        dio = (self.totals.inventory / self.totals.cost_of_goods_sold) * DAYS_IN_YEAR

        if dio <= DIO_EXCELLENT:
            health = "above_threshold"
            interpretation = "Rapid inventory turnover"
        elif dio <= DIO_MODERATE:
            health = "above_threshold"
            interpretation = "Standard inventory turnover"
        elif dio <= DIO_EXTENDED:
            health = "at_threshold"
            interpretation = "Extended inventory holding period"
        else:
            health = "below_threshold"
            interpretation = "Significantly extended inventory holding period"

        return RatioResult(
            name="Days Inventory Outstanding",
            value=round(dio, 1),
            display_value=f"{dio:.0f} days",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_ccc(
        self,
        *,
        precomputed_dso: RatioResult | None = None,
        precomputed_dpo: RatioResult | None = None,
        precomputed_dio: RatioResult | None = None,
    ) -> RatioResult:
        """
        Cash Conversion Cycle (CCC) = DIO + DSO - DPO.

        Measures the total days from cash outlay (inventory purchase) to
        cash receipt (customer payment). Lower CCC indicates faster cash
        recovery. Negative CCC means the company collects before paying.

        Sprint 293 - Phase XL: Cash Conversion Cycle
        Sprint 492: Accept precomputed components to avoid redundant calculation.
        """
        dso_result = precomputed_dso or self.calculate_dso()
        dpo_result = precomputed_dpo or self.calculate_dpo()
        dio_result = precomputed_dio or self.calculate_dio()

        # Sprint 936 (evaluation P2-4): a component withheld for a wrong-signed balance withholds the
        # cycle too — "CCC -11,595 days" was built from two of them.
        withheld = [r for r in (dso_result, dpo_result, dio_result) if r.display_value == "N/M"]
        if withheld:
            return RatioResult(
                name="Cash Conversion Cycle",
                value=None,
                display_value="N/M",
                is_calculable=False,
                interpretation="Not meaningful: " + "; ".join(r.name for r in withheld) + " withheld (see each).",
                threshold_status="neutral",
            )

        # Need at least DSO and one of DPO/DIO to be calculable
        if not dso_result.is_calculable:
            return RatioResult(
                name="Cash Conversion Cycle",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: DSO unavailable (no revenue)",
                threshold_status="neutral",
            )

        dso_val = dso_result.value or 0.0
        dpo_val = dpo_result.value or 0.0 if dpo_result.is_calculable else 0.0
        dio_val = dio_result.value or 0.0 if dio_result.is_calculable else 0.0

        ccc = dio_val + dso_val - dpo_val

        if ccc < CCC_NEGATIVE_THRESHOLD:
            health = "at_threshold"
            interpretation = "Significantly negative cycle — aggressive supplier financing"
        elif ccc < 0:
            health = "above_threshold"
            interpretation = "Negative cycle — cash collected before supplier payment due"
        elif ccc <= CCC_SHORT:
            health = "above_threshold"
            interpretation = "Short cash cycle"
        elif ccc <= CCC_MODERATE:
            health = "above_threshold"
            interpretation = "Standard cash cycle"
        elif ccc <= CCC_EXTENDED:
            health = "at_threshold"
            interpretation = "Extended cash cycle"
        else:
            health = "below_threshold"
            interpretation = "Long cash cycle — significant working capital tied up"

        return RatioResult(
            name="Cash Conversion Cycle",
            value=round(ccc, 1),
            display_value=f"{ccc:.0f} days",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_equity_ratio(self) -> RatioResult:
        """
        Equity Ratio = Total Equity / Total Assets.

        Measures the proportion of total assets financed by shareholders' equity.
        Higher ratio indicates greater financial stability and lower reliance on debt.

        Thresholds: Strong >=0.5, Moderate >=0.3, Low <0.3

        Sprint 832: Total Equity is effective equity (``self.equity``).
        """
        if self.totals.total_assets == 0:
            return RatioResult(
                name="Equity Ratio",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No assets identified",
                threshold_status="neutral",
            )

        ratio = self.equity / self.totals.total_assets

        # Sprint 806 (finding A-6): the threshold ladder below is sign-correct
        # for negative equity — a negative ratio does land in `below_threshold` —
        # but "high reliance on debt financing" materially understates it. A
        # negative equity ratio means liabilities exceed assets, which is a
        # different statement about the entity, and a going-concern indicator.
        if self.equity < 0:
            return RatioResult(
                name="Equity Ratio",
                value=float(round(ratio, 2)),  # see the note in calculate_debt_to_equity
                display_value=f"{ratio:.2f}",
                is_calculable=True,
                interpretation=(
                    "Negative equity: liabilities exceed assets (balance-sheet insolvency), "
                    "not merely a high reliance on debt financing. Going-concern indicator "
                    "under ISA 570."
                ),
                threshold_status="below_threshold",
            )

        if ratio >= EQUITY_RATIO_STRONG:
            health = "above_threshold"
            interpretation = "Strong equity position relative to assets"
        elif ratio >= EQUITY_RATIO_MODERATE:
            health = "at_threshold"
            interpretation = "Moderate equity financing"
        else:
            health = "below_threshold"
            interpretation = "Low equity ratio - high reliance on debt financing"

        return RatioResult(
            name="Equity Ratio",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_long_term_debt_ratio(self) -> RatioResult:
        """
        Long-Term Debt Ratio = (Total Liabilities - Current Liabilities) / Total Assets.

        Measures the proportion of assets financed by long-term debt.
        Lower is better, indicating less long-term leverage.

        Thresholds: Conservative <=0.2, Moderate <=0.4, High >0.4
        """
        if self.totals.total_assets == 0:
            return RatioResult(
                name="Long-Term Debt Ratio",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No assets identified",
                threshold_status="neutral",
            )

        long_term_debt = self.totals.total_liabilities - self.totals.current_liabilities
        ratio = long_term_debt / self.totals.total_assets

        if ratio <= LT_DEBT_CONSERVATIVE:
            health = "above_threshold"
            interpretation = "Conservative long-term debt position"
        elif ratio <= LT_DEBT_MODERATE:
            health = "at_threshold"
            interpretation = "Moderate long-term debt level"
        else:
            health = "below_threshold"
            interpretation = "High long-term debt relative to assets"

        return RatioResult(
            name="Long-Term Debt Ratio",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_asset_turnover(self) -> RatioResult:
        """
        Asset Turnover = Total Revenue / Total Assets.

        Measures how efficiently assets are used to generate revenue.
        Higher is better, indicating more efficient asset utilization.

        Thresholds: Strong >=2.0, Adequate >=1.0, Low <1.0
        """
        if self.totals.total_assets == 0:
            return RatioResult(
                name="Asset Turnover",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No assets identified",
                threshold_status="neutral",
            )

        ratio = self.totals.total_revenue / self.totals.total_assets

        if ratio >= ASSET_TURNOVER_STRONG:
            health = "above_threshold"
            interpretation = "Strong asset utilization efficiency"
        elif ratio >= ASSET_TURNOVER_ADEQUATE:
            health = "at_threshold"
            interpretation = "Adequate asset turnover"
        else:
            health = "below_threshold"
            interpretation = "Low asset turnover - assets underutilized"

        return RatioResult(
            name="Asset Turnover",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}x",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_inventory_turnover(self) -> RatioResult:
        """
        Inventory Turnover = COGS / Inventory (times/year).

        Measures how many times inventory is sold and replaced in a period.
        Higher is better, indicating efficient inventory management.

        Thresholds: Strong >=8, Adequate >=4, Low <4
        """
        wrong = self._wrong_sign(
            "Inventory Turnover", cost_of_goods_sold=self.totals.cost_of_goods_sold, inventory=self.totals.inventory
        )
        if wrong:
            return wrong
        if self.totals.inventory == 0:
            return RatioResult(
                name="Inventory Turnover",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No inventory identified",
                threshold_status="neutral",
            )

        if self.totals.cost_of_goods_sold == 0:
            return RatioResult(
                name="Inventory Turnover",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No cost of goods sold identified",
                threshold_status="neutral",
            )

        ratio = self.totals.cost_of_goods_sold / self.totals.inventory

        if ratio >= INV_TURNOVER_STRONG:
            health = "above_threshold"
            interpretation = "Strong inventory turnover"
        elif ratio >= INV_TURNOVER_ADEQUATE:
            health = "at_threshold"
            interpretation = "Adequate inventory turnover"
        else:
            health = "below_threshold"
            interpretation = "Low inventory turnover - potential overstock or obsolescence"

        return RatioResult(
            name="Inventory Turnover",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}x",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_receivables_turnover(self) -> RatioResult:
        """
        Receivables Turnover = Revenue / Accounts Receivable (times/year).

        Measures how efficiently receivables are collected.
        Higher is better, indicating faster collection.

        Thresholds: Strong >=12, Adequate >=6, Low <6
        """
        wrong = self._wrong_sign(
            "Receivables Turnover",
            total_revenue=self.totals.total_revenue,
            accounts_receivable=self.totals.accounts_receivable,
        )
        if wrong:
            return wrong
        if self.totals.accounts_receivable == 0:
            return RatioResult(
                name="Receivables Turnover",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No accounts receivable identified",
                threshold_status="neutral",
            )

        if self.totals.total_revenue == 0:
            return RatioResult(
                name="Receivables Turnover",
                value=None,
                display_value="N/A",
                is_calculable=False,
                interpretation="Cannot calculate: No revenue identified",
                threshold_status="neutral",
            )

        ratio = self.totals.total_revenue / self.totals.accounts_receivable

        if ratio >= REC_TURNOVER_STRONG:
            health = "above_threshold"
            interpretation = "Strong receivables collection efficiency"
        elif ratio >= REC_TURNOVER_ADEQUATE:
            health = "at_threshold"
            interpretation = "Adequate receivables turnover"
        else:
            health = "below_threshold"
            interpretation = "Low receivables turnover - review collection policies"

        return RatioResult(
            name="Receivables Turnover",
            value=round(ratio, 2),
            display_value=f"{ratio:.2f}x",
            is_calculable=True,
            interpretation=interpretation,
            threshold_status=health,
        )

    def calculate_dupont(
        self,
        previous_totals: Optional[CategoryTotals] = None,
    ) -> Optional[DupontDecomposition]:
        """
        Three-component DuPont decomposition of Return on Equity.

        ROE = Net Profit Margin × Asset Turnover × Equity Multiplier

        Components:
        - Net Profit Margin = Net Income / Revenue
        - Asset Turnover = Revenue / Total Assets
        - Equity Multiplier = Total Assets / Total Equity

        Sprint 832: Total Equity is effective equity (``self.equity``), the
        same basis as debt-to-equity, ROE and the equity ratio; the prior
        period's multiplier uses that period's own effective equity.

        Returns None if any denominator is zero.
        """
        if self.totals.total_revenue == 0 or self.totals.total_assets == 0 or self.equity == 0:
            return None

        net_income = self.totals.total_revenue - self.totals.total_expenses

        net_profit_margin = net_income / self.totals.total_revenue
        asset_turnover = self.totals.total_revenue / self.totals.total_assets
        equity_multiplier = self.totals.total_assets / self.equity
        decomposed_roe = net_profit_margin * asset_turnover * equity_multiplier

        # Verify the decomposition against ROE computed directly.
        #
        # SPRINT 798 — this flag used to be false 99.85% of the time.
        # Measured over 2,000 randomly generated realistic trial balances:
        # 3 True, 1,997 False. Two independent causes, either one sufficient:
        #
        #   1. It compared the full-precision `decomposed_roe` against
        #      `calculate_return_on_equity().value / 100`, and that `.value`
        #      is `round(roe, 1)` of a *percentage* — three decimals of the
        #      fraction. A `rel_tol` of 1e-6 against a value rounded to 0.1
        #      percentage points can only agree when ROE lands almost exactly
        #      on the grid.
        #   2. Sprint 681 moved ROE to an *average*-equity denominator while
        #      the equity multiplier here still uses *ending* equity. Those
        #      are two different quantities, so even at full precision they
        #      are not required to match.
        #
        # The test pinning it (`test_dupont_verification_matches_with_isclose`)
        # used revenue 1M / expenses 800K / assets 1.5M / equity 500K — ROE
        # exactly 40.0%, decomposed exactly 0.4 — and asserted in its docstring
        # that "legitimate decompositions always verify".
        #
        # Both are fixed by comparing like with like: the direct ROE is
        # recomputed here on the *same ending-balance basis* the three
        # components use, at full precision. `ending_basis_roe` is what the
        # decomposition must reproduce; the published ROE ratio keeps its
        # average-balance denominator, which is the correct convention for
        # that ratio and is reported separately.
        import math

        ending_basis_roe = net_income / self.equity
        verification_matches = math.isclose(float(decomposed_roe), float(ending_basis_roe), rel_tol=1e-9, abs_tol=1e-12)

        # Calculate prior period deltas if previous_totals provided
        prior_period_deltas: Optional[dict[str, float]] = None
        prev_equity = effective_equity(previous_totals) if previous_totals is not None else Decimal("0")
        if previous_totals is not None and (
            previous_totals.total_revenue != 0 and previous_totals.total_assets != 0 and prev_equity != 0
        ):
            prev_net_income = previous_totals.total_revenue - previous_totals.total_expenses
            prev_npm = prev_net_income / previous_totals.total_revenue
            prev_at = previous_totals.total_revenue / previous_totals.total_assets
            prev_em = previous_totals.total_assets / prev_equity
            prev_roe = prev_npm * prev_at * prev_em

            prior_period_deltas = {
                "net_profit_margin_delta": round(net_profit_margin - prev_npm, 4),
                "asset_turnover_delta": round(asset_turnover - prev_at, 4),
                "equity_multiplier_delta": round(equity_multiplier - prev_em, 4),
                "decomposed_roe_delta": round(decomposed_roe - prev_roe, 4),
            }

        return DupontDecomposition(
            net_profit_margin=round(net_profit_margin, 4),
            asset_turnover=round(asset_turnover, 4),
            equity_multiplier=round(equity_multiplier, 4),
            decomposed_roe=round(decomposed_roe, 4),
            verification_matches=verification_matches,
            prior_period_deltas=prior_period_deltas,
        )

    def calculate_all_ratios(self) -> dict[str, RatioResult]:
        """Calculate all available ratios and return as dictionary.

        Sprint 492: DSO/DPO/DIO are computed once and passed to CCC
        to avoid redundant calculation in the same flow.
        """
        dso = self.calculate_dso()
        dpo = self.calculate_dpo()
        dio = self.calculate_dio()

        ratios = {
            "current_ratio": self.calculate_current_ratio(),
            "quick_ratio": self.calculate_quick_ratio(),
            "debt_to_equity": self.calculate_debt_to_equity(),
            "gross_margin": self.calculate_gross_margin(),
            "net_profit_margin": self.calculate_net_profit_margin(),
            "operating_margin": self.calculate_operating_margin(),
            "interest_coverage": self.calculate_interest_coverage(),
            "return_on_assets": self.calculate_return_on_assets(),
            "return_on_equity": self.calculate_return_on_equity(),
            "dso": dso,
            "dpo": dpo,
            "dio": dio,
            "ccc": self.calculate_ccc(
                precomputed_dso=dso,
                precomputed_dpo=dpo,
                precomputed_dio=dio,
            ),
            "equity_ratio": self.calculate_equity_ratio(),
            "long_term_debt_ratio": self.calculate_long_term_debt_ratio(),
            "asset_turnover": self.calculate_asset_turnover(),
            "inventory_turnover": self.calculate_inventory_turnover(),
            "receivables_turnover": self.calculate_receivables_turnover(),
        }
        return {key: with_period_basis_note(key, ratio) for key, ratio in ratios.items()}

    def to_dict(self) -> dict[str, Any]:
        """Return all ratios as a serializable dictionary.

        Sprint 886 (OUT-09): each ratio carries its ``unit`` (see ``RATIO_UNITS``)
        so an export formats it exactly as the screen's ``display_value`` does,
        instead of guessing from the value's size.
        """
        ratios = self.calculate_all_ratios()
        return {key: {**ratio.to_dict(), "unit": RATIO_UNITS[key]} for key, ratio in ratios.items()}


class CommonSizeAnalyzer:
    """Expresses items as percentages of a base (Total Assets or Revenue)."""

    def __init__(self, category_totals: CategoryTotals):
        self.totals = category_totals

    def balance_sheet_percentages(self) -> dict[str, float]:
        """Express balance sheet items as percentage of Total Assets."""
        base = self.totals.total_assets
        if base == 0:
            return {}

        non_current_assets = self.totals.total_assets - self.totals.current_assets

        return {
            "current_assets_pct": float(round((self.totals.current_assets / base) * 100, 1)),
            "inventory_pct": float(round((self.totals.inventory / base) * 100, 1)),
            "accounts_receivable_pct": float(round((self.totals.accounts_receivable / base) * 100, 1)),
            "non_current_assets_pct": float(round((non_current_assets / base) * 100, 1)),
            "total_liabilities_pct": float(round((self.totals.total_liabilities / base) * 100, 1)),
            "current_liabilities_pct": float(round((self.totals.current_liabilities / base) * 100, 1)),
            "accounts_payable_pct": float(round((self.totals.accounts_payable / base) * 100, 1)),
            # Sprint 832: effective equity, so this equals the equity ratio × 100
            # and liabilities % + equity % sums to 100 on an unclosed TB.
            "total_equity_pct": float(round((effective_equity(self.totals) / base) * 100, 1)),
        }

    def income_statement_percentages(self) -> dict[str, float]:
        """Express income statement items as percentage of Revenue."""
        base = self.totals.total_revenue
        if base == 0:
            return {}

        gross_profit = base - self.totals.cost_of_goods_sold
        net_income = base - self.totals.total_expenses
        operating_income = base - self.totals.cost_of_goods_sold - self.totals.operating_expenses

        return {
            "cogs_pct": float(round((self.totals.cost_of_goods_sold / base) * 100, 1)),
            "gross_profit_pct": float(round((gross_profit / base) * 100, 1)),
            "operating_expenses_pct": float(round((self.totals.operating_expenses / base) * 100, 1)),
            "operating_income_pct": float(round((operating_income / base) * 100, 1)),
            "total_expenses_pct": float(round((self.totals.total_expenses / base) * 100, 1)),
            "net_income_pct": float(round((net_income / base) * 100, 1)),
        }

    def to_dict(self) -> dict[str, dict[str, float]]:
        """Return all common-size percentages."""
        return {
            "balance_sheet": self.balance_sheet_percentages(),
            "income_statement": self.income_statement_percentages(),
        }


class VarianceAnalyzer:
    """Compare current vs previous diagnostic runs using aggregate totals."""

    def __init__(self, current_totals: CategoryTotals, previous_totals: Optional[CategoryTotals] = None):
        self.current = current_totals
        self.previous = previous_totals

    def _calculate_variance(
        self, metric_name: str, current_value: float, previous_value: float, higher_is_better: bool = True
    ) -> VarianceResult:
        """Calculate variance between current and previous values."""
        change_amount = current_value - previous_value

        if previous_value != 0:
            change_percent = (change_amount / abs(previous_value)) * 100
        else:
            change_percent = 100.0 if current_value != 0 else 0.0

        # Determine direction (favorable vs unfavorable)
        if abs(change_percent) < 1.0:
            direction = TrendDirection.NEUTRAL
        elif higher_is_better:
            direction = TrendDirection.POSITIVE if change_amount > 0 else TrendDirection.NEGATIVE
        else:
            direction = TrendDirection.NEGATIVE if change_amount > 0 else TrendDirection.POSITIVE

        # Generate display text
        if direction == TrendDirection.NEUTRAL:
            display_text = "Unchanged"
        elif change_percent >= 0:
            display_text = f"Up {abs(change_percent):.1f}%"
        else:
            display_text = f"Down {abs(change_percent):.1f}%"

        return VarianceResult(
            metric_name=metric_name,
            current_value=round(current_value, 2),
            previous_value=round(previous_value, 2),
            change_amount=round(change_amount, 2),
            change_percent=round(change_percent, 1),
            direction=direction,
            display_text=display_text,
        )

    def calculate_variances(self) -> dict[str, VarianceResult]:
        """Calculate variances for all category totals. Returns empty dict if no previous data."""
        if self.previous is None:
            return {}

        return {
            "total_assets": self._calculate_variance(
                "Total Assets", self.current.total_assets, self.previous.total_assets, higher_is_better=True
            ),
            "total_liabilities": self._calculate_variance(
                "Total Liabilities",
                self.current.total_liabilities,
                self.previous.total_liabilities,
                higher_is_better=False,  # Lower liabilities generally better
            ),
            "total_equity": self._calculate_variance(
                "Total Equity", self.current.total_equity, self.previous.total_equity, higher_is_better=True
            ),
            "total_revenue": self._calculate_variance(
                "Total Revenue", self.current.total_revenue, self.previous.total_revenue, higher_is_better=True
            ),
            "current_assets": self._calculate_variance(
                "Current Assets", self.current.current_assets, self.previous.current_assets, higher_is_better=True
            ),
        }

    def to_dict(self) -> dict[str, Any]:
        """Return all variances as serializable dictionary."""
        variances = self.calculate_variances()
        return {key: var.to_dict() for key, var in variances.items()}


# ============================================================================
# Sprint 33: Multi-Period Trend Analysis
# ============================================================================


@dataclass
class PeriodSnapshot:
    """A single period's data for trend analysis."""

    period_date: date
    period_type: str  # monthly, quarterly, annual
    category_totals: CategoryTotals
    ratios: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "period_date": self.period_date.isoformat(),
            "period_type": self.period_type,
            "category_totals": self.category_totals.to_dict(),
            "ratios": self.ratios,
        }


@dataclass
class TrendPoint:
    """A data point in a trend line."""

    period_date: date
    value: float
    change_from_previous: Optional[float] = None
    change_percent: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "period_date": self.period_date.isoformat(),
            "value": round(self.value, 2) if self.value is not None else None,
            "change_from_previous": round(self.change_from_previous, 2)
            if self.change_from_previous is not None
            else None,
            "change_percent": round(self.change_percent, 1) if self.change_percent is not None else None,
        }


@dataclass
class TrendSummary:
    """Summary of a trend across multiple periods."""

    metric_name: str
    data_points: list[TrendPoint]
    overall_direction: TrendDirection
    total_change: float
    total_change_percent: float
    periods_analyzed: int
    average_value: float
    min_value: float
    max_value: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "data_points": [dp.to_dict() for dp in self.data_points],
            "overall_direction": self.overall_direction.value,
            "total_change": round(self.total_change, 2),
            "total_change_percent": round(self.total_change_percent, 1),
            "periods_analyzed": self.periods_analyzed,
            "average_value": round(self.average_value, 2),
            "min_value": round(self.min_value, 2),
            "max_value": round(self.max_value, 2),
        }


class TrendAnalyzer:
    """
    Analyze trends across multiple historical periods.

    Zero-Storage Compliance:
    - Only aggregate totals and ratios are stored
    - No raw transaction data is retained
    - Trend metadata is calculated on-demand
    """

    def __init__(self, snapshots: list[PeriodSnapshot]):
        """
        Initialize with a list of period snapshots sorted by date.

        Args:
            snapshots: List of PeriodSnapshot objects, oldest first
        """
        # Sort snapshots by period_date (oldest first)
        self.snapshots = sorted(snapshots, key=lambda s: s.period_date)
        log_secure_operation("trend_analyzer_init", f"Initializing trend analysis with {len(snapshots)} periods")

    def _calculate_trend_points(self, values: list[tuple[date, float]]) -> list[TrendPoint]:
        """Calculate trend points with period-over-period changes."""
        if not values:
            return []

        points = []
        previous_value = None

        for period_date, value in values:
            change_from_previous = None
            change_percent = None

            if previous_value is not None:
                change_from_previous = value - previous_value
                if previous_value != 0:
                    change_percent = (change_from_previous / abs(previous_value)) * 100

            points.append(
                TrendPoint(
                    period_date=period_date,
                    value=value,
                    change_from_previous=change_from_previous,
                    change_percent=change_percent,
                )
            )
            previous_value = value

        return points

    def _determine_overall_direction(self, points: list[TrendPoint], higher_is_better: bool = True) -> TrendDirection:
        """Determine the overall trend direction based on majority of changes."""
        if len(points) < 2:
            return TrendDirection.NEUTRAL

        positive_changes = 0
        negative_changes = 0

        for point in points[1:]:  # Skip first point (no previous)
            if point.change_from_previous is not None:
                if point.change_from_previous > 0:
                    positive_changes += 1
                elif point.change_from_previous < 0:
                    negative_changes += 1

        total_changes = positive_changes + negative_changes
        if total_changes == 0:
            return TrendDirection.NEUTRAL

        # Majority wins
        if positive_changes > negative_changes:
            return TrendDirection.POSITIVE if higher_is_better else TrendDirection.NEGATIVE
        elif negative_changes > positive_changes:
            return TrendDirection.NEGATIVE if higher_is_better else TrendDirection.POSITIVE
        else:
            return TrendDirection.NEUTRAL

    def analyze_metric_trend(
        self, metric_name: str, extractor: Callable[..., Any], higher_is_better: bool = True
    ) -> Optional[TrendSummary]:
        """
        Analyze trend for a specific metric.

        Args:
            metric_name: Name of the metric being analyzed
            extractor: Function that takes a PeriodSnapshot and returns the value
            higher_is_better: Whether an increase is favorable

        Returns:
            TrendSummary or None if insufficient data
        """
        if len(self.snapshots) < 2:
            return None

        # Extract values for each period
        values = []
        for snapshot in self.snapshots:
            try:
                value = extractor(snapshot)
                if value is not None:
                    values.append((snapshot.period_date, value))
            except (KeyError, AttributeError):
                continue

        if len(values) < 2:
            return None

        # Calculate trend points
        points = self._calculate_trend_points(values)

        # Calculate summary statistics
        all_values = [v for _, v in values]
        first_value = all_values[0]
        last_value = all_values[-1]
        total_change = last_value - first_value
        total_change_percent = (total_change / abs(first_value) * 100) if first_value != 0 else 0

        return TrendSummary(
            metric_name=metric_name,
            data_points=points,
            overall_direction=self._determine_overall_direction(points, higher_is_better),
            total_change=total_change,
            total_change_percent=total_change_percent,
            periods_analyzed=len(values),
            average_value=sum(all_values) / len(all_values),
            min_value=min(all_values),
            max_value=max(all_values),
        )

    def analyze_category_totals(self) -> dict[str, TrendSummary]:
        """Analyze trends for all category totals."""
        trends = {}

        # Define metrics with their extractors and interpretation
        metrics = [
            ("total_assets", lambda s: s.category_totals.total_assets, True),
            ("total_liabilities", lambda s: s.category_totals.total_liabilities, False),
            ("total_equity", lambda s: s.category_totals.total_equity, True),
            ("total_revenue", lambda s: s.category_totals.total_revenue, True),
            ("total_expenses", lambda s: s.category_totals.total_expenses, False),
            ("current_assets", lambda s: s.category_totals.current_assets, True),
            ("current_liabilities", lambda s: s.category_totals.current_liabilities, False),
        ]

        for metric_name, extractor, higher_is_better in metrics:
            trend = self.analyze_metric_trend(metric_name, extractor, higher_is_better)
            if trend:
                trends[metric_name] = trend

        return trends

    def analyze_ratio_trends(self) -> dict[str, TrendSummary]:
        """Analyze trends for all calculated ratios."""
        trends = {}

        # Define ratio metrics with their extractors and interpretation
        ratio_metrics = [
            ("current_ratio", lambda s: s.ratios.get("current_ratio"), True),
            ("quick_ratio", lambda s: s.ratios.get("quick_ratio"), True),
            ("debt_to_equity", lambda s: s.ratios.get("debt_to_equity"), False),
            ("gross_margin", lambda s: s.ratios.get("gross_margin"), True),
            ("net_profit_margin", lambda s: s.ratios.get("net_profit_margin"), True),
            ("operating_margin", lambda s: s.ratios.get("operating_margin"), True),
            ("return_on_assets", lambda s: s.ratios.get("return_on_assets"), True),
            ("return_on_equity", lambda s: s.ratios.get("return_on_equity"), True),
        ]

        for metric_name, extractor, higher_is_better in ratio_metrics:
            trend = self.analyze_metric_trend(metric_name, extractor, higher_is_better)
            if trend:
                trends[metric_name] = trend

        return trends

    def get_full_analysis(self) -> dict[str, Any]:
        """Get complete trend analysis for all metrics."""
        category_trends = self.analyze_category_totals()
        ratio_trends = self.analyze_ratio_trends()

        return {
            "periods_analyzed": len(self.snapshots),
            "date_range": {
                "start": self.snapshots[0].period_date.isoformat() if self.snapshots else None,
                "end": self.snapshots[-1].period_date.isoformat() if self.snapshots else None,
            },
            "category_trends": {k: v.to_dict() for k, v in category_trends.items()},
            "ratio_trends": {k: v.to_dict() for k, v in ratio_trends.items()},
        }

    def to_dict(self) -> dict[str, Any]:
        """Return full analysis as serializable dictionary."""
        return self.get_full_analysis()


# ============================================================================
# Sprint 37: Rolling Window Analysis
# ============================================================================


class MomentumType(str, Enum):
    """Momentum classification for trend acceleration."""

    ACCELERATING = "accelerating"
    DECELERATING = "decelerating"
    STEADY = "steady"
    REVERSING = "reversing"


@dataclass
class RollingAverage:
    """A rolling average value with period context."""

    window_months: int
    value: float
    data_points: int
    start_date: date
    end_date: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_months": self.window_months,
            "value": round(self.value, 2),
            "data_points": self.data_points,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
        }


@dataclass
class MomentumIndicator:
    """Trend momentum analysis result."""

    momentum_type: MomentumType
    rate_of_change: float  # Average change between periods
    acceleration: float  # Change in rate of change
    confidence: float  # 0.0 to 1.0 based on data consistency

    def to_dict(self) -> dict[str, Any]:
        return {
            "momentum_type": self.momentum_type.value,
            "rate_of_change": round(self.rate_of_change, 2),
            "acceleration": round(self.acceleration, 4),
            "confidence": round(self.confidence, 2),
        }


@dataclass
class RollingWindowResult:
    """Complete rolling window analysis for a metric."""

    metric_name: str
    rolling_averages: dict[int, RollingAverage]  # window_months -> RollingAverage
    momentum: MomentumIndicator
    current_value: float
    trend_direction: TrendDirection

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "rolling_averages": {str(k): v.to_dict() for k, v in self.rolling_averages.items()},
            "momentum": self.momentum.to_dict(),
            "current_value": round(self.current_value, 2),
            "trend_direction": self.trend_direction.value,
        }


class RollingWindowAnalyzer:
    """
    Calculate rolling window averages and trend momentum.

    Sprint 37: Rolling Window Analysis

    Supports 3, 6, and 12 month rolling windows for smoothing
    short-term fluctuations and identifying underlying trends.

    Momentum calculation measures whether trends are accelerating,
    decelerating, holding steady, or reversing.

    Zero-Storage Compliance:
    - Only aggregate totals and ratios are used
    - No raw transaction data is retained
    - Rolling calculations are computed on-demand
    """

    SUPPORTED_WINDOWS = [3, 6, 12]  # months

    def __init__(self, snapshots: list[PeriodSnapshot]):
        """
        Initialize with a list of period snapshots sorted by date.

        Args:
            snapshots: List of PeriodSnapshot objects, oldest first
        """
        # Sort snapshots by period_date (oldest first)
        self.snapshots = sorted(snapshots, key=lambda s: s.period_date)
        log_secure_operation(
            "rolling_window_init", f"Initializing rolling window analysis with {len(snapshots)} periods"
        )

    def _get_values_for_metric(self, extractor: Callable[..., Any]) -> list[tuple[date, float]]:
        """Extract (date, value) pairs for a metric."""
        values = []
        for snapshot in self.snapshots:
            try:
                value = extractor(snapshot)
                if value is not None:
                    values.append((snapshot.period_date, value))
            except (KeyError, AttributeError):
                continue
        return values

    def _calculate_rolling_average(
        self, values: list[tuple[date, float]], window_months: int
    ) -> Optional[RollingAverage]:
        """
        Calculate rolling average for a specific window size.

        Uses all data points within the window period from the most recent date.
        """
        if not values or len(values) < 2:
            return None

        # Get the most recent date
        end_date = values[-1][0]

        # Calculate start date based on window
        # Approximate months as 30 days
        from datetime import timedelta

        window_days = window_months * 30
        start_date = end_date - timedelta(days=window_days)

        # Filter values within the window
        window_values = [(d, v) for d, v in values if d >= start_date]

        if len(window_values) < 2:
            return None

        # Calculate average
        avg_value = sum(v for _, v in window_values) / len(window_values)

        return RollingAverage(
            window_months=window_months,
            value=avg_value,
            data_points=len(window_values),
            start_date=window_values[0][0],
            end_date=window_values[-1][0],
        )

    def _calculate_momentum(self, values: list[tuple[date, float]], higher_is_better: bool = True) -> MomentumIndicator:
        """
        Calculate trend momentum (acceleration/deceleration).

        Momentum is determined by analyzing the rate of change
        over time and whether that rate is increasing or decreasing.
        """
        if len(values) < 3:
            return MomentumIndicator(
                momentum_type=MomentumType.STEADY,
                rate_of_change=0.0,
                acceleration=0.0,
                confidence=0.0,
            )

        # Calculate period-over-period changes
        changes = []
        for i in range(1, len(values)):
            prev_val = values[i - 1][1]
            curr_val = values[i][1]
            if prev_val != 0:
                change_pct = (curr_val - prev_val) / abs(prev_val) * 100
                changes.append(change_pct)

        if len(changes) < 2:
            avg_change = changes[0] if changes else 0.0
            return MomentumIndicator(
                momentum_type=MomentumType.STEADY,
                rate_of_change=avg_change,
                acceleration=0.0,
                confidence=0.3,
            )

        # Calculate average rate of change
        avg_change = sum(changes) / len(changes)

        # Calculate acceleration (change in rate of change)
        accelerations = []
        for i in range(1, len(changes)):
            accelerations.append(changes[i] - changes[i - 1])

        avg_acceleration = sum(accelerations) / len(accelerations) if accelerations else 0.0

        # Determine momentum type
        # Use module-level momentum thresholds

        if abs(avg_acceleration) < MOMENTUM_ACCELERATION:
            if abs(avg_change) < MOMENTUM_CHANGE:
                momentum_type = MomentumType.STEADY
            else:
                # Consistent direction without acceleration
                momentum_type = MomentumType.STEADY
        elif avg_change > 0 and avg_acceleration > 0:
            # Positive trend, accelerating
            momentum_type = MomentumType.ACCELERATING
        elif avg_change < 0 and avg_acceleration < 0:
            # Negative trend, accelerating (getting worse faster)
            momentum_type = MomentumType.ACCELERATING
        elif avg_change > 0 and avg_acceleration < 0:
            # Positive trend, decelerating (slowing down)
            momentum_type = MomentumType.DECELERATING
        elif avg_change < 0 and avg_acceleration > 0:
            # Negative trend, decelerating (getting better)
            momentum_type = MomentumType.DECELERATING
        else:
            # Check for trend reversal
            recent_changes = changes[-3:] if len(changes) >= 3 else changes
            if len(recent_changes) >= 2:
                first_half = sum(changes[: len(changes) // 2]) / (len(changes) // 2) if len(changes) >= 2 else 0
                second_half = (
                    sum(changes[len(changes) // 2 :]) / (len(changes) - len(changes) // 2) if len(changes) >= 2 else 0
                )
                if (first_half > 0 and second_half < 0) or (first_half < 0 and second_half > 0):
                    momentum_type = MomentumType.REVERSING
                else:
                    momentum_type = MomentumType.STEADY
            else:
                momentum_type = MomentumType.STEADY

        # Calculate confidence based on consistency
        if len(changes) >= 3:
            # Standard deviation as measure of consistency
            mean_change = avg_change
            variance = sum((c - mean_change) ** 2 for c in changes) / len(changes)
            std_dev = float(variance) ** 0.5

            # Lower std_dev = higher confidence (more consistent)
            if std_dev < STDDEV_HIGH_CONFIDENCE:
                confidence = 0.9
            elif std_dev < STDDEV_MEDIUM_CONFIDENCE:
                confidence = 0.7
            elif std_dev < STDDEV_LOW_CONFIDENCE:
                confidence = 0.5
            else:
                confidence = 0.3
        else:
            confidence = 0.3

        return MomentumIndicator(
            momentum_type=momentum_type,
            rate_of_change=avg_change,
            acceleration=avg_acceleration,
            confidence=confidence,
        )

    def _determine_trend_direction(
        self, values: list[tuple[date, float]], higher_is_better: bool = True
    ) -> TrendDirection:
        """Determine overall trend direction from values."""
        if len(values) < 2:
            return TrendDirection.NEUTRAL

        first_value = values[0][1]
        last_value = values[-1][1]
        change = last_value - first_value

        if abs(change) < abs(first_value) / 100:  # Less than 1% change
            return TrendDirection.NEUTRAL

        if change > 0:
            return TrendDirection.POSITIVE if higher_is_better else TrendDirection.NEGATIVE
        else:
            return TrendDirection.NEGATIVE if higher_is_better else TrendDirection.POSITIVE

    def analyze_metric(
        self, metric_name: str, extractor: Callable[..., Any], higher_is_better: bool = True
    ) -> Optional[RollingWindowResult]:
        """
        Analyze rolling windows for a specific metric.

        Args:
            metric_name: Name of the metric being analyzed
            extractor: Function that takes a PeriodSnapshot and returns the value
            higher_is_better: Whether an increase is favorable

        Returns:
            RollingWindowResult or None if insufficient data
        """
        values = self._get_values_for_metric(extractor)

        if len(values) < 2:
            return None

        # Calculate rolling averages for each window
        rolling_averages = {}
        for window in self.SUPPORTED_WINDOWS:
            avg = self._calculate_rolling_average(values, window)
            if avg:
                rolling_averages[window] = avg

        if not rolling_averages:
            return None

        # Calculate momentum
        momentum = self._calculate_momentum(values, higher_is_better)

        # Get current value and trend direction
        current_value = values[-1][1]
        trend_direction = self._determine_trend_direction(values, higher_is_better)

        return RollingWindowResult(
            metric_name=metric_name,
            rolling_averages=rolling_averages,
            momentum=momentum,
            current_value=current_value,
            trend_direction=trend_direction,
        )

    def analyze_category_totals(self) -> dict[str, RollingWindowResult]:
        """Analyze rolling windows for all category totals."""
        results = {}

        metrics = [
            ("total_assets", lambda s: s.category_totals.total_assets, True),
            ("total_liabilities", lambda s: s.category_totals.total_liabilities, False),
            ("total_equity", lambda s: s.category_totals.total_equity, True),
            ("total_revenue", lambda s: s.category_totals.total_revenue, True),
            ("total_expenses", lambda s: s.category_totals.total_expenses, False),
        ]

        for metric_name, extractor, higher_is_better in metrics:
            result = self.analyze_metric(metric_name, extractor, higher_is_better)
            if result:
                results[metric_name] = result

        return results

    def analyze_ratios(self) -> dict[str, RollingWindowResult]:
        """Analyze rolling windows for all calculated ratios."""
        results = {}

        ratio_metrics = [
            ("current_ratio", lambda s: s.ratios.get("current_ratio"), True),
            ("quick_ratio", lambda s: s.ratios.get("quick_ratio"), True),
            ("debt_to_equity", lambda s: s.ratios.get("debt_to_equity"), False),
            ("gross_margin", lambda s: s.ratios.get("gross_margin"), True),
            ("net_profit_margin", lambda s: s.ratios.get("net_profit_margin"), True),
            ("operating_margin", lambda s: s.ratios.get("operating_margin"), True),
            ("return_on_assets", lambda s: s.ratios.get("return_on_assets"), True),
            ("return_on_equity", lambda s: s.ratios.get("return_on_equity"), True),
        ]

        for metric_name, extractor, higher_is_better in ratio_metrics:
            result = self.analyze_metric(metric_name, extractor, higher_is_better)
            if result:
                results[metric_name] = result

        return results

    def get_full_analysis(self) -> dict[str, Any]:
        """Get complete rolling window analysis for all metrics."""
        category_results = self.analyze_category_totals()
        ratio_results = self.analyze_ratios()

        return {
            "periods_analyzed": len(self.snapshots),
            "supported_windows": self.SUPPORTED_WINDOWS,
            "date_range": {
                "start": self.snapshots[0].period_date.isoformat() if self.snapshots else None,
                "end": self.snapshots[-1].period_date.isoformat() if self.snapshots else None,
            },
            "category_rolling": {k: v.to_dict() for k, v in category_results.items()},
            "ratio_rolling": {k: v.to_dict() for k, v in ratio_results.items()},
        }

    def to_dict(self) -> dict[str, Any]:
        """Return full analysis as serializable dictionary."""
        return self.get_full_analysis()


def create_period_snapshot(
    period_date: date, period_type: str, category_totals: CategoryTotals, ratios: Optional[dict[str, float]] = None
) -> PeriodSnapshot:
    """
    Factory function to create a PeriodSnapshot.

    Args:
        period_date: End date of the period
        period_type: "monthly", "quarterly", or "annual"
        category_totals: CategoryTotals object with aggregate amounts
        ratios: Optional dict of pre-calculated ratio values

    Returns:
        PeriodSnapshot object
    """
    if ratios is None:
        # Calculate ratios from category totals
        engine = RatioEngine(category_totals)
        all_ratios = engine.calculate_all_ratios()
        ratios = {name: result.value for name, result in all_ratios.items() if result.value is not None}

    return PeriodSnapshot(
        period_date=period_date,
        period_type=period_type,
        category_totals=category_totals,
        ratios=ratios,
    )


# Keywords for identifying current vs non-current assets
CURRENT_ASSET_KEYWORDS = [
    "cash",
    "bank",
    # Sprint 930: QuickBooks-style cash names carry no "cash" / "bank" — they were
    # left out of current assets (current ratio 1.05 where 2.16 was right).
    "checking",
    "savings",
    "undeposited",
    "money market",
    "a/r",
    "receivable",
    "inventory",
    # Sprint 933 (evaluation P1-3): inventory stages, advances to employees and the
    # construction contract asset are current; none carried a current keyword.
    "raw material",
    "work in process",
    "work in progress",
    "finished goods",
    "merchandise",
    "obsolescence",
    "advance",
    "in excess of billing",
    "prepaid",
    "supplies",
    "short-term",
    "short term",
    "current",
    "marketable securities",
]

# Sprint 829: names that mark an account non-current. The current-keyword
# fallback matched substrings, so "Non-current Receivable" ("current",
# "receivable") and "Long-term Notes Payable" ("payable") were counted as
# current — inflating or deflating the current ratio. Deferred taxes are
# non-current under ASC 740 (ASU 2015-17) / IAS 1.56.
_NON_CURRENT_MARKERS = (
    "non-current",
    "noncurrent",
    "non current",
    "long-term",
    "long term",
)
# Non-current by nature unless the name says otherwise ("Pension Liability - Current",
# "Short-term Mortgage"): an explicit current label wins (Codex #424). Deferred taxes
# stay non-current whatever the name (ASC 740 / IAS 1.56 allow no current part).
_DEFERRED_TAX_MARKERS = ("deferred tax",)
_NON_CURRENT_BY_NATURE = (
    "mortgage",
    # Sprint 930: bonds are long-term debt (a current portion is caught first).
    "bonds payable",
    "bond payable",
    # Sprint 933: settled beyond the year by nature.
    "pension",
    "asset retirement",
)
# Current liabilities whose names carry no "payable"/"accrued": they were left
# out of current liabilities entirely. A revolving line of credit is current.
_CURRENT_LIABILITY_EXTRA = (
    "deferred revenue",
    "unearned",
    "customer deposit",
    "line of credit",
    # Sprint 930: a credit card balance is due within the year; "a/p" carries no "payable".
    "credit card",
    "a/p",
    # Sprint 933 (evaluation P1-3): due within the year, no "payable" / "accrued" in the name.
    "payroll liabilit",
    "withholding",
    "customer credit",
    "sales tax",
    "overdraft",
    "billings in excess",
    "gift card",
    "customer advance",
    "advances from customer",
)
# Sprint 933: inventory stages and the obsolescence reserve (contra-inventory) feed
# ``inventory`` as well as current assets — the quick ratio takes them out.
_INVENTORY_MARKERS = (
    "inventory",
    "raw material",
    "work in process",
    "work in progress",
    "finished goods",
    "merchandise",
    "obsolescence",
)
# The allowance is contra-AR: DSO and the current ratio use net receivables.
_AR_ALLOWANCE_MARKERS = ("doubtful", "bad debt", "credit loss", "receivable")
# ...unless the name is the current slice of a long-term balance.
_CURRENT_PORTION_MARKERS = ("current portion", "current maturit", "due within one year")


_CURRENT_LABELS = ("current", "short-term", "short term")


def _is_non_current_name(account_lower: str) -> bool:
    if any(m in account_lower for m in _CURRENT_PORTION_MARKERS):
        return False
    if any(m in account_lower for m in _NON_CURRENT_MARKERS):
        return True  # labeled non-current / long-term ("non-current" also contains "current")
    if any(m in account_lower for m in _DEFERRED_TAX_MARKERS):
        return True
    if any(m in account_lower for m in _NON_CURRENT_BY_NATURE):
        return not any(m in account_lower for m in _CURRENT_LABELS)
    return False


# Sprint 933 (CEO decision 2026-12-11, evaluation P1-3): a loan, note or lease
# liability whose name says neither current nor long-term is non-current, and the
# ratios say so. Before, "Notes Payable" / "Loan Payable" were current (they contain
# "payable") while "Equipment Loan" / "SBA Loan" were non-current — one kind of
# account in two buckets. Most small-business borrowing is multi-year; counting it
# all as current could report a working-capital deficit the entity does not have.
_DEBT_MARKERS = ("loan", "note payable", "notes payable", "lease liabilit", "lease obligation", "debt")
_DEBT_TERM_MARKERS = ("current", "short-term", "short term", "line of credit", "credit card", "overdraft", "due within")


def _is_unlabeled_debt(account_lower: str) -> bool:
    """A borrowing whose name gives no term — not interest on it, not a revolving line."""
    if not any(m in account_lower for m in _DEBT_MARKERS) or "interest" in account_lower:
        return False
    if _is_non_current_name(account_lower):
        return False  # labeled long-term, or long-term by nature (mortgage, bonds)
    return not any(m in account_lower for m in _DEBT_TERM_MARKERS)


# Sprint 530 Fix 5 (module level since Sprint 933): a supplied subtype decides the bucket.
_CURRENT_LIABILITY_SUBTYPES = ("current liability", "current liabilities")
_NON_CURRENT_LIABILITY_SUBTYPES = (
    "non-current liability",
    "non-current liabilities",
    "noncurrent liability",
    "noncurrent liabilities",
    "long-term liability",
    "long-term liabilities",
)


def summarize_unlabeled_debt(
    account_balances: dict[str, dict[str, Any]],
    classified_accounts: dict[str, str],
    account_subtypes: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Liability accounts ``extract_category_totals`` treated as non-current because their name gives no term."""
    subtypes = account_subtypes or {}
    count = 0
    total = Decimal("0")
    for name, balances in account_balances.items():
        if classified_accounts.get(name, "unknown") != "liability":
            continue
        subtype = (subtypes.get(name) or "").strip().lower()
        if subtype in _CURRENT_LIABILITY_SUBTYPES or subtype in _NON_CURRENT_LIABILITY_SUBTYPES:
            continue
        if not _is_unlabeled_debt(name.lower()):
            continue
        net = Decimal(str(balances.get("credit", 0))) - Decimal(str(balances.get("debit", 0)))
        if net == 0:
            continue
        count += 1
        total += net
    return {"count": count, "total_balance": float(quantize_monetary(total))}


def debt_basis_disclosure(unlabeled_debt: dict[str, Any] | None) -> Optional[str]:
    """Sprint 933: the sentence shown wherever the current ratio is shown. ``None`` when nothing to disclose."""
    count = int((unlabeled_debt or {}).get("count") or 0)
    if count == 0:
        return None
    total = float((unlabeled_debt or {}).get("total_balance") or 0)
    plural = count != 1
    return (
        f"{count} loan, note or lease account{'s' if plural else ''} (${total:,.2f}) "
        f"{'carry' if plural else 'carries'} no current or long-term label and "
        f"{'are' if plural else 'is'} treated as non-current: the current ratio and working capital exclude "
        f'{"them" if plural else "it"}. Name the part due within a year (e.g. "Current Portion of ...") or '
        "supply an account subtype to include it."
    )


# Sprint 293: Keywords for identifying accounts payable (trade payables)
# Excludes notes payable, interest payable, taxes payable, etc.
ACCOUNTS_PAYABLE_KEYWORDS = [
    "accounts payable",
    "trade payable",
    "trade payables",
    "a/p",
    "vendor payable",
]

# Keywords for COGS identification
COGS_KEYWORDS = [
    "cost of goods",
    "cogs",
    "cost of sales",
    "cost of revenue",
    "direct cost",
    "direct material",
    "direct labor",
    "manufacturing cost",
    # Sprint 917 (MP-1): manufacturing cost-of-sales lines that were left in
    # operating expenses (or out of every total), so the gross margin of every
    # trial balance tool overstated it.
    "manufacturing overhead",
    "factory overhead",
    "freight in",
    "freight-in",
    "inbound freight",
    "purchase price variance",
    "cost variance",
    "shrinkage",
]

# Sprint 917 (MP-1): revenue-typed accounts that are not sales. Gross margin is
# computed on net sales (ASC 606 revenue less returns and discounts), not on
# interest income or a gain on disposal. They stay in ``total_revenue`` (so net
# income is unchanged) and are also summed into ``other_income``.
OTHER_INCOME_KEYWORDS = [
    "interest income",
    "dividend income",
    "investment income",
    "gain on",
    "gains on",
    "gain from",
    "other income",
    "non-operating",
    "nonoperating",
    "foreign exchange gain",
    "exchange gain",
]

# Sprint 26: Keywords for Operating Expenses identification
OPERATING_EXPENSE_KEYWORDS = [
    "salary",
    "salaries",
    "wage",
    "wages",
    "payroll",
    "rent",
    "lease",
    "utilities",
    "utility",
    "insurance",
    "depreciation",
    "amortization",
    "office",
    "supplies",
    "maintenance",
    "repair",
    "advertising",
    "marketing",
    "promotion",
    "travel",
    "entertainment",
    "meals",
    "professional fee",
    "legal",
    "accounting",
    "consulting",
    "telephone",
    "internet",
    "communication",
    "training",
    "education",
    "subscription",
    "bank fee",
    "bank charge",
    "service charge",
    "operating",
    "administrative",
    "general expense",
    "g&a",
    "selling expense",
    "distribution",
]

# Keywords that indicate NON-operating expenses (exclude from operating expenses)
NON_OPERATING_KEYWORDS = [
    "interest expense",
    "interest payment",
    "tax",
    "taxation",
    "income tax",
    "tax expense",
    "extraordinary",
    "unusual",
    "non-recurring",
    "loss on sale",
    "loss on disposal",
    "impairment",
    "discontinued",
    "restructuring",
]

# Sprint 624: Keywords identifying interest expense for the Interest Coverage
# ratio. "Interest income" and "interest receivable" are revenue/asset items —
# excluded by both category routing (these flow through revenue/asset paths,
# not the expense branch) and by the explicit "income"/"receivable" check.
INTEREST_EXPENSE_KEYWORDS = [
    "interest expense",
    "interest payment",
    "interest paid",
    "finance charge",
    "finance cost",
    "borrowing cost",
]


# Sprint 530: a supplied subtype decides the asset bucket (module level since Sprint 938).
_CURRENT_ASSET_SUBTYPES = ("current asset", "current assets")
_NON_CURRENT_ASSET_SUBTYPES = (
    "non-current asset",
    "non-current assets",
    "noncurrent asset",
    "noncurrent assets",
    "long-term asset",
    "long-term assets",
    "fixed asset",
    "fixed assets",
)
_CURRENT_LIABILITY_NAME_MARKERS = (
    "payable",
    "current",
    "short-term",
    "short term",
    "accrued",
    *_CURRENT_LIABILITY_EXTRA,
)


def _is_ar_allowance_by_name(account_lower: str, subtype_lower: str = "") -> bool:
    """An allowance against receivables placed current by its name (Sprint 829), not by a subtype."""
    if subtype_lower in _CURRENT_ASSET_SUBTYPES or subtype_lower in _NON_CURRENT_ASSET_SUBTYPES:
        return False
    if _is_non_current_name(account_lower):
        return False
    return "allowance" in account_lower and any(m in account_lower for m in _AR_ALLOWANCE_MARKERS)


def is_current(category: str, account_lower: str, subtype_lower: str = "") -> bool:
    """Whether an asset or liability belongs in the current bucket.

    Sprint 938 (evaluation P2-9): the single rule for the current ratio, working capital and the
    financial statements. The statements' lead sheets had their own name rules and put Credit Card,
    Payroll Liabilities and Billings in Excess under long-term liabilities, and an unlabeled
    Loan Payable under current — against the CEO's 2026-12-11 decision (Sprint 933).

    A supplied subtype decides; then a non-current name; then (assets) an allowance against
    receivables; then the current keywords. Liabilities: a loan, note or lease with no term in
    its name is non-current. Anything that is not an asset or liability returns False.
    """
    if category == "asset":
        if subtype_lower in _NON_CURRENT_ASSET_SUBTYPES:
            return False
        if subtype_lower in _CURRENT_ASSET_SUBTYPES:
            return True
        if _is_non_current_name(account_lower):
            return False
        if _is_ar_allowance_by_name(account_lower, subtype_lower):
            return True
        return any(kw in account_lower for kw in CURRENT_ASSET_KEYWORDS)
    if category == "liability":
        if subtype_lower in _NON_CURRENT_LIABILITY_SUBTYPES:
            return False
        if subtype_lower in _CURRENT_LIABILITY_SUBTYPES:
            return True
        if _is_non_current_name(account_lower) or _is_unlabeled_debt(account_lower):
            return False
        return any(kw in account_lower for kw in _CURRENT_LIABILITY_NAME_MARKERS)
    return False


def extract_category_totals(
    account_balances: dict[str, dict[str, Any]],
    classified_accounts: dict[str, str],
    account_subtypes: dict[str, str] | None = None,
) -> CategoryTotals:
    """Extract aggregate category totals from account balances.

    Sprint 530 Fix 5/7: When ``account_subtypes`` is provided (raw CSV type
    values like "Current Asset", "Cost of Revenue"), uses them for
    current/non-current stratification and COGS recognition *before* falling
    back to keyword matching.
    """
    totals = CategoryTotals()
    subtypes = account_subtypes or {}

    _COGS_SUBTYPES = (
        "cost of revenue",
        "cost of goods sold",
        "cogs",
        "cost of sales",
        "direct costs",
        "direct cost",
    )

    for account_name, balances in account_balances.items():
        debit = Decimal(str(balances.get("debit", 0)))
        credit = Decimal(str(balances.get("credit", 0)))
        net_balance = debit - credit

        # Get classification for this account
        category = classified_accounts.get(account_name, "unknown")
        account_lower = account_name.lower()
        subtype_raw = subtypes.get(account_name, "")
        subtype_lower = subtype_raw.strip().lower() if subtype_raw else ""

        if category == "asset":
            # Assets have natural debit balance
            amount = abs(net_balance) if net_balance > 0 else -abs(net_balance)
            totals.total_assets += amount

            # Sprint 938: one rule for the ratios and the financial statements (``is_current``).
            if is_current("asset", account_lower, subtype_lower):
                totals.current_assets += amount
                if _is_ar_allowance_by_name(account_lower, subtype_lower):
                    totals.accounts_receivable += amount  # Sprint 829: net AR (amount is negative)
                else:
                    if any(m in account_lower for m in _INVENTORY_MARKERS):
                        totals.inventory += amount
                    if "receivable" in account_lower:
                        totals.accounts_receivable += amount

        elif category == "liability":
            # Liabilities have natural credit balance
            amount = abs(net_balance) if net_balance < 0 else -abs(net_balance)
            totals.total_liabilities += amount

            if is_current("liability", account_lower, subtype_lower):
                totals.current_liabilities += amount
                if any(kw in account_lower for kw in ACCOUNTS_PAYABLE_KEYWORDS):
                    totals.accounts_payable += amount

        elif category == "equity":
            # Equity has natural credit balance
            amount = abs(net_balance) if net_balance < 0 else -abs(net_balance)
            totals.total_equity += amount

        elif category == "revenue":
            # Revenue has natural credit balance
            amount = abs(net_balance) if net_balance < 0 else -abs(net_balance)
            totals.total_revenue += amount
            if any(kw in account_lower for kw in OTHER_INCOME_KEYWORDS):
                totals.other_income += amount

        elif category == "expense":
            # Expenses have natural debit balance
            amount = abs(net_balance) if net_balance > 0 else -abs(net_balance)
            totals.total_expenses += amount

            # Sprint 530 Fix 7: Use subtype for COGS recognition
            if subtype_lower in _COGS_SUBTYPES:
                totals.cost_of_goods_sold += amount
            elif any(kw in account_lower for kw in COGS_KEYWORDS):
                totals.cost_of_goods_sold += amount
            # Sprint 26: Check if Operating Expense (not COGS, not non-operating)
            elif any(kw in account_lower for kw in OPERATING_EXPENSE_KEYWORDS):
                # Exclude non-operating items
                if not any_word_in(account_lower, NON_OPERATING_KEYWORDS):
                    totals.operating_expenses += amount

            # Sprint 624: Capture interest expense separately for coverage ratio
            if "income" not in account_lower and "receivable" not in account_lower:
                if any(kw in account_lower for kw in INTEREST_EXPENSE_KEYWORDS):
                    totals.interest_expense += amount

    log_secure_operation(
        "category_totals_extracted",
        f"Extracted totals - Assets: ${totals.total_assets:,.2f}, "
        f"Liabilities: ${totals.total_liabilities:,.2f}, "
        f"Current Assets: ${totals.current_assets:,.2f}, "
        f"Current Liabilities: ${totals.current_liabilities:,.2f}, "
        f"COGS: ${totals.cost_of_goods_sold:,.2f}, "
        f"Revenue: ${totals.total_revenue:,.2f}",
    )

    return totals


def summarize_unclassified(
    account_balances: dict[str, dict[str, Any]],
    classified_accounts: dict[str, str],
) -> dict[str, Any]:
    """Accounts ``extract_category_totals`` leaves out because their category is unknown.

    Sprint 829: the ratios were computed without them and said nothing — a TB
    with 59 unclassified accounts produced a confident current ratio. The
    count and absolute balance travel with the analytics so every surface can
    state what the ratios exclude.
    """
    count = 0
    total = Decimal("0")
    for name, balances in account_balances.items():
        if classified_accounts.get(name, "unknown") != "unknown":
            continue
        net = Decimal(str(balances.get("debit", 0))) - Decimal(str(balances.get("credit", 0)))
        if net == 0:
            continue
        count += 1
        total += abs(net)
    return {"count": count, "total_abs_balance": float(quantize_monetary(total))}


def calculate_analytics(
    category_totals: CategoryTotals, previous_totals: Optional[CategoryTotals] = None
) -> dict[str, Any]:
    """Calculate all analytics (ratios, common-size, variances, DuPont)."""
    # Calculate ratios. Prior-period totals feed the average-balance
    # denominators for ROA/ROE (Sprint 681).
    ratio_engine = RatioEngine(category_totals, prior_period_totals=previous_totals)
    ratios = ratio_engine.to_dict()

    # Calculate common-size percentages
    common_size = CommonSizeAnalyzer(category_totals)
    common_size_analysis = common_size.to_dict()

    # Calculate variances if previous data available
    variance_analyzer = VarianceAnalyzer(category_totals, previous_totals)
    variances = variance_analyzer.to_dict()

    # DuPont decomposition (Sprint 798).
    #
    # The engine for this has existed since the ratio work, and
    # `docs/07-user-facing/USER_GUIDE.md` has told customers it "is available
    # when all components are calculable" — but nothing called it. Its only
    # caller in the repository was a unit test: no route, no PDF section, no
    # frontend reference, and no mention in the OpenAPI snapshot. The claim
    # was true of the code and false of the product.
    #
    # Attaching it here rather than behind a new endpoint is deliberate: every
    # surface that shows ratios already consumes `calculate_analytics`, so the
    # decomposition appears wherever the ratios it decomposes appear. `None`
    # when any denominator is zero, which is exactly the documented condition.
    #
    # NOTE on prior-period deltas: `calculate_dupont` returns them when
    # `previous_totals` is supplied, but both call sites of this function
    # (`audit/pipeline.py:429` and `:697`) currently pass `previous_totals=None`,
    # so in the shipped product the deltas never appear. The user guide
    # deliberately does not promise them — claiming a capability no path can
    # reach is the exact defect Sprint 798 was fixing. Threading prior-period
    # totals through the pipeline is separate follow-up work; when it lands,
    # the frontend already renders the deltas and the guide can say so.
    dupont = ratio_engine.calculate_dupont(previous_totals=previous_totals)

    return {
        "category_totals": category_totals.to_dict(),
        "ratios": ratios,
        "common_size": common_size_analysis,
        "variances": variances,
        "dupont": dupont.to_dict() if dupont else None,
        "has_previous_data": previous_totals is not None,
        # Sprint 832: the equity basis every equity-based ratio above used.
        # `category_totals.total_equity` stays the equity accounts as they
        # stand; `effective_equity` = that + `equity_includes_current_earnings`
        # (0.0 on closed books). `equity_basis_note` is the disclosure text,
        # None when there is nothing to disclose.
        "equity_includes_current_earnings": float(quantize_monetary(ratio_engine.unclosed_earnings)),
        "effective_equity": float(quantize_monetary(ratio_engine.equity)),
        "equity_basis_note": equity_basis_disclosure(ratio_engine.unclosed_earnings),
    }
