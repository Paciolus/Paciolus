"""Counts written as English: "1 entry", "2 entries", never "1 entries" or "2 account(s)"."""

from __future__ import annotations

import re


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


def singular(units: str) -> str:
    """The singular of a regular plural label: entries/entry, payments/payment."""
    if units.endswith("ies"):
        return units[:-3] + "y"
    return units[:-1] if units.endswith("s") else units


_ONE_OF_MANY_RE = re.compile(r"(?<![\d.,])1 (entries|payments|rows|accounts|items)\b( have\b)?")


def agree(text: str) -> str:
    """A count template filled with 1, put in the singular: "1 entries have" becomes "1 entry has"."""
    return _ONE_OF_MANY_RE.sub(lambda m: f"1 {singular(m[1])}{' has' if m[2] else ''}", text)
