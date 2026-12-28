/**
 * Sprint 1114 (pre-launch order 44, 44A): a chart-of-accounts check that did not run shows
 * "Not run" and its reason, never a score or "no issues".
 */
import { ClassificationQualitySection } from '@/components/diagnostics/ClassificationQualitySection'
import { render, screen } from '@/test-utils'

const REASON = 'Not run when the analysis combines selected sheets.'

describe('ClassificationQualitySection', () => {
  it('says the check did not run, and why', () => {
    const { container } = render(
      <ClassificationQualitySection
        data={{ issues: [], quality_score: null, issue_counts: {}, total_issues: null, skipped: true, skip_reason: REASON }}
      />,
    )
    expect(screen.getByText('Not run')).toBeInTheDocument()
    expect(screen.getByText(REASON)).toBeInTheDocument()
    expect(container).not.toHaveTextContent('%')
    expect(container).not.toHaveTextContent(/no structural issues/i)
  })

  it('still shows the score of a check that ran', () => {
    render(<ClassificationQualitySection data={{ issues: [], quality_score: 100, issue_counts: {}, total_issues: 0 }} />)
    expect(screen.getByText('100%')).toBeInTheDocument()
    expect(screen.getByText(/no structural issues/i)).toBeInTheDocument()
  })
})
