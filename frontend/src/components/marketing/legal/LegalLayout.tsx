import type { ReactNode } from 'react'
import Link from 'next/link'
import { DotGridHero } from '@/components/marketing/stage'
import { LegalToc, type LegalTocItem } from './LegalToc'
import './legal.css'

/**
 * LegalLayout — Sprint 954 (Product Stage). One layout for Privacy, Terms,
 * Security Policy, Data Handling and Subprocessors.
 *
 * The layout adds chrome only — crumbs, the section count, the contents list and
 * links to the other documents. Everything else it shows is the document's own
 * text, passed in by the page:
 *   - `meta`: the document's own date / version line(s), verbatim. Pass nothing if
 *     the document states none — the layout never makes one up (the Privacy Policy
 *     states only an effective date, so it shows no version).
 *   - `brief`: lines quoted from the document (never paraphrased). Omit it when the
 *     document has no summary lines.
 *   - `toc`: the document's real section headings and their element ids.
 *
 * The page renders the `<main id="main-content" className="ps-legal">` around it
 * (MarketingNav.test checks every marketing page declares the skip-link target).
 */

export const LEGAL_DOCUMENTS = [
  { href: '/privacy', label: 'Privacy Policy' },
  { href: '/terms', label: 'Terms of Service' },
  { href: '/security', label: 'Security Policy' },
  { href: '/data-handling', label: 'Data Handling' },
  { href: '/subprocessors', label: 'Subprocessors' },
] as const

export type LegalHref = (typeof LEGAL_DOCUMENTS)[number]['href']

export interface LegalBrief {
  /** Box label. "In brief" unless the document has its own heading for it. */
  label: string
  /** Set when the label is the document's own heading: rendered as an h2 with this id. */
  headingId?: string
  /** Quoted lines. One line renders as a paragraph, several as a list. */
  items: ReactNode[]
}

export function LegalLayout({
  href,
  title,
  meta = [],
  brief,
  preamble,
  toc,
  children,
}: {
  href: LegalHref
  title: ReactNode
  meta?: ReactNode[]
  brief?: LegalBrief
  preamble?: ReactNode
  toc: LegalTocItem[]
  children: ReactNode
}) {
  const crumb = LEGAL_DOCUMENTS.find(d => d.href === href)?.label
  const others = LEGAL_DOCUMENTS.filter(d => d.href !== href)
  return (
    <>
      <DotGridHero className="ps-legal-hero" glow={{ width: 900, height: 420, top: 160 }} lines={false}>
        <div className="ps-wrap">
          <p className="ps-legal-crumbs" aria-hidden="true">LEGAL <b>/</b> {crumb?.toUpperCase()}</p>
          <h1 className="ps-display-m ps-grad-text ps-legal-title">{title}</h1>
          <div className="ps-legal-meta">
            {meta.map((item, i) => (
              <span key={i} className="ps-legal-meta-group">
                {i > 0 && <span className="ps-legal-meta-sep"> · </span>}
                <span className="ps-legal-meta-item">{item}</span>
              </span>
            ))}
            <span className="ps-legal-meta-item ps-legal-meta-count"><b>SECTIONS</b>{toc.length}</span>
          </div>
        </div>
      </DotGridHero>

      <div className="ps-wrap">
        <div className="ps-legal-grid-main">
          <aside className="ps-legal-aside">
            <LegalToc items={toc} />
            <nav aria-label="Other legal documents" className="ps-legal-others">
              <p className="ps-legal-label">OTHER DOCUMENTS</p>
              <ul>
                {others.map(d => <li key={d.href}><Link href={d.href}>{d.label}</Link></li>)}
              </ul>
            </nav>
          </aside>

          <article className="ps-legal-doc">
            {preamble && <div className="ps-legal-prose ps-legal-preamble">{preamble}</div>}
            {brief && (
              <section className="ps-card ps-legal-brief" aria-label={brief.headingId ? undefined : brief.label} aria-labelledby={brief.headingId}>
                {brief.headingId
                  ? <h2 id={brief.headingId} className="ps-legal-label ps-legal-brief-label">{brief.label}</h2>
                  : <p className="ps-legal-label ps-legal-brief-label">{brief.label.toUpperCase()}</p>}
                {brief.items.length === 1
                  ? <p className="ps-legal-brief-text" data-legal-brief-item>{brief.items[0]}</p>
                  : (
                    <ul className="ps-ticks ps-legal-brief-list">
                      {brief.items.map((item, i) => <li key={i} data-legal-brief-item>{item}</li>)}
                    </ul>
                  )}
              </section>
            )}
            <div className="ps-legal-prose">{children}</div>
          </article>
        </div>
      </div>
    </>
  )
}
