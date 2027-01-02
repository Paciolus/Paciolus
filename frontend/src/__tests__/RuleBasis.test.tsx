/**
 * Each finding names the rule it applies, the threshold it ran with and
 * its source (or "Paciolus convention"), and opens to show the detail.
 */
import userEvent from '@testing-library/user-event'
import { AnomalyCard } from '@/components/risk/AnomalyCard'
import { TestResultGrid } from '@/components/shared/testing/TestResultGrid'
import { TEST_RULE_REFS, rulesForTest } from '@/content/rule-refs'
import { render, screen } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) =>
      <div {...rest}>{children}</div>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))
jest.mock('@/components/mapping', () => ({
  AccountTypeDropdown: () => <div />,
  MappingIndicator: () => <div />,
}))

const tierSections = [
  { tier: 'structural' as const, label: 'Structural Tests' },
  { tier: 'statistical' as const, label: 'Statistical Tests' },
]

const jeResult = (overrides: Record<string, unknown> = {}) => ({
  test_name: 'Unbalanced Entries',
  test_key: 'unbalanced_entries',
  test_tier: 'structural' as const,
  entries_flagged: 2,
  total_entries: 100,
  flag_rate: 0.02,
  severity: 'high' as const,
  description: 'Entries whose debits and credits differ.',
  flagged_entries: [],
  parameters: [{ label: 'Tolerance', value: '$0.01' }],
  ...overrides,
})

describe('rule-refs map', () => {
  it('resolves every mapped test to a Sources & Methodology rule', () => {
    for (const [toolKey, tests] of Object.entries(TEST_RULE_REFS)) {
      for (const [testKey, refs] of Object.entries(tests)) {
        expect([toolKey, testKey, rulesForTest(toolKey, testKey).length]).toEqual([toolKey, testKey, refs.length])
      }
    }
  })
})

describe('TestResultGrid rule basis', () => {
  it('shows the basis closed and the rule, threshold and source when opened', async () => {
    render(
      <TestResultGrid
        results={[jeResult()]}
        entryRenderer={() => null}
        expandedLabel="entries"
        tierSections={tierSections}
        toolKey="journal_entry_testing"
      />,
    )
    expect(screen.getByText('Paciolus convention')).toBeInTheDocument()
    const button = screen.getByRole('button', { name: /Rule, threshold and source/ })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('Threshold this run')).not.toBeInTheDocument()

    // Keyboard: focus the disclosure and press Enter.
    button.focus()
    await userEvent.keyboard('{Enter}')
    expect(button).toHaveAttribute('aria-expanded', 'true')
    const panel = document.getElementById(button.getAttribute('aria-controls')!)
    expect(panel).not.toBeNull()
    expect(panel).toHaveTextContent('T1 Unbalanced Entries.')
    expect(panel).toHaveTextContent('Threshold this run')
    expect(panel).toHaveTextContent('Tolerance: $0.01')
    expect(panel).toHaveTextContent('SourcePaciolus convention')
    expect(screen.getByRole('link', { name: 'Sources & Methodology' })).toHaveAttribute(
      'href',
      '/sources#tool-journal-entry-testing',
    )

    await userEvent.click(button)
    expect(button).toHaveAttribute('aria-expanded', 'false')
  })

  it('names the standards for a rule a standard describes', async () => {
    render(
      <TestResultGrid
        results={[jeResult({ test_name: 'Missing Fields', test_key: 'missing_fields', parameters: [] })]}
        entryRenderer={() => null}
        expandedLabel="entries"
        tierSections={tierSections}
        toolKey="journal_entry_testing"
      />,
    )
    expect(screen.getByText('Described by a standard')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Rule, threshold and source/ }))
    expect(screen.getByText('Described by a standard: ISA 240, AS 2401')).toBeInTheDocument()
    expect(screen.queryByText('Threshold this run')).not.toBeInTheDocument()
  })

  it('lists both rules when a test applies two', async () => {
    render(
      <TestResultGrid
        results={[jeResult({ test_name: 'Month-End Clustering', test_key: 'month_end_clustering', test_tier: 'statistical' })]}
        entryRenderer={() => null}
        expandedLabel="entries"
        tierSections={tierSections}
        toolKey="journal_entry_testing"
      />,
    )
    expect(screen.getByText('Described by a standard')).toBeInTheDocument()
    expect(screen.getByText('Published method')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Rule, threshold and source/ }))
    expect(screen.getByText('T8 Month-End Clustering (volume ratio).')).toBeInTheDocument()
    expect(screen.getByText('T8 Month-End Clustering (comparison with the client\'s own months).')).toBeInTheDocument()
  })

  it.each([
    ['a test with a saved threshold', 'ap_testing', 'round_dollar_amounts', true],
    ['a test nothing can change', 'ap_testing', 'missing_critical_fields', false],
    ['a tool without saved thresholds', 'revenue_testing', 'cutoff_risk', false],
  ])('says the thresholds are the defaults only for %s that does not report them', async (_case, toolKey, testKey, shown) => {
    render(
      <TestResultGrid
        results={[jeResult({ test_key: testKey, parameters: undefined })]}
        entryRenderer={() => null}
        expandedLabel="entries"
        tierSections={tierSections}
        toolKey={toolKey}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: /Rule, threshold and source/ }))
    const text = 'These are the default thresholds. Any saved settings you changed are listed above the results.'
    expect(screen.queryAllByText(text)).toHaveLength(shown ? 1 : 0)
  })

  it('shows no basis without a tool key', () => {
    render(
      <TestResultGrid results={[jeResult()]} entryRenderer={() => null} expandedLabel="entries" tierSections={tierSections} />,
    )
    expect(screen.queryByTestId('rule-basis')).not.toBeInTheDocument()
  })
})

