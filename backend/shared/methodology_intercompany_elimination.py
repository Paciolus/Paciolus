"""What intercompany elimination records about its methodology (Sprint 1102)."""

from __future__ import annotations

import intercompany_elimination_engine as ic
from shared.methodology_common import AMOUNT
from shared.methodology_record import MethodologySpec, constant, fixed, setting, withheld

NAMES = "Account names"
MATCHING = "Matching"


def _phrases() -> list[str]:
    """Every phrase that makes an account name read as a balance between entities."""
    lists = (
        ic._DUE_FROM_PATTERNS,
        ic._DUE_TO_PATTERNS,
        ic._IC_REVENUE_PATTERNS,
        ic._IC_EXPENSE_PATTERNS,
        ic._INVESTMENT_PATTERNS,
        ic._STRONG_PHRASES,
    )
    return list(dict.fromkeys(phrase for phrases in lists for phrase in phrases))


INTERCOMPANY_METHODOLOGY = MethodologySpec(
    tool="intercompany_elimination",
    prefix="ICE",
    config_cls=ic.IntercompanyConfig,
    standards=("ASC 810", "IFRS 10", "ISA 600"),
    logic_sources=("intercompany_elimination_engine.py",),
    groups=(NAMES, MATCHING),
    excluded_fields={"entities": "the trial balances analysed, not a setting"},
    settings=(setting("tolerance", MATCHING, "A pair reconciles within", AMOUNT),),
    fixed_rules=(
        withheld("phrases", NAMES, "Names read as a balance between entities", "phrases", _phrases),
        withheld("not_entities", NAMES, "Names never read as an entity", "words", lambda: list(ic._NOT_ENTITIES)),
        fixed(
            "counterparty_first",
            NAMES,
            "An account with a stated counterparty",
            "",
            lambda: "always read as a balance between entities, whatever its name",
        ),
        constant("min_entities", MATCHING, "Entities, at least", "entities", ic, "MIN_ENTITIES"),
        fixed(
            "matching_order",
            MATCHING,
            "Order of matching",
            "",
            lambda: (
                "opposite sides that agree within the tolerance first, then opposite sides that differ; "
                "each balance is used once"
            ),
        ),
        fixed(
            "elimination_rule",
            MATCHING,
            "Elimination entries",
            "",
            lambda: "one for each pair that reconciles, at the smaller of the two amounts",
        ),
    ),
)
