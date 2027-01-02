/**
 * Tax-figures banners, with per-year sign-off.
 *
 * Shown, non-dismissible, on each tool that applies built-in statutory
 * figures, and printed as the first line of that tool's CSV export. Each banner
 * names the tax years built in and who signed off which years, so a sign-off
 * (recorded in `backend/tax_tables/ty<year>.py`) changes this text. Each
 * figure's source is in the tool's Sources panel (`TaxFigureSources`).
 * Book-to-Tax, Depreciation and Loan Amortization apply no year-indexed figure
 * and carry no banner.
 *
 * Backend source of truth: `backend/tax_figures_status.py`.
 * `backend/tests/test_tax_figures_status.py` fails if these strings drift from it.
 */

export const W2_TAX_FIGURES_BANNER =
  'Statutory limits built in for tax years 2025, 2026 and 2027; 2025 and 2026 signed off by Paciolus on 2026-12-05; 2027 signed off by Paciolus on 2026-12-28. Each figure links to the IRS document it was read from. Other years are refused unless you supply the figures. Verify before relying.'

export const FORM_1099_TAX_FIGURES_BANNER =
  'Reporting thresholds built in for tax years through 2027 (years before 2025 use the 2025 figures); 2025 and 2026 signed off by Paciolus on 2026-12-05; 2027 signed off by Paciolus on 2026-12-28. The 1099-INT thresholds were checked on 2027-01-01. Each figure links to the IRS document it was read from. Later years are refused until their figures are added. Verify before relying.'
