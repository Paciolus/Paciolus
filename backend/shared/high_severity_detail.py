"""High-severity detail sections choose entries by their own severity (Sprint 1018).

Pre-launch order 21, item 10D (approved 2026-12-23; the same principle as
decision 6). The memos' "High Severity ... Detail" sections listed every entry
of the tests whose *test* severity was HIGH, MEDIUM and LOW entries included,
and never the HIGH entries of MEDIUM or LOW tests. Now each test with at least
one HIGH entry gets its table, holding only its HIGH entries, under a heading
that says how many HIGH entries the test has and how many it flagged in all
("4 HIGH of 37 flagged"). Aggregate findings (``details.is_aggregate``) are not
entries and stay out, as in the revenue High-Risk Entries figure (10C).
"""

from __future__ import annotations

from typing import Any

from shared.flag_listing import listing_of, shown_text


def is_high_entry(fe: dict[str, Any]) -> bool:
    """A listed flag whose own severity is HIGH and which is an entry (not an aggregate finding)."""
    return fe.get("severity") == "high" and not (fe.get("details") or {}).get("is_aggregate")


def high_entries(tr: dict[str, Any]) -> list[dict[str, Any]]:
    return [fe for fe in tr.get("flagged_entries") or [] if is_high_entry(fe)]


def high_total(tr: dict[str, Any], listed_high: list[dict[str, Any]]) -> int:
    """HIGH entries the test has: from the listing of a cut list, else the listed ones."""
    listing = listing_of(tr)
    by_severity = listing.get("by_severity") if listing else None
    if isinstance(by_severity, dict) and isinstance(by_severity.get("high"), int):
        return max(int(by_severity["high"]), len(listed_high))
    return len(listed_high)


def high_detail_tests(
    test_results: list[dict[str, Any]], keys: set[str] | None = None
) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    """``(test, its listed HIGH entries)`` for each test with one, in result order (``keys`` limits the tests)."""
    out: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for tr in test_results:
        if tr.get("skipped") or (keys is not None and tr.get("test_key") not in keys):
            continue
        listed = high_entries(tr)
        if listed:
            out.append((tr, listed))
    return out


def high_heading_counts(tr: dict[str, Any], listed_high: list[dict[str, Any]]) -> str:
    """'4 HIGH of 37 flagged'"""
    flagged = int(tr.get("entries_flagged") or 0)
    return f"{high_total(tr, listed_high):,} HIGH of {max(flagged, len(listed_high)):,} flagged"


def csv_lists_every_entry(tr: dict[str, Any]) -> bool:
    """Whether the CSV export holds every flag of the test (not when its list was cut at the cap)."""
    return listing_of(tr) is None


def csv_note(tr: dict[str, Any]) -> str:
    """What the CSV export holds of this test's flags, for a truncation note."""
    listing = listing_of(tr)
    if listing is None:
        return "See CSV export for complete listing."
    return f"The CSV export lists {shown_text(listing)} ({listing.get('selection', '')})."


def truncation_note(tr: dict[str, Any], listed_high: list[dict[str, Any]], max_rows: int) -> str | None:
    """'Showing 20 of 52 HIGH entries.' plus what the CSV holds, when a HIGH table is cut (Sprint 1020, 10F)."""
    total = high_total(tr, listed_high)
    shown = min(max_rows, len(listed_high))
    if total <= shown:
        return None
    return f"Showing {shown:,} of {total:,} HIGH entries. {csv_note(tr)}"
