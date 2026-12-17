/**
 * Sprint 975 — the "Sources and dates" line (wording CEO-approved 2026-12-17).
 */
import { DisclaimerBox, SourcesAndDatesLine } from '@/components/shared/DisclaimerBox'
import { SOURCE_DATE_BODIES } from '@/content/source-dates.generated'
import { render, screen } from '@/test-utils'

describe('SourcesAndDatesLine', () => {
  it('names the sources and dates from the register, and links to /sources', () => {
    render(<SourcesAndDatesLine tool="book_to_tax" />)
    const line = screen.getByTestId('sources-and-dates')
    expect(line).toHaveTextContent(
      `Sources and dates: ${SOURCE_DATE_BODIES.book_to_tax}. Figures and standards can change; each one is listed on Sources.`,
    )
    expect(screen.getByRole('link', { name: 'Sources' })).toHaveAttribute('href', '/sources')
  })

  it('says a tool applies Paciolus conventions only when it uses no outside figure', () => {
    render(<SourcesAndDatesLine tool="loan_amortization" />)
    expect(screen.getByTestId('sources-and-dates')).toHaveTextContent(
      'Sources and dates: this tool applies Paciolus conventions only, listed on Sources.',
    )
  })

  it('DisclaimerBox shows the line only when given a tool', () => {
    const { rerender } = render(<DisclaimerBox>text</DisclaimerBox>)
    expect(screen.queryByTestId('sources-and-dates')).not.toBeInTheDocument()
    rerender(<DisclaimerBox sourcesFor="conventions">text</DisclaimerBox>)
    expect(screen.getByTestId('sources-and-dates')).toBeInTheDocument()
  })
})
