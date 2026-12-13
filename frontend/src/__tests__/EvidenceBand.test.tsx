/**
 * EvidenceBand component tests
 *
 * Tests: rendering section header, credential cells,
 * CTA link, stat values.
 */
import { EvidenceBand } from '@/components/marketing/EvidenceBand'
import { render, screen } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) =>
      <div {...rest}>{children}</div>,
  },
}))

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

jest.mock('@/components/shared', () => ({
  BrandIcon: ({ name, className }: any) => <span data-testid={`icon-${name}`} className={className} />,
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children, className }: any) => <div className={className}>{children}</div>,
}))

jest.mock('@/utils/marketingMotion', () => ({
  VIEWPORT: { eager: { once: true }, default: { once: true } },
}))

jest.mock('@/lib/motion', () => ({
  staggerContainerTight: { hidden: {}, visible: {} },
  fadeUp: { hidden: {}, visible: {} },
}))


describe('EvidenceBand', () => {
  it('renders section heading', () => {
    render(<EvidenceBand />)
    expect(screen.getByText('Standards-Driven by Design')).toBeInTheDocument()
  })

  it('has no eyebrow label above the headline (Sprint 940)', () => {
    render(<EvidenceBand />)
    expect(screen.queryByText('Platform Credentials')).not.toBeInTheDocument()
  })

  it('renders stat values', () => {
    render(<EvidenceBand />)
    expect(screen.getByText('97')).toBeInTheDocument() // TOTAL_AUTOMATED_TESTS, derived from the ledger
    expect(screen.getByText('In memory')).toBeInTheDocument()
  })

  it('renders cell labels', () => {
    render(<EvidenceBand />)
    expect(screen.getByText('Automated Tests')).toBeInTheDocument()
    expect(screen.getByText('Rules With Their Source')).toBeInTheDocument()
    expect(screen.getByText('Uploaded Files')).toBeInTheDocument()
    expect(screen.queryByText('Typical Runtime')).not.toBeInTheDocument()
  })

  it('links every claim to where it can be checked (Sprint 861)', () => {
    render(<EvidenceBand />)
    expect(screen.getByText('See every test').closest('a')).toHaveAttribute('href', '/sources')
    expect(screen.getByText('See exactly what we keep').closest('a')).toHaveAttribute('href', '/trust#transparency')
  })

  it('renders demo CTA link', () => {
    render(<EvidenceBand />)
    const link = screen.getByText(/Explore all 18 tools/)
    expect(link.closest('a')).toHaveAttribute('href', '/demo')
  })

  it('renders description text', () => {
    render(<EvidenceBand />)
    expect(screen.getByText(/Every test names the rule it applies/)).toBeInTheDocument()
  })
})
