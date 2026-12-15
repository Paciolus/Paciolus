import type { ReactNode } from 'react'

/**
 * StageSection — Sprint 950 (Product Stage).
 *
 * A page section with the standard head: mono eyebrow, serif title and an
 * optional lede. `aside` sits to the right of the head (e.g. a "See the
 * tools" link). Headings are `h2` so each page keeps one `h1`.
 */
export function StageSection({
  id,
  eyebrow,
  title,
  lede,
  aside,
  center = false,
  alt = false,
  bordered = false,
  tight = false,
  wrap = 'default',
  className = '',
  headClassName = '',
  children,
}: {
  id?: string
  eyebrow?: string
  title?: ReactNode
  lede?: ReactNode
  aside?: ReactNode
  center?: boolean
  /** Slightly raised band (gradient from #1b1b1b). */
  alt?: boolean
  bordered?: boolean
  tight?: boolean
  wrap?: 'default' | 'narrow' | 'wide'
  className?: string
  headClassName?: string
  children?: ReactNode
}) {
  const wrapClass = wrap === 'narrow' ? 'ps-wrap-narrow' : wrap === 'wide' ? 'ps-wrap-wide' : 'ps-wrap'
  const sectionClass = ['ps-section', alt && 'ps-alt', bordered && 'ps-bordered', tight && 'ps-tight', className]
    .filter(Boolean)
    .join(' ')
  const hasHead = Boolean(eyebrow || title || lede)

  const head = hasHead && (
    <div className={`ps-section-head${center ? ' ps-center' : ''} ${aside ? '' : headClassName}`.trim()} style={aside ? { marginBottom: 0 } : undefined}>
      {eyebrow && <span className="ps-eyebrow">{eyebrow}</span>}
      {title && (
        <h2 className="ps-h2 font-serif" style={eyebrow ? undefined : { marginTop: 0 }}>
          {title}
        </h2>
      )}
      {lede && <p className="ps-body-l">{lede}</p>}
    </div>
  )

  return (
    <section id={id} className={sectionClass}>
      <div className={wrapClass}>
        {aside ? (
          <div className={`flex flex-col gap-6 md:flex-row md:items-end md:justify-between mb-14 ${headClassName}`.trim()}>
            {head}
            <div className="shrink-0">{aside}</div>
          </div>
        ) : (
          head
        )}
        {children}
      </div>
    </section>
  )
}
