import type { CSSProperties, ReactNode } from 'react'
import { StageImage } from './StageImage'
import type { MarketingImage } from '@/content/marketing-images'

/**
 * FloatingCard — Sprint 950 (Product Stage).
 *
 * A real piece of the product (a flagged-account card) floating in front of a
 * frame. The caller positions it with `className`/`style`; on its own it is a
 * white card with a deep shadow and a faint sage glow.
 */
export function FloatingCard({
  image,
  alt,
  className = '',
  style,
}: {
  image: MarketingImage
  alt?: string
  className?: string
  style?: CSSProperties
}) {
  return (
    <div className={`ps-float ${className}`.trim()} style={style}>
      <StageImage image={image} alt={alt} />
    </div>
  )
}

/** A small mono label pinned beside a floating card, e.g. "Sample data". */
export function Callout({ children, className = '', style }: { children: ReactNode; className?: string; style?: CSSProperties }) {
  return (
    <span className={`ps-callout ${className}`.trim()} style={style}>
      <span className="ps-dot" aria-hidden="true" />
      {children}
    </span>
  )
}
