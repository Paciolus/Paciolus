import { InsightRail } from '@/components/workspace/InsightRail'
import { fireEvent, render, screen } from '@/test-utils'

const mockInsights = jest.fn()
jest.mock('@/hooks/useWorkspaceInsights', () => ({ useWorkspaceInsights: () => mockInsights() }))
jest.mock('@/contexts/WorkspaceContext', () => ({
  useWorkspaceContext: () => ({
    clients: [], engagements: [], activeEngagement: { id: 1 }, insightRailCollapsed: false, toggleInsightRail: jest.fn(),
  }),
}))

const EMPTY = {
  riskSignals: [], followUpSummary: null, toolRunTrends: [], recentActivity: [], toolsCovered: 0, totalTools: 12,
  proofReadiness: { toolsWithEvidence: 0, totalTools: 12, percentage: 0, level: 'insufficient' },
  isLoading: false, hasError: false, retry: jest.fn(),
}

it('says the insights could not be loaded, rather than that there are no risk signals', () => {
  const retry = jest.fn()
  mockInsights.mockReturnValue({ ...EMPTY, hasError: true, retry })
  render(<InsightRail />)
  expect(screen.getByRole('alert')).toHaveTextContent('Insights for this engagement could not be loaded.')
  expect(screen.queryByText('No active risk signals')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(retry).toHaveBeenCalledTimes(1)
})

it('shows the figures when everything loaded', () => {
  mockInsights.mockReturnValue(EMPTY)
  render(<InsightRail />)
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(screen.getByText('No active risk signals')).toBeInTheDocument()
})
