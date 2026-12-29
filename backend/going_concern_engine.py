"""
Paciolus — Going Concern Indicator Profile Engine
Sprint 360: Phase XLIX — ISA 570
Sprint 685: expanded indicator set + test consolidation.

Aggregates TB + optional cash-flow signals into ISA 570 going concern
indicators. Deterministic tests (Sprint 685 post-consolidation):

1. Net liability position — total liabilities exceed total assets
2. Working capital deficit — merged from the prior current-ratio and
   negative-working-capital tests, which were mathematically
   equivalent (current_ratio < 1.0 ⇔ working_capital < 0). Keeps the
   dollar-magnitude output — more informative for GC than the ratio.
3. Net loss / recurring losses — a loss in the current period is reported as
   "Net Loss"; it is called "Recurring Losses" only when the prior period also
   shows a loss (Sprint 898 A-F8: one period cannot show recurrence)
4. Revenue decline — period-over-period revenue decrease
5. High leverage — debt-to-equity ratio above 3.0
6. Negative operating cash flow — optional; runs when
   ``operating_cash_flow`` is supplied. ISA 570's application material lists
   negative operating cash flows among its examples of financial events
   or conditions, distinct from accrual-basis losses.
7. Covenant breach — optional; runs when ``covenant_thresholds``
   is supplied (auditor-configurable floors/ceilings on current
   ratio, interest coverage, debt/equity).

Example categories in ISA 570's application material that this engine CANNOT detect from TB
alone are documented in ``DISCLAIMER`` and surfaced as narrative
prompts in ``_build_narrative``:
  * Loss of key customer / supplier
  * Loss of key management
  * Labor disputes
  * Pending litigation with material exposure
  * Non-compliance with capital requirements
  * Inability to obtain financing for essential investments

Guardrail: Descriptive metrics only — factual observations, no
conclusions. This analysis does NOT constitute an audit opinion on
going concern. All computation is ephemeral (zero-storage compliance).

ISA 570 (Going Concern) application material (examples of events or conditions;
Sprint 837 removed unconfirmed paragraph numbers), IAS 1.25–26 (IAS 8 from 2027).
The 3.0 leverage and 10% revenue-decline thresholds are Paciolus conventions.
"""

from dataclasses import dataclass, field
from typing import Optional

import standards_registry
from shared.plurals import counted


def _usd(value: float) -> str:
    """Money with the sign before the symbol: -$1,000.00, not $-1,000.00 (evaluation P3)."""
    return f"-${abs(value):,.2f}" if value < 0 else f"${value:,.2f}"


NEAR_ZERO = 1e-10

# Thresholds
LEVERAGE_THRESHOLD = 3.0
REVENUE_DECLINE_THRESHOLD = 0.10  # 10% decline triggers indicator
# Where a triggered indicator is "high" rather than "medium".
LEVERAGE_HIGH = 5.0
REVENUE_DECLINE_HIGH = 0.25
WORKING_CAPITAL_HIGH_DIVISOR = 2  # a deficit above current assets divided by this
CASH_FLOW_HIGH_MATERIALITY_MULTIPLE = 2
COVENANT_HIGH_BREACHES = 2

DISCLAIMER = (
    "IMPORTANT: This analysis presents factual financial metrics only and does "
    "not constitute an audit conclusion regarding going concern. The indicators "
    "surfaced here are a TB-derivable subset of the examples in ISA 570's "
    "application material — they cover "
    "liquidity, leverage, profitability, revenue trajectory, and (when "
    "supplied) operating cash flow and covenant compliance. ISA 570 also "
    "gives examples this engine CANNOT derive from a trial balance alone: "
    "loss of key customers or management, labor disputes, material pending "
    "litigation, non-compliance with capital requirements, and inability to "
    "obtain essential financing. Auditors must evaluate those categories "
    "independently. No automated analysis replaces the auditor's professional "
    f"judgment under {standards_registry.get('ISA 570').edition}. "
    f"{standards_registry.get('ISA 570').edition}: {standards_registry.get('ISA 570').revision_note}"
)


