/**
 * SODPage gating + happy-path render tests.
 *
 * SoD has the same boundary as every other paid tool: paid/Free. Professional and Solo get the
 * upload surface; only Free sees the gate.
 */
import SODPage from '@/app/tools/sod/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useSOD } from '@/hooks/useSOD'
import { render, screen } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(),
}))

jest.mock('@/hooks/useSOD', () => ({
  useSOD: jest.fn(),
}))

jest.mock('@/utils/telemetry', () => ({
  trackEvent: jest.fn(),
}))

const mockUseAuthSession = useAuthSession as jest.Mock
const mockUseSOD = useSOD as jest.Mock

const defaultHookReturn = {
  status: 'idle' as const,
  result: null,
  rules: [],
  error: '',
  analyze: jest.fn(),
  loadRules: jest.fn(),
  exportCsv: jest.fn(),
  reset: jest.fn(),
}

describe('SODPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseSOD.mockReturnValue(defaultHookReturn)
  })

  it('renders GuestCTA for unauthenticated visitors', () => {
    mockUseAuthSession.mockReturnValue({
      user: null,
      isAuthenticated: false,
      isLoading: false,
      token: null,
    })

    render(<SODPage />)

    expect(screen.getByText('Segregation of Duties Checker')).toBeInTheDocument()
    expect(screen.getByText(/requires a verified account on a paid plan/i)).toBeInTheDocument()
  })

  it('renders UnverifiedCTA for authenticated but unverified users', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: false, tier: 'enterprise' },
      isAuthenticated: true,
      isLoading: false,
      token: 'test-token',
    })

    render(<SODPage />)

    expect(screen.getByText(/verify your email/i)).toBeInTheDocument()
  })

  it('renders the upgrade gate for Free tier only', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'free' },
      isAuthenticated: true,
      isLoading: false,
      token: 'test-token',
    })

    render(<SODPage />)

    // UpgradeGate renders a generic "Upgrade Required" heading
    expect(screen.getByRole('heading', { name: /Upgrade Required/i, level: 3 })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /view plans/i })).toHaveAttribute('href', '/pricing')
    expect(screen.queryByText(/Upload Matrices/i)).not.toBeInTheDocument()
  })

  // SoD is sold to Solo and Professional in the Terms of Service tier table, the pricing page and
  // the entitlements table. Both tiers are asserted because a single tier comparison could block
  // either one.
  it.each(['solo', 'professional'])('renders the upload surface for %s tier', (tier) => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier },
      isAuthenticated: true,
      isLoading: false,
      token: 'test-token',
    })

    render(<SODPage />)

    expect(screen.getByText('Upload Matrices')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Run SoD Analysis/i })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Upgrade Required/i })).not.toBeInTheDocument()
    expect(defaultHookReturn.loadRules).toHaveBeenCalled()
  })

  it('renders upload surface, info cards, and disclaimer for Enterprise tier', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'enterprise' },
      isAuthenticated: true,
      isLoading: false,
      token: 'test-token',
    })

    render(<SODPage />)

    // Hero
    expect(screen.getAllByText('Segregation of Duties Checker').length).toBeGreaterThanOrEqual(1)

    // loadRules fires on mount for any verified, authenticated user
    expect(defaultHookReturn.loadRules).toHaveBeenCalled()

    // Upload surface
    expect(screen.getByText('Upload Matrices')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Run SoD Analysis/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download CSV/i })).toBeInTheDocument()

    // Info cards
    expect(screen.getByText('Hardcoded Rule Library')).toBeInTheDocument()
    expect(screen.getByText('Per-User Risk Ranking')).toBeInTheDocument()
    expect(screen.getByText('Your Data')).toBeInTheDocument()

    // Disclaimer + badge + citation footer all cite COSO 2013
    expect(screen.getAllByText(/COSO 2013/i).length).toBeGreaterThanOrEqual(1)
    // Disclaimer body text is unique
    expect(screen.getByText(/segregation-of-incompatible-duties guidance/i)).toBeInTheDocument()
  })
})
