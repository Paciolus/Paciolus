/**
 * Sprint 1015 (pre-launch order 21, item 10A / decision 5): a round-amount list cut at its
 * cap says how many it shows of how many were flagged, on the test row and in the
 * flagged-entries table. A list that was not cut says nothing new.
 */
import { fireEvent } from '@testing-library/react'
import { FlaggedEntriesTable } from '@/components/shared/testing/FlaggedEntriesTable'
import { TestResultGrid } from '@/components/shared/testing/TestResultGrid'
import { cutListing, listingShownText } from '@/utils/flagListing'
import { render, screen } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) =>
      <div {...rest}>{children}</div>,
    tr: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) =>
      <tr {...rest}>{children}</tr>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children }: any) => <div>{children}</div>,
}))

const SELECTION = 'the most severe, largest first within each severity'

const flags = (n: number) =>
  Array.from({ length: n }, (_, i) => ({
    entry: { amount: 100000 - i },
    severity: 'high' as const,
    test_name: 'Round Dollar Amounts',
    test_key: 'round_amounts',
    test_tier: 'structural' as const,
    issue: `Round amount ${i}`,
    confidence: 0.7,
    details: null,
  }))

const roundResult = (flagged: number, shown: number, cap = 50) => ({
  test_name: 'Round Dollar Amounts',
  test_key: 'round_amounts',
  test_tier: 'structural' as const,
  entries_flagged: flagged,
  total_entries: 5000,
  flag_rate: flagged / 5000,
  severity: 'low' as const,
  description: 'Flags round dollar amounts',
  flagged_entries: flags(shown),
  ...(flagged > shown ? { listing: { shown, flagged, cap, selection: SELECTION } } : {}),
})

const tierSections = [{ tier: 'structural' as const, label: 'Structural Tests' }]

describe('flagListing helper', () => {
  it('builds "50 of 812 shown" with en-US grouping', () => {
    expect(listingShownText({ shown: 50, flagged: 812, cap: 50, selection: SELECTION })).toBe('50 of 812 shown')
    expect(listingShownText({ shown: 5, flagged: 1812, cap: 5, selection: SELECTION })).toBe('5 of 1,812 shown')
  })

  it('treats a listing that lists everything as no listing', () => {
    expect(cutListing({ listing: { shown: 50, flagged: 50, cap: 50, selection: SELECTION } })).toBeNull()
    expect(cutListing({})).toBeNull()
  })
})

describe('TestResultGrid — cut list', () => {
  it('says 50 of 812 shown on the row and counts what exists in "+ N more"', () => {
    render(
      <TestResultGrid
        results={[roundResult(812, 50)]}
        entryRenderer={(fe: any) => <div>{fe.issue}</div>}
        expandedLabel="entries"
        tierSections={tierSections}
      />
    )
    expect(screen.getByText('50 of 812 shown')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Round Dollar Amounts/ }))
    expect(screen.getByText(/\+ 807 more entries/)).toBeInTheDocument()
    expect(screen.queryByText(/\+ 45 more/)).not.toBeInTheDocument()
  })

  it('says 5 of 812 shown at a user-set cap of 5', () => {
    render(
      <TestResultGrid
        results={[roundResult(812, 5, 5)]}
        entryRenderer={(fe: any) => <div>{fe.issue}</div>}
        expandedLabel="entries"
        tierSections={tierSections}
      />
    )
    expect(screen.getByText('5 of 812 shown')).toBeInTheDocument()
  })

  it.each([49, 50])('says nothing new at %i', n => {
    render(
      <TestResultGrid
        results={[roundResult(n, n)]}
        entryRenderer={(fe: any) => <div>{fe.issue}</div>}
        expandedLabel="entries"
        tierSections={tierSections}
      />
    )
    expect(screen.queryByText(/ shown/)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Round Dollar Amounts/ }))
    expect(screen.getByText(`+ ${n - 5} more entries`)).toBeInTheDocument()
  })
})

describe('FlaggedEntriesTable — cut list', () => {
  const columns = [{ field: 'amount', label: 'Amount', render: (fe: any) => <span>{fe.entry.amount}</span> }]

  const table = (results: any[]) =>
    render(
      <FlaggedEntriesTable
        results={results}
        columns={columns}
        searchFields={['amount']}
        searchPlaceholder="Search..."
        emptyMessage="None"
        entityLabel="entries"
      />
    )

  it('says which test was cut and 50 of 812 shown', () => {
    table([roundResult(812, 50)])
    expect(screen.getByText('50 of 50 entries')).toBeInTheDocument()
    expect(screen.getByText(`Round Dollar Amounts: 50 of 812 shown (${SELECTION})`)).toBeInTheDocument()
  })

  it.each([49, 50])('says nothing new at %i', n => {
    table([roundResult(n, n)])
    expect(screen.queryByText(/ shown/)).not.toBeInTheDocument()
  })
})

describe('Representative entries (Sprint 1019, 10E)', () => {
  const group = {
    group: "posted by user 'akim'",
    shown: 20,
    of: 3100,
    text: "the 20 largest of 3,100 entries posted by user 'akim'",
  }
  const t9 = {
    test_name: 'Single-User High Volume',
    test_key: 'single_user_high_volume',
    test_tier: 'statistical' as const,
    entries_flagged: 20,
    total_entries: 5000,
    flag_rate: 0.004,
    severity: 'medium' as const,
    description: 'Flags users posting a large share of entries',
    flagged_entries: flags(20),
    representative: [group],
  }

  it('the test row says what the flagged entries are', () => {
    render(
      <TestResultGrid
        results={[t9]}
        entryRenderer={(fe: any) => <div>{fe.issue}</div>}
        expandedLabel="entries"
        tierSections={[{ tier: 'statistical' as const, label: 'Statistical Tests' }]}
      />
    )
    expect(screen.getByText("Flags the 20 largest of 3,100 entries posted by user 'akim'")).toBeInTheDocument()
    expect(screen.getByText('20')).toBeInTheDocument()
  })

  it('the flagged-entries table says it too', () => {
    render(
      <FlaggedEntriesTable
        results={[t9]}
        columns={[{ field: 'amount', label: 'Amount', render: (fe: any) => <span>{fe.entry.amount}</span> }]}
        searchFields={['amount']}
        searchPlaceholder="Search..."
        emptyMessage="None"
        entityLabel="entries"
      />
    )
    expect(
      screen.getByText("Single-User High Volume: flags the 20 largest of 3,100 entries posted by user 'akim'")
    ).toBeInTheDocument()
  })
})