@dataclass(frozen=True)
class CovenantThresholds:
    """Sprint 685: auditor-configurable covenant thresholds.

    Only thresholds set to a non-None value are evaluated. A breach fires
    one indicator; the narrative names which specific floor/ceiling
    tripped. Defaults are typical mid-market private-credit covenants
    but should be overridden to match the entity's actual loan agreement.
    """

    # Current ratio MUST be at or above this value (floor).
    min_current_ratio: Optional[float] = None
    # Interest coverage (EBIT / interest expense) MUST be at or above this.
    min_interest_coverage: Optional[float] = None
    # Debt-to-equity MUST be at or below this (ceiling).
    max_debt_to_equity: Optional[float] = None


# ═══════════════════════════════════════════════════════════════
# Dataclasses
# ═══════════════════════════════════════════════════════════════


@dataclass
class GoingConcernIndicator:
    """A single going concern indicator observation."""

    indicator_name: str
    triggered: bool
    threshold_proximity: str  # "far_above", "above", "near" — distance from threshold
    description: str
    metric_value: Optional[float] = None
    threshold: Optional[float] = None

    def to_dict(self) -> dict:
        result: dict = {
            "indicator_name": self.indicator_name,
            "triggered": self.triggered,
            "threshold_proximity": self.threshold_proximity,
            "description": self.description,
        }
        if self.metric_value is not None:
            result["metric_value"] = round(self.metric_value, 2)
        if self.threshold is not None:
            result["threshold"] = round(self.threshold, 2)
        return result


@dataclass
class GoingConcernReport:
    """Complete going concern indicator profile."""

    indicators: list[GoingConcernIndicator] = field(default_factory=list)
    indicators_triggered: int = 0
    indicators_checked: int = 0
    prior_period_available: bool = False
    narrative: str = ""
    disclaimer: str = DISCLAIMER
    # Sprint 931 (evaluation 2026-12-11 P1-1): accounts the classifier left
    # "unknown" are outside every total these indicators read. ``evaluated`` is
    # False when their balance exceeds materiality — the indicators are then not
    # computed, because they could state a loss, a deficit or negative equity
    # the trial balance does not show. ``unclassified_note`` says why, or (when
    # evaluated) what the figures leave out.
    evaluated: bool = True
    unclassified_note: str = ""

    def to_dict(self) -> dict:
        return {
            "indicators": [i.to_dict() for i in self.indicators],
            "indicators_triggered": self.indicators_triggered,
            "indicators_checked": self.indicators_checked,
            "prior_period_available": self.prior_period_available,
            "narrative": self.narrative,
            "disclaimer": self.disclaimer,
            "evaluated": self.evaluated,
            "unclassified_note": self.unclassified_note,
        }


# ═══════════════════════════════════════════════════════════════
# Indicator tests
# ═══════════════════════════════════════════════════════════════


def _test_net_liability_position(
    total_assets: float,
    total_liabilities: float,
    total_equity: float,
) -> GoingConcernIndicator:
    """Test 1: Net liability position — liabilities exceed assets (negative equity)."""
    triggered = total_equity < -NEAR_ZERO and total_liabilities > total_assets
    excess = total_liabilities - total_assets if triggered else 0.0

    if triggered:
        severity = "high"
        description = (
            f"Total liabilities ({_usd(total_liabilities)}) exceed total assets "
            f"({_usd(total_assets)}) by {_usd(excess)}. "
            f"Total equity is {_usd(total_equity)}."
        )
    else:
        severity = "low"
        description = (
            f"Total assets ({_usd(total_assets)}) exceed total liabilities "
            f"({_usd(total_liabilities)}). Total equity is {_usd(total_equity)}."
        )

    return GoingConcernIndicator(
        indicator_name="Net Liability Position",
        triggered=triggered,
        threshold_proximity=severity,
        description=description,
        metric_value=total_equity,
    )


