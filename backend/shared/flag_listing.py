"""Capped flag lists say how many they show of how many were flagged (Sprint 1015).

Pre-launch order 21, item 10A (decision 5). The round-amount tests count every
round amount but list only the ``round_amount_max_flags`` most severe (50 by
default; a firm can change it). A result whose list was cut carries a
``listing``::

    {"shown": 50, "flagged": 812, "cap": 50,
     "selection": "the most severe, largest first within each severity"}

and every output that lists the flags says "50 of 812 shown". A list that was
not cut carries no ``listing``. The wording is built here for the memo and the
CSV; the screen builds the same text in ``frontend/src/utils/flagListing.ts``
(``test_sprint1015_round_listing.py`` pins the two to the same words).

The cut result also keeps one ``FlagRecord`` per flag (row, severity, amount)
outside ``to_dict()``, so the composite counts the whole flagged population
(item 10B) without the response carrying the uncapped list.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from decimal import Decimal
from typing import Any, NamedTuple, Optional

ROUND_AMOUNT_SELECTION = "the most severe, largest first within each severity"


class FlagRecord(NamedTuple):
    """One flag of a cut list: enough to count it (10B) and to sum it (10C)."""

    row: Any
    severity: str
    amount: Decimal


def build_listing(
    *,
    shown: int,
    flagged: int,
    cap: int,
    selection: str,
    by_severity: Optional[dict[str, int]] = None,
) -> Optional[dict[str, Any]]:
    """The ``listing`` of a capped list, or ``None`` when every flag is listed.

    ``by_severity`` (Sprint 1018, 10D): the flags of every severity, listed or
    not, so a memo heading can say "4 HIGH of 812 flagged" whatever the cap.
    """
    if flagged <= shown:
        return None
    listing: dict[str, Any] = {"shown": shown, "flagged": flagged, "cap": cap, "selection": selection}
    if by_severity is not None:
        listing["by_severity"] = by_severity
    return listing


def severity_counts(records: Iterable[FlagRecord]) -> dict[str, int]:
    counts = {"high": 0, "medium": 0, "low": 0}
    for record in records:
        counts[record.severity] = counts.get(record.severity, 0) + 1
    return counts


def flag_records(
    flags: Iterable[Any],
    *,
    row_of: Callable[[Any], Any],
    severity_of: Callable[[Any], str],
    amount_of: Callable[[Any], Decimal],
) -> list[FlagRecord]:
    return [FlagRecord(row_of(f), severity_of(f), amount_of(f)) for f in flags]


def listing_of(test_result: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The listing of a serialized test result when its list was cut, else ``None``."""
    listing = test_result.get("listing")
    if not isinstance(listing, dict):
        return None
    try:
        if int(listing["flagged"]) > int(listing["shown"]):
            return listing
    except (KeyError, TypeError, ValueError):
        return None
    return None


def shown_text(listing: dict[str, Any]) -> str:
    """'50 of 812 shown' — the one wording every output uses."""
    return f"{int(listing['shown']):,} of {int(listing['flagged']):,} shown"


def csv_listing_line(test_name: str, listing: dict[str, Any]) -> list[str]:
    """CSV line after the rows: ``["Round Dollar Amounts: 50 of 812 shown", selection]``."""
    return [f"{test_name}: {shown_text(listing)}", f"Rows listed: {listing.get('selection', '')}"]


def memo_listing_line(test_name: str, listing: dict[str, Any]) -> str:
    """Memo line under the Results by test table."""
    return (
        f"{test_name}: {shown_text(listing)} in the CSV export and on screen "
        f"({listing.get('selection', '')}); all {int(listing['flagged']):,} are counted above."
    )


def cut_listings(test_results: Iterable[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """``(test_name, listing)`` for every serialized test whose list was cut, in result order."""
    out: list[tuple[str, dict[str, Any]]] = []
    for tr in test_results:
        listing = listing_of(tr)
        if listing is not None:
            out.append((str(tr.get("test_name", "")), listing))
    return out


# ---------------------------------------------------------------------------
# Representative entries (Sprint 1019, item 10E)
# ---------------------------------------------------------------------------
# JE T9 and four AR tests flag representative entries by design: the largest
# few of a group (a user's postings, an aging bucket, a customer's items). The
# count printed as "flagged" is the representative count. A result whose
# groups were cut carries ``representative``: one dict per cut group with the
# group's population, and every output that lists the entries says what they are.


def representative_group(*, shown: int, of: int, unit: str, group: str) -> Optional[dict[str, Any]]:
    """One group whose largest ``shown`` of ``of`` entries are flagged, or ``None`` when all are."""
    if of <= shown:
        return None
    return {"group": group, "shown": shown, "of": of, "text": f"the {shown:,} largest of {of:,} {unit} {group}"}


def representative_of(test_result: dict[str, Any]) -> list[dict[str, Any]]:
    groups = test_result.get("representative")
    return [g for g in groups if isinstance(g, dict) and g.get("text")] if isinstance(groups, list) else []


def representative_tests(test_results: Iterable[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    """``(test_name, groups)`` for every serialized test that flagged a selection of a group."""
    out: list[tuple[str, list[dict[str, Any]]]] = []
    for tr in test_results:
        groups = representative_of(tr)
        if groups:
            out.append((str(tr.get("test_name", "")), groups))
    return out


def memo_representative_line(test_name: str, groups: list[dict[str, Any]]) -> str:
    """Memo line under the Results by test table."""
    texts = "; ".join(str(g["text"]) for g in groups)
    return f"{test_name} flags a selection: {texts}. Its flagged count is of the entries selected."


def csv_representative_lines(test_name: str, groups: list[dict[str, Any]]) -> list[list[str]]:
    return [[f"{test_name}: flags {g['text']}"] for g in groups]


def preparer_population_label(test_results: Iterable[dict[str, Any]]) -> str:
    """What the preparer analysis counts (Sprint 1020, 10F).

    It reads the listed flags; a list cut at its cap lists only part of its
    flags, so when one was cut the figure is said to be of the flags listed.
    """
    if cut_listings(test_results):
        return "flags listed in the CSV export (a list cut at its cap lists only part of its flags)"
    return "flagged entries"
