/**
 * Team Dashboard page: team activity history is parked (owner decision
 * 2026-12-23) because nothing records team activity yet. The page keeps
 * Total Members, Uploads and the member usage table, and shows no Team
 * Activity section, no Export CSV button and no "Active (30d)" or "Top Tool"
 * overview cards.
 *
 * Sprint 1079: the page runs with the real useAdminDashboard hook; only the API client is
 * mocked, with the bodies the /admin routes send.
 */
import AdminDashboardPage from '@/app/settings/admin-dashboard/page'
import { render, screen, within } from '@/test-utils'
import seededFirm from './fixtures/team-dashboard-responses.json'

const mockApiGet = jest.fn()
const mockApiDownload = jest.fn()

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>
})

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ token: 'test-token', isAuthenticated: true, isLoading: false })),
}))

jest.mock('@/components/shared/FeatureGate', () => ({
  FeatureGate: ({ children }: any) => <>{children}</>,
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children, className }: any) => <div className={className}>{children}</div>,
}))

jest.mock('@/utils/apiClient', () => ({
  ...jest.requireActual('@/utils/apiClient'),
  apiGet: (...args: unknown[]) => mockApiGet(...args),
}))

jest.mock('@/utils/downloadAdapter', () => ({
  ...jest.requireActual('@/utils/downloadAdapter'),
  apiDownload: (...args: unknown[]) => mockApiDownload(...args),
}))

const OVERVIEW = {
  total_members: 3,
  uploads_this_period: 123,
  uploads_limit: 500,
  active_members_30d: 0,
  tool_usage: {},
  organization_name: 'Test Firm',
}

const USAGE = [
  {
    user_id: 1,
    user_name: 'Olive Owner',
    analyses_run: 14,
    top_tool: 'AP Testing',
    last_active: '2026-12-20T15:00:00Z',
  },
]

/** The body each /admin route answers with. */
function mockApi(overview: unknown = OVERVIEW, usage: unknown = USAGE) {
  mockApiGet.mockImplementation(async (path: string) => {
    if (path === '/admin/overview') return { data: overview, ok: true, status: 200 }
    if (path === '/admin/usage-by-member') return { data: usage, ok: true, status: 200 }
    return { data: null, ok: false, status: 501, error: 'Team activity history is not available yet.' }
  })
}

/** The member table's cell under a column header, for one row. */
function cell(row: HTMLElement, header: string) {
  const headers = screen.getAllByRole('columnheader').map(h => h.textContent)
  const index = headers.indexOf(header)
  expect(index).toBeGreaterThanOrEqual(0)
  return within(row).getAllByRole('cell')[index]
}

describe('Team Dashboard', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockApi()
  })

  it('shows the member name the API sends under a Member header', async () => {
    render(<AdminDashboardPage />)
    const row = (await screen.findByText('Olive Owner')).closest('tr') as HTMLElement
    expect(cell(row, 'Member')).toHaveTextContent('Olive Owner')
    expect(screen.queryByRole('columnheader', { name: 'Email' })).not.toBeInTheDocument()
  })

  it('shows the metered count against the plan allowance', async () => {
    render(<AdminDashboardPage />)
    const card = (await screen.findByText('123 of 500')).parentElement as HTMLElement
    expect(within(card).getByText('Uploads this period')).toBeInTheDocument()
  })

  it('shows the count alone on an unlimited plan', async () => {
    mockApi({ ...OVERVIEW, uploads_limit: 0 })
    render(<AdminDashboardPage />)
    const card = (await screen.findByText('123')).parentElement as HTMLElement
    expect(within(card).getByText('Uploads this period')).toBeInTheDocument()
  })

  it('shows analyses run, top tool and last active, and says what they count', async () => {
    render(<AdminDashboardPage />)
    const row = (await screen.findByText('Olive Owner')).closest('tr') as HTMLElement
    expect(cell(row, 'Analyses run')).toHaveTextContent(/^14$/)
    expect(cell(row, 'Top tool')).toHaveTextContent('AP Testing')
    expect(cell(row, 'Last active')).toHaveTextContent(new Date(USAGE[0].last_active).toLocaleDateString())
    expect(
      screen.getByText(/including failed runs, so these numbers won't add up to Uploads this period/)
    ).toBeInTheDocument()
  })

  it('lists a member with no runs, with 0 and no top tool or date', async () => {
    mockApi(OVERVIEW, [
      ...USAGE,
      { user_id: 2, user_name: 'Max Member', analyses_run: 0, top_tool: null, last_active: null },
    ])
    render(<AdminDashboardPage />)
    const row = (await screen.findByText('Max Member')).closest('tr') as HTMLElement
    expect(cell(row, 'Analyses run')).toHaveTextContent(/^0$/)
    expect(cell(row, 'Top tool')).toHaveTextContent('—')
    expect(cell(row, 'Last active')).toHaveTextContent('—')
    expect(screen.getByText('Olive Owner')).toBeInTheDocument()
  })

  it('shows a seeded firm the numbers the API sends it', async () => {
    // The bodies the backend returns for a real firm: test_sprint1082_team_dashboard_end_to_end.py.
    mockApi(seededFirm.overview, seededFirm.usage_by_member)
    render(<AdminDashboardPage />)
    expect(await screen.findByText('4 of 500')).toBeInTheDocument()
    for (const member of seededFirm.usage_by_member) {
      const row = screen.getByText(member.user_name).closest('tr') as HTMLElement
      expect(cell(row, 'Analyses run')).toHaveTextContent(new RegExp(`^${member.analyses_run}$`))
      expect(cell(row, 'Top tool')).toHaveTextContent(member.top_tool)
      expect(cell(row, 'Last active')).toHaveTextContent(new Date(member.last_active).toLocaleDateString())
    }
    expect(screen.queryByText('—')).not.toBeInTheDocument()
  })

  it('keeps Total Members, Uploads and the member usage table', async () => {
    render(<AdminDashboardPage />)
    await screen.findByText('3')
    expect(screen.getByText('Total Members')).toBeInTheDocument()
    expect(screen.getByText('Uploads this period')).toBeInTheDocument()
    expect(screen.queryByText(/30d/)).not.toBeInTheDocument()
    expect(screen.getByText('Usage by Member')).toBeInTheDocument()
    expect(mockApiGet).toHaveBeenCalledWith('/admin/overview', 'test-token')
    expect(mockApiGet).toHaveBeenCalledWith('/admin/usage-by-member', 'test-token')
  })

  it('shows no Team Activity section, Export CSV button or activity-fed cards', async () => {
    render(<AdminDashboardPage />)
    await screen.findByText('3')
    expect(screen.queryByText('Team Activity')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /export csv/i })).not.toBeInTheDocument()
    expect(screen.queryByText('Active (30d)')).not.toBeInTheDocument()
    // "Top tool" remains only as the member table's column header, not as an overview card.
    expect(screen.getAllByText('Top tool')).toHaveLength(1)
    expect(screen.getByText('Top tool').tagName).toBe('TH')
    expect(screen.queryByText('No activity in this period.')).not.toBeInTheDocument()
    expect(screen.queryByPlaceholderText(/filter by/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/activity/i)).not.toBeInTheDocument()
  })

  it('does not call the team activity routes', async () => {
    render(<AdminDashboardPage />)
    await screen.findByText('3')
    expect(mockApiGet.mock.calls.map(call => call[0]).sort()).toEqual(['/admin/overview', '/admin/usage-by-member'])
    expect(mockApiDownload).not.toHaveBeenCalled()
  })
})
