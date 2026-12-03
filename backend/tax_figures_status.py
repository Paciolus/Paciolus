"""
Tax-figure status for the tools that apply built-in statutory figures (Sprint 856).

Sprint 793b (practitioner confirmation of the year-keyed statutory tables) is
still open. Until it closes, every tool that applies a built-in statutory figure
says so on screen and in its export: the export is what a CPA files.

Which tools this covers, verified per tool against the engines (Sprint 856):

* **W-2 / W-3 Reconciliation** (``w2_reconciliation_engine.STATUTORY_LIMITS_BY_YEAR``):
  one table, tax year 2025. Any other year is **refused** unless the caller
  supplies the figures through the ``statutory_limits`` override.
* **Form 1099 Preparation** (``form_1099_engine.THRESHOLDS_BY_TABLE_YEAR``):
  the engine holds tables for 2025 (the pre-2026 $600 rules) and 2026 (the
  $2,000 OBBBA figures, taken from secondary sources; box 10 flagged
  ``needs_confirmation``), but the app runs **tax year 2025 only**
  (``AVAILABLE_TAX_YEARS``) until a practitioner confirms the 2026 figures.

Sprint 912 (launch review AE-2, the fallback for an unsigned PR #336): the
council decision of 2026-10-28 was that no tool may run on unconfirmed 2026
figures after 2026-12-15. It used to be enforced by switching both tools off
entirely after that date. It is now enforced by year: each tool runs only the
years in ``AVAILABLE_TAX_YEARS``, and a year from 2026 on may be listed only
with a recorded practitioner confirmation for it (pinned by
``tests/test_tax_figures_status.py``). The tools stay usable for 2025, never
apply the unconfirmed 2026 figures, and are labelled "Tax year 2025 only".

Not covered, because they apply no year-indexed figure:

* **Book-to-Tax** — the tax rates are the user's inputs; the only built-in figure
  is the $10M Schedule M-3 total-assets test, which is not year-indexed.
  Standard-adjustment entries are labels; the amounts are entered by the user.
* **Depreciation** — MACRS percentages from IRS Publication 946 Table A-1 etc.,
  which do not vary by tax year. No bonus depreciation or §179 limit is applied.
* **Loan Amortization** — no statutory figure at all.

The banner text below is the single backend source. The frontend copy lives in
``frontend/src/content/tax-figures.ts``; ``tests/test_tax_figures_status.py``
fails if the two drift, if a banner stops matching its engine's tables, or if the
council's decision date passes without a recorded practitioner confirmation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException

# Council decision, 2026-10-28 (Sprint 856 item 5): no tool runs on 2026
# figures that no practitioner has confirmed. Sprint 912 enforces it per year
# (``AVAILABLE_TAX_YEARS``) instead of switching the tools off on this date.
PRACTITIONER_CONFIRMATION_DEADLINE = date(2026, 12, 15)
FIRST_UNCONFIRMED_TAX_YEAR = 2026


@dataclass(frozen=True)
class PractitionerConfirmation:
    """A practitioner's sign-off of one tool's 2026 figures (Sprint 793b)."""

    confirmed_by: str
    confirmed_on: date
    tax_year: int


# One entry per covered tool. ``None`` = nobody has confirmed that tool's 2026
# figures yet. Record a confirmation only when a practitioner has actually
# checked the figures against the cited authorities.
PRACTITIONER_CONFIRMATIONS: dict[str, PractitionerConfirmation | None] = {
    "w2_reconciliation": None,
    "form_1099": None,
}

# Sprint 912: the years each tool runs. W-2 also refuses any year without a
# built-in table in its engine; the API (not the app) can supply its own
# statutory limits for another year, which this list does not restrict.
AVAILABLE_TAX_YEARS: dict[str, tuple[int, ...]] = {
    "w2_reconciliation": (2025,),
    "form_1099": (2025,),
}

# The catalog and page label (frontend/src/content/tool-ledger.ts TAX_YEAR_SCOPE_LABEL).
TAX_YEAR_SCOPE_LABEL = "Tax year 2025 only"

W2_TAX_FIGURES_BANNER = (
    "Statutory limits built in for tax year 2025 only, pending practitioner confirmation — "
    "other years are refused unless you supply the figures. Verify before relying."
)

FORM_1099_TAX_FIGURES_BANNER = (
    "Reporting thresholds built in for tax year 2025 only. Tax year 2026 (the $2,000 thresholds) "
    "opens once a practitioner confirms its figures; other years are refused. Verify before relying."
)

TAX_FIGURES_BANNERS: dict[str, str] = {
    "w2_reconciliation": W2_TAX_FIGURES_BANNER,
    "form_1099": FORM_1099_TAX_FIGURES_BANNER,
}


def tools_overdue_for_confirmation(today: date) -> list[str]:
    """Covered tools that would run a 2026+ year with no recorded confirmation for it.

    Kept for the council test. Since Sprint 912 the answer does not depend on the
    date: a tool is overdue when ``AVAILABLE_TAX_YEARS`` lists a year from
    ``FIRST_UNCONFIRMED_TAX_YEAR`` on that ``PRACTITIONER_CONFIRMATIONS`` does not cover.
    """
    del today  # the per-year rule holds before and after the deadline alike
    overdue = []
    for tool, years in AVAILABLE_TAX_YEARS.items():
        confirmation = PRACTITIONER_CONFIRMATIONS.get(tool)
        confirmed = {confirmation.tax_year} if confirmation is not None else set()
        if any(y >= FIRST_UNCONFIRMED_TAX_YEAR and y not in confirmed for y in years):
            overdue.append(tool)
    return sorted(overdue)


def available_tax_years(tool_name: str) -> tuple[int, ...]:
    return AVAILABLE_TAX_YEARS[tool_name]


def enforce_tax_year_available(tool_name: str, tax_year: int) -> None:
    """Refuse a tax year the tool does not run (Sprint 912).

    Called at the top of each covered tool's analysis and export routes, before
    any upload is counted. 400 ``TAX_YEAR_UNAVAILABLE`` with the years that do
    run, so the page can say what to enter instead.
    """
    years = AVAILABLE_TAX_YEARS.get(tool_name)
    if years is None or tax_year in years:
        return
    listed = ", ".join(str(y) for y in years)
    raise HTTPException(
        status_code=400,
        detail={
            "code": "TAX_YEAR_UNAVAILABLE",
            "message": (
                f"Tax year {tax_year} is not available in this tool. It runs tax year {listed} only; "
                f"later years open once a practitioner confirms that year's figures."
            ),
            "tax_years": list(years),
        },
    )