def _test_working_capital_deficit(
    current_assets: float,
    current_liabilities: float,
) -> GoingConcernIndicator:
    """Sprint 685: merged test for liquidity risk.

    The prior implementation had two separate tests — "Current Ratio < 1.0"
    and "Negative Working Capital" — that were mathematically equivalent:
    current_ratio < 1.0 ⇔ current_assets < current_liabilities ⇔
    working_capital < 0. Running both double-counted the indicator in the
    "2-of-6 triggered" threshold logic.

    The consolidated test preserves both the ratio AND the dollar deficit
    in the description (ratio is comparable across entities, deficit is
    more actionable for a specific engagement). Keeps ``metric_value``
    as the working-capital dollar amount (more informative for GC memos).
    """
    # Edge case: zero current liabilities — ratio is undefined, but
    # working capital = current_assets and is always non-negative.
    if abs(current_liabilities) < NEAR_ZERO:
        working_capital = current_assets
        return GoingConcernIndicator(
            indicator_name="Working Capital Deficit",
            triggered=False,
            threshold_proximity="low",
            description=(
                f"Current liabilities are zero; working capital equals "
                f"current assets ({_usd(current_assets)}). Current ratio "
                "is not meaningful."
            ),
            metric_value=working_capital,
        )

    working_capital = current_assets - current_liabilities
    ratio = current_assets / current_liabilities
    triggered = working_capital < -NEAR_ZERO

    if triggered:
        deficit = abs(working_capital)
        # Severity escalates when the deficit is more than half of current
        # assets (i.e., current liabilities are more than 1.5× current
        # assets) — indicates severe liquidity stress.
        severity = "high" if deficit > max(current_assets / WORKING_CAPITAL_HIGH_DIVISOR, NEAR_ZERO) else "medium"
        description = (
            f"Working capital deficit of {_usd(deficit)} "
            f"(current assets {_usd(current_assets)} vs. current "
            f"liabilities {_usd(current_liabilities)}; current ratio "
            f"{ratio:.2f})."
        )
    else:
        severity = "low"
        description = f"Working capital is {_usd(working_capital)} (current ratio {ratio:.2f})."

    return GoingConcernIndicator(
        indicator_name="Working Capital Deficit",
        triggered=triggered,
        threshold_proximity=severity,
        description=description,
        metric_value=working_capital,
        threshold=0.0,  # Deficit threshold is zero (working capital must be ≥ 0)
    )


def _test_negative_operating_cash_flow(
    operating_cash_flow: float,
    materiality_threshold: float,
) -> GoingConcernIndicator:
    """Sprint 685: negative operating cash flow (an ISA 570 example indicator).

    Distinct from "recurring losses" because accrual-basis losses can
    co-exist with positive cash flow (e.g., depreciation-heavy businesses),
    and cash losses can co-exist with accrual profit (e.g., working
    capital growth). ISA 570's application material lists both among
    its examples of financial events or conditions.

    Fires when operating cash flow is negative and its magnitude exceeds
    the engagement's materiality threshold. Below-materiality negative
    OCF is noted but not flagged — small operational cash timing
    differences are normal and not a GC concern.
    """
    if operating_cash_flow >= -NEAR_ZERO:
        return GoingConcernIndicator(
            indicator_name="Negative Operating Cash Flow",
            triggered=False,
            threshold_proximity="low",
            description=(f"Operating cash flow is positive ({_usd(operating_cash_flow)})."),
            metric_value=operating_cash_flow,
        )

    abs_deficit = abs(operating_cash_flow)
    # Sub-materiality deficit is noted but not flagged.
    if materiality_threshold > 0 and abs_deficit < materiality_threshold:
        return GoingConcernIndicator(
            indicator_name="Negative Operating Cash Flow",
            triggered=False,
            threshold_proximity="low",
            description=(
                f"Operating cash flow is slightly negative "
                f"({_usd(operating_cash_flow)}); below the materiality "
                f"threshold of {_usd(materiality_threshold)}."
            ),
            metric_value=operating_cash_flow,
            threshold=-materiality_threshold,
        )

    # Materially negative OCF — severity scales with magnitude relative to
    # materiality (2× materiality = high, otherwise medium).
    severity = "high" if abs_deficit > CASH_FLOW_HIGH_MATERIALITY_MULTIPLE * materiality_threshold else "medium"
    return GoingConcernIndicator(
        indicator_name="Negative Operating Cash Flow",
        triggered=True,
        threshold_proximity=severity,
        description=(
            f"Operating cash flow is negative at {_usd(operating_cash_flow)} "
            f"(exceeds materiality threshold of {_usd(materiality_threshold)}). "
            "ISA 570 lists negative operating cash flows among its examples of "
            "events or conditions that may cast doubt on going concern."
        ),
        metric_value=operating_cash_flow,
        threshold=-materiality_threshold,
    )


