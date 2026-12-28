"""
Cash Flow Projector Engine (Sprint 633).

Forward-looking 30/60/90-day cash position forecast driven by AR aging,
AP aging, opening cash balance, and recurring cash flows. Three
scenarios — base, stress, best — apply collection-rate and AP-deferral
adjustments to a deterministic weekly grid.

Zero-storage compliant: form-input only, nothing persisted.

The existing historical `financial_statement_builder.py` produces an
indirect-method cash flow statement from the trial balance. This engine
is its forward-looking counterpart, intended for operational finance
teams rather than financial reporting.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any, Literal

from shared.methodology_record import MethodologyRecord, build_methodology_record, ran

CENT = Decimal("0.01")
ZERO = Decimal("0")

FORECAST_DAYS = 90  # Fixed horizon — sprint spec: 30 / 60 / 90 day windows
HORIZON_BUCKETS: tuple[int, ...] = (30, 60, 90)

# Sprint 855 (C2): AP a scenario leaves unpaid on schedule is deferred, not
# forgiven. The unpaid share is paid evenly over this many days immediately
# after the bucket's scheduled payment window.
AP_DEFERRAL_DAYS = 30
AP_DEFERRAL_RULE = (
    "AP not paid on schedule in this scenario is deferred, not forgiven: the unpaid share of each "
    f"aging bucket is paid evenly over the {AP_DEFERRAL_DAYS} days after that bucket's scheduled payment window."
)

# Days over which each AR bucket's expected collections arrive, from day 0.
_AR_COLLECTION_DAYS: dict[str, int] = {"current": 30, "1-30": 20, "31-60": 15, "61-90": 10, "over-90": 45}

# Days, or calendar months, between the occurrences of a recurring flow.
_STEP_DAYS = {"weekly": 7, "biweekly": 14}
_STEP_MONTHS = {"monthly": 1, "quarterly": 3}

# Scheduled payment window per AP bucket: (first day, number of days).
_AP_WINDOWS: dict[str, tuple[int, int]] = {
    "current": (10, 30),
    "1-30": (0, 15),
    "31-60": (0, 10),
    "61-90": (0, 7),
    "over-90": (0, 5),
}


class ScenarioName(str, Enum):
    BASE = "base"
    STRESS = "stress"
    BEST = "best"


Frequency = Literal["weekly", "biweekly", "monthly", "quarterly"]


class CashFlowInputError(ValueError):
    """Raised for invalid cash flow projection inputs."""


# =============================================================================
# Aging buckets (day ranges) — matches AR / AP aging conventions
# =============================================================================


@dataclass
class AgingBuckets:
    """AR or AP aging, in days-past-due buckets.

    Values are totals (Decimal dollars) in each bucket. Either set of
    buckets can be omitted when the caller only has one side of the
    aging — the engine degrades gracefully.
    """

    current: Decimal = ZERO  # not yet due
    days_1_30: Decimal = ZERO
    days_31_60: Decimal = ZERO
    days_61_90: Decimal = ZERO
    days_over_90: Decimal = ZERO

    def total(self) -> Decimal:
        return self.current + self.days_1_30 + self.days_31_60 + self.days_61_90 + self.days_over_90


@dataclass
class RecurringFlow:
    """A repeating cash inflow or outflow (payroll, rent, loan service)."""

    label: str
    amount: Decimal  # Positive = inflow, negative = outflow
    frequency: Frequency
    first_date: date


@dataclass
class ScenarioAssumptions:
    """Per-scenario adjustments applied to the base collection and deferral rates."""

    # Collection rate on AR. 1.0 = assume all current AR collects on time.
    ar_current_collection: Decimal
    ar_1_30_collection: Decimal
    ar_31_60_collection: Decimal
    ar_61_90_collection: Decimal
    ar_over_90_collection: Decimal
    # AP pay-down rate. 1.0 = pay all AP on schedule. <1.0 = defer some.
    ap_current_payment: Decimal
    ap_1_30_payment: Decimal
    ap_31_60_payment: Decimal
    ap_61_90_payment: Decimal
    ap_over_90_payment: Decimal


SCENARIOS: dict[ScenarioName, ScenarioAssumptions] = {
    ScenarioName.BASE: ScenarioAssumptions(
        ar_current_collection=Decimal("0.95"),
        ar_1_30_collection=Decimal("0.85"),
        ar_31_60_collection=Decimal("0.70"),
        ar_61_90_collection=Decimal("0.50"),
        ar_over_90_collection=Decimal("0.20"),
        ap_current_payment=Decimal("1.00"),
        ap_1_30_payment=Decimal("1.00"),
        ap_31_60_payment=Decimal("0.95"),
        ap_61_90_payment=Decimal("0.90"),
        ap_over_90_payment=Decimal("0.80"),
    ),
    ScenarioName.STRESS: ScenarioAssumptions(
        ar_current_collection=Decimal("0.80"),
        ar_1_30_collection=Decimal("0.65"),
        ar_31_60_collection=Decimal("0.50"),
        ar_61_90_collection=Decimal("0.30"),
        ar_over_90_collection=Decimal("0.10"),
        ap_current_payment=Decimal("1.00"),
        ap_1_30_payment=Decimal("1.00"),
        ap_31_60_payment=Decimal("1.00"),
        ap_61_90_payment=Decimal("1.00"),
        ap_over_90_payment=Decimal("1.00"),
    ),
    ScenarioName.BEST: ScenarioAssumptions(
        ar_current_collection=Decimal("1.00"),
        ar_1_30_collection=Decimal("0.95"),
        ar_31_60_collection=Decimal("0.85"),
        ar_61_90_collection=Decimal("0.70"),
        ar_over_90_collection=Decimal("0.40"),
        ap_current_payment=Decimal("0.90"),
        ap_1_30_payment=Decimal("0.85"),
        ap_31_60_payment=Decimal("0.80"),
        ap_61_90_payment=Decimal("0.75"),
        ap_over_90_payment=Decimal("0.70"),
    ),
}


# =============================================================================
# Engine config / result
# =============================================================================


@dataclass
class CashFlowConfig:
    opening_balance: Decimal
    start_date: date
    ar_aging: AgingBuckets = field(default_factory=AgingBuckets)
    ap_aging: AgingBuckets = field(default_factory=AgingBuckets)
    recurring_flows: list[RecurringFlow] = field(default_factory=list)
    # Materiality threshold for "low-cash week" flag — if the ending
    # balance drops below this at any point, the scenario surfaces a
    # warning. Default None disables the check.
    min_safe_cash: Decimal | None = None


@dataclass(frozen=True)
class CashFlowSettings:
    """What one run applied, for its methodology record (Sprint 1106). ``None``: not supplied."""

    start_date: date | None = None
    min_safe_cash: Decimal | None = None


def _methodology(config: CashFlowConfig) -> MethodologyRecord:
    from shared.methodology_specs import SPECS  # the specs read the engine's constants

    applied = CashFlowSettings(start_date=config.start_date, min_safe_cash=config.min_safe_cash)
    return build_methodology_record(SPECS["cash_flow_projector"], applied, ran(*(s.value for s in SCENARIOS)))


@dataclass
class DailyPoint:
    day_index: int  # 0..89
    day_date: date
    ar_inflow: Decimal
    ap_outflow: Decimal
    recurring_net: Decimal
    net_change: Decimal
    ending_balance: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "day_index": self.day_index,
            "day_date": self.day_date.isoformat(),
            "ar_inflow": str(self.ar_inflow),
            "ap_outflow": str(self.ap_outflow),
            "recurring_net": str(self.recurring_net),
            "net_change": str(self.net_change),
            "ending_balance": str(self.ending_balance),
        }


@dataclass
class HorizonSummary:
    day: int  # 30 / 60 / 90
    cumulative_inflow: Decimal
    cumulative_outflow: Decimal
    ending_balance: Decimal
    lowest_balance: Decimal
    lowest_balance_day: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "cumulative_inflow": str(self.cumulative_inflow),
            "cumulative_outflow": str(self.cumulative_outflow),
            "ending_balance": str(self.ending_balance),
            "lowest_balance": str(self.lowest_balance),
            "lowest_balance_day": self.lowest_balance_day,
        }


@dataclass
class CollectionPriority:
    """AR bucket prioritised for follow-up (highest expected-value at risk)."""

    bucket: str
    amount_outstanding: Decimal
    expected_collection: Decimal
    collection_probability: Decimal  # base-scenario

    def to_dict(self) -> dict[str, Any]:
        return {
            "bucket": self.bucket,
            "amount_outstanding": str(self.amount_outstanding),
            "expected_collection": str(self.expected_collection),
            "collection_probability": str(self.collection_probability),
        }


@dataclass
class ScenarioResult:
    scenario: str
    daily: list[DailyPoint]
    horizon: dict[int, HorizonSummary]
    goes_negative: bool
    first_negative_day: int | None
    breach_min_safe_cash: bool
    collection_priorities: list[CollectionPriority]
    ap_deferral_candidates: list[dict[str, Any]]
    ap_deferral_rule: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "daily": [d.to_dict() for d in self.daily],
            "horizon": {str(k): v.to_dict() for k, v in self.horizon.items()},
            "goes_negative": self.goes_negative,
            "first_negative_day": self.first_negative_day,
            "breach_min_safe_cash": self.breach_min_safe_cash,
            "collection_priorities": [p.to_dict() for p in self.collection_priorities],
            "ap_deferral_candidates": self.ap_deferral_candidates,
            "ap_deferral_rule": self.ap_deferral_rule,
        }


@dataclass
class CashFlowForecast:
    """Top-level engine output."""

    inputs: dict[str, Any]
    scenarios: dict[str, ScenarioResult]
    horizon_days: tuple[int, ...] = HORIZON_BUCKETS
    methodology: MethodologyRecord | None = None  # Sprint 1106: what this run applied

    def to_dict(self) -> dict[str, Any]:
        return {
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
            "inputs": self.inputs,
            "scenarios": {k: v.to_dict() for k, v in self.scenarios.items()},
            "horizon_days": list(self.horizon_days),
        }


# =============================================================================
# Core projection logic
# =============================================================================


def _quantise(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _ar_rows(ar: AgingBuckets, assumptions: ScenarioAssumptions) -> list[tuple[str, Decimal, Decimal]]:
    return [
        ("current", ar.current, assumptions.ar_current_collection),
        ("1-30", ar.days_1_30, assumptions.ar_1_30_collection),
        ("31-60", ar.days_31_60, assumptions.ar_31_60_collection),
        ("61-90", ar.days_61_90, assumptions.ar_61_90_collection),
        ("over-90", ar.days_over_90, assumptions.ar_over_90_collection),
    ]


def _ar_inflow_schedule(ar: AgingBuckets, assumptions: ScenarioAssumptions) -> dict[int, Decimal]:
    """Spread expected AR collections across the 90-day horizon.

    Heuristic:
      * ``current`` AR collects linearly across days 0–30 at the
        assumed rate.
      * ``1–30`` AR collects linearly across days 0–20.
      * ``31–60`` AR collects linearly across days 0–15.
      * ``61–90`` AR collects linearly across days 0–10.
      * ``over 90`` AR collects linearly across days 0–45.
    Remaining (uncollected) AR never enters the inflow schedule.
    """
    schedule: dict[int, Decimal] = {d: ZERO for d in range(FORECAST_DAYS)}

    def _spread(total: Decimal, rate: Decimal, days: int) -> None:
        if total <= ZERO or rate <= ZERO or days <= 0:
            return
        expected = total * rate
        per_day = expected / Decimal(days)
        for d in range(min(days, FORECAST_DAYS)):
            schedule[d] += per_day

    for name, total, rate in _ar_rows(ar, assumptions):
        _spread(total, rate, _AR_COLLECTION_DAYS[name])

    return schedule


def _ap_rows(ap: AgingBuckets, assumptions: ScenarioAssumptions) -> list[tuple[str, Decimal, Decimal]]:
    return [
        ("current", ap.current, assumptions.ap_current_payment),
        ("1-30", ap.days_1_30, assumptions.ap_1_30_payment),
        ("31-60", ap.days_31_60, assumptions.ap_31_60_payment),
        ("61-90", ap.days_61_90, assumptions.ap_61_90_payment),
        ("over-90", ap.days_over_90, assumptions.ap_over_90_payment),
    ]


def _ap_outflow_schedule(ap: AgingBuckets, assumptions: ScenarioAssumptions) -> dict[int, Decimal]:
    """Spread AP payments across the 90-day horizon.

    Heuristic (``_AP_WINDOWS``):
      * ``current`` AP pays linearly across days 10–40 (the 30-day
        term window after the balance date).
      * ``1–30`` AP pays linearly across days 0–15.
      * ``31–60`` AP pays linearly across days 0–10.
      * ``61–90`` AP pays linearly across days 0–7 (more urgent).
      * ``over 90`` AP pays linearly across days 0–5.

    The scenario's payment rate sets the share paid in that window. Sprint 855
    (C2): the rest is paid over the ``AP_DEFERRAL_DAYS`` that follow, rather
    than never — dropping it overstated ending cash by every deferred dollar.
    """
    schedule: dict[int, Decimal] = {d: ZERO for d in range(FORECAST_DAYS)}

    def _spread(amount: Decimal, start: int, days: int) -> None:
        if amount <= ZERO or days <= 0:
            return
        end = min(start + days, FORECAST_DAYS)
        actual_days = end - start
        if actual_days <= 0:
            return
        # Re-scale if the horizon cuts off the tail, so the whole amount lands.
        per_day = amount / Decimal(actual_days)
        for d in range(start, end):
            schedule[d] += per_day

    for name, total, rate in _ap_rows(ap, assumptions):
        if total <= ZERO:
            continue
        start, days = _AP_WINDOWS[name]
        paid_share = min(max(rate, ZERO), Decimal("1"))
        _spread(total * paid_share, start, days)
        _spread(total * (Decimal("1") - paid_share), start + days, AP_DEFERRAL_DAYS)

    return schedule


def _add_months(anchor: date, months: int) -> date:
    """``anchor`` moved by whole calendar months, day clamped to month end."""
    month_index = anchor.month - 1 + months
    year, month = anchor.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(anchor.day, calendar.monthrange(year, month)[1]))


def _recurring_schedule(flows: list[RecurringFlow], start: date) -> dict[int, Decimal]:
    """Flatten recurring flows into per-day amounts over the 90-day horizon."""
    schedule: dict[int, Decimal] = {d: ZERO for d in range(FORECAST_DAYS)}

    # Sprint 827 (C1): calendar months, not 30-day steps. Rent due Jan 31 fell
    # on Mar 2 and a whole payment dropped out of the horizon; a Feb 1 start in
    # 2028 landed on Mar 2 instead of Mar 1. Each occurrence is computed from
    # the first date, so a month-end anchor does not drift (Jan 31 -> Feb 28 ->
    # Mar 31).
    for flow in flows:
        if flow.frequency in _STEP_MONTHS:
            months = _STEP_MONTHS[flow.frequency]
            n = 0
            while True:
                occurrence = _add_months(flow.first_date, n * months)
                day = (occurrence - start).days
                if day >= FORECAST_DAYS:
                    break
                if day >= 0:
                    schedule[day] += flow.amount
                n += 1
            continue

        step = _STEP_DAYS[flow.frequency]
        # First hit day relative to the forecast start.
        day = (flow.first_date - start).days
        while day < 0:
            day += step
        while day < FORECAST_DAYS:
            schedule[day] += flow.amount
            day += step

    return schedule


def _run_scenario(
    config: CashFlowConfig,
    scenario: ScenarioName,
) -> ScenarioResult:
    assumptions = SCENARIOS[scenario]
    ar_schedule = _ar_inflow_schedule(config.ar_aging, assumptions)
    ap_schedule = _ap_outflow_schedule(config.ap_aging, assumptions)
    rec_schedule = _recurring_schedule(config.recurring_flows, config.start_date)

    daily: list[DailyPoint] = []
    # Sprint 855 (C3): every displayed figure foots. Each component is shown as
    # the change in its rounded running total, so per-day rounding residuals
    # carry forward instead of accumulating, and the net change and balance are
    # built from those displayed cents. The opening balance is rounded once.
    balance = _quantise(config.opening_balance)
    # Sprint 855 (C6, PR #254 review): the warnings start from the opening
    # position. Checking closing balances only let day-0 receipts hide an
    # account that is already overdrawn (or below minimum safe cash) today.
    goes_negative = balance < ZERO
    first_negative_day: int | None = 0 if goes_negative else None
    lowest_balance = balance
    lowest_balance_day = 0
    breach_min_safe_cash = config.min_safe_cash is not None and balance < config.min_safe_cash

    cumulative_in = ZERO
    cumulative_out = ZERO
    horizon: dict[int, HorizonSummary] = {}

    exact_totals = {"ar": ZERO, "ap": ZERO, "rec": ZERO}
    shown_totals = {"ar": ZERO, "ap": ZERO, "rec": ZERO}

    def _displayed(key: str, amount: Decimal) -> Decimal:
        exact_totals[key] += amount
        shown = _quantise(exact_totals[key]) - shown_totals[key]
        shown_totals[key] += shown
        return shown

    for d in range(FORECAST_DAYS):
        ar_in = _displayed("ar", ar_schedule.get(d, ZERO))
        ap_out = _displayed("ap", ap_schedule.get(d, ZERO))
        rec_net = _displayed("rec", rec_schedule.get(d, ZERO))

        net_change = ar_in - ap_out + rec_net
        balance += net_change

        # Sprint 827 (C4): day 0's ending balance seeds the minimum. Seeding from
        # the opening balance reported "lowest $100,000 on day 0" when day 0
        # actually ended at $100,950 — a balance that never occurred in the
        # projection.
        if d == 0 or balance < lowest_balance:
            lowest_balance = balance
            lowest_balance_day = d

        if balance < ZERO and not goes_negative:
            goes_negative = True
            first_negative_day = d

        if config.min_safe_cash is not None and balance < config.min_safe_cash:
            breach_min_safe_cash = True

        cumulative_in += ar_in
        if rec_net > ZERO:
            cumulative_in += rec_net
        cumulative_out += ap_out
        if rec_net < ZERO:
            cumulative_out += -rec_net

        point = DailyPoint(
            day_index=d,
            day_date=config.start_date + timedelta(days=d),
            ar_inflow=ar_in,
            ap_outflow=ap_out,
            recurring_net=rec_net,
            net_change=net_change,
            ending_balance=balance,
        )
        daily.append(point)

        if (d + 1) in HORIZON_BUCKETS:
            horizon[d + 1] = HorizonSummary(
                day=d + 1,
                cumulative_inflow=cumulative_in,
                cumulative_outflow=cumulative_out,
                ending_balance=balance,
                lowest_balance=lowest_balance,
                lowest_balance_day=lowest_balance_day,
            )

    collection_priorities = _collection_priorities(config.ar_aging)
    ap_deferral_candidates = _ap_deferral_candidates(config.ap_aging, scenario)

    return ScenarioResult(
        scenario=scenario.value,
        daily=daily,
        horizon=horizon,
        goes_negative=goes_negative,
        first_negative_day=first_negative_day,
        breach_min_safe_cash=breach_min_safe_cash,
        collection_priorities=collection_priorities,
        ap_deferral_candidates=ap_deferral_candidates,
        ap_deferral_rule=AP_DEFERRAL_RULE if ap_deferral_candidates else None,
    )


def _collection_priorities(ar: AgingBuckets) -> list[CollectionPriority]:
    """Rank AR buckets by expected-collection contribution under the base scenario.

    Highest expected cash at reasonable probability wins priority. Older
    buckets typically have the widest expected / outstanding gap — that
    delta is where chasing pays off most.
    """
    rows = _ar_rows(ar, SCENARIOS[ScenarioName.BASE])
    results = [
        CollectionPriority(
            bucket=name,
            amount_outstanding=_quantise(total),
            expected_collection=_quantise(total * rate),
            collection_probability=rate,
        )
        for name, total, rate in rows
        if total > ZERO
    ]
    # Priority = amount at risk = outstanding - expected.
    results.sort(key=lambda p: p.amount_outstanding - p.expected_collection, reverse=True)
    return results


def _ap_deferral_candidates(ap: AgingBuckets, scenario: ScenarioName) -> list[dict[str, Any]]:
    """Identify AP buckets where deferring payment produces the most liquidity.

    Under the ``best`` scenario assumptions the engine defers more
    aggressively; under ``stress`` no deferral is recommended because
    late fees compound the liquidity problem.
    """
    if scenario == ScenarioName.STRESS:
        return []
    candidates: list[dict[str, Any]] = []
    for name, total, rate in _ap_rows(ap, SCENARIOS[scenario]):
        if total > ZERO and rate < Decimal("1.0"):
            deferred = total * (Decimal("1.0") - rate)
            start, days = _AP_WINDOWS[name]
            deferred_start = start + days
            candidates.append(
                {
                    "bucket": name,
                    "outstanding": str(_quantise(total)),
                    "defer_amount": str(_quantise(deferred)),
                    "defer_rate": str(Decimal("1.0") - rate),
                    # Sprint 855 (C2): the days on which the projection pays the deferred share.
                    "paid_between_days": [
                        min(deferred_start, FORECAST_DAYS - 1),
                        min(deferred_start + AP_DEFERRAL_DAYS, FORECAST_DAYS) - 1,
                    ],
                }
            )
    candidates.sort(key=lambda r: Decimal(r["defer_amount"]), reverse=True)
    return candidates


# =============================================================================
# Public entry point
# =============================================================================


def project_cash_flow(config: CashFlowConfig) -> CashFlowForecast:
    """Run the 30 / 60 / 90-day forecast across all three scenarios."""
    # Sprint 855 (C6): an overdrawn opening balance is accepted — that is when a
    # cash forecast matters most. The projection starts below zero and
    # ``goes_negative`` reports it.
    #
    # Sprint 855 (C5): aging buckets must not be negative. A negative bucket was
    # netted into ``ar_total``/``ap_total`` but skipped by the projection, so the
    # stated total and the projected cash disagreed. A bucket that nets to a
    # credit (unapplied cash, a vendor credit) carries no payment date this
    # engine could schedule, so the caller offsets it against the bucket it
    # belongs to instead.
    for side, aging in (("AR", config.ar_aging), ("AP", config.ap_aging)):
        for bucket, amount in (
            ("current", aging.current),
            ("1-30", aging.days_1_30),
            ("31-60", aging.days_31_60),
            ("61-90", aging.days_61_90),
            ("over-90", aging.days_over_90),
        ):
            if amount < ZERO:
                raise CashFlowInputError(
                    f"{side} aging bucket '{bucket}' cannot be negative. Offset a credit balance "
                    "(unapplied cash, a vendor credit) against the bucket it belongs to."
                )

    scenarios: dict[str, ScenarioResult] = {}
    for name in (ScenarioName.BASE, ScenarioName.STRESS, ScenarioName.BEST):
        scenarios[name.value] = _run_scenario(config, name)

    inputs = {
        "opening_balance": str(_quantise(config.opening_balance)),
        "start_date": config.start_date.isoformat(),
        "ar_total": str(_quantise(config.ar_aging.total())),
        "ap_total": str(_quantise(config.ap_aging.total())),
        "recurring_flow_count": len(config.recurring_flows),
        "min_safe_cash": str(_quantise(config.min_safe_cash)) if config.min_safe_cash is not None else None,
    }

    return CashFlowForecast(inputs=inputs, scenarios=scenarios, methodology=_methodology(config))
