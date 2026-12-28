/**
 * Sprint 1042 (pre-launch order 36E): the expiry countdown reads share times as UTC.
 *
 * The API now writes created_at / expires_at with "+00:00". This runs in US Eastern
 * with a fixed clock: 24 hours left shows "24h 0m". The same time without the
 * offset (what the API used to send) would read as local time and show 29 hours.
 *
 * The zone is set in jest.config.js. Setting process.env.TZ in this file does not
 * work: Jest gives each test file a sandbox copy of process.env. The first test
 * checks that the zone is in effect.
 */

import ExportSharingPage from '@/app/settings/shares/page'
import { render, screen, waitFor } from '@/test-utils'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { tier: 'professional', is_verified: true }, token: 'tok', isAuthenticated: true, isLoading: false }),
}))
const mockApiGet = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: jest.fn(),
  apiDelete: jest.fn(),
}))

const NOW = Date.parse('2026-12-24T15:00:00Z')

describe('share expiry countdown in a non-UTC time zone', () => {
  beforeEach(() => {
    jest.spyOn(Date, 'now').mockReturnValue(NOW)
  })
  afterEach(() => {
    jest.restoreAllMocks()
  })

  it('runs in a zone where an offset-less time would be misread', () => {
    expect(new Date('2026-12-25T15:00:00').getTime()).toBe(Date.parse('2026-12-25T20:00:00Z'))
  })

  it('shows the right remaining time for a UTC time with an offset', async () => {
    mockApiGet.mockResolvedValue({
      ok: true,
      data: [{
        id: 1, tool_name: 'ap_testing', export_format: 'pdf', shared_by_name: null,
        created_at: '2026-12-24T15:00:00+00:00', expires_at: '2026-12-25T15:00:00+00:00', revoked_at: null,
        access_count: 0, single_use: false, has_passcode: false,
      }],
    })
    render(<ExportSharingPage />)
    await waitFor(() => expect(screen.getByText('ap_testing')).toBeInTheDocument())
    expect(screen.getByText('24h 0m')).toBeInTheDocument()
    expect(screen.queryByText('29h 0m')).not.toBeInTheDocument()
  })
})