def _test_covenant_breach(
    current_assets: float,
    current_liabilities: float,
    total_liabilities: float,
    total_equity: float,
    operating_income: Optional[float],
    interest_expense: Optional[float],
    thresholds: CovenantThresholds,
) -> GoingConcernIndicator:
    """Sprint 685: debt-covenant breach indicator (an ISA 570 example indicator).

    Takes auditor-supplied covenant floors/ceilings and flags the FIRST
    breach found (breaches compound; the auditor memo lists them all
    through the description). Skipped entirely when no thresholds are
    provided.

    Covenants evaluated:
      * min_current_ratio: current_assets / current_liabilities
      * min_interest_coverage: operating_income / interest_expense
      * max_debt_to_equity: total_liabilities / total_equity
    """
    breaches: list[str] = []

    if thresholds.min_current_ratio is not None and abs(current_liabilities) >= NEAR_ZERO:
        cr = current_assets / current_liabilities
        if cr < thresholds.min_current_ratio:
            breaches.append(f"current ratio {cr:.2f} below covenant floor {thresholds.min_current_ratio:.2f}")

    if (
        thresholds.min_interest_coverage is not None
        and operating_income is not None
        and interest_expense is not None
        and abs(interest_expense) >= NEAR_ZERO
    ):
        icr = operating_income / abs(interest_expense)
        if icr < thresholds.min_interest_coverage:
            breaches.append(f"interest coverage {icr:.2f} below covenant floor {thresholds.min_interest_coverage:.2f}")

    if thresholds.max_debt_to_equity is not None:
        if total_equity < NEAR_ZERO and total_liabilities > 0:
            # Sprint 898 (council A-F2): with zero or negative equity the ratio is
            # negative or undefined, so ``dte > ceiling`` was never true — a firm
            # with liabilities and a deficit passed every leverage covenant.
            breaches.append(
                f"debt-to-equity undefined: equity is {total_equity:,.2f} (zero or negative) against liabilities "
                f"of {total_liabilities:,.2f}, which breaches any debt-to-equity ceiling "
                f"({thresholds.max_debt_to_equity:.2f})"
            )
        elif total_equity >= NEAR_ZERO:
            dte = total_liabilities / total_equity
            if dte > thresholds.max_debt_to_equity:
                breaches.append(f"debt-to-equity {dte:.2f} above covenant ceiling {thresholds.max_debt_to_equity:.2f}")

    if breaches:
        # Multiple concurrent breaches = high severity; single breach = medium.
        severity = "high" if len(breaches) >= COVENANT_HIGH_BREACHES else "medium"
        description = (
            f"{len(breaches)} debt-covenant breach"
            + ("es" if len(breaches) > 1 else "")
            + f": {'; '.join(breaches)}. ISA 570 lists breach of loan agreement terms among its examples "
            "of events or conditions that may cast doubt on going concern."
        )
        return GoingConcernIndicator(
            indicator_name="Debt Covenant Breach",
            triggered=True,
            threshold_proximity=severity,
            description=description,
            metric_value=float(len(breaches)),
        )

    return GoingConcernIndicator(
        indicator_name="Debt Covenant Breach",
        triggered=False,
        threshold_proximity="low",
        description="No auditor-configured covenant thresholds were breached.",
        metric_value=0.0,
    )


def _test_recurring_losses(
    total_revenue: float,
    total_expenses: float,
    prior_revenue: Optional[float] = None,
    prior_expenses: Optional[float] = None,
) -> GoingConcernIndicator:
    """Test 4: Net loss in the current period; "Recurring Losses" only when the
    prior period also recorded a loss.

    Sprint 898 (A-F8): a single period cannot show that losses recur, so a
    current-period loss without a prior-period loss is named "Net Loss".
    """
    net_income = total_revenue - total_expenses
    current_loss = net_income < -NEAR_ZERO

    prior_loss = False
    if prior_revenue is not None and prior_expenses is not None:
        prior_net = prior_revenue - prior_expenses
        prior_loss = prior_net < -NEAR_ZERO

    if current_loss and prior_loss:
        assert prior_revenue is not None and prior_expenses is not None
        severity = "high"
        description = (
            f"Net loss of {_usd(abs(net_income))} in the current period "
            f"(revenue {_usd(total_revenue)} minus expenses {_usd(total_expenses)}). "
            f"Prior period also recorded a net loss of {_usd(abs(prior_revenue - prior_expenses))}."
        )
    elif current_loss:
        severity = "medium"
        description = (
            f"Net loss of {_usd(abs(net_income))} in the current period "
            f"(revenue {_usd(total_revenue)} minus expenses {_usd(total_expenses)})."
        )
    else:
        severity = "low"
        description = (
            f"Net income of {_usd(net_income)} in the current period "
            f"(revenue {_usd(total_revenue)} minus expenses {_usd(total_expenses)})."
        )

    if current_loss and not prior_loss:
        if prior_revenue is None or prior_expenses is None:
            description += " No prior period was supplied, so recurrence cannot be assessed."
        else:
            description += " The prior period did not record a net loss."

    return GoingConcernIndicator(
        indicator_name="Recurring Losses" if (current_loss and prior_loss) else "Net Loss",
        triggered=current_loss,
        threshold_proximity=severity,
        description=description,
        metric_value=net_income,
    )