describe('AnomalyCard rule basis', () => {
  it('lists each rule that flagged the account with its thresholds', async () => {
    render(
      <AnomalyCard
        anomaly={{
          account: 'Suspense Account',
          type: 'Asset',
          issue: 'Suspense/clearing account with outstanding balance',
          amount: 12000,
          debit: 12000,
          credit: 0,
          materiality: 'material',
          severity: 'high',
          rules: [
            {
              rule: 'Suspense and clearing accounts',
              parameters: [
                { label: 'Keyword confidence needed', value: '0.60' },
                { label: 'Materiality threshold (this run)', value: '$5,000' },
              ],
            },
            { rule: 'Abnormal balance direction', parameters: [] },
          ],
        }}
        index={0}
        currentType="asset"
        isManual={false}
        onTypeChange={jest.fn()}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: /Rule, threshold and source/ }))
    expect(screen.getByText('Suspense and clearing accounts.')).toBeInTheDocument()
    expect(screen.getByText('Abnormal balance direction.')).toBeInTheDocument()
    expect(screen.getByText('$5,000')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sources & Methodology' })).toHaveAttribute('href', '/sources#tool-trial-balance')
  })

  it('does not present a related standard as the source of our own threshold', async () => {
    render(
      <AnomalyCard
        anomaly={{
          account: 'Sales', type: 'Revenue', issue: 'x', amount: 1, debit: 0, credit: 1, materiality: 'material',
          rules: [{ rule: 'Revenue and expense concentration', parameters: [] }],
        }}
        index={0}
        currentType="revenue"
        isManual={false}
        onTypeChange={jest.fn()}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: /Rule, threshold and source/ }))
    expect(screen.getByText('Paciolus convention (related standard: ASC 275)')).toBeInTheDocument()
  })

  it('shows nothing for a finding without rules', () => {
    render(
      <AnomalyCard
        anomaly={{ account: 'Cash', type: 'Asset', issue: 'x', amount: 1, debit: 1, credit: 0, materiality: 'immaterial' }}
        index={0}
        currentType="asset"
        isManual={false}
        onTypeChange={jest.fn()}
      />,
    )
    expect(screen.queryByTestId('rule-basis')).not.toBeInTheDocument()
  })
})
