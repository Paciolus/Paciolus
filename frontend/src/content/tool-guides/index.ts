import { METHODOLOGY_SOURCES, type MethodologyRule } from '@/content/methodology-sources'
import { TOOL_CATALOG } from '@/content/tool-catalog.generated'
import { TOOL_IO } from '@/content/tool-io'
import { registryStandards } from '@/content/tool-ledger'
import { AP_TESTING_GUIDE } from './ap-testing'
import { AR_AGING_GUIDE } from './ar-aging'
import { BANK_REC_GUIDE } from './bank-rec'
import { BOOK_TO_TAX_GUIDE } from './book-to-tax'
import { CASH_FLOW_PROJECTOR_GUIDE } from './cash-flow-projector'
import { FIXED_ASSETS_GUIDE } from './fixed-assets'
import { FORM_1099_GUIDE } from './form-1099'
import { INTERCOMPANY_GUIDE } from './intercompany'
import { INVENTORY_TESTING_GUIDE } from './inventory-testing'
import { JOURNAL_ENTRY_TESTING_GUIDE } from './journal-entry-testing'
import { MULTI_PERIOD_GUIDE } from './multi-period'
import { PAYROLL_TESTING_GUIDE } from './payroll-testing'
import { REVENUE_TESTING_GUIDE } from './revenue-testing'
import { SOD_GUIDE } from './sod'
import { STATISTICAL_SAMPLING_GUIDE } from './statistical-sampling'
import { THREE_WAY_MATCH_GUIDE } from './three-way-match'
import { TRIAL_BALANCE_GUIDE } from './trial-balance'
import { W2_RECONCILIATION_GUIDE } from './w2-reconciliation'
import type { ToolGuide } from './types'

export type { ToolGuide, GuideBand, GuideReadingSection, GuideStandard, BandTone } from './types'

/** One guide per marketing audit tool (Sprints 956–959), in catalog order. */
export const TOOL_GUIDES: readonly ToolGuide[] = [
  TRIAL_BALANCE_GUIDE,
  MULTI_PERIOD_GUIDE,
  BANK_REC_GUIDE,
  THREE_WAY_MATCH_GUIDE,
  JOURNAL_ENTRY_TESTING_GUIDE,
  AP_TESTING_GUIDE,
  REVENUE_TESTING_GUIDE,
  AR_AGING_GUIDE,
  PAYROLL_TESTING_GUIDE,
  FIXED_ASSETS_GUIDE,
  INVENTORY_TESTING_GUIDE,
  STATISTICAL_SAMPLING_GUIDE,
  SOD_GUIDE,
  INTERCOMPANY_GUIDE,
  W2_RECONCILIATION_GUIDE,
  FORM_1099_GUIDE,
  BOOK_TO_TAX_GUIDE,
  CASH_FLOW_PROJECTOR_GUIDE,
]

export function getToolGuide(toolKey: string): ToolGuide | undefined {
  return TOOL_GUIDES.find(g => g.toolKey === toolKey)
}

/** `/tools/journal-entry-testing/guide` — the tool page's href plus `/guide`. */
export function toolGuideHref(toolKey: string): string | null {
  const href = TOOL_CATALOG.find(t => t.slug === toolKey)?.href
  return href && getToolGuide(toolKey) ? `${href}/guide` : null
}

export function toolPageHref(toolKey: string): string | null {
  return TOOL_CATALOG.find(t => t.slug === toolKey)?.href ?? null
}

export function toolDisplayName(toolKey: string): string {
  return TOOL_CATALOG.find(t => t.slug === toolKey)?.displayName ?? toolKey
}

/** The tool's methodology rules, in catalog order. */
export function toolRules(toolKey: string): MethodologyRule[] {
  return METHODOLOGY_SOURCES.find(m => m.toolKey === toolKey)?.rules ?? []
}

export function toolIO(toolKey: string) {
  return TOOL_IO.find(t => t.id === toolKey)
}

/** Every standard the guide relies on: its own "why it matters" codes, then each rule's sources. */
export function guideSourceCodes(guide: ToolGuide): string[] {
  const codes = [
    ...guide.whyItMatters.standards.map(s => s.code),
    ...toolRules(guide.toolKey).flatMap(r => r.sources),
    ...registryStandards(guide.toolKey),
  ]
  return Array.from(new Set(codes))
}

/** Anchors used by the guide page and by links from the tool page. */
export const GUIDE_SECTIONS = [
  { id: 'what-it-does', title: 'What it does' },
  { id: 'why-it-matters', title: 'Why it matters in an audit' },
  { id: 'what-you-need', title: 'What you need' },
  { id: 'checks', title: 'What it checks' },
  { id: 'reading-results', title: 'How to read the results' },
  { id: 'next-steps', title: 'What to do next' },
  { id: 'limits', title: 'What it does not do' },
  { id: 'sources', title: 'Sources' },
] as const
