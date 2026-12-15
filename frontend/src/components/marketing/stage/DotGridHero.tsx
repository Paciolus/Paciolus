import type { CSSProperties, ReactNode } from 'react'

/**
 * DotGridHero — Sprint 950 (Product Stage).
 *
 * The hero backdrop every marketing page opens with: a masked dot grid, faint
 * ruled lines and a soft sage glow, all decorative. Content goes on top.
 */
export function DotGridHero({
  children,
  className = '',
  glow = { width: 1100, height: 700, top: 420 },
  lines = true,
  style,
}: {
  children: ReactNode
  className?: string
  /** Size and vertical position of the sage glow in px; `false` for none. */
  glow?: { width: number; height: number; top: number } | false
  lines?: boolean
  style?: CSSProperties
}) {
  return (
    <section className={`ps-hero ${className}`.trim()} style={style}>
      <div className="ps-hero-grid" aria-hidden="true" />
      {lines && <div className="ps-hero-lines" aria-hidden="true" />}
      {glow && (
        <div
          className="ps-glow"
          aria-hidden="true"
          style={{ width: glow.width, maxWidth: '140%', height: glow.height, left: '50%', top: glow.top, transform: 'translateX(-50%)' }}
        />
      )}
      {children}
    </section>
  )
}
