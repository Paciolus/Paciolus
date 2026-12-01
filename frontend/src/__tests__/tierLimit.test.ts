/**
 * Sprint 903 (A8): a plan limit (403 TIER_LIMIT_EXCEEDED) reads as what it is,
 * with frontend-owned copy keyed by resource — never "Access denied".
 */
import { tierLimitFromBody, tierLimitNotice } from '@/utils/tierLimit'
import { codedErrorMessage } from '@/utils/transport'
import { classifyTrialBalanceFailure } from '@/utils/trialBalanceUpload'
import { uploadFetch } from '@/utils/uploadTransport'

const limit = (resource: string, extra: Record<string, unknown> = {}) => ({
  code: 'TIER_LIMIT_EXCEEDED',
  message: 'backend text',
  resource,
  current_tier: 'free',
  upgrade_url: '/pricing',
  ...extra,
})

describe('tierLimitNotice', () => {
  it('names Solo and its price for a Free export, and keeps results on screen', () => {
    const n = tierLimitNotice(limit('export'))!
    expect(n.message).toBe(
      'PDF, Excel and CSV exports are on Solo ($100/mo). Your results stay on screen until you leave this page.',
    )
    expect(n.showPlans).toBe(true)
  })

  it('states the free upload allowance from the plan file', () => {
    expect(tierLimitNotice(limit('uploads'))!.message).toBe("You've used this month's 10 free uploads.")
  })

  it('gives a paid user the reset date and a contact, not an upgrade', () => {
    const n = tierLimitNotice(limit('uploads', { current_tier: 'solo', resets_on: '2027-01-14' }))!
    expect(n.message).toBe(
      "You've used this month's uploads. Your allowance resets on January 14, 2027. Need more? Contact sales@paciolus.com.",
    )
    expect(n.showPlans).toBe(false)
  })

  it('ignores other errors', () => {
    expect(tierLimitNotice({ code: 'EMAIL_NOT_VERIFIED' })).toBeNull()
    expect(tierLimitNotice('TIER_LIMIT_EXCEEDED')).toBeNull()
    expect(tierLimitNotice(null)).toBeNull()
  })

  it('reads the legacy { detail } body shape', () => {
    expect(tierLimitFromBody({ detail: limit('tool_access') })!.message).toMatch(/^This tool is on Solo/)
  })

  it('is what codedErrorMessage returns for a plan limit', () => {
    expect(codedErrorMessage(limit('export'))).toMatch(/^PDF, Excel and CSV exports are on Solo/)
  })
})

describe('trial balance upload hitting the Free upload cap', () => {
  const realFetch = global.fetch
  afterEach(() => {
    global.fetch = realFetch
  })

  it('classifies as tier_limit with a plans link, not "Access denied."', async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: false,
      status: 403,
      json: async () => ({ detail: limit('uploads') }),
    }) as unknown as typeof fetch
    const raw = await uploadFetch('/audit/trial-balance', new FormData(), null)
    const outcome = classifyTrialBalanceFailure(raw)
    expect(outcome).toEqual({
      kind: 'tier_limit',
      message: "You've used this month's 10 free uploads.",
      showPlans: true,
    })
  })
})

describe('export download on the Free plan', () => {
  const realFetch = global.fetch
  afterEach(() => {
    global.fetch = realFetch
  })

  it('returns the export notice instead of "Access denied"', async () => {
    const { apiDownload } = await import('@/utils/downloadAdapter')
    global.fetch = jest.fn().mockResolvedValue({
      ok: false,
      status: 403,
      headers: { get: () => null },
      json: async () => ({ detail: limit('export') }),
    }) as unknown as typeof fetch
    const result = await apiDownload('/export/memo', null, { method: 'POST', body: {} })
    expect(result.ok).toBe(false)
    expect(result.error).toMatch(/^PDF, Excel and CSV exports are on Solo/)
  })
})
