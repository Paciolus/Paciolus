/**
 * The fiscal-year-end badge counts calendar days, so the year-end date itself is "soon".
 */
import { render, screen } from '@testing-library/react'
import { ClientCard } from '@/components/portfolio/ClientCard'
import type { Client } from '@/types/client'

jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: () => ({ token: 't', isAuthenticated: true }) }))

const client = {
  id: 1, user_id: 1, name: 'Acme Corp', industry: 'technology', fiscal_year_end: '12-31',
  created_at: '2026-01-05T15:00:00+00:00', updated_at: '2026-01-05T15:00:00+00:00', settings: '{}',
} as unknown as Client

afterEach(() => jest.useRealTimers())

// Local times: the suite runs in US Eastern. Year end 31 December.
it.each([
  ['on the day itself, in the evening', new Date(2026, 11, 31, 20, 30), 'FYE Soon'],
  ['30 days before (1 December)', new Date(2026, 11, 1, 23, 59), 'FYE Soon'],
  ['31 days before (30 November)', new Date(2026, 10, 30, 0, 1), 'Q4'],
  ['the day after: 364 days to go', new Date(2027, 0, 1, 9, 0), 'December 31'],
])('%s', (_name, now, label) => {
  jest.useFakeTimers().setSystemTime(now)
  render(<ClientCard client={client} index={0} />)
  expect(screen.getByText(new RegExp(label))).toBeInTheDocument()
})
