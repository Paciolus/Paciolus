/**
 * Sources of the built-in statutory figures — Sprint 860.
 *
 * Mirrors `TaxFigureSourcesResponse` (`backend/shared/tax_figure_sources_schema.py`),
 * served by `GET /audit/w2-reconciliation/sources` and `GET /audit/form-1099/sources`.
 */

export type TaxFigureTool = 'w2_reconciliation' | 'form_1099'

export interface TaxFigureSource {
  key: string
  label: string
  /** Exact decimal string; a rate is a fraction (0.062 = 6.2%). */
  value: string
  /** As the source writes it: $184,500, 6.2%. */
  display_value: string
  citation: string
  source_url: string
  /** The sentence in the source that states the figure. */
  excerpt: string
}

export interface TaxFigureSourcesResponse {
  tool: TaxFigureTool
  tax_year: number
  figures_from_tax_year: number
  built_in_years: number[]
  sources_read_on: string | null
  signed_off: boolean
  signed_off_by: string | null
  signed_off_on: string | null
  sign_off_line: string
  figures: TaxFigureSource[]
}
