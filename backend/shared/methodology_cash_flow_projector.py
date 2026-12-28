"""What the cash flow projector records about its methodology (Sprint 1106).

The catalog cites no standard for this tool, so its record cites none.
"""

from __future__ import annotations

import cash_flow_projector_engine as cf
from shared.methodology_common import AMOUNT, DAYS
from shared.methodology_record import FixedRuleSpec, MethodologySpec, constant, fixed, setting
from tools_registry import BatteryTest

PROJECTION = "Projection"
TIMING = "Timing"

_NAMES = {
    cf.ScenarioName.BASE: "Base scenario",
    cf.ScenarioName.STRESS: "Stress scenario",
    cf.ScenarioName.BEST: "Best scenario",
}


def _rates(scenario: cf.ScenarioName, rows: str) -> str:
    read = {"ar": cf._ar_rows, "ap": cf._ap_rows}[rows]
    return "; ".join(
        f"{bucket}: {rate:.0%}" for bucket, _total, rate in read(cf.AgingBuckets(), cf.SCENARIOS[scenario])
    )


def _scenario_rules(scenario: cf.ScenarioName) -> tuple[FixedRuleSpec, FixedRuleSpec]:
    key = scenario.value
    return (
        fixed(f"{key}_ar", key, "Receivables collected, by days past due", "", lambda: _rates(scenario, "ar")),
        fixed(f"{key}_ap", key, "Payables paid on schedule, by days past due", "", lambda: _rates(scenario, "ap")),
    )


def _ap_windows() -> str:
    return "; ".join(f"{bucket}: {days} days from day {start}" for bucket, (start, days) in cf._AP_WINDOWS.items())


def _recurring() -> str:
    days = [f"{name}: every {n} days" for name, n in cf._STEP_DAYS.items()]
    months = [f"{name}: every {n} calendar month{'s' if n > 1 else ''}" for name, n in cf._STEP_MONTHS.items()]
    return "; ".join(days + months)


CASH_FLOW_METHODOLOGY = MethodologySpec(
    tool="cash_flow_projector",
    prefix="CFP",
    config_cls=cf.CashFlowSettings,
    standards=("ISA 570", "AU-C 570"),
    logic_sources=("cash_flow_projector_engine.py",),
    battery=tuple(BatteryTest(s.value, _NAMES[s], "structural") for s in cf.SCENARIOS),
    groups=(PROJECTION, TIMING),
    settings=(
        setting("start_date", PROJECTION, "First day of the projection", "date"),
        setting("min_safe_cash", PROJECTION, "Warn when cash falls below", AMOUNT),
    ),
    fixed_rules=(
        *(rule for scenario in cf.SCENARIOS for rule in _scenario_rules(scenario)),
        constant("forecast_days", PROJECTION, "Length of the projection", DAYS, cf, "FORECAST_DAYS"),
        fixed("horizons", PROJECTION, "Summaries at day", DAYS, lambda: "; ".join(map(str, cf.HORIZON_BUCKETS))),
        fixed(
            "ar_days",
            TIMING,
            "Expected collections arrive evenly from day 0 over",
            "",
            lambda: "; ".join(f"{bucket}: {days} days" for bucket, days in cf._AR_COLLECTION_DAYS.items()),
        ),
        fixed("ap_windows", TIMING, "Payables on schedule are paid evenly over", "", _ap_windows),
        constant(
            "ap_deferral",
            TIMING,
            "Payables not paid on schedule are paid evenly over the following",
            DAYS,
            cf,
            "AP_DEFERRAL_DAYS",
        ),
        fixed("recurring", TIMING, "Recurring flows", "", _recurring),
    ),
)
