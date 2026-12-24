/**
 * Sprint 953 (Product Stage): Pricing, Contact and Demo.
 *
 * - Pricing: the monthly/annual switch is an accessible radiogroup and swaps
 *   every plan price, the subtitle and the intro offer from the single source
 *   (`@/domain/pricing`); the Free line reads the plan file; the FAQ is
 *   disclosures with verbatim answers; the wizard and seat calculators are gone.
 * - Contact: two columns; the reply time is stated once; the form is unchanged.
 * - Demo: the three-step tour on sample data, the free-trial block, and the
 *   tool suite with counts derived from the tool ledger.
 */
import React from 'react'
import ContactPage from '@/app/(marketing)/contact/page'
import DemoPage from '@/app/(marketing)/demo/page'
import PricingPage from '@/app/(marketing)/pricing/page'
import { STORAGE_STATEMENT } from '@/content/storage-statement'
import { BETA_TOOL_LABEL, CANONICAL_TOOL_COUNT, TOOL_LEDGER } from '@/content/tool-ledger'
import {
  clientsLimit,
  faqItems,
  formatPrice,
  getPromoCopy,
  SALES_CONTACT_HREF,
  tiers,
  uploadsPerMonth,
} from '@/domain/pricing'
import { fireEvent, render, screen, within } from '@/test-utils'

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  )
})
jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))
jest.mock('@/utils/apiClient', () => ({ apiPost: jest.fn() }))
jest.mock('next/navigation', () => ({ useSearchParams: () => new URLSearchParams() }))

describe('Pricing page (Sprint 953)', () => {
  it('the switch is a radiogroup with Monthly selected by default', () => {
    render(<PricingPage />)
    const group = screen.getByRole('radiogroup', { name: 'Billing interval' })
    expect(within(group).getByRole('radio', { name: 'Monthly' })).toHaveAttribute('aria-checked', 'true')
    expect(within(group).getByRole('radio', { name: 'Annual' })).toHaveAttribute('aria-checked', 'false')
  })

  it('switching to annual shows every plan price, subtitle and the annual offer from the single source', () => {
    render(<PricingPage />)
    for (const tier of tiers) expect(screen.getByText(formatPrice(tier, 'monthly'))).toBeInTheDocument()
    expect(getPromoCopy('monthly').body).toContain('MONTHLY20')
    expect(screen.getByText('MONTHLY20')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('radio', { name: 'Annual' }))
    expect(screen.getByRole('radio', { name: 'Annual' })).toHaveAttribute('aria-checked', 'true')
    for (const tier of tiers) {
      expect(screen.getByText(formatPrice(tier, 'annual'))).toBeInTheDocument()
      expect(screen.getByText(tier.priceSubtitle('annual'))).toBeInTheDocument()
    }
    expect(getPromoCopy('annual').body).toContain('ANNUAL10')
    expect(screen.getByText('ANNUAL10')).toBeInTheDocument()
    expect(screen.queryByText('MONTHLY20')).not.toBeInTheDocument()
  })

  it('arrow keys move the switch (radio group pattern)', () => {
    render(<PricingPage />)
    fireEvent.keyDown(screen.getByRole('radio', { name: 'Monthly' }), { key: 'ArrowRight' })
    expect(screen.getByRole('radio', { name: 'Annual' })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByText(formatPrice(tiers[0]!, 'annual'))).toBeInTheDocument()
  })

  it('plan CTAs keep their hrefs on both intervals', () => {
    render(<PricingPage />)
    fireEvent.click(screen.getByRole('radio', { name: 'Annual' }))
    expect(screen.getByRole('link', { name: 'Start Free Trial' })).toHaveAttribute('href', '/register?plan=solo&interval=annual')
    screen.getAllByRole('link', { name: 'Contact us' }).forEach(l => expect(l).toHaveAttribute('href', SALES_CONTACT_HREF))
  })

  it('the Free line reads the plan file', () => {
    const { container } = render(<PricingPage />)
    const free = container.querySelector('.ps-pricing-free')!
    expect(free.textContent).toContain(`${uploadsPerMonth('free')} uploads a month`)
    expect(free.textContent).toContain(`${clientsLimit('free')} clients`)
    expect(within(free as HTMLElement).getByRole('link', { name: 'Start free' })).toHaveAttribute('href', '/register')
  })

  it('FAQ: every question is a disclosure with its verbatim answer, in two columns', () => {
    const { container } = render(<PricingPage />)
    const details = container.querySelectorAll('.ps-pricing-faq details')
    expect(details).toHaveLength(faqItems.length)
    faqItems.forEach((item, i) => {
      expect(details[i]!.querySelector('summary')!.textContent).toBe(item.question)
      expect(details[i]!.querySelector('p')!.textContent).toBe(item.answer)
    })
    expect(container.querySelectorAll('.ps-pricing-faq > div')).toHaveLength(2)
  })

  // Pre-launch order 26 (16A): the app has no scheduled downgrade, so the answer must
  // not promise one; cancellation is the way to Free, and the Free limits come from the plan file.
  it('the downgrade answer names cancellation as the way to Free and promises no end-of-period plan change', () => {
    const item = faqItems.find(f => f.question === 'Can I downgrade my plan?')!
    expect(item.answer).not.toMatch(/end of the billing period/i)
    expect(item.answer).not.toMatch(/transitions to the lower tier/i)
    expect(item.answer).toMatch(/To move from Solo to Free, cancel in Settings → Billing/)
    expect(item.answer).toMatch(/undo the cancellation/)
    expect(item.answer).toContain(`up to ${uploadsPerMonth('free')} uploads a month`)
    expect(item.answer).toContain(`beyond ${clientsLimit('free')} or export`)
    expect(item.answer).toContain('keep the ones you downloaded')
    const { container } = render(<PricingPage />)
    expect(container.textContent).toContain(item.answer)
  })

  it('the storage statement appears once', () => {
    const { container } = render(<PricingPage />)
    expect(container.textContent!.split(STORAGE_STATEMENT).length - 1).toBe(1)
  })
})

