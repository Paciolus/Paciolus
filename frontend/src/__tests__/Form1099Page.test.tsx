/**
 * Sprint 689e: Form1099Page gating + happy-path render tests.
 */
import Form1099Page from '@/app/tools/form-1099/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useForm1099 } from '@/hooks/useForm1099'
import { useTaxFigureSources } from '@/hooks/useTaxFigureSources'
import { FORM_1099_TAX_FIGURES_BANNER } from '@/content/tax-figures'
import { render, screen } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(),
}))

jest.mock('@/hooks/useForm1099', () => ({
  useForm1099: jest.fn(),
}))

// Sprint 1134: the tax years come from the backend; the page tests set them.
jest.mock('@/hooks/useTaxYear', () => ({
  useBuiltInTaxYear: jest.fn(() => ({
    status: 'ready',
    options: [
      { year: 2027, label: '2027 (awaiting sign-off)', disabled: true },
      { year: 2026, label: '2026', disabled: false },
      { year: 2025, label: '2025', disabled: false },
    ],
    year: 2025,
    setYear: jest.fn(),
    note: 'Each year needs a sign-off.',
    retry: jest.fn(),
  })),
}))

// Sprint 860: the Sources panel reads its own endpoint.
jest.mock('@/hooks/useTaxFigureSources', () => ({
  useTaxFigureSources: jest.fn(() => ({ sources: null, error: '', loading: true })),
}))

jest.mock('@/utils/telemetry', () => ({
  trackEvent: jest.fn(),
}))

const mockUseAuthSession = useAuthSession as jest.Mock
const mockUseHook = useForm1099 as jest.Mock

const defaultHookReturn = {
  status: 'idle' as const,
  result: null,
  error: '',
  analyze: jest.fn(),
  exportCsv: jest.fn(),
  reset: jest.fn(),
}

describe('Form1099Page', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseHook.mockReturnValue(defaultHookReturn)
  })

  it('renders GuestCTA for unauthenticated visitors', () => {
    mockUseAuthSession.mockReturnValue({ user: null, isAuthenticated: false, isLoading: false, token: null })
    render(<Form1099Page />)
    expect(screen.getByText('1099 Vendor Threshold Review')).toBeInTheDocument()
    expect(screen.getByText(/requires a verified account/i)).toBeInTheDocument()
  })

  it('renders UnverifiedCTA for authenticated but unverified users', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: false, tier: 'solo' }, isAuthenticated: true, isLoading: false, token: 't',
    })
    render(<Form1099Page />)
    expect(screen.getByText(/verify your email/i)).toBeInTheDocument()
  })

  it('renders upgrade gate for FREE tier', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'free' }, isAuthenticated: true, isLoading: false, token: 't',
    })
    render(<Form1099Page />)
    expect(screen.getByText('Upgrade Required')).toBeInTheDocument()
    expect(screen.queryByText(/Upload Vendors and Payments/i)).not.toBeInTheDocument()
  })

  it('renders upload surface + info cards + disclaimer for paid tiers', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'professional' }, isAuthenticated: true, isLoading: false, token: 't',
    })
    render(<Form1099Page />)
    expect(screen.getAllByText('1099 Vendor Threshold Review').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Upload Vendors and Payments')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Prepare 1099 Candidates/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download CSV/i })).toBeInTheDocument()
    // Sprint 837: card renamed — thresholds are now selected by tax year.
    expect(screen.getByText('Thresholds by Tax Year')).toBeInTheDocument()
    expect(screen.getByText('Processor Safe-Harbor')).toBeInTheDocument()
    expect(screen.getByText('Your Data')).toBeInTheDocument()
    expect(screen.getByText(/corporate \/ processor safe-harbors/i)).toBeInTheDocument()
  })

  // Sprint 856 (793b): the tax-figures banner is shown and cannot be dismissed.
  it('shows the non-dismissible tax-figures banner for paid tiers', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'professional' }, isAuthenticated: true, isLoading: false, token: 't',
    })
    render(<Form1099Page />)
    const banner = screen.getByRole('note', { name: /tax figures notice/i })
    expect(banner).toHaveTextContent(FORM_1099_TAX_FIGURES_BANNER)
    expect(banner.querySelector('button')).toBeNull()
  })

  // Sprint 860: each figure's source is on the page, for the selected tax year.
  it('shows the Sources panel for paid tiers', () => {
    mockUseAuthSession.mockReturnValue({
      user: { is_verified: true, tier: 'professional' }, isAuthenticated: true, isLoading: false, token: 't',
    })
    render(<Form1099Page />)
    expect(screen.getByText('Sources of the statutory figures')).toBeInTheDocument()
    expect(useTaxFigureSources).toHaveBeenCalledWith('form_1099', 2025)
  })
})
