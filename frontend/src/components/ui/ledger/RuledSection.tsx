import { useId, type ReactNode } from 'react'

/**
 * RuledSection — Sprint 962 (E2 "Annual Report" look).
 *
 * The boxless replacement for a card on the light app pages: a serif heading
 * sitting on a 4px obsidian rule, an optional right-side action (usually a
 * sage-700 text link), then the content. `.theme-card` stays for pop-ups,
 * menus and drawers; page sections use this.
 */

interface RuledSectionProps {
  title: ReactNode
  children: ReactNode
  /** Right side of the heading row, e.g. a "View history" link. */
  action?: ReactNode
  /** Heading element. Default h2. */
  as?: 'h2' | 'h3'
  /** Smaller heading + 1px rule, for a section nested inside another. */
  minor?: boolean
  id?: string
  className?: string
  'data-testid'?: string
}

export function RuledSection({
  title,
  children,
  action,
  as: Heading = 'h2',
  minor = false,
  id,
  className = '',
  'data-testid': testId,
}: RuledSectionProps) {
  const autoId = useId()
  const headingId = `${id ?? autoId}-heading`
  const rule = minor ? 'border-b border-obsidian-800 pb-2' : 'border-b-4 border-obsidian-800 pb-2.5'
  const size = minor ? 'text-base' : 'text-xl'

  return (
    <section id={id} aria-labelledby={headingId} className={className} data-testid={testId}>
      <div className={`ruled-section-head flex items-baseline justify-between gap-4 ${rule}`}>
        <Heading id={headingId} className={`m-0 font-serif font-bold ${size} text-obsidian-800`}>
          {title}
        </Heading>
        {action && <div className="shrink-0 text-sm font-sans">{action}</div>}
      </div>
      {children}
    </section>
  )
}

export default RuledSection