describe('Contact page (Sprint 953)', () => {
  it('states the reply time once, beside the email and the sales link', () => {
    const { container } = render(<ContactPage />)
    expect(screen.getByRole('heading', { level: 1, name: 'Contact us' })).toBeInTheDocument()
    expect(container.textContent!.match(/we aim to reply within 1–2 business days/gi)).toHaveLength(1)
    expect(screen.queryByText('Response Time')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'contact@paciolus.com' })).toHaveAttribute('href', 'mailto:contact@paciolus.com')
    expect(screen.getByRole('link', { name: /Schedule a call/ })).toHaveAttribute(
      'href',
      'mailto:sales@paciolus.com?subject=Organization%20Inquiry',
    )
  })

  it('keeps the form fields and the inquiry-type select', () => {
    render(<ContactPage />)
    for (const label of [/^Name/, /^Email/, /^Company/, /Inquiry Type/, /^Message/]) {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    }
    const select = screen.getByLabelText(/Inquiry Type/)
    expect(select.tagName).toBe('SELECT')
    expect(within(select).getAllByRole('option').map(o => o.textContent)).toEqual([
      'Select inquiry type',
      'General',
      'Walkthrough Request',
      'Support',
      'Organization',
    ])
    expect(screen.getByRole('button', { name: 'Send Message' })).toBeInTheDocument()
  })

  it('still validates before sending', () => {
    render(<ContactPage />)
    fireEvent.click(screen.getByRole('button', { name: 'Send Message' }))
    expect(screen.getByText('Name is required')).toBeInTheDocument()
    expect(screen.getByText('Please select an inquiry type')).toBeInTheDocument()
  })
})

describe('Demo page (Sprint 953)', () => {
  it('opens with the sample-data tour: Upload → Flagged items → Memo', () => {
    render(<DemoPage />)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('See Paciolus on a sample trial balance.')
    const tour = screen.getByRole('list', { name: /Tour of the product/ })
    const steps = within(tour).getAllByRole('listitem')
    expect(steps.map(s => within(s).getByRole('heading', { level: 2 }).textContent)).toEqual(['Upload', 'Flagged items', 'Memo'])
    steps.forEach(s => expect(s.textContent).toMatch(/sample/i))
    expect(within(tour).getAllByRole('img')).toHaveLength(3)
  })

  it('puts the free-trial block right under the tour', () => {
    render(<DemoPage />)
    expect(screen.getByRole('link', { name: 'Start free' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'View pricing' })).toHaveAttribute('href', '/pricing')
    expect(screen.getByText('Free plan, no card. Solo: 7-day trial.')).toBeInTheDocument()
  })

  it('keeps The Complete Tool Suite with counts and Beta tags from the ledger', () => {
    render(<DemoPage />)
    expect(screen.getByRole('heading', { level: 2, name: 'The Complete Tool Suite' })).toBeInTheDocument()
    const cards = screen.getAllByTestId('demo-tool')
    expect(cards).toHaveLength(CANONICAL_TOOL_COUNT)

    const withTests = TOOL_LEDGER.filter(t => t.testCount !== null)
    const shown = cards.map(c => c.querySelector('.ps-demo-tests')?.textContent ?? null).filter(Boolean)
    expect(shown.sort()).toEqual(withTests.map(t => `${t.testCount} tests`).sort())

    expect(screen.getAllByText(BETA_TOOL_LABEL)).toHaveLength(TOOL_LEDGER.filter(t => t.beta).length)
    cards.forEach(c => {
      expect(c.textContent).toMatch(/^Solo/)
      expect(c.textContent).toMatch(/Analyze|Detect|Validate|Assess/)
    })
  })

  it('offers the five headline sample memos as PDFs (M-5)', () => {
    render(<DemoPage />)
    expect(screen.getByRole('heading', { level: 2, name: 'Download the memos the tools produce.' })).toBeInTheDocument()
    expect(screen.getByText(/fictional company, Example Company, Inc\./)).toBeInTheDocument()
    const items = screen.getAllByTestId('demo-sample-memo')
    expect(items).toHaveLength(5)
    const links = items.map(li => li.querySelector('a'))
    expect(links.map(a => a?.textContent)).toEqual([
      'Trial Balance Diagnostic', 'Journal Entry Testing', 'AP Payment Testing', 'Revenue Testing', 'Bank Reconciliation',
    ])
    links.forEach(a => expect(a?.getAttribute('href')).toMatch(/^\/samples\/paciolus-sample-[a-z-]+\.pdf$/))
    items.forEach(li => expect(li.textContent).toMatch(/PDF, \d+ pages$/))
  })

  it('the mock tab explorer is gone', () => {
    render(<DemoPage />)
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.queryByText('Testing Suite')).not.toBeInTheDocument()
    expect(screen.queryByText('Sample Reports')).not.toBeInTheDocument()
  })
})
