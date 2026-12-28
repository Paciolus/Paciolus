"""
Tax-figure status for the tools that apply built-in statutory figures.

Sprint 856 put a banner on each such tool and disabled both on a fixed date
(2026-12-15) unless a practitioner confirmed the 2026 figures. Sprint 860
replaces the one-off date with a per-year rule (CEO directive 2026-11-14):

* Each tax year's figures live in ``backend/tax_tables/ty<year>.py`` with a
  sign-off per tool (who, when, and that the sources are final).
* ``enforce_tax_year_signed_off`` refuses a run whose built-in table is not
  signed off — ``403 TAX_YEAR_NOT_SIGNED_OFF``. Through
  ``UNSIGNED_GRACE_UNTIL`` (the council's 2026-12-15 date) an unsigned table
  still runs behind the banner, so the tools do not go dark the day this lands.
* Form 1099 refuses a tax year after its latest table —
  ``400 TAX_YEAR_NOT_AVAILABLE`` (it used to reuse the latest table with a
  notice). W-2 already refuses a year with no table unless the caller supplies
  the figures (``w2_reconciliation_engine.statutory_limits_for_year``); a caller
  that supplies every required figure uses no built-in table and is not gated.
* ``season_table_gaps`` is the CI early warning: from Nov 1 of a year, that
  year's table must exist and be signed off for each tool (filings are due the
  next January). ``tests/test_sprint860_tax_tables.py`` warns from Nov 1 and
  fails from Jan 1.

Which tools this covers, verified per tool against the engines (Sprint 856):
W-2 / W-3 Reconciliation and Form 1099 Preparation. Not covered, because they
apply no year-indexed figure: Book-to-Tax (rates are the user's inputs; the
$10M Schedule M-3 test is not year-indexed), Depreciation (MACRS tables do not
vary by year; no bonus or §179 limit applied), Loan Amortization.

The banner text below is the single backend source. The frontend copy lives in
``frontend/src/content/tax-figures.ts``; ``tests/test_tax_figures_status.py``
fails if the two drift.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException

import tax_tables

# The council's date (2026-10-28, Sprint 856 item 5): unsigned figures may run
# behind the banner through this day, and not after it.
UNSIGNED_GRACE_UNTIL = date(2026, 12, 15)

COVERED_TOOLS: tuple[str, ...] = tax_tables.TOOLS


def _join_years(years: list[int]) -> str:
    words = [str(y) for y in years]
    if not words:
        return "none yet"
    if len(words) == 1:
        return words[0]
    return f"{', '.join(words[:-1])} and {words[-1]}"


def _sign_off_clause(tool: str) -> str:
    """Who signed off which years, e.g. "2025 and 2026 signed off by A. Name on 2026-12-05"."""
    groups: dict[tuple[str, str], list[int]] = {}
    unsigned: list[int] = []
    for year in tax_tables.years_for(tool):
        if not tax_tables.is_signed_off(tool, year):
            unsigned.append(year)
            continue
        record = tax_tables.TABLES[year].sign_off(tool)
        who = (record.signed_off_by or "").strip() or "a practitioner"
        on = record.signed_off_on.isoformat() if record.signed_off_on else ""
        groups.setdefault((who, on), []).append(year)
    if not groups:
        return "signed off by a practitioner: none yet"
    parts = [
        f"{_join_years(years)} signed off by {who}{f' on {on}' if on else ''}" for (who, on), years in groups.items()
    ]
    if unsigned:
        parts.append(f"not yet signed off, so not available: {_join_years(unsigned)}")
    return "; ".join(parts)


_SOURCES_SENTENCE = "Each figure links to the IRS document it was read from."


def w2_banner() -> str:
    years = tax_tables.w2_years()
    return (
        f"Statutory limits built in for tax year{'s' if len(years) != 1 else ''} {_join_years(years)}; "
        f"{_sign_off_clause('w2_reconciliation')}. {_SOURCES_SENTENCE} Other years are refused unless you "
        "supply the figures. Verify before relying."
    )


def form_1099_banner() -> str:
    years = tax_tables.form_1099_years()
    return (
        f"Reporting thresholds built in for tax years through {max(years)} (years before {min(years)} use the "
        f"{min(years)} figures); {_sign_off_clause('form_1099')}. {_SOURCES_SENTENCE} Later years are refused "
        "until their figures are added. Verify before relying."
    )


W2_TAX_FIGURES_BANNER = w2_banner()
FORM_1099_TAX_FIGURES_BANNER = form_1099_banner()

TAX_FIGURES_BANNERS: dict[str, str] = {
    "w2_reconciliation": W2_TAX_FIGURES_BANNER,
    "form_1099": FORM_1099_TAX_FIGURES_BANNER,
}


def table_year_for(tool: str, tax_year: int) -> int | None:
    """The table a run for ``tax_year`` applies, or None when there is none.

    W-2: the year's own table. Form 1099: the latest table not after the year
    (the 2025 table serves every earlier year); None after the latest table.
    """
    years = tax_tables.years_for(tool)
    if tool == "w2_reconciliation":
        return tax_year if tax_year in years else None
    if tax_year > max(years):
        return None
    eligible = [y for y in years if y <= tax_year]
    return max(eligible) if eligible else min(years)


def _today() -> date:
    """The current UTC date (a seam so tests can move the clock)."""
    return datetime.now(UTC).date()


def enforce_tax_year_signed_off(tool: str, tax_year: int) -> None:
    """Refuse a run on built-in figures that are missing or not signed off.

    Called at the top of each covered tool's analysis and export routes. A W-2
    year with no table passes through here: the engine refuses it (or the caller
    supplied every figure, and no built-in table is used).
    """
    table_year = table_year_for(tool, tax_year)
    if table_year is None:
        if tool == "w2_reconciliation":
            return
        latest = max(tax_tables.years_for(tool))
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TAX_YEAR_NOT_AVAILABLE",
                "message": (
                    f"Tax year {tax_year} is not available: Paciolus has reporting thresholds through tax year "
                    f"{latest}. The {tax_year} figures are added once the IRS publishes them and a "
                    "practitioner signs them off."
                ),
                "resource": "tool_access",
            },
        )
    if tax_tables.is_signed_off(tool, table_year):
        return
    if _today() <= UNSIGNED_GRACE_UNTIL:
        return
    raise HTTPException(
        status_code=403,
        detail={
            "code": "TAX_YEAR_NOT_SIGNED_OFF",
            "message": (
                f"Tax year {tax_year} is unavailable until a practitioner signs off the built-in {table_year} figures."
            ),
            "resource": "tool_access",
        },
    )


def runnable_years(tool: str) -> list[int]:
    """Built-in years a run can use today: signed off, or unsigned within the grace period."""
    in_grace = _today() <= UNSIGNED_GRACE_UNTIL
    return [y for y in tax_tables.years_for(tool) if in_grace or tax_tables.is_signed_off(tool, y)]


# Tax years before the first 1099 table that the page offers: the 2025 table
# holds the $600 rules that applied to them, for late or corrected filings.
EARLIER_1099_YEARS_OFFERED = 3


def tax_year_options(tool: str) -> dict:
    """The tax years a page offers for one tool (Sprint 1133).

    ``tax_years`` can be run today. ``awaiting_sign_off`` have built-in figures
    no practitioner has signed off: shown, never selectable, and refused by
    ``enforce_tax_year_signed_off``. ``earlier_years`` have no table of their
    own and run on the first table (Form 1099 only).
    """
    runnable = runnable_years(tool)
    first = min(tax_tables.years_for(tool))
    earlier: list[int] = []
    if tool == "form_1099" and first in runnable:
        earlier = list(range(first - EARLIER_1099_YEARS_OFFERED, first))
    return {
        "tax_years": runnable,
        "awaiting_sign_off": [y for y in tax_tables.years_for(tool) if y not in runnable],
        "earlier_years": earlier,
        "figures_for_earlier_years": first if earlier else None,
    }


def season_tax_year(today: date) -> tuple[int, str]:
    """The tax year whose table must be ready, and whether a gap warns or fails.

    From Nov 1 of year Y the Y table must be ready (W-2s and 1099s are due the
    next January): a gap warns. From Jan 1 of Y+1 the same gap fails.
    """
    if today.month >= 11:
        return today.year, "warn"
    return today.year - 1, "fail"


def season_table_gaps(today: date) -> list[str]:
    """Covered tools whose table for the season's tax year is missing or unsigned."""
    year, _ = season_tax_year(today)
    gaps = []
    for tool in COVERED_TOOLS:
        if year not in tax_tables.years_for(tool):
            gaps.append(f"{tool}: no {year} table")
        elif not tax_tables.is_signed_off(tool, year):
            gaps.append(f"{tool}: {year} table not signed off")
    return gaps


