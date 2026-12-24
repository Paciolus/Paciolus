/**
 * Sprint 997 (pre-launch 6D): the settings landing page states the share-link
 * lifetime of the signed-in user's plan, from the generated plan data
 * (backend/shared/plans.json share_ttl_hours), not a fixed "48h" for everyone.
 */
import SettingsPage from '@/app/settings/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { PLANS } from '@/content/plans.generated'
import { shareLinkHours } from '@/domain/pricing'
import { render, screen, waitFor } from '@/test-utils'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(),
}))

// Sprint 1041 (36D): a plan without sharing sees the card only with a live link.
const mockApiGet = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: jest.fn(),
  apiDelete: jest.fn(),
}))

jest.mock('framer-motion', () => {
  const R = require('react')
  return {
    motion: new Proxy(
      {},
      {
        get: (_: unknown, tag: string) =>
          R.forwardRef(({ initial, animate, exit, transition, variants, whileHover, ...rest }: any, ref: any) =>
            R.createElement(tag, { ...rest, ref })
          ),
      }
    ),
    AnimatePresence: ({ children }: any) => children,
  }
})

const mockUseAuthSession = useAuthSession as jest.Mock

beforeEach(() => {
  mockApiGet.mockReset()
  mockApiGet.mockResolvedValue({ ok: true, data: [] })
})

function renderAs(tier: string) {
  mockUseAuthSession.mockReturnValue({ user: { is_verified: true, tier }, isAuthenticated: true, isLoading: false })
  render(<SettingsPage />)
}

describe('Settings landing — share-link lifetime (Sprint 997, 6D)', () => {
  it('reads the lifetimes from the plan file', () => {
    expect(shareLinkHours('professional')).toBe(PLANS.tiers.professional.entitlements.share_ttl_hours)
    expect(shareLinkHours('enterprise')).toBe(PLANS.tiers.enterprise.entitlements.share_ttl_hours)
    expect(shareLinkHours('solo')).toBe(0)
    expect(shareLinkHours('toString')).toBe(0)
  })

  it('a Professional user is told 24 hours', () => {
    renderAs('professional')
    expect(screen.getByText('Links expire after 24 hours')).toBeInTheDocument()
    expect(screen.queryByText(/48h/)).not.toBeInTheDocument()
  })

  it('an Enterprise user is told 48 hours', () => {
    renderAs('enterprise')
    expect(screen.getByText('Links expire after 48 hours')).toBeInTheDocument()
  })

  it('a Solo user does not see the export sharing card', () => {
    renderAs('solo')
    expect(screen.queryByText('Export Sharing')).not.toBeInTheDocument()
  })

  it('a Solo user with no links sees no card (Sprint 1041, 36D)', async () => {
    renderAs('solo')
    await waitFor(() => expect(mockApiGet).toHaveBeenCalledWith('/export-sharing/', undefined))
    expect(screen.queryByText('Export Sharing')).not.toBeInTheDocument()
  })

  it('a downgraded Solo user with a live link sees the card (Sprint 1041, 36D)', async () => {
    mockApiGet.mockResolvedValue({
      ok: true,
      data: [{
        id: 3, tool_name: 'ap_testing', export_format: 'pdf', shared_by_name: null,
        created_at: null, expires_at: new Date(Date.now() + 3_600_000).toISOString(), revoked_at: null,
        access_count: 0, single_use: false, has_passcode: false,
      }],
    })
    renderAs('solo')
    expect(await screen.findByText('Export Sharing')).toBeInTheDocument()
    expect(screen.getByText('Links expire automatically')).toBeInTheDocument()
  })

  it('a Professional user sees the card without asking for the list', () => {
    renderAs('professional')
    expect(screen.getByText('Export Sharing')).toBeInTheDocument()
    expect(mockApiGet).not.toHaveBeenCalled()
  })
})
