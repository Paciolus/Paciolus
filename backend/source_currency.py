"""Source currency register — Sprint 975 (figure currency standard, CEO 2026-12-16).

One entry per outside source a tool depends on: a published figure, table,
list or standard that its publisher can change. Each entry says what edition
the code applies, when someone last checked it against the publisher, how
often it must be checked, and when the next edition is expected.

The standard (docs/runbooks/figure-currency.md):

1. Automation finds changes; a person approves them. Nothing here, and no
   scheduled job, writes a figure into the code.
2. Every outside figure or citation has an entry here (the tax tables keep
   their per-figure detail in ``tax_tables/``; their entry points there).
3. ``checked_on`` is the day a person (or the automated check named in
   ``how_checked``) compared the code with the publisher. ``None`` means
   nobody has: that is shown, not hidden.
4. An entry is *due* when it was never checked, when ``review_every_days``
   has passed since ``checked_on``, or when ``next_edition_expected`` has
   arrived and nobody has checked since. ``tests/test_source_currency.py``
   warns on due entries until ``FAIL_FROM`` and fails after it.

To clear a due entry: check the source, update the code if it changed (with
the practitioner's sign-off when users see the figure), then set
``checked_on`` (and ``edition`` / ``next_edition_expected`` if they moved).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final, Literal

from shared import audit_figure_registry
from tax_tables import TABLES as TAX_TABLES

# Due entries warn in CI until this day and fail from it. The date gives the
# first review (most entries were never checked) a few weeks after the register
# went in; move it only with the CEO's OK.
FAIL_FROM: Final = date(2027, 2, 1)

# Pages that apply an outside source but are not in tools_registry.TOOLS.
EXTRA_PAGES: Final = frozenset({"depreciation", "loan_amortization", "composite_risk"})

Status = Literal["current", "due", "never_checked", "new_edition_expected"]


@dataclass(frozen=True)
class SourceEntry:
    key: str
    title: str  # what the source is, as a user would recognise it
    publisher: str
    edition: str  # the edition / version the code applies
    applies: str  # what the code takes from it
    used_by: tuple[str, ...]  # tools_registry slugs or EXTRA_PAGES
    where: tuple[str, ...]  # files that hold the figures
    checked_on: date | None  # last compared with the publisher; None = never
    review_every_days: int
    how_checked: str
    next_edition_expected: date | None = None
    note: str = ""


def _tax_tables_read_on() -> date | None:
    read = [t.sources_read_on for t in TAX_TABLES.values() if t.sources_read_on]
    return min(read) if read else None


def _sampling_checked_on() -> date:
    return min(date.fromisoformat(p["verified_on"]) for p in audit_figure_registry.provenance().values())


_ALL_AUDIT_TOOLS: Final = (
    "trial_balance",
    "multi_period",
    "bank_reconciliation",
    "three_way_match",
    "journal_entry_testing",
    "ap_testing",
    "revenue_testing",
    "ar_aging",
    "payroll_testing",
    "fixed_asset_testing",
    "inventory_testing",
    "statistical_sampling",
    "sod_checker",
    "intercompany_elimination",
)

SOURCES: Final[tuple[SourceEntry, ...]] = (
    SourceEntry(
        key="irs_ssa_tax_figures",
        title="IRS and SSA statutory figures (W-2 limits, 1099 thresholds)",
        publisher="IRS; Social Security Administration",
        edition="Tax years 2025 and 2026",
        applies="Wage base, rates, retirement and HSA limits, 1099 reporting thresholds",
        used_by=("w2_reconciliation", "form_1099"),
        where=("backend/tax_tables/",),
        checked_on=_tax_tables_read_on(),
        review_every_days=366,
        how_checked=(
            "Automated: scripts/fetch_tax_tables.py --check-built-in reads every figure from its cited "
            "document (tax-tables-fetch.yml); a practitioner signs off each year (annual-tax-tables.md)"
        ),
        note="Per-figure sources, quoted sentences and sign-offs live in backend/tax_tables/ty<year>.py.",
    ),
    SourceEntry(
        key="aicpa_audit_sampling_guide",
        title="AICPA Audit Sampling Guide — Poisson reliability and expansion factors",
        publisher="AICPA",
        edition="2019 edition (values unchanged in the 2023 revision)",
        applies="Monetary unit sampling reliability factors, Stringer increments, expansion factors",
        used_by=("statistical_sampling",),
        where=("backend/shared/audit_figure_registry.py",),
        checked_on=_sampling_checked_on(),
        review_every_days=366,
        how_checked="Manual: compare the tables with the current Guide edition",
    ),
    SourceEntry(
        key="acfe_report_to_the_nations",
        title="ACFE Occupational Fraud: A Report to the Nations",
        publisher="Association of Certified Fraud Examiners",
        edition="2026 (14th edition)",
        applies="Fraud-scheme prevalence cited as the rationale for AP and payroll tests",
        used_by=("ap_testing", "payroll_testing"),
        where=(
            "backend/standards_registry.py",
            "backend/services/audit/ap_testing/analysis.py",
            "backend/services/audit/payroll_testing/analysis.py",
            "backend/ap_testing_memo_generator.py",
        ),
        checked_on=date(2026, 12, 16),
        review_every_days=366,
        how_checked="Manual: check acfe.com for a newer edition and whether the cited figures still hold",
        next_edition_expected=date(2028, 4, 1),
        note=(
            "Checked 2026-12-16 against the 2026 PDF (acfe.com/RTTN, 108 pp.): billing schemes (p.13 fraud tree; "
            "p.106 glossary, fictitious or inflated invoices) and ghost employees (p.13; p.106 payroll scheme) are "
            "described as before, so the citations moved from 2024 to 2026. Published every two years."
        ),
    ),
    SourceEntry(
        key="nigrini_benford",
        title="Nigrini, Benford's Law (MAD conformity bands)",
        publisher="Wiley (Mark J. Nigrini)",
        edition="2012",
        applies="First-digit MAD conformity bands",
        used_by=("journal_entry_testing", "ap_testing", "payroll_testing"),
        where=("backend/shared/benford.py",),
        checked_on=date(2026, 12, 16),
        note=(
            "Checked 2026-12-16: the first-digit and first-two-digit bands match several papers restating "
            "Nigrini (2012) (e.g. arXiv 2202.05237, citing p. 160); the second-digit bands match one second-hand "
            "source. The CEO accepted these restatements with the methodology shown on /sources (2026-12-16). Users "
            "can change the Benford population settings (minimum entries, amount, magnitude range), not the bands."
        ),
        review_every_days=1096,
        how_checked="Manual: confirm the bands against the book and any newer edition",
    ),
    SourceEntry(
        key="us_federal_holidays",
        title="US federal holidays (5 U.S.C. §6103)",
        publisher="US Code",
        edition="5 U.S.C. §6103(a): 11 holidays, Juneteenth the latest (Pub. L. 117-17, 2021)",
        applies="Holiday-posting test dates",
        used_by=("journal_entry_testing",),
        where=("backend/shared/holiday_calendar.py",),
        checked_on=date(2026, 12, 16),
        note="Checked 2026-12-16 against law.cornell.edu/uscode/text/5/6103: the 11 holidays and date rules match the code.",
        review_every_days=366,
        how_checked="Manual: compare the rules with 5 U.S.C. §6103 (a new holiday needs a code change)",
    ),
    SourceEntry(
        key="iso_4217",
        title="ISO 4217 currency codes",
        publisher="ISO (SIX maintenance agency)",
        edition="Common subset; XCG and ZWG added 2026-12-16",
        applies="Accepted currency codes",
        used_by=("currency_rates",),
        where=("backend/currency_engine.py",),
        checked_on=date(2026, 12, 16),
        note="Checked 2026-12-16 against the SIX amendment archive and the National Bank of Belgium ISO 4217 list: XCG (2025) and ZWG (2024) were missing and are added; withdrawn codes stay for historical rates.",
        review_every_days=366,
        how_checked="Manual: compare with the current list published by the maintenance agency",
    ),
    SourceEntry(
        key="paciolus_benchmarks",
        title="Paciolus industry reference values (benchmark ranges)",
        publisher="Paciolus",
        edition="Compiled 2025-01-01 (fiscal 2025)",
        applies="Industry ratio ranges shown for comparison",
        used_by=("trial_balance",),
        where=("backend/benchmark_engine.py",),
        checked_on=date(2026, 12, 16),
        review_every_days=366,
        how_checked="Manual: recompile or re-confirm the ranges; update the compiled date",
        note=(
            "Paciolus convention values, not a published study; dated so users can judge them. Compiled "
            "2025-01-01; re-confirmed by the CEO 2026-12-16 as Paciolus reference values, disclosed as such."
        ),
    ),
    SourceEntry(
        key="us_corporate_tax_rate",
        title="US federal corporate income tax rate (IRC §11(b))",
        publisher="US Code",
        edition="21% (tax years beginning after 2017)",
        applies="Default rate offered in Book-to-Tax and Depreciation (the user can change it)",
        used_by=("book_to_tax", "depreciation"),
        where=(
            "backend/depreciation_engine.py",
            "frontend/src/components/bookToTax/BookToTaxForm.tsx",
            "frontend/src/app/tools/depreciation/page.tsx",
        ),
        checked_on=date(2026, 12, 16),
        note='Checked 2026-12-16: 26 U.S.C. §11(b) reads "21 percent of taxable income" (law.cornell.edu).',
        review_every_days=366,
        how_checked="Manual: confirm IRC §11(b) after each year's tax legislation",
    ),
    SourceEntry(
        key="schedule_m3_threshold",
        title="Schedule M-3 filing threshold ($10 million total assets)",
        publisher="IRS (Instructions for Schedule M-3, Form 1120)",
        edition="Instructions for Schedule M-3 (Form 1120), Rev. 06/2025: total assets equal or exceed $10 million",
        applies="Whether the M-3 (rather than M-1) presentation is indicated",
        used_by=("book_to_tax",),
        where=("backend/book_to_tax_engine.py",),
        checked_on=date(2026, 12, 16),
        note="Checked 2026-12-16 against irs.gov/instructions/i1120sm3 (Rev. 06/2025); the engine uses >= $10,000,000.",
        review_every_days=366,
        how_checked="Manual: read the current year's Schedule M-3 instructions",
    ),
    SourceEntry(
        key="irs_pub_946_macrs",
        title="IRS Publication 946 — MACRS percentage tables",
        publisher="IRS",
        edition="Publication 946 (2025): Table A-1 (half-year, 3-20 year) and Tables A-2 to A-5 (mid-quarter, 5-year)",
        applies="Tax depreciation percentages",
        used_by=("depreciation",),
        where=("backend/depreciation_engine.py",),
        checked_on=date(2026, 12, 16),
        review_every_days=366,
        how_checked=(
            "Automated: scripts/check_pub946.py downloads the current Publication 946 and compares every table "
            "(tax-tables-fetch.yml); a difference opens the 'Tax tables check' issue for a person to review"
        ),
    ),
    SourceEntry(
        key="pcaob_auditing_standards",
        title="PCAOB auditing standards cited in memos and guides",
        publisher="PCAOB",
        edition="As listed in backend/standards_registry.py",
        applies="Standard numbers, titles and the procedures memos attribute to them",
        used_by=_ALL_AUDIT_TOOLS,
        where=("backend/standards_registry.py", "frontend/src/lib/citations.ts"),
        checked_on=date(2026, 12, 16),
        review_every_days=183,
        how_checked="Manual: check pcaobus.org for amended, renumbered or superseded standards",
        note=(
            "Reviewed 2026-12-16 (pcaobus.org pages partly refused automated reads; some points from the SEC release and "
            "summaries). AS 2310 replaced by 'The Auditor's Use of Confirmation' (FY ending on/after 15 Jun 2025): title "
            "corrected. AS 1105 technology-assisted analysis amendments effective FY beginning on/after 15 Dec 2025. AS "
            "1215 assembly period 45 -> 14 days with QC 1000, postponed to 15 Dec 2026. AS 2305 replacement proposed "
            "(2024), not adopted; AS 2401 fraud project on the agenda. Next review: watch AS 2305 and AS 2401."
        ),
    ),
    SourceEntry(
        key="iaasb_isas",
        title="International Standards on Auditing (ISA) cited in memos and guides",
        publisher="IAASB",
        edition="As listed in backend/standards_registry.py",
        applies="Standard numbers, titles and the procedures memos attribute to them",
        used_by=(*_ALL_AUDIT_TOOLS, "composite_risk"),
        where=("backend/standards_registry.py", "frontend/src/lib/citations.ts"),
        checked_on=date(2026, 12, 16),
        review_every_days=183,
        how_checked="Manual: check iaasb.org for revised standards and their effective dates",
        note=(
            "Reviewed 2026-12-16 (iaasb.org). ISA 240 (Revised, July 2025) and ISA 570 (Revised 2024) apply to periods "
            "beginning on or after 15 Dec 2026: how memos cite them is a CEO wording decision (Sprint 975 todo). ISA 600 "
            "(Revised, in force Dec 2023): full title corrected. ISA 330, 500 and 520 revisions are an August 2026 "
            "exposure draft only — cite them unrevised."
        ),
    ),
    SourceEntry(
        key="aicpa_au_c",
        title="AICPA auditing standards (AU-C sections) cited in memos and guides",
        publisher="AICPA Auditing Standards Board",
        edition="As listed in backend/standards_registry.py (AU-C 265, 320, 330, 450, 520, 570)",
        applies="Section numbers, titles and the procedures memos attribute to them",
        used_by=("trial_balance", "multi_period", "sod_checker"),
        where=("backend/standards_registry.py",),
        checked_on=date(2026, 12, 16),
        note=(
            "Checked 2026-12-16 against the AICPA's AU-C sections PDF (current as of August 2026, linked from "
            "aicpa-cima.com 'Statements on Auditing Standards currently effective'): all six titles match. SAS 150 "
            "(July 2026) makes conforming changes to 330 and 570 for periods ending on or after 15 Dec 2028, titles "
            "unchanged. Watch: an ASB project may align AU-C 570 with ISA 570 (Revised 2024)."
        ),
        review_every_days=183,
        how_checked="Manual: check the AICPA for new SASs amending these sections and their effective dates",
    ),
    SourceEntry(
        key="fasb_iasb_frameworks",
        title="FASB ASC and IFRS / IAS topics cited",
        publisher="FASB; IASB",
        edition="As listed in backend/standards_registry.py",
        applies="Topic numbers and requirements memos refer to (ASC 230/330/360/606/740/810; IFRS 10/15; IAS 2/7/16)",
        used_by=(
            "revenue_testing",
            "fixed_asset_testing",
            "inventory_testing",
            "intercompany_elimination",
            "book_to_tax",
            "cash_flow_projector",
        ),
        where=("backend/standards_registry.py",),
        checked_on=date(2026, 12, 16),
        note="Reviewed 2026-12-16 (ifrs.org; FASB via Deloitte/KPMG/PwC summaries — fasb.org refused automated reads). IFRS 18 replaces IAS 1 for periods beginning on or after 1 Jan 2027; IAS 1's going concern paragraphs move unchanged to IAS 8 ('Basis of Preparation of Financial Statements'): the diagnostic PDF's 'IAS 1.25-26' citation is a CEO wording decision. ASU 2025-05 adds a practical expedient for current AR under ASC 326. ASU 2023-09 (ASC 740 disclosures) now effective for all entities. Titles unchanged.",
        review_every_days=366,
        how_checked="Manual: check FASB and IFRS Foundation for Accounting Standards Updates / amendments",
    ),
    SourceEntry(
        key="coso_soc",
        title="COSO Internal Control framework and SOC 1 reporting",
        publisher="COSO; AICPA",
        edition="COSO 2013",
        applies="Control framework references in the segregation of duties tool",
        used_by=("sod_checker",),
        where=("backend/standards_registry.py",),
        checked_on=date(2026, 12, 16),
        note="Reviewed 2026-12-16: no new COSO framework edition; supplemental guidance only (internal control over sustainability reporting, 2023; generative AI, February 2026) — COSO 2013 remains the framework.",
        review_every_days=731,
        how_checked="Manual: check coso.org and the AICPA for an updated framework or guide",
    ),
)


def status(entry: SourceEntry, today: date) -> Status:
    """``current`` unless the entry needs a person to look at it (see module docstring)."""
    if entry.checked_on is None:
        return "never_checked"
    if (
        entry.next_edition_expected
        and entry.next_edition_expected <= today
        and entry.checked_on < entry.next_edition_expected
    ):
        return "new_edition_expected"
    if entry.checked_on + timedelta(days=entry.review_every_days) < today:
        return "due"
    return "current"


def due_entries(today: date) -> list[tuple[SourceEntry, Status]]:
    return [(e, s) for e in SOURCES if (s := status(e, today)) != "current"]


def by_key() -> dict[str, SourceEntry]:
    return {e.key: e for e in SOURCES}
