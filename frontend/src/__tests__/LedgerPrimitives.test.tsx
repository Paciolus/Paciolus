/**
 * Sprint 962 — E2 "Annual Report" ledger primitives.
 * Structure only: roles, heading levels, the classes the look depends on.
 */
import { render, screen, within } from '@testing-library/react'
import { HeadlineFigure, LedgerTable, PageMasthead, RuledSection } from '@/components/ui/ledger'

describe('RuledSection', () => {
  it('is a region named by its serif heading on a 4px rule, with an optional action', () => {
    render(
      <RuledSection title="Recent activity" action={<a href="/history">View history</a>}>
        <p>rows</p>
      </RuledSection>,
    )
    const region = screen.getByRole('region', { name: 'Recent activity' })
    const heading = within(region).getByRole('heading', { level: 2, name: 'Recent activity' })
    expect(heading.className).toContain('font-serif')
    expect(heading.parentElement?.className).toContain('border-b-4')
    expect(within(region).getByRole('link', { name: 'View history' })).toHaveAttribute('href', '/history')
    expect(within(region).getByText('rows')).toBeInTheDocument()
  })

  it('renders an h3 with a 1px rule when minor', () => {
    render(
      <RuledSection title="Reading the results" as="h3" minor>
        <p>x</p>
      </RuledSection>,
    )
    const heading = screen.getByRole('heading', { level: 3, name: 'Reading the results' })
    expect(heading.parentElement?.className).not.toContain('border-b-4')
    expect(heading.parentElement?.className).toContain('border-b ')
  })
})

describe('HeadlineFigure', () => {
  it('shows a large serif value above an eyebrow label', () => {
    render(<HeadlineFigure value={7} label="Runs today" data-testid="fig" />)
    const fig = screen.getByTestId('fig')
    const value = within(fig).getByText('7')
    expect(value.className).toContain('font-serif')
    expect(within(fig).getByText('Runs today').className).toContain('eyebrow')
  })
})

describe('PageMasthead', () => {
  it('has one h1 in serif 900, the eyebrow and the actions', () => {
    render(
      <PageMasthead eyebrow="References ISA 240" title="Journal Entry Testing" actions={<button>Export</button>} />,
    )
    const h1 = screen.getByRole('heading', { level: 1, name: 'Journal Entry Testing' })
    expect(h1.className).toContain('font-serif')
    expect(h1.className).toContain('font-black')
    expect(screen.getByText('References ISA 240').className).toContain('eyebrow')
    expect(screen.getByRole('button', { name: 'Export' })).toBeInTheDocument()
  })
})

describe('LedgerTable', () => {
  it('renders a ledger-table with a tfoot total inside a sideways-scroll box', () => {
    render(
      <LedgerTable aria-label="Schedule of flagged tests">
        <thead>
          <tr>
            <th scope="col">Test</th>
            <th scope="col" className="ledger-num">Amount</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>T4</td>
            <td className="ledger-num">1,184,000.00</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <td>Total flagged</td>
            <td className="ledger-num">1,184,000.00</td>
          </tr>
        </tfoot>
      </LedgerTable>,
    )
    const table = screen.getByRole('table', { name: 'Schedule of flagged tests' })
    expect(table.className).toContain('ledger-table')
    expect(table.parentElement?.className).toContain('overflow-x-auto')
    expect(table.querySelector('tfoot')).not.toBeNull()
    expect(within(table).getByText('Total flagged')).toBeInTheDocument()
    const amounts = within(table).getAllByText('1,184,000.00')
    amounts.forEach(a => expect(a.className).toContain('ledger-num'))
  })
})
