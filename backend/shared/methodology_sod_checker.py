"""What the segregation of duties checker records about its methodology (Sprint 1101)."""

from __future__ import annotations

import sod_engine as sod
from shared.methodology_record import SCORING_KEY, MethodologySpec, constant, fixed, setting, withheld
from tools_registry import BatteryTest

RULES = "Rule library"


def _combinations() -> list[str]:
    """The permission names each rule looks for: the names a tested party could avoid."""
    return [
        f"{r.code}: {', '.join(sorted(r.permissions_required))} with {', '.join(sorted(r.permissions_alternate))}"
        for r in sod.DEFAULT_SOD_RULES
    ]


def _points() -> str:
    return "; ".join(f"{severity.value} {points:g}" for severity, points in sod.SEVERITY_POINTS.items())


SOD_METHODOLOGY = MethodologySpec(
    tool="sod_checker",
    prefix="SOD",
    config_cls=sod.SodSettings,
    standards=("COSO 2013", "ISA 315"),
    logic_sources=("sod_engine.py",),
    battery=tuple(BatteryTest(r.code, f"{r.code} {r.title}", "structural") for r in sod.DEFAULT_SOD_RULES),
    groups=(RULES,),
    run_inputs=frozenset({"extra_rules"}),
    settings=(setting("extra_rules", RULES, "Rules added for this run"),),
    fixed_rules=(
        fixed(
            "rule_severity",
            RULES,
            "Severity of each rule",
            "",
            lambda: "; ".join(f"{r.code} {r.severity.value}" for r in sod.DEFAULT_SOD_RULES),
        ),
        withheld("permissions", RULES, "Names each rule looks for", "permission combinations", _combinations),
        fixed("points", SCORING_KEY, "Points for each conflict, by severity", "", _points),
        constant("high_tier", SCORING_KEY, "High tier: score at least", "points", sod, "HIGH_TIER_SCORE"),
        constant("moderate_tier", SCORING_KEY, "Moderate tier: score at least", "points", sod, "MODERATE_TIER_SCORE"),
        fixed(
            "high_floor",
            SCORING_KEY,
            "High tier at any score",
            "",
            lambda: "a user with one or more high-severity conflicts",
        ),
    ),
)
