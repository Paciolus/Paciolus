import type { ReactNode } from 'react'
import Link from 'next/link'
import { INDEPENDENCE_NOTE, TAX_TOOL_DISCLAIMER, TOOL_RESULTS_DISCLAIMER } from '@/content/disclaimers'
import { SOURCE_DATE_BODIES, type SourceTool } from '@/content/source-dates.generated'

interface DisclaimerBoxProps {
  children?: ReactNode
  className?: string
  /** Sprint 843: add the standard tax-tool disclaimer (1099, W-2, book-to-tax, MACRS, loans). */
  tax?: boolean
  /** Sprint 843: add the independence note (tools that prepare entries or statements). */
  independence?: boolean
  /**
   * Sprint 975: show the "Sources and dates" line for this tool, read from the source register
   * (backend/source_currency.py via content/source-dates.generated.ts). `'conventions'` for a page
   * that applies Paciolus conventions only. Left out on W-2 and 1099, which carry their own
   * tax-figure banner and Sources panel.
   */
  sourcesFor?: SourceTool | 'conventions'
}

/** The "Sources and dates" line (wording CEO-approved 2026-12-17). */
export function SourcesAndDatesLine({ tool }: { tool: SourceTool | 'conventions' }) {
  const body = tool === 'conventions' ? null : SOURCE_DATE_BODIES[tool]
  const sources = (
    <Link href="/sources" className="text-sage-700 underline underline-offset-2 hover:text-obsidian-800">
      Sources
    </Link>
  )
  return (
    <p className="font-sans text-xs text-content-secondary leading-relaxed" data-testid="sources-and-dates">
      {body ? (
        <>
          Sources and dates: {body}. Figures and standards can change; each one is listed on {sources}.
        </>
      ) : (
        <>Sources and dates: this tool applies Paciolus conventions only, listed on {sources}.</>
      )}
    </p>
  )
}

/**
 * DisclaimerBox — Styled disclaimer wrapper with "Disclaimer:" bold prefix.
 *
 * Each tool page passes its own ISA/PCAOB-specific text as children.
 *
 * Sprint 239: Extracted from 11 duplicated inline blocks.
 * Sprint 843: every tool page now also carries the standard results
 * disclaimer above its own text (one source: `content/disclaimers.ts`).
 */
export function DisclaimerBox({
  children,
  className = 'mt-8',
  tax = false,
  independence = false,
  sourcesFor,
}: DisclaimerBoxProps) {
  return (
    <div className={`border-t border-obsidian-800 pt-3 space-y-2 ${className}`}>
      <p className="font-sans text-xs text-content-secondary leading-relaxed">{TOOL_RESULTS_DISCLAIMER}</p>
      {tax && <p className="font-sans text-xs text-content-secondary leading-relaxed">{TAX_TOOL_DISCLAIMER}</p>}
      {independence && !tax && (
        <p className="font-sans text-xs text-content-secondary leading-relaxed">{INDEPENDENCE_NOTE}</p>
      )}
      {sourcesFor && <SourcesAndDatesLine tool={sourcesFor} />}
      {children && (
        <p className="font-sans text-xs text-content-tertiary leading-relaxed">
          <span className="text-content-secondary font-medium">Disclaimer:</span>{' '}
          {children}
        </p>
      )}
    </div>
  )
}
