import { MarketingNav, MarketingFooter } from '@/components/marketing'
import '@/components/marketing/stage/stage.css'

/**
 * Marketing Route Group Layout — shared nav + footer for all public pages.
 *
 * Wraps: homepage, about, approach, contact, pricing, privacy, terms, trust.
 * Route groups are URL-transparent — paths remain /about, /pricing, etc.
 *
 * Sprint 703: the outer wrapper carries `.marketing-type`, which sets
 * `font-variant-numeric: oldstyle-nums proportional-nums` as the default
 * for marketing prose. Tables, `.font-mono` surfaces, and anything with a
 * `.tabular` / Tailwind `tabular-nums` class override back to tabular
 * lining figures — those overrides live in `globals.css`.
 *
 * Sprint 950 (Product Stage): the wrapper also carries `.ps`, the root of the
 * stage styles (`components/marketing/stage/stage.css`) — the #161616 stage,
 * the type scale and the `ps-` classes every marketing page uses.
 *
 * Marketing Route Group
 */
export default function MarketingLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <div className="marketing-type ps">
      <MarketingNav />
      {children}
      <MarketingFooter />
    </div>
  )
}
