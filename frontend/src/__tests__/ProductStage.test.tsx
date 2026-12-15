/**
 * Sprint 950 — Product Stage shared components.
 *
 * The proof band's numbers are derived from the catalog constants, never
 * typed; the frames crop real screenshots (WebP + PNG fallback, with width
 * and height); the intro offer reads the pricing page's own copy.
 */
import fs from 'fs'
import path from 'path'
import { CtaBand, FloatingCard, IntroOfferRibbon, ProductFrame, ProofBand, PROOF_ITEMS, cropVars } from '@/components/marketing/stage'
import { STANDARD_SETTERS } from '@/content/authorities'
import { MARKETING_IMAGES } from '@/content/marketing-images'
import { METHODOLOGY_RULE_COUNT, METHODOLOGY_SOURCES, RULE_COUNT_BY_KIND } from '@/content/methodology-sources'
import { CANONICAL_TOOL_COUNT, TOOL_LEDGER, TOTAL_AUTOMATED_TESTS } from '@/content/tool-ledger'
import { getPromoCopy } from '@/domain/pricing'
import { render, screen } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

describe('ProofBand', () => {
  it('shows 97 · 18 · 220 · 6 from the catalog constants', () => {
    render(<ProofBand />)
    const values = screen.getAllByRole('definition').map(dd => dd.textContent)
    expect(values).toEqual([
      String(TOTAL_AUTOMATED_TESTS),
      String(CANONICAL_TOOL_COUNT),
      String(METHODOLOGY_RULE_COUNT),
      String(STANDARD_SETTERS.length),
    ])
    // The figures the CEO signed off on; if the catalog changes, this fails and the copy is re-checked.
    expect(values).toEqual(['97', '18', '220', '6'])
  })

  it('derives each count rather than typing it', () => {
    expect(TOTAL_AUTOMATED_TESTS).toBe(TOOL_LEDGER.reduce((n, t) => n + (t.testCount ?? 0), 0))
    expect(METHODOLOGY_RULE_COUNT).toBe(METHODOLOGY_SOURCES.flatMap(t => t.rules).length)
    expect(Object.values(RULE_COUNT_BY_KIND).reduce((a, b) => a + b, 0)).toBe(METHODOLOGY_RULE_COUNT)
    expect(PROOF_ITEMS.map(i => i.value)).toEqual([97, 18, 220, 6])

    const source = fs.readFileSync(path.join(__dirname, '..', 'components', 'marketing', 'stage', 'ProofBand.tsx'), 'utf-8')
    const items = source.slice(source.indexOf('export const PROOF_ITEMS'), source.indexOf('] as const'))
    expect(items).not.toMatch(/value:\s*\d/)
  })

  it('names the six standard-setters and links to Sources', () => {
    render(<ProofBand />)
    expect(screen.getByText('IAASB · PCAOB · AICPA · FASB · IASB · IRS')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Sources & Methodology/ })).toHaveAttribute('href', '/sources')
    expect(screen.getByText('Every test names the rule it applies, or says when a threshold is our own convention.')).toBeInTheDocument()
  })
})

describe('ProductFrame', () => {
  it('serves the screenshot as WebP with a PNG fallback and fixed dimensions', () => {
    const { container } = render(
      <ProductFrame image={MARKETING_IMAGES.results} label="paciolus.com/tools/trial-balance" crop={{ view: [1160, 720], img: 1687, at: [-264, 0] }} />,
    )
    expect(container.querySelector('source')).toHaveAttribute('srcset', '/marketing/c1-results.webp')
    const img = screen.getByRole('img')
    expect(img).toHaveAttribute('src', '/marketing/c1-results.png')
    expect(img).toHaveAttribute('width', '1920')
    expect(img).toHaveAttribute('height', '1080')
    expect(img).toHaveAttribute('alt', expect.stringMatching(/sample trial balance/))
  })

  it('turns a pixel crop into percentages so it scales with the frame', () => {
    const vars = cropVars({ view: [1000, 500], img: 1500, at: [-250, -100] }) as Record<string, string>
    expect(vars['--ps-aspect']).toBe('1000 / 500')
    expect(vars['--ps-w']).toBe('150%')
    expect(vars['--ps-x']).toBe('-25%')
    expect(vars['--ps-y']).toBe('-20%')
  })
})

describe('marketing screenshots', () => {
  const publicDir = path.join(__dirname, '..', '..', 'public', 'marketing')

  it('every image ships as WebP and PNG', () => {
    for (const img of Object.values(MARKETING_IMAGES)) {
      expect(fs.existsSync(path.join(publicDir, `${img.file}.webp`))).toBe(true)
      expect(fs.existsSync(path.join(publicDir, `${img.file}.png`))).toBe(true)
    }
  })

  it('captions say sample data and name no company; the defective frames are not used', () => {
    for (const img of Object.values(MARKETING_IMAGES)) {
      expect(img.alt).toMatch(/sample/i)
      expect(img.alt).not.toMatch(/Northwind|Meridian/i)
    }
    const files = fs.readdirSync(publicDir).join(' ')
    expect(files).not.toMatch(/lead-sheet|financial-statement|e2|e3|f2/i)
  })

  it('a floating card renders the real finding card', () => {
    render(<FloatingCard image={MARKETING_IMAGES.relatedPartyCard} />)
    expect(screen.getByRole('img')).toHaveAttribute('src', '/marketing/d1-related-party-card.png')
  })
})

describe('IntroOfferRibbon and CtaBand', () => {
  it('uses the pricing page wording for the intro offer and links to pricing', () => {
    render(<IntroOfferRibbon />)
    const link = screen.getByRole('link')
    expect(link).toHaveAttribute('href', '/pricing')
    expect(link.textContent).toContain(getPromoCopy('monthly').body)
    expect(screen.getByText('MONTHLY20').tagName).toBe('CODE')
  })

  it('renders the closing CTA with the Free-plan line', () => {
    render(<CtaBand title="Upload a file." secondary={{ label: 'View pricing', href: '/pricing' }} />)
    expect(screen.getByRole('link', { name: 'Start free' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'View pricing' })).toHaveAttribute('href', '/pricing')
    expect(screen.getByText('Free plan, no card. Solo: 7-day trial.')).toBeInTheDocument()
  })
})
