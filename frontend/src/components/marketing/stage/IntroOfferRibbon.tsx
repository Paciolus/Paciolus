import Link from 'next/link'
import { getPromoCopy } from '@/domain/pricing'

/**
 * IntroOfferRibbon — Sprint 950 (Product Stage).
 *
 * The introductory offer as a slim pill linking to /pricing. The wording comes
 * from `getPromoCopy` (the pricing page's own source), so it cannot drift; the
 * promo code is set in mono.
 */
export function IntroOfferRibbon({ className = '' }: { className?: string }) {
  const { body } = getPromoCopy('monthly')
  const code = body.match(/\b[A-Z]+\d+\b/)?.[0]
  const [before, after] = code ? body.split(code) : [body, '']

  return (
    <Link href="/pricing" className={`ps-pill ${className}`.trim()}>
      <span className="ps-tag">Intro offer</span>
      <span>
        {before}
        {code && <code>{code}</code>}
        {after}
      </span>
      <span className="ps-arr" aria-hidden="true">
        →
      </span>
    </Link>
  )
}
