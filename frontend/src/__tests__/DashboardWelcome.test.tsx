/**
 * The dashboard greets a brand-new account with "Welcome", not
 * "Welcome back", and says the activity rows are summaries. Kept apart from
 * DashboardPage.test.tsx (same mocks) so the two change independently.
 */
import DashboardPage from '@/app/dashboard/page'
import { render, screen, waitFor } from '@/test-utils'

const mockPush = jest.fn()
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { id: 1, email: 'test@example.com', name: 'Test User', is_verified: true, tier: 'professional' },
    token: 'test-token',
    isAuthenticated: true,
    isLoading: false,
  })),
}))

const mockToastError = jest.fn()
jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ error: mockToastError, success: jest.fn(), info: jest.fn() }),
}))

const mockApiGet = jest.fn()
const mockApiPut = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPut: (...args: unknown[]) => mockApiPut(...args),
}))

jest.mock('@/components/shared/WelcomeModal', () => ({
  WelcomeModal: () => null,
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

const sampleStats = {
  total_clients: 5,
  assessments_today: 2,
  last_assessment_date: '2026-04-29T12:00:00Z',
  total_assessments: 17,
  tool_runs_today: 3,
  total_tool_runs: 42,
  active_workspaces: 1,
  tools_used: 6,
}

const sampleActivity = [
  {
    id: 101,
    tool_name: 'journal_entry_testing',
    tool_label: 'JE Testing',
    filename: 'JE-Q1-2026.xlsx',
    record_count: 4500,
    summary: { flagged_count: 12 },
    created_at: '2026-04-29T11:30:00Z',
  },
]

const emptyStats = {
  total_clients: 0, assessments_today: 0, last_assessment_date: null, total_assessments: 0,
  tool_runs_today: 0, total_tool_runs: 0, active_workspaces: 0, tools_used: 0,
}

function serve(stats: object, activity: object[]) {
  mockApiGet.mockImplementation((endpoint: string) => {
    if (endpoint.startsWith('/dashboard/stats')) return Promise.resolve({ ok: true, status: 200, data: stats })
    if (endpoint.startsWith('/activity/tool-feed')) return Promise.resolve({ ok: true, status: 200, data: activity })
    if (endpoint === '/settings/preferences') return Promise.resolve({ ok: true, status: 200, data: { favorite_tools: [] } })
    return Promise.resolve({ ok: false, status: 404 })
  })
}

describe('DashboardPage greeting and activity note', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockApiPut.mockResolvedValue({ ok: true, status: 200, data: { favorite_tools: [] } })
  })

  it('says "Welcome", not "Welcome back", to a brand-new account', async () => {
    serve(emptyStats, [])
    render(<DashboardPage />)
    await waitFor(() => expect(mockApiGet).toHaveBeenCalledWith(expect.stringMatching(/^\/dashboard\/stats\?day_start=/), 'test-token'))
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/^Welcome, Test User/))
    expect(screen.queryByText(/Welcome back/)).toBeNull()
    expect(screen.queryByTestId('activity-summary-note')).toBeNull()
  })

  it('says "Welcome back" once the account has been used', async () => {
    serve(sampleStats, sampleActivity)
    render(<DashboardPage />)
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/^Welcome back, Test User/))
  })

  it('tells the user the activity rows are summaries, not saved results', async () => {
    serve(sampleStats, sampleActivity)
    render(<DashboardPage />)
    await waitFor(() => expect(screen.getByText('JE-Q1-2026.xlsx')).toBeInTheDocument())
    expect(screen.getByTestId('activity-summary-note')).toHaveTextContent('Summary only — re-upload to see detail.')
  })
})
