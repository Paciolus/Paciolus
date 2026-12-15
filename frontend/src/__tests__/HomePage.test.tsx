/**
 * Sprint 951 — the home page in the Product Stage look.
 *
 * Hero copy and calls to action; the 18 tools listed once each in five groups
 * (membership by tool id, so a catalog change cannot drop a tool); Beta tags
 * from the ledger; test counts derived from the ledger; the in-memory sentence
 * once on the page; signed-in users still go to /dashboard.
 */
import React from 'react'
import HomePage from '@/app/(marketing)/page'
import { HOME_TOOL_GROUPS } from '@/content/home-tool-groups'
import { UPLOAD_HANDLING, STORAGE_DETAIL_HREF, STORAGE_DETAIL_LABEL } from '@/content/storage-statement'
import { BETA_TOOL_LABEL, CANONICAL_TOOL_COUNT, TOOL_LEDGER, TOTAL_AUTOMATED_TESTS } from '@/content/tool-ledger'
import { render, screen, within } from '@/test-utils'

const mockPush = jest.fn()
let mockAuth = { isAuthenticated: false, isLoading: false }

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush, replace: jest.fn(), prefetch: jest.fn() }),
  usePathname: () => '/',
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => mockAuth,
}))

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

beforeEach(() => {
  mockPush.mockClear()
  mockAuth = { isAuthenticated: false, isLoading: false }
})

describe('Home page — hero', () => {
  it('has one h1 with the headline and the live sub-line', () => {
    render(<HomePage />)
    const h1s = screen.getAllByRole('heading', { level: 1 })
    expect(h1s).toHaveLength(1)
    expect(h1s[0]).toHaveTextContent('Trial balance and ledger testing for audit teams.')
    expect(
      screen.getByText(
        'Upload a file. Paciolus runs the tests, flags items for you to review, and produces PDF memos and Excel workpapers. The conclusions are yours.',
      ),
    ).toBeInTheDocument()
  })

  it('offers Start free → /register and See the tools → #tools, with the fine print', () => {
    render(<HomePage />)
    const startFree = screen.getAllByRole('link', { name: 'Start free' })
    expect(startFree[0]).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'See the tools' })).toHaveAttribute('href', '#tools')
    expect(screen.getAllByText('Free plan, no card. Solo: 7-day trial.').length).toBeGreaterThanOrEqual(1)
    expect(document.getElementById('tools')).not.toBeNull()
  })

  it('shows the intro offer and marks the hero screenshot as sample data', () => {
    render(<HomePage />)
    expect(screen.getByRole('link', { name: /Intro offer/ })).toHaveAttribute('href', '/pricing')
    expect(screen.getAllByText(/sample data/i).length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText('Trial Balance Diagnostics on a sample trial balance: two accounts flagged for review.')).toBeInTheDocument()
  })

  it('links the sample memo', () => {
    render(<HomePage />)
    expect(screen.getByRole('link', { name: 'Download the sample memo (PDF)' })).toHaveAttribute(
      'href',
      '/samples/paciolus-sample-je-testing-memo.pdf',
    )
  })

  it('keeps id="main-content" and sends signed-in users to the dashboard', () => {
    mockAuth = { isAuthenticated: true, isLoading: false }
    const { container } = render(<HomePage />)
    expect(container.querySelector('main#main-content')).not.toBeNull()
    expect(mockPush).toHaveBeenCalledWith('/dashboard')
  })
})

describe('Home page — tools', () => {
  it('puts every ledger tool in exactly one group', () => {
    const ids = HOME_TOOL_GROUPS.flatMap((g) => g.toolIds)
    expect(HOME_TOOL_GROUPS).toHaveLength(5)
    expect(new Set(ids).size).toBe(ids.length)
    expect([...ids].sort()).toEqual(TOOL_LEDGER.map((t) => t.id).sort())
    expect(ids).toHaveLength(CANONICAL_TOOL_COUNT)
  })

  it('lists all 18 tools once, in five group cards', () => {
    render(<HomePage />)
    const tools = document.getElementById('tools')!
    const rows = tools.querySelectorAll('[data-tool-id]')
    expect(rows).toHaveLength(CANONICAL_TOOL_COUNT)
    for (const entry of TOOL_LEDGER) {
      expect(within(tools).getAllByText(entry.name)).toHaveLength(1)
    }
    expect(tools.querySelectorAll('[data-testid^="tool-group-"]')).toHaveLength(5)
    for (const title of ['Ledger testing', 'Core analysis', 'Matching', 'Tax & compliance', 'Other']) {
      expect(within(tools).getByRole('heading', { level: 3, name: title })).toBeInTheDocument()
    }
  })

  it('tags exactly the Beta tools', () => {
    render(<HomePage />)
    const tools = document.getElementById('tools')!
    const beta = TOOL_LEDGER.filter((t) => t.beta)
    expect(within(tools).getAllByText(BETA_TOOL_LABEL)).toHaveLength(beta.length)
    for (const entry of beta) {
      const row = tools.querySelector(`[data-tool-id="${entry.id}"]`)!
      expect(row).toHaveTextContent(BETA_TOOL_LABEL)
    }
  })

  it('derives the per-tool test counts and the total from the ledger', () => {
    render(<HomePage />)
    const ledger = screen.getByTestId('tool-group-ledger')
    expect(within(ledger).getByTestId('ledger-total')).toHaveTextContent(String(TOTAL_AUTOMATED_TESTS))
    for (const entry of TOOL_LEDGER.filter((t) => t.testCount !== null)) {
      const row = ledger.querySelector(`[data-tool-id="${entry.id}"]`)!
      expect(row).toHaveTextContent(`${entry.name}${entry.testCount}tests`)
    }
    expect(screen.getByText(`Every paid plan includes all ${CANONICAL_TOOL_COUNT} tools.`)).toBeInTheDocument()
  })
})

describe('Home page — data and proof', () => {
  it('says the in-memory sentence exactly once and links to what we keep', () => {
    const { container } = render(<HomePage />)
    const text = container.querySelector('main')!.textContent ?? ''
    expect(text.split(UPLOAD_HANDLING).length - 1).toBe(1)
    expect(text.match(/processed in memory/gi)).toHaveLength(1)
    expect(screen.getByRole('link', { name: STORAGE_DETAIL_LABEL })).toHaveAttribute('href', STORAGE_DETAIL_HREF)
  })

  it('has one proof band and closes with Start free / View pricing', () => {
    render(<HomePage />)
    expect(screen.getAllByText('Every test names the rule it applies, or says when a threshold is our own convention.')).toHaveLength(1)
    expect(screen.getByRole('heading', { level: 2, name: 'Upload a file. Review what it flags. Keep the conclusions.' })).toBeInTheDocument()
    const pricing = screen.getAllByRole('link', { name: 'View pricing' })
    expect(pricing.length).toBeGreaterThanOrEqual(1)
    pricing.forEach((a) => expect(a).toHaveAttribute('href', '/pricing'))
  })
})