def figure_sources(tool: str, tax_year: int | None = None) -> dict:
    """Where each figure a run for ``tax_year`` applies was read, and who signed it off.

    The sources panel, the CSV sources block and ``GET .../sources`` all read
    this. ``tax_year=None`` means the latest year a run can use (the latest
    built-in year when none can). Raises
    ``HTTPException(400, TAX_YEAR_NOT_AVAILABLE)`` when the year has no
    built-in table for the tool.
    """
    years = tax_tables.years_for(tool)
    if tax_year is None:
        tax_year = max(runnable_years(tool) or years)
    table_year = table_year_for(tool, tax_year)
    if table_year is None:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TAX_YEAR_NOT_AVAILABLE",
                "message": f"Tax year {tax_year} has no built-in figures. Built-in years: {_join_years(years)}.",
                "resource": "tool_access",
            },
        )
    table = tax_tables.TABLES[table_year]
    record = table.sign_off(tool)
    return {
        "tool": tool,
        "tax_year": tax_year,
        "figures_from_tax_year": table_year,
        "built_in_years": years,
        "sources_read_on": table.sources_read_on,
        "signed_off": record.is_signed,
        "signed_off_by": record.signed_off_by if record.is_signed else None,
        "signed_off_on": record.signed_off_on if record.is_signed else None,
        "sign_off_line": sign_off_line(tool, table_year),
        "figures": [
            {
                "key": key,
                "label": label,
                "value": format(figure.value.normalize(), "f"),
                "display_value": display_value(figure.value),
                "citation": figure.citation,
                "source_url": figure.source_url,
                "excerpt": figure.excerpt,
            }
            for key, label, figure in tax_tables.figure_rows(tool, table_year)
        ],
    }