def _test_revenue_decline(
    total_revenue: float,
    prior_revenue: float,
) -> GoingConcernIndicator:
    """Test 5: Revenue decline — period-over-period revenue decrease > 10%."""
    if abs(prior_revenue) < NEAR_ZERO:
        return GoingConcernIndicator(
            indicator_name="Revenue Decline",
            triggered=False,
            threshold_proximity="low",
            description="Prior period revenue is zero; revenue decline is not calculable.",
        )

    change_pct = (total_revenue - prior_revenue) / abs(prior_revenue)
    triggered = change_pct < -REVENUE_DECLINE_THRESHOLD

    if triggered:
        severity = "high" if change_pct < -REVENUE_DECLINE_HIGH else "medium"
        description = (
            f"Revenue declined {abs(change_pct) * 100:.1f}% from {_usd(prior_revenue)} to {_usd(total_revenue)}."
        )
    else:
        severity = "low"
        direction = "increased" if change_pct > NEAR_ZERO else "remained stable"
        description = (
            f"Revenue {direction} ({change_pct * 100:+.1f}%) from {_usd(prior_revenue)} to {_usd(total_revenue)}."
        )

    return GoingConcernIndicator(
        indicator_name="Revenue Decline",
        triggered=triggered,
        threshold_proximity=severity,
        description=description,
        metric_value=change_pct * 100,
        threshold=-REVENUE_DECLINE_THRESHOLD * 100,
    )


def _test_high_leverage(
    total_liabilities: float,
    total_equity: float,
    net_liability_flagged: bool = False,
) -> GoingConcernIndicator:
    """Test 6: High leverage — debt-to-equity ratio above 3.0.

    Sprint 898 (A-F8): negative equity is already the Net Liability Position
    indicator. When that indicator fired, this one reports the condition but
    does not count it a second time.
    """
    if abs(total_equity) < NEAR_ZERO:
        triggered = total_liabilities > NEAR_ZERO
        return GoingConcernIndicator(
            indicator_name="High Leverage",
            triggered=triggered,
            threshold_proximity="far_above" if triggered else "near",
            description=(
                f"Total equity is approximately zero ({_usd(total_equity)}). "
                f"Debt-to-equity ratio is not calculable."
                + (f" Total liabilities are {_usd(total_liabilities)}." if triggered else "")
            ),
        )

    if total_equity < -NEAR_ZERO:
        description = (
            f"Total equity is negative ({_usd(total_equity)}). "
            f"Debt-to-equity ratio is not meaningful when equity is negative. "
            f"Total liabilities are {_usd(total_liabilities)}."
        )
        if net_liability_flagged:
            description += " Counted once, under Net Liability Position."
        return GoingConcernIndicator(
            indicator_name="High Leverage",
            triggered=not net_liability_flagged,
            threshold_proximity="far_above",
            description=description,
        )

    dte = total_liabilities / total_equity
    triggered = dte > LEVERAGE_THRESHOLD

    if triggered:
        severity = "high" if dte > LEVERAGE_HIGH else "medium"
        description = (
            f"Debt-to-equity ratio is {dte:.2f} "
            f"(total liabilities {_usd(total_liabilities)} / "
            f"total equity {_usd(total_equity)}). "
            f"Ratio exceeds {LEVERAGE_THRESHOLD:.1f}."
        )
    else:
        severity = "low"
        description = (
            f"Debt-to-equity ratio is {dte:.2f} "
            f"(total liabilities {_usd(total_liabilities)} / "
            f"total equity {_usd(total_equity)})."
        )

    return GoingConcernIndicator(
        indicator_name="High Leverage",
        triggered=triggered,
        threshold_proximity=severity,
        description=description,
        metric_value=dte,
        threshold=LEVERAGE_THRESHOLD,
    )


