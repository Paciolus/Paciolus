/**
 * Sprint 982 (Sprint 949 finding, found with the Northwind Supply sample file):
 * lead-sheet cards were all grey, abbreviated their totals ($1.2M) and clipped the
 * expanded account list at a fixed height. Cards are now coloured by section,
 * amounts show in full, and the expanded list grows with its accounts. The section
 * filter now matches the backend's category text ("Current Assets", "Cost of Sales").
 */
import { fireEvent, render, screen, within } from '@testing-library/react'
import { LeadSheetCard } from '@/components/leadSheet/LeadSheetCard'
import { LeadSheetSection } from '@/components/leadSheet/LeadSheetSection'
import { SECTION_STYLES, sectionOf } from '@/components/leadSheet/leadSheetSections'
import type { LeadSheetCode, LeadSheetGrouping, LeadSheetSummary } from '@/types/leadSheet'

jest.mock('framer-motion', () => {
  const React = require('react')
  const strip = ({ initial, animate, exit, transition, variants, layout, whileHover, whileTap, ...rest }: Record<string, unknown>) => rest
  const make = (tag: string) =>
    React.forwardRef((props: Record<string, unknown>, ref: unknown) => React.createElement(tag, { ...strip(props), ref }))
  return {
    // Cache one component per tag: a fresh component on every access would remount
    // the card on each render and drop its expanded state.
    motion: new Proxy({} as Record<string, unknown>, { get: (cache, tag: string) => (cache[tag] ??= make(tag)) }),
    AnimatePresence: ({ children }: { children: React.ReactNode }) => children,
  }
})

function summary(letter: LeadSheetCode, category: string, accounts = 2, over: Partial<LeadSheetSummary> = {}): LeadSheetSummary {
  return {
    lead_sheet: letter,
    lead_sheet_name: `Sheet ${letter}`,
    category,
    accounts: Array.from({ length: accounts }, (_, i) => ({
      account: `${category} account ${i + 1} with a long descriptive name`,
      lead_sheet: letter,
      lead_sheet_name: `Sheet ${letter}`,
      confidence: 1,
      match_reason: 'keyword',
      debit: 1000 + i,
      credit: 0,
    })),
    total_debit: 12_345_678.9,
    total_credit: 1_234.5,
    net_balance: 12_344_444.4,
    account_count: accounts,
    ...over,
  }
}

// The backend's LEAD_SHEET_CATEGORY values (backend/lead_sheet_mapping.py).
const BACKEND_CATEGORIES: Array<[string, string]> = [
  ['Current Assets', 'asset'],
  ['Non-Current Assets', 'asset'],
  ['Current Liabilities', 'liability'],
  ['Non-Current Liabilities', 'liability'],
  ['Equity', 'equity'],
  ['Revenue', 'revenue'],
  ['Cost of Sales', 'expense'],
  ['Operating Expenses', 'expense'],
  ['Other', 'other'],
  ['Unclassified', 'other'],
]

describe('lead-sheet sections', () => {
  it.each(BACKEND_CATEGORIES)('maps %s to %s', (category, section) => {
    expect(sectionOf(category)).toBe(section)
  })

  it('gives the five statement sections five different badges, none of them grey', () => {
    const badges = (['asset', 'liability', 'equity', 'revenue', 'expense'] as const).map(s => SECTION_STYLES[s].badge)
    expect(new Set(badges).size).toBe(5)
    badges.forEach(b => expect(b).toMatch(/\b(?:sage|clay|obsidian)-\d+\b/))
  })

  it('uses Oat & Obsidian tokens only', () => {
    const all = Object.values(SECTION_STYLES).flatMap(s => [s.rule, s.badge]).join(' ')
    expect(all).not.toMatch(/\b(?:slate|gray|grey|zinc|neutral|stone|red|green|blue|emerald)-\d/)
  })
})

describe('LeadSheetCard', () => {
  it('colours the card and its badge by section', () => {
    const { container } = render(<LeadSheetCard summary={summary('G', 'Current Liabilities')} />)
    const card = container.firstElementChild as HTMLElement
    expect(card.dataset.section).toBe('liability')
    expect(card.className).toContain(SECTION_STYLES.liability.rule)
    expect(screen.getByTestId('lead-sheet-badge').className).toContain('bg-clay-700')
  })

  it('shows totals in full, in mono, never abbreviated or truncated', () => {
    const { container } = render(<LeadSheetCard summary={summary('A', 'Current Assets')} />)
    expect(screen.getByText('$12,345,678.90')).toHaveClass('font-mono')
    expect(screen.getByText('$1,234.50')).toHaveClass('font-mono')
    expect(screen.getByText('$12,344,444.40')).toHaveClass('font-mono')
    expect(container.textContent).not.toMatch(/\$[\d.]+[KM]\b/)
    container.querySelectorAll('*').forEach(el => {
      expect(el.className).not.toMatch(/\b(?:truncate|text-ellipsis)\b/)
    })
  })

  it('shows a negative net balance in full', () => {
    render(<LeadSheetCard summary={summary('L', 'Revenue', 1, { net_balance: -987_654.32 })} />)
    expect(screen.getByText('-$987,654.32')).toHaveClass('text-clay-700')
  })

  it('expands to list every account without a fixed max-height or truncated names', () => {
    const s = summary('N', 'Operating Expenses', 40)
    const { container } = render(<LeadSheetCard summary={s} />)
    const header = screen.getByRole('button')
    expect(header).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(header)
    expect(header).toHaveAttribute('aria-expanded', 'true')

    const rows = within(container.querySelector('tbody') as HTMLElement).getAllByRole('row')
    expect(rows).toHaveLength(40)
    expect(screen.getByText(s.accounts[39]!.account)).toBeInTheDocument()
    container.querySelectorAll('*').forEach(el => {
      expect(el.className).not.toMatch(/\bmax-h-|\btruncate\b|\bmax-w-\[/)
    })
  })
})

describe('LeadSheetSection filter', () => {
  const data: LeadSheetGrouping = {
    summaries: [
      summary('A', 'Current Assets'),
      summary('E', 'Non-Current Assets'),
      summary('G', 'Current Liabilities'),
      summary('K', 'Equity'),
      summary('L', 'Revenue'),
      summary('M', 'Cost of Sales'),
      summary('N', 'Operating Expenses'),
    ],
    total_accounts: 14,
    unclassified_count: 0,
    unclassified_accounts: [],
  }

  it.each([
    ['asset', ['Sheet A', 'Sheet E']],
    ['liability', ['Sheet G']],
    ['equity', ['Sheet K']],
    ['revenue', ['Sheet L']],
    ['expense', ['Sheet M', 'Sheet N']],
  ])('the %s filter shows the matching lead sheets', (value, expected) => {
    render(<LeadSheetSection data={data} />)
    fireEvent.change(screen.getByRole('combobox'), { target: { value } })
    const names = screen.getAllByRole('heading', { level: 4 }).map(h => h.textContent)
    expect(names).toEqual(expected)
  })
})
