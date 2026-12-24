/**
 * Team Dashboard page: team activity history is parked (owner decision
 * 2026-12-23) because nothing records team activity yet. The page keeps
 * Total Members, Uploads and the member usage table, and shows no Team
 * Activity section, no Export CSV button and no "Active (30d)" or "Top Tool"
 * overview cards.
 */
import AdminDashboardPage from '@/app/settings/admin-dashboard/page'
import { render, screen } from '@/test-utils'

const mockFetchOverview = jest.fn()
const mockFetchUsageByMember = jest.fn()
const mockFetchTeamActivity = jest.fn()
const mockExportActivityCsv = jest.fn()

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>
})

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ isAuthenticated: true, isLoading: false })),
}))

jest.mock('@/components/shared/FeatureGate', () => ({
  FeatureGate: ({ children }: any) => <>{children}</>,
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children, className }: any) => <div className={className}>{children}</div>,
}))

jest.mock('@/hooks/useAdminDashboard', () => ({
  useAdminDashboard: () => ({
    overview: {
      total_members: 3,
      total_uploads_30d: 12,
      active_members_30d: 0,
      top_tool: null,
    },
    teamActivity: [],
    memberUsage: [],
    isLoading: false,
    error: null,
    fetchOverview: mockFetchOverview,
    fetchTeamActivity: mockFetchTeamActivity,
    fetchUsageByMember: mockFetchUsageByMember,
    exportActivityCsv: mockExportActivityCsv,
  }),
}))

describe('Team Dashboard', () => {
  beforeEach(() => jest.clearAllMocks())

  it('keeps Total Members, Uploads and the member usage table', () => {
    render(<AdminDashboardPage />)
    expect(screen.getByText('Total Members')).toBeInTheDocument()
    expect(screen.getAllByText('Uploads (30d)').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Usage by Member')).toBeInTheDocument()
    expect(mockFetchOverview).toHaveBeenCalled()
    expect(mockFetchUsageByMember).toHaveBeenCalled()
  })

  it('shows no Team Activity section, Export CSV button or activity-fed cards', () => {
    render(<AdminDashboardPage />)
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

  it('does not call the team activity routes', () => {
    render(<AdminDashboardPage />)
    expect(mockFetchTeamActivity).not.toHaveBeenCalled()
    expect(mockExportActivityCsv).not.toHaveBeenCalled()
  })
})
