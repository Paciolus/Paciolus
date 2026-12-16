import type { ReactNode } from 'react'

/**
 * PageMasthead — Sprint 962 (E2 "Annual Report" look).
 *
 * Eyebrow · serif 900 page title · actions on the right (they wrap under the
 * title on a phone). Optional `children` render under the title, for a short
 * description line.
 */

interface PageMastheadProps {
  title: ReactNode
  eyebrow?: ReactNode
  actions?: ReactNode
  children?: ReactNode
  /** Smaller title for long tool names (40px vs 44px at desktop). */
  compact?: boolean
  titleId?: string
  className?: string
  'data-testid'?: string
}

export function PageMasthead({
  title,
  eyebrow,
  actions,
  children,
  compact = false,
  titleId,
  className = '',
  'data-testid': testId,
}: PageMastheadProps) {
  const titleSize = compact ? 'text-3xl sm:text-[40px]' : 'text-[32px] sm:text-[44px]'
  return (
    <header
      className={`page-masthead flex flex-col md:flex-row md:items-end justify-between gap-x-6 gap-y-4 ${className}`}
      data-testid={testId}
    >
      <div className="min-w-0 md:flex-1">
        {eyebrow && <p className="eyebrow mb-2 mt-0 tracking-[0.16em]">{eyebrow}</p>}
        <h1
          id={titleId}
          className={`m-0 font-serif font-black ${titleSize} leading-tight tracking-[-0.01em] text-obsidian-800`}
        >
          {title}
        </h1>
        {children && <div className="mt-2 text-sm font-sans text-content-secondary">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 md:shrink-0 md:justify-end">{actions}</div>}
    </header>
  )
}

export default PageMasthead