def display_value(value: Decimal) -> str:
    """A figure as its source writes it: 6.2%, $184,500."""
    if value < 1:
        return f"{(value * 100).normalize():f}%"
    return f"${value:,.0f}"


def sign_off_line(tool: str, table_year: int) -> str:
    """One sentence on the sign-off of one table year, for the panel, the CSV and the API."""
    table = tax_tables.TABLES[table_year]
    record = table.sign_off(tool)
    read = f" Sources read {table.sources_read_on.isoformat()}." if table.sources_read_on else ""
    if record.is_signed and record.signed_off_on:
        return (
            f"Tax year {table_year} figures signed off by {record.signed_off_by} on "
            f"{record.signed_off_on.isoformat()}.{read}"
        )
    return f"Tax year {table_year} figures are not yet signed off by a practitioner.{read}"


SOURCES_SECTION_TITLE = "Sources of statutory figures"


def write_sources_csv_block(
    writer: Any,
    tool: str,
    tax_year: int,
    supplied: frozenset[str] = frozenset(),
    fully_supplied: bool = False,
) -> None:
    """Append the sources block to a tool's CSV export, after the data.

    One row per built-in figure the run applied: figure, value, citation, URL
    and the quoted sentence; then the sign-off line. ``supplied`` names W-2
    figures the request supplied itself (marked, not attributed to the IRS
    document); ``fully_supplied`` means no built-in table was used at all.
    Every cell is fixed text from ``backend/tax_tables``, never user input.
    """
    writer.writerow([])
    writer.writerow([SOURCES_SECTION_TITLE])
    if fully_supplied:
        writer.writerow(["No built-in figures were used: this run applied the figures supplied with the request."])
        return
    sources = figure_sources(tool, tax_year)
    writer.writerow(["Figure", "Value", "Citation", "Source URL", "Quoted sentence"])
    for row in sources["figures"]:
        if row["key"] in supplied:
            writer.writerow([row["label"], "Supplied with the request", "", "", ""])
            continue
        writer.writerow([row["label"], row["display_value"], row["citation"], row["source_url"], row["excerpt"]])
    writer.writerow([sources["sign_off_line"]])
