/**
 * Sprint 1003 (pre-launch prompt 9A): the reciprocal test lists each pair group
 * once — amount, dates, debit and credit rows, pair count and the rule — and the
 * flagged entries table shows each row once with its partner count and group.
 */
import { FlaggedEntryTable } from '@/components/jeTesting/FlaggedEntryTable'
import { PairGroupsTable, compressRows } from '@/components/jeTesting/PairGroupsTable'
import type { JETestResult } from '@/types/jeTesting'
import { render, screen, within } from '@/test-utils'

const entry = (row: number, debit: number, credit: number) => ({
  entry_id: `JE${row}`, entry_date: null, posting_date: '2025-03-14', account: debit ? 'Cash' : 'Revenue',
  description: null, debit, credit, posted_by: null, source: null, reference: null, currency: null, row_number: row,
})

const reciprocal: JETestResult = {
  test_name: 'Reciprocal Entries', test_key: 'reciprocal_entries', test_tier: 'advanced',
  entries_flagged: 4, total_entries: 4, flag_rate: 1, severity: 'high', description: '',
  flagged_entries: [1, 2, 3, 4].map((row) => ({
    entry: entry(row, row % 2 ? 1250.5 : 0, row % 2 ? 0 : 1250.5),
    test_name: 'Reciprocal Entries', test_key: 'reciprocal_entries', test_tier: 'advanced' as const,
    severity: 'high' as const, issue: 'Matching pairs: $1,250.50 with 1 partner within 7 days in group R1', confidence: 0.9,
    details: { partner_count: 1, pair_group: 'R1' },
  })),
  pair_groups: [{
    group_id: 'R1', amount: 1250.5, window_days: 7, dates: ['2025-03-14'],
    rule: 'A debit member and a credit member pair when they are different rows, are not the two sides of one entry (same entry ID), and their dates are at most 7 days apart.',
    members: [1, 2, 3, 4].map((row) => ({ row_number: row, side: row % 2 ? 'debit' as const : 'credit' as const, date: '2025-03-14', entry_id: `JE${Math.ceil(row / 2)}`, account: 'Cash' })),
    pair_count: 2,
  }],
}

describe('PairGroupsTable', () => {
  it('lists each group once with its rows, pairs and the rule', () => {
    render(<PairGroupsTable results={[reciprocal]} />)
    const panel = screen.getByTestId('je-pair-groups')
    expect(panel).toHaveTextContent('4 entries, 2 pairs in 1 group.')
    expect(panel).toHaveTextContent('at most 7 days apart')
    const cells = within(panel).getAllByRole('row')[1]!
    expect(cells).toHaveTextContent('R1')
    expect(cells).toHaveTextContent('$1,250.50')
    expect(cells).toHaveTextContent('1, 3')
    expect(cells).toHaveTextContent('2, 4')
  })

  it('renders nothing without pair groups', () => {
    const { container } = render(<PairGroupsTable results={[{ ...reciprocal, pair_groups: [] }]} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('compresses consecutive rows into ranges', () => {
    expect(compressRows([5, 1, 2, 3, 9])).toBe('1-3, 5, 9')
  })

  it('shows each flagged row once with its partner count and group', () => {
    render(<FlaggedEntryTable results={[reciprocal]} />)
    expect(screen.getAllByText('(R1)')).toHaveLength(4)
  })
})
