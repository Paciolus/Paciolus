"""Counts written as English: "1 entry", "2 entries", never "1 entries" or "2 account(s)"."""

from __future__ import annotations


def plural(unit: str) -> str:
    """The regular plural of ``unit``: entry/entries, account/accounts, batch/batches."""
    if unit.endswith("y") and unit[-2:-1] not in "aeiou":
        return unit[:-1] + "ies"
    if unit.endswith(("s", "x", "ch", "sh")):
        return unit + "es"
    return unit + "s"


def pick(count: int | float, one: str, many: str) -> str:
    """``one`` when the count is 1, otherwise ``many`` (for verbs and irregular nouns)."""
    return one if count == 1 else many


def counted(count: int, unit: str) -> str:
    """``count`` with its unit in the right number: ``counted(1, "account") == "1 account"``."""
    return f"{count:,} {pick(count, unit, plural(unit))}"
