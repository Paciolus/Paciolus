import { METHODOLOGY_SOURCES, type MethodologyRule } from '@/content/methodology-sources'
import { TOOL_CATALOG } from '@/content/tool-catalog.generated'
import { TOOL_IO } from '@/content/tool-io'
import { JOURNAL_ENTRY_TESTING_GUIDE } from './journal-entry-testing'
import type { ToolGuide } from './types'

export type { ToolGuide, GuideBand, GuideReadingSection, GuideStandard, BandTone } from './types'

/** Every written guide. Sprints 957–959 add the remaining tools. */
export const TOOL_GUIDES: readonly ToolGuide[] = [
  JOURNAL_ENTRY_TESTING_GUIDE,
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
