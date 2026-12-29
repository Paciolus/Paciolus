/**
 * The tax years a page offers and the one it starts on (Sprint 1134).
 */

/** Mirrors `TaxYearOptionsResponse` (`backend/shared/tax_figure_sources_schema.py`). */
export interface SupportedTaxYears {
  /** Years that can be run today. */
  tax_years: number[]
  /** Built-in years refused until a practitioner signs them off. */
  awaiting_sign_off: number[]
  /** Years with no table of their own that use the first table (1099). */
  earlier_years: number[]
  figures_for_earlier_years: number | null
  note: string
}

export interface TaxYearOption {
  year: number
  label: string
  disabled: boolean
}

/** How many years a tool with no built-in figures lists. */
const RECENT_YEARS = 7

const newestFirst = (a: TaxYearOption, b: TaxYearOption) => b.year - a.year

export function builtInYearOptions(supported: SupportedTaxYears): TaxYearOption[] {
  return [
    ...supported.tax_years.map(year => ({ year, label: String(year), disabled: false })),
    ...supported.awaiting_sign_off.map(year => ({ year, label: `${year} (awaiting sign-off)`, disabled: true })),
    ...supported.earlier_years.map(year => ({
      year,
      label: `${year} (uses ${supported.figures_for_earlier_years} figures)`,
      disabled: false,
    })),
  ].sort(newestFirst)
}

/** For a tool whose year only labels the work: this year and the ones before it. */
export function recentYearOptions(today: Date): TaxYearOption[] {
  return Array.from({ length: RECENT_YEARS }, (_, i) => {
    const year = today.getFullYear() - i
    return { year, label: String(year), disabled: false }
  })
}

/** The year whose filing season it is (last calendar year), else the newest year that can be run. */
export function defaultTaxYear(options: TaxYearOption[], today: Date): number | null {
  const selectable = options.filter(o => !o.disabled).map(o => o.year)
  const season = today.getFullYear() - 1
  if (selectable.includes(season)) return season
  return selectable.length > 0 ? Math.max(...selectable) : null
}
