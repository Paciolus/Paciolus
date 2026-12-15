import Image from 'next/image'
import Link from 'next/link'
import { SITE_FOOTER_DISCLAIMER } from '@/content/disclaimers'
import { DOCUMENTATION_STATEMENT, RESPONSIBILITY_STATEMENT, STORAGE_DETAIL_HREF, STORAGE_DETAIL_LABEL, UPLOAD_HANDLING } from '@/content/storage-statement'

/**
 * MarketingFooter — Sprint 950 (Product Stage), from the Sprint 338 footer.
 *
 * Four columns (brand · Solutions · Company · Legal), then a base row with the
 * Pacioli colophon, the copyright and the legal disclaimer in small print.
 *
 * Sprint 950: the long storage paragraph is one line — the approved upload
 * sentence (`UPLOAD_HANDLING`) and the "See exactly what we keep" link. The
 * full statement lives on the pages it links to.
 */

interface FooterLink {
  label: string
  href: string
}

const SOLUTIONS_LINKS: FooterLink[] = [
  { label: 'Platform Demo', href: '/demo' },
  { label: 'Pricing', href: '/pricing' },
]

const COMPANY_LINKS: FooterLink[] = [
  { label: 'About', href: '/about' },
  { label: 'Our Approach', href: '/approach' },
  { label: 'Trust & Security', href: '/trust' },
  { label: 'Sources & Methodology', href: '/sources' },
  { label: 'Contact', href: '/contact' },
]

const LEGAL_LINKS: FooterLink[] = [
  { label: 'Privacy Policy', href: '/privacy' },
  { label: 'Terms of Service', href: '/terms' },
  { label: 'Security Policy', href: '/security' },
  { label: 'Data Handling', href: '/data-handling' },
  { label: 'Subprocessors', href: '/subprocessors' },
]

function FooterLinkList({ title, links }: { title: string; links: FooterLink[] }) {
  return (
    <div>
      <h2>{title}</h2>
      <ul>
        {links.map((link) => (
          <li key={link.href}>
            <Link href={link.href}>{link.label}</Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function MarketingFooter() {
  return (
    <footer className="ps-footer font-sans">
      <div className="ps-wrap">
        <div className="ps-footer-cols">
          <div>
            <Link href="/" className="ps-brand">
              <Image src="/PaciolusLogo_DarkBG.png" alt="Paciolus" width={370} height={510} className="object-contain" />
              <span className="font-serif" aria-hidden="true">
                Paciolus
              </span>
            </Link>
            <p className="ps-footer-tagline">Trial balance and ledger testing for audit teams. Eighteen tools.</p>
            <p className="ps-footer-memline">
              <span className="ps-dot" aria-hidden="true" />
              {UPLOAD_HANDLING} <Link href={STORAGE_DETAIL_HREF}>{STORAGE_DETAIL_LABEL}</Link>
            </p>
            <div className="ps-footer-ctas">
              <Link href="/register" className="ps-btn ps-btn-primary ps-btn-sm">
                Start free
              </Link>
              <Link href="/login" className="ps-btn ps-btn-ghost ps-btn-sm">
                Sign In
              </Link>
            </div>
          </div>
          <FooterLinkList title="Solutions" links={SOLUTIONS_LINKS} />
          <FooterLinkList title="Company" links={COMPANY_LINKS} />
          <FooterLinkList title="Legal" links={LEGAL_LINKS} />
        </div>

        <div className="ps-footer-base">
          <p className="ps-footer-latin">
            &ldquo;Particularis de Computis et Scripturis&rdquo;
            <span>On Accounts &amp; Records · Luca Pacioli · 1494</span>
          </p>
          <p className="ps-footer-copy">&copy; {new Date().getFullYear()} Paciolus LLC</p>
          <div className="ps-footer-legal">
            <p>{SITE_FOOTER_DISCLAIMER}</p>
            <p>
              {RESPONSIBILITY_STATEMENT} {DOCUMENTATION_STATEMENT}
            </p>
          </div>
        </div>
      </div>
    </footer>
  )
}
