# Figure currency (Sprint 975)

Paciolus applies figures, tables and standards that other bodies publish and change: IRS and SSA
limits, AICPA sampling factors, ACFE statistics, PCAOB and IAASB standards, and more. This runbook
is the standard for keeping them current. CEO decision 2026-12-16.

## The standard

1. **Automation finds changes; a person approves them.** No scheduled job writes a figure into the
   code. A check may report a difference or open an issue; a person updates the code, and a
   practitioner signs off when users see the figure.
2. **Every outside source has one entry** in `backend/source_currency.py`: the edition the code
   applies, the files that hold it, the tools that use it, when it was last checked against the
   publisher (`checked_on`; `None` means never), how often it must be checked, and when the next
   edition is expected. The tax tables keep per-figure detail in `backend/tax_tables/` (see
   `annual-tax-tables.md`); their entry points there.
3. **Checks run on a schedule by volatility.**

   | Kind | Check |
   |------|-------|
   | Figures set every year (tax tables) | Automated: weekly Oct–Jan, monthly Feb–Sep (`tax-tables-fetch.yml`) |
   | Standards (PCAOB, IAASB) | Every 6 months |
   | Other published figures and lists | Every year, or every 2–3 years for stable sources (`review_every_days`) |
   | Sources with a known release cycle (ACFE, every 2 years) | When `next_edition_expected` arrives |

4. **Overdue sources warn, then fail.** `tests/test_source_currency.py::test_no_source_is_overdue`
   lists every source that was never checked, is past its review interval, or has a new edition
   expected. It warns until `FAIL_FROM` and fails CI from that date. For tax years the tools
   already refuse an unsigned year (`annual-tax-tables.md`).
5. **Users see sources and dates** on each tool page, memo and the TB Excel workbook: one line built
   by `source_currency.sources_line()` from the entry's `line_label` and `checked_on` (wording
   CEO-approved 2026-12-17). After editing the register, run `python scripts/generate_source_dates.py`
   so the site matches; `test_source_currency.py` fails if it does not.
6. **Every change is dated**: the commit that updates a source also updates `checked_on`, and a
   change users can see gets a line in `CHANGE_LOG`, shown newest first on `/sources`.

## Clearing a due source

1. Open the publisher's current edition (the entry's `how_checked` says where to look).
2. Compare it with the files in `where`.
3. If nothing changed: set `checked_on` to today. If the edition moved but the figures did not,
   update `edition` too.
4. If a figure or citation changed: update the code and its tests, get the practitioner's sign-off
   for anything users see, then set `checked_on` and `edition`.
5. Set `next_edition_expected` when the publisher has a release cycle.

One commit per source is easiest to review. Never set `checked_on` without having compared the
source: a stamp nobody earned is worse than `None`, because it hides the gap.

## Adding a source

Any new figure, table, list or citation from outside Paciolus gets an entry in the same change
that adds it. `test_source_currency.py` checks that every entry is complete, that `used_by` names
real tools or pages, and that the `where` paths exist.
