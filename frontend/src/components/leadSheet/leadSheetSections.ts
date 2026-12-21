/**
 * Lead-sheet sections — Sprint 982
 *
 * The backend sends each lead sheet's category as display text ("Current Assets",
 * "Non-Current Liabilities", "Cost of Sales", ... — `LEAD_SHEET_CATEGORY` in
 * `backend/lead_sheet_mapping.py`). This maps that text to the financial-statement
 * section it belongs to, which drives both the card colour and the section filter.
 *
 * Colours use Oat & Obsidian tokens only. Balance-sheet sections get a solid badge
 * (assets sage, liabilities clay, equity obsidian); income-statement sections get an
 * outlined badge in the same hues (revenue sage, expenses clay); anything else is
 * neutral. Badge text sits on its own fill (oatmeal-50 on a 700/800 shade, about
 * 8:1 or more) or uses the theme's text tokens, so it reads on both themes.
 */

export type LeadSheetSectionType = 'asset' | 'liability' | 'equity' | 'revenue' | 'expense' | 'other'

export function sectionOf(category: string | null | undefined): LeadSheetSectionType {
  const c = (category ?? '').toLowerCase()
  if (c.includes('asset')) return 'asset'
  if (c.includes('liabilit')) return 'liability'
  if (c.includes('equity')) return 'equity'
  if (c.includes('revenue')) return 'revenue'
  if (c.includes('expense') || c.includes('cost of')) return 'expense'
  return 'other'
}

interface SectionStyle {
  /** Top rule of the card */
  rule: string
  /** Letter badge */
  badge: string
}

export const SECTION_STYLES: Record<LeadSheetSectionType, SectionStyle> = {
  asset: { rule: 'border-sage-600', badge: 'bg-sage-700 text-oatmeal-50' },
  liability: { rule: 'border-clay-600', badge: 'bg-clay-700 text-oatmeal-50' },
  equity: { rule: 'border-obsidian-800', badge: 'bg-obsidian-800 text-oatmeal-50' },
  revenue: { rule: 'border-sage-600', badge: 'border-2 border-sage-600 text-theme-success-text' },
  expense: { rule: 'border-clay-600', badge: 'border-2 border-clay-600 text-theme-error-text' },
  other: { rule: 'border-theme-hover', badge: 'border-2 border-theme-hover text-content-secondary' },
}
