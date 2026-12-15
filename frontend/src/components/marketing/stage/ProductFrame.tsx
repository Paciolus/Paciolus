import type { CSSProperties } from 'react'
import { StageImage } from './StageImage'
import type { MarketingImage } from '@/content/marketing-images'

/**
 * A CSS crop of a screenshot, given in the pixels of a reference layout:
 * the visible area is `view[0]` × `view[1]`, the image is drawn `img` pixels
 * wide with its top-left corner at `at`. The component turns that into
 * percentages, so the crop keeps its shape at every width.
 */
export interface Crop {
  view: readonly [number, number]
  img: number
  at: readonly [number, number]
}

/** CSS custom properties consumed by `.ps-shot` / `.ps-paper` in stage.css. */
export function cropVars(crop: Crop, mobile?: Crop): CSSProperties {
  const [vw, vh] = crop.view
  const vars: Record<string, string> = {
    '--ps-aspect': `${vw} / ${vh}`,
    '--ps-w': `${(crop.img / vw) * 100}%`,
    '--ps-x': `${(crop.at[0] / vw) * 100}%`,
    '--ps-y': `${(crop.at[1] / vh) * 100}%`,
  }
  if (mobile) {
    const [mw, mh] = mobile.view
    vars['--ps-aspect-m'] = `${mw} / ${mh}`
    vars['--ps-w-m'] = `${(mobile.img / mw) * 100}%`
    vars['--ps-x-m'] = `${(mobile.at[0] / mw) * 100}%`
    vars['--ps-y-m'] = `${(mobile.at[1] / mh) * 100}%`
  }
  return vars as CSSProperties
}

/**
 * ProductFrame — Sprint 950 (Product Stage).
 *
 * A real product screen in thin browser chrome: three dots, a mono label pill,
 * a sage glow and a deep shadow (stage.css `.ps-frame`). The screenshot is
 * cropped in CSS, never edited.
 */
export function ProductFrame({
  image,
  label,
  crop,
  mobileCrop,
  alt,
  tilt = false,
  fade = false,
  priority = false,
  className = '',
  style,
}: {
  image: MarketingImage
  /** Shown in the bar's pill — a URL or a screen name. */
  label: string
  crop: Crop
  mobileCrop?: Crop
  alt?: string
  /** Perspective tilt (home hero). Flattened on phones. */
  tilt?: boolean
  /** Fade the bottom of the frame into the stage. */
  fade?: boolean
  priority?: boolean
  className?: string
  style?: CSSProperties
}) {
  return (
    <figure
      className={`ps-frame${tilt ? ' ps-tilt' : ''}${fade ? ' ps-fade' : ''} ${className}`.trim()}
      style={style}
    >
      <div className="ps-frame-bar" aria-hidden="true">
        <i />
        <i />
        <i />
        <span className="ps-frame-url">{label}</span>
      </div>
      <div className="ps-shot" style={cropVars(crop, mobileCrop)}>
        <StageImage image={image} alt={alt} priority={priority} />
      </div>
    </figure>
  )
}

/**
 * A memo or PDF page lying on the stage (no browser chrome), cropped the
 * same way. Positioned by the caller.
 */
export function PaperPage({
  image,
  crop,
  alt,
  className = '',
  style,
}: {
  image: MarketingImage
  crop: Crop
  alt?: string
  className?: string
  style?: CSSProperties
}) {
  return (
    <div className={`ps-paper ${className}`.trim()} style={{ ...cropVars(crop), aspectRatio: `${crop.view[0]} / ${crop.view[1]}`, ...style }}>
      <StageImage image={image} alt={alt} />
    </div>
  )
}
