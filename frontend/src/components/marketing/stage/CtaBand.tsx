import Link from 'next/link'

interface CtaLink {
  label: string
  href: string
}

/**
 * CtaBand — Sprint 950 (Product Stage).
 *
 * The closing call to action: a rounded panel with a sage glow rising from the
 * bottom, a dot grid, a serif headline and two buttons.
 */
export function CtaBand({
  eyebrow,
  title,
  primary = { label: 'Start free', href: '/register' },
  secondary,
  fine = 'Free plan, no card. Solo: 7-day trial.',
  className = '',
}: {
  eyebrow?: string
  title: string
  primary?: CtaLink
  secondary?: CtaLink
  /** Small print under the buttons; `null` for none. */
  fine?: string | null
  className?: string
}) {
  return (
    <section className={`ps-section ${className}`.trim()} style={{ paddingTop: 0 }}>
      <div className="ps-wrap">
        <div className="ps-cta-band">
          <div className="ps-hero-grid" aria-hidden="true" />
          {eyebrow && <span className="ps-eyebrow ps-plain">{eyebrow}</span>}
          <h2 className="font-serif">{title}</h2>
          <div className="ps-btn-row ps-center" style={{ marginTop: 40 }}>
            <Link href={primary.href} className="ps-btn ps-btn-primary ps-btn-lg">
              {primary.label}
            </Link>
            {secondary && (
              <Link href={secondary.href} className="ps-btn ps-btn-ghost ps-btn-lg">
                {secondary.label}
              </Link>
            )}
          </div>
          {fine && (
            <p className="ps-small" style={{ marginTop: 18 }}>
              {fine}
            </p>
          )}
        </div>
      </div>
    </section>
  )
}
