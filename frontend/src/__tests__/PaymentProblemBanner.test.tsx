/** A failed renewal is shown on every signed-in page, to the person who can fix the card. */
import { PaymentProblemBanner } from '@/components/billing/PaymentProblemBanner'
import { render, screen } from '@/test-utils'

const session = { user: { id: 1, tier: 'solo' }, isAuthenticated: true }
const fetchSubscription = jest.fn()
let subscription: object | null
let pathname: string

jest.mock('next/navigation', () => ({ usePathname: () => pathname }))
jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: () => session }))
jest.mock('@/hooks/useBilling', () => ({ useBilling: () => ({ subscription, fetchSubscription }) }))

beforeEach(() => {
  fetchSubscription.mockReset()
  session.user.tier = 'solo'
  subscription = { status: 'past_due', can_manage_payment: true }
  pathname = '/dashboard'
})

it('asks for a new card and links to billing', () => {
  render(<PaymentProblemBanner />)
  expect(screen.getByRole('status')).toHaveTextContent('Your last payment did not go through.')
  expect(screen.getByRole('link', { name: 'Update payment details' })).toHaveAttribute('href', '/settings/billing')
  expect(fetchSubscription).toHaveBeenCalledTimes(1)
})

it.each([
  ['the plan is paid up', () => { subscription = { status: 'active', can_manage_payment: true } }],
  ['a firm member cannot change the card', () => { subscription = { status: 'past_due', can_manage_payment: false } }],
  ['the lookup failed', () => { subscription = null }],
  ['the page is the billing page, which says it itself', () => { pathname = '/settings/billing' }],
])('shows nothing when %s', (_case, arrange) => {
  arrange()
  render(<PaymentProblemBanner />)
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
})

it('does not look up a free account', () => {
  session.user.tier = 'free'
  render(<PaymentProblemBanner />)
  expect(fetchSubscription).not.toHaveBeenCalled()
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
})
