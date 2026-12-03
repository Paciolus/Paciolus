/**
 * Sprint 689e: Form1099Page gating + happy-path render tests.
 */
import Form1099Page from '@/app/tools/form-1099/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useForm1099 } from '@/hooks/useForm1099'
import { FORM_1099_TAX_FIGURES_BANNER } from '@/content/tax-figures'
import { fireEvent, render, screen } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(),
}))

jest.mock('@/hooks/useForm1099', () => ({
  useForm1099: jest.fn(),
  // Sprint 912: supported tax years come from the backend.
  useForm1099SupportedYears: jest.fn(() => ({
    supported: { tax_years: [2025], note: 'Tax year 2026 (the $2,000 thresholds) opens once its figures are confirmed.' },
    loaded: true,
  })),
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

  // Sprint 912 (launch review AE-2 fallback)
  describe('tax year 2025 only', () => {
    beforeEach(() => {
      mockUseAuthSession.mockReturnValue({
        user: { is_verified: true, tier: 'professional' }, isAuthenticated: true, isLoading: false, token: 't',
      })
    })

    it('labels the tool and states the supported tax years before upload', () => {
      render(<Form1099Page />)
      expect(screen.getByText(/Tax year 2025 only/)).toBeInTheDocument()
      const notice = screen.getByTestId('form1099-supported-years')
      expect(notice).toHaveTextContent('Tax year supported in the app: 2025')
      expect(notice).toHaveTextContent(/2026 .* opens once its figures are confirmed/)
    })

    it('explains an unsupported tax year before the run and blocks it', () => {
      render(<Form1099Page />)
      fireEvent.change(screen.getByLabelText('Tax year'), { target: { value: '2026' } })
      const alert = screen.getByTestId('form1099-unsupported-year')
      expect(alert).toHaveTextContent('Tax year 2026 cannot be reviewed in the app yet')
      expect(alert).toHaveTextContent('for tax year 2025 only')
      expect(screen.getByRole('button', { name: /Prepare 1099 Candidates/i })).toBeDisabled()
      expect(screen.getByRole('button', { name: /Download CSV/i })).toBeDisabled()
    })

    it('shows no year message for 2025', () => {
      render(<Form1099Page />)
      fireEvent.change(screen.getByLabelText('Tax year'), { target: { value: '2025' } })
      expect(screen.queryByTestId('form1099-unsupported-year')).not.toBeInTheDocument()
    })
  })
})
