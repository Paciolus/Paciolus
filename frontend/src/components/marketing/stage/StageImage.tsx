import type { CSSProperties } from 'react'
import { imageSrc, type MarketingImage } from '@/content/marketing-images'

/**
 * A product screenshot as WebP with a PNG fallback (Sprint 950).
 *
 * Plain `<picture>` rather than `next/image`: the frames crop the image with
 * CSS (absolute position + percentage width), which the optimiser's fixed
 * sizes would fight. Width and height are always set so nothing shifts.
 */
export function StageImage({
  image,
  alt,
  priority = false,
  style,
  className,
}: {
  image: MarketingImage
  /** Overrides `image.alt`; pass '' for a decorative repeat of a screen already described nearby. */
  alt?: string
  priority?: boolean
  style?: CSSProperties
  className?: string
}) {
  return (
    <picture>
      <source srcSet={imageSrc(image, 'webp')} type="image/webp" />
      <img
        src={imageSrc(image, 'png')}
        alt={alt ?? image.alt}
        width={image.width}
        height={image.height}
        loading={priority ? 'eager' : 'lazy'}
        fetchPriority={priority ? 'high' : undefined}
        decoding="async"
        style={style}
        className={className}
      />
    </picture>
  )
}