# ═══════════════════════════════════════════════════════════════
# Main computation
# ═══════════════════════════════════════════════════════════════


def compute_going_concern_profile(
    total_assets: float,
    total_liabilities: float,
    total_equity: float,
    current_assets: float,
    current_liabilities: float,
    total_revenue: float,
    total_expenses: float,
    prior_revenue: Optional[float] = None,
    prior_expenses: Optional[float] = None,
    operating_cash_flow: Optional[float] = None,
    materiality_threshold: float = 0.0,
    covenant_thresholds: Optional[CovenantThresholds] = None,
    operating_income: Optional[float] = None,
    interest_expense: Optional[float] = None,
    unclassified_count: int = 0,
    unclassified_abs_balance: float = 0.0,
    current_basis_note: str = "",
) -> GoingConcernReport:
    """Compute ISA 570 going concern indicator profile from pre-aggregated totals.

    Args:
        total_assets: Sum of all asset balances
        total_liabilities: Sum of all liability balances
        total_equity: Sum of all equity balances
        current_assets: Sum of current asset balances
        current_liabilities: Sum of current liability balances
        total_revenue: Sum of revenue balances
        total_expenses: Sum of expense balances
        prior_revenue: Optional prior-period revenue for recurring-losses
            and revenue-decline tests.
        prior_expenses: Optional prior-period expenses for recurring-losses.
        operating_cash_flow: Sprint 685 — optional. When supplied and the
            entity has negative OCF exceeding materiality, the negative-OCF
            indicator fires.
        materiality_threshold: The cash-flow test's sub-materiality filter
            (pass 0 to flag any negative OCF) and, since Sprint 931, the limit
            on unclassified balances above which no indicator is evaluated.
        covenant_thresholds: Sprint 685 — optional. Auditor-configurable
            loan-covenant floors/ceilings. When supplied, the covenant
            breach indicator evaluates.
        operating_income: Needed only if
            ``covenant_thresholds.min_interest_coverage`` is set.
        interest_expense: Needed only if
            ``covenant_thresholds.min_interest_coverage`` is set.
        unclassified_count: Sprint 931 — accounts with a non-zero balance left
            out of every total above because their category is unknown.
        unclassified_abs_balance: Sprint 931 — the sum of those accounts'
            absolute balances. Above ``materiality_threshold`` the indicators
            are not evaluated; at or below it they are, with a note.
        current_basis_note: Sprint 936 — the ratio engine's debt-basis disclosure
            (loans with no term in the name are non-current), appended to the
            working-capital indicator's description.

    Returns:
        GoingConcernReport with indicator observations and narrative.
    """
    prior_available = prior_revenue is not None and prior_expenses is not None

    # Sprint 931 (P1-1): an unknown account could belong to any side — asset,
    # liability, equity, revenue or expense — so no indicator is safe from it.
    # On the 2026-12-11 nonprofit TB six unclassified accounts turned a $40,000
    # surplus into a stated "$180,000 net loss" and "negative equity".
    unclassified_note = ""
    if unclassified_count > 0:
        noun = "account" if unclassified_count == 1 else "accounts"
        verb = "was" if unclassified_count == 1 else "were"
        excluded = (
            f"{unclassified_count} {noun} ({_usd(unclassified_abs_balance)} in absolute balance) "
            f"could not be classified and {verb} left out of the totals these indicators use"
        )
        if unclassified_abs_balance > materiality_threshold:
            basis = (
                f"more than materiality ({_usd(materiality_threshold)})"
                if materiality_threshold > 0
                else "and no materiality threshold was set"
            )
            return GoingConcernReport(
                prior_period_available=prior_available,
                narrative="Going concern indicators were not evaluated.",
                evaluated=False,
                unclassified_note=(
                    f"Going concern indicators were not evaluated: {excluded}, {basis}. "
                    "Indicators computed without them could report a loss, a working capital "
                    "deficit or negative equity that the trial balance does not show. Assign an "
                    "account type to these accounts and re-run the analysis."
                ),
            )
        unclassified_note = f"{excluded}. Their balance is within materiality ({_usd(materiality_threshold)})."

    # Check if we have any meaningful data. After the unclassified check (Codex #422):
    # when every account is unclassified the totals are all zero, and that must read
    # "not evaluated", not "no indicators".
    all_zero = (
        abs(total_assets) < NEAR_ZERO
        and abs(total_liabilities) < NEAR_ZERO
        and abs(total_equity) < NEAR_ZERO
        and abs(total_revenue) < NEAR_ZERO
        and abs(total_expenses) < NEAR_ZERO
    )

    if all_zero:
        return GoingConcernReport(
            prior_period_available=prior_available,
            narrative="No financial data available for going concern analysis."
            + (f" {unclassified_note}" if unclassified_note else ""),
            unclassified_note=unclassified_note,
        )

    indicators: list[GoingConcernIndicator] = []

    # Test 1: Net liability position
    net_liability = _test_net_liability_position(
        total_assets,
        total_liabilities,
        total_equity,
    )
    indicators.append(net_liability)

    # Test 2 (Sprint 685 — consolidated): Working Capital Deficit.
    # Prior implementation ran Current Ratio AND Negative Working Capital
    # as two tests; they were mathematically equivalent and double-counted.
    working_capital = _test_working_capital_deficit(current_assets, current_liabilities)
    if current_basis_note:
        # Sprint 936 (Sprint 933 follow-up): the current / non-current split rests on account names;
        # loans with no term in the name are counted non-current. The indicator says so.
        working_capital.description = f"{working_capital.description} {current_basis_note}"
    indicators.append(working_capital)

    # Test 3: Net loss / recurring losses (always runs; uses prior if available)
    indicators.append(
        _test_recurring_losses(
            total_revenue,
            total_expenses,
            prior_revenue=prior_revenue if prior_available else None,
            prior_expenses=prior_expenses if prior_available else None,
        )
    )

    # Test 4: Revenue decline (requires prior period)
    if prior_available:
        indicators.append(_test_revenue_decline(total_revenue, prior_revenue or 0.0))

    # Test 5: High leverage
    indicators.append(
        _test_high_leverage(total_liabilities, total_equity, net_liability_flagged=net_liability.triggered)
    )

    # Sprint 685 Test 6: negative operating cash flow (optional). Only
    # runs when OCF is supplied — otherwise we can't derive it from a
    # trial balance alone.
    if operating_cash_flow is not None:
        indicators.append(
            _test_negative_operating_cash_flow(
                operating_cash_flow,
                materiality_threshold=materiality_threshold,
            )
        )

    # Sprint 685 Test 7: covenant breach (optional). Only runs when
    # the auditor has supplied covenant thresholds for this engagement.
    if covenant_thresholds is not None:
        indicators.append(
            _test_covenant_breach(
                current_assets,
                current_liabilities,
                total_liabilities,
                total_equity,
                operating_income=operating_income,
                interest_expense=interest_expense,
                thresholds=covenant_thresholds,
            )
        )

    # Aggregate
    triggered_count = sum(1 for i in indicators if i.triggered)
    checked_count = len(indicators)

    # Build narrative
    narrative = _build_narrative(indicators, triggered_count, checked_count, prior_available)

    return GoingConcernReport(
        indicators=indicators,
        indicators_triggered=triggered_count,
        indicators_checked=checked_count,
        prior_period_available=prior_available,
        narrative=narrative + (f" {unclassified_note}" if unclassified_note else ""),
        unclassified_note=unclassified_note,
    )


def _build_narrative(
    indicators: list[GoingConcernIndicator],
    triggered_count: int,
    checked_count: int,
    prior_available: bool,
) -> str:
    """Build a descriptive narrative for the going concern profile.

    Guardrail: uses ONLY descriptive language. Never states that the entity
    has going concern issues or that professional judgment is needed in an
    evaluative manner.
    """
    parts: list[str] = []

    parts.append(f"{counted(checked_count, 'going concern indicator')} evaluated.")

    if triggered_count > 0:
        triggered_names = [i.indicator_name for i in indicators if i.triggered]
        parts.append(f"{counted(triggered_count, 'indicator')} triggered: {', '.join(triggered_names)}.")
    else:
        parts.append("No going concern indicators triggered.")

    if not prior_available:
        parts.append("Prior period data not available — revenue decline test was skipped.")

    return " ".join(parts)
