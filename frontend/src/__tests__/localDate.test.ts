import { localIsoDate } from '@/utils/localDate'

// The suite runs in US Eastern: 9:30 pm on 31 December is already 1 January in UTC.
it("is the user's calendar date, not the UTC date", () => {
  const evening = new Date(2026, 11, 31, 21, 30)
  expect(evening.toISOString().slice(0, 10)).toBe('2027-01-01')
  expect(localIsoDate(evening)).toBe('2026-12-31')
})

it('pads single-digit months and days', () => {
  expect(localIsoDate(new Date(2026, 2, 5, 0, 5))).toBe('2026-03-05')
})
