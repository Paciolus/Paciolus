/**
 * Sprint 952 — Trust Center in the Product Stage look.
 *
 * All 18 controls in 5 domains with their references, the certification
 * honesty statement, the vendor facts, the 3 direct answers, the incident
 * lines unchanged, the 7 documents, and the `#transparency` anchor that
 * "See exactly what we keep" (footer, home, upload notices) links to.
 */
import React from 'react'
import TrustAndSecurity from '@/app/(marketing)/trust/page'
import { STORAGE_DETAIL_HREF, UPLOAD_HANDLING } from '@/content/storage-statement'
import { controlCategories, incidentStatements, securityControls, trustFaq, vendorFacts } from '@/content/trust'
import { render, screen, within } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

describe('Trust page (Sprint 952)', () => {
  it('has one h1', () => {
    render(<TrustAndSecurity />)
    const h1s = screen.getAllByRole('heading', { level: 1 })
    expect(h1s).toHaveLength(1)
    expect(h1s[0]).toHaveTextContent('Trust Center')
  })

  it('shows all 18 controls in 5 domains, each with its reference', () => {
    const { container } = render(<TrustAndSecurity />)
    expect(securityControls).toHaveLength(18)
    expect(controlCategories).toHaveLength(5)
    const inventory = container.querySelector('#controls') as HTMLElement
    for (const cat of controlCategories) {
      expect(within(inventory).getByRole('heading', { level: 3, name: cat.label })).toBeInTheDocument()
    }
    const controls = inventory.querySelectorAll('.ps-trust-ctl')
    expect(controls).toHaveLength(18)
    for (const control of securityControls) {
      const row = within(inventory).getByRole('heading', { level: 4, name: control.name }).closest('li') as HTMLElement
      expect(row).toHaveTextContent(control.description)
      if (control.standard !== '—') expect(within(row).getByText(control.standard)).toBeInTheDocument()
    }
    expect(inventory).toHaveTextContent('18 controls across 5 domains')
  })

  it('states the certifications it does not hold, prominently', () => {
    const { container } = render(<TrustAndSecurity />)
    const claim = container.querySelector('#certifications') as HTMLElement
    expect(within(claim).getByRole('heading', { level: 2 })).toHaveTextContent('What we do and don’t claim')
    expect(
      within(claim).getByText('Paciolus holds no SOC 1, SOC 2, ISO 27001 or other third-party certification, and does not claim one.')
    ).toHaveClass('ps-trust-claim-big')
    expect(within(claim).getByRole('link', { name: /Request the DPA/ })).toHaveAttribute('href', '/contact?inquiry_type=organization')
  })

  it('lists every vendor-review fact', () => {
    const { container } = render(<TrustAndSecurity />)
    const facts = container.querySelector('#vendor-review') as HTMLElement
    for (const fact of vendorFacts) {
      expect(within(facts).getByText(fact.term)).toBeInTheDocument()
      expect(within(facts).getByText(fact.term).nextElementSibling).toHaveTextContent(fact.detail)
    }
  })

  it('answers the 3 direct questions with the full answer text', () => {
    const { container } = render(<TrustAndSecurity />)
    const qa = container.querySelector('#questions') as HTMLElement
    expect(trustFaq).toHaveLength(3)
    for (const item of trustFaq) {
      const dt = within(qa).getByText(item.question)
      expect((dt.nextElementSibling?.textContent ?? '').replace(/^No\./, 'No. ')).toBe(item.answer)
    }
  })

  it('keeps the incident lines word for word', () => {
    render(<TrustAndSecurity />)
    expect(incidentStatements).toContain('Incidents are handled by the founder as soon as they are seen; there is no 24/7 on-call.')
    for (const line of incidentStatements) expect(screen.getByText(line)).toBeInTheDocument()
  })

  it('links the 7 documents', () => {
    const { container } = render(<TrustAndSecurity />)
    const docs = container.querySelector('#artifacts') as HTMLElement
    const links = within(docs).getAllByRole('link')
    expect(links).toHaveLength(7)
    expect(links.map(a => a.getAttribute('href'))).toEqual([
      '/security',
      '/data-handling',
      '/subprocessors',
      '/privacy',
      '/terms',
      '/approach',
      '/contact?inquiry_type=organization',
    ])
  })

  it('keeps the #transparency anchor as a short data card that points to /approach', () => {
    const { container } = render(<TrustAndSecurity />)
    expect(STORAGE_DETAIL_HREF).toBe('/trust#transparency')
    const card = container.querySelector('#transparency') as HTMLElement
    expect(card).not.toBeNull()
    expect(within(card).getByRole('heading', { level: 2 })).toHaveTextContent(UPLOAD_HANDLING)
    expect(within(card).getByRole('link', { name: /See exactly what we keep/ })).toHaveAttribute('href', '/approach')
    expect(screen.getByRole('link', { name: 'Your data' })).toHaveAttribute('href', '#transparency')
    // The full lists live on /approach, not here.
    expect(card.querySelectorAll('li')).toHaveLength(0)
  })

  it('states the in-memory sentence once', () => {
    const { container } = render(<TrustAndSecurity />)
    expect((container.textContent ?? '').split(UPLOAD_HANDLING)).toHaveLength(2)
  })
})
