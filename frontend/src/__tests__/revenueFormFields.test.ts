/** Sprint 977: the form fields a revenue run sends besides the file. */
import { revenueFormFields } from '@/hooks/useRevenueTesting'
import { getCitation } from '@/lib/citations'

describe('revenueFormFields', () => {
  it('sends only what was entered', () => {
    expect(revenueFormFields({})).toEqual([])
    expect(revenueFormFields({ priorPeriodTotal: 0, periodEnd: '2026-12-31' })).toEqual([
      ['prior_period_total', '0'],
      ['period_end', '2026-12-31'],
    ])
  })
})

describe('getCitation (Sprint 977)', () => {
  it.each(['AS 2501', 'AS 2310', 'AS 2305', 'AS 1105', 'AS 2401', 'AS 2315', 'ASC 360', 'ASC 330'])('%s resolves', code => {
    expect(getCitation(code)?.officialUrl).toMatch(/^https:\/\//)
  })
  it('does not invent an entry', () => {
    expect(getCitation('AS 9999')).toBeUndefined()
  })
})
