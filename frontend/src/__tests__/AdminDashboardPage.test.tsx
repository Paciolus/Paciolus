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
  uploads_this_month: 12,
  active_members_30d: 0,
  tool_usage: {},
  organization_name: 'Test Firm',
}

const USAGE = [{ user_id: 1, user_name: 'Olive Owner', uploads: 12 }]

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

  it('keeps Total Members, Uploads and the member usage table', async () => {
    render(<AdminDashboardPage />)
    await screen.findByText('3')
    expect(screen.getByText('Total Members')).toBeInTheDocument()
    expect(screen.getAllByText('Uploads (30d)').length).toBeGreaterThanOrEqual(1)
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
    // "Top Tool" remains only as the member table's column header, not as an overview card.
    expect(screen.getAllByText('Top Tool')).toHaveLength(1)
    expect(screen.getByText('Top Tool').tagName).toBe('TH')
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
