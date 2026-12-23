/**
 * Pricing Launch Checkout Page Tests
 *
 * Tests the checkout page rendering, seat stepper, promo code input,
 * price breakdown, and interaction logic.
 */
import React from 'react'
import CheckoutPage from '@/app/(auth)/checkout/page'
import { render, screen, fireEvent, waitFor } from '@/test-utils'

// ── Mocks ─────────────────────────────────────────────────────────

const mockCreateCheckoutSession = jest.fn()
type MockSubscription = { id?: number; tier: string; status: string; trial_eligible?: boolean; trial_days?: number }
// No subscription yet: the backend answers {tier, status: 'active'} with no id, and
// (Sprint 997) its own trial answer for the account.
const NEW_ACCOUNT: MockSubscription = { tier: 'free', status: 'active', trial_eligible: true, trial_days: 7 }
const mockUseBilling: { subscription: MockSubscription | null; [k: string]: unknown } = {
  subscription: NEW_ACCOUNT,
  usage: null,
  isLoading: false,
  error: null,
  fetchSubscription: jest.fn(),
  fetchUsage: jest.fn(),
  createCheckoutSession: mockCreateCheckoutSession,
  cancelSubscription: jest.fn(),
  reactivateSubscription: jest.fn(),
  getPortalUrl: jest.fn(),
  addSeats: jest.fn(),
  removeSeats: jest.fn(),
}

jest.mock('@/hooks/useBilling', () => ({
  useBilling: () => mockUseBilling,
}))

jest.mock('framer-motion', () => {
  const R = require('react')
  return {
    motion: new Proxy(
      {},
      {
        get: (_: unknown, tag: string) =>
          R.forwardRef(
            (
              {
                initial,
                animate,
                exit,
                transition,
                variants,
                whileHover,
                whileInView,
                whileTap,
                viewport,
                layout,
                layoutId,
                ...rest
              }: any,
              ref: any
            ) => R.createElement(tag, { ...rest, ref })
          ),
      }
    ),
    AnimatePresence: ({ children }: any) => children,
  }
})

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  )
})

// Mock useSearchParams with controllable return value
let mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
jest.mock('next/navigation', () => ({
  useSearchParams: () => mockSearchParams,
}))


// Sprint 858: Professional/Enterprise are sales-only while
// SELF_SERVE_TEAM_TIERS_ENABLED is off. The checkout-mechanics tests below run
// with the flag "on" (as Sprint 853 will ship it); the sales-only block turns it off.
let mockTeamTiersOn = true
jest.mock('@/domain/pricing', () => {
  const actual = jest.requireActual('@/domain/pricing')
  return {
    ...actual,
    isSelfServePlan: (id: string) => mockTeamTiersOn || actual.isSelfServePlan(id),
  }
})

describe('PricingLaunchCheckout', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockTeamTiersOn = true
    mockUseBilling.error = null
    mockUseBilling.isLoading = false
    mockCreateCheckoutSession.mockResolvedValue('https://checkout.stripe.com/test')
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    mockUseBilling.fetchSubscription = jest.fn().mockResolvedValue(NEW_ACCOUNT)
  })

  // ── Plan summary rendering ────────────────────────────────

  it('renders Solo plan summary for plan=solo', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Solo')).toBeInTheDocument()
  })

  it('renders Professional plan summary for plan=professional', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Professional')).toBeInTheDocument()
  })

  // ── Price display ────────────────────────────────────────

  it('displays monthly price correctly for solo', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    const priceElements = screen.getAllByText('$100/mo')
    expect(priceElements.length).toBeGreaterThanOrEqual(1)
  })

  it('displays annual price correctly for professional', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=annual')
    render(<CheckoutPage />)
    const priceElements = screen.getAllByText('$5,000/yr')
    expect(priceElements.length).toBeGreaterThanOrEqual(1)
  })

  // ── Seat stepper visibility ─────────────────────────────

  it('shows seat stepper for professional plan', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Additional Seats')).toBeInTheDocument()
  })

  it('does not show seat stepper for solo plan', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.queryByText('Additional Seats')).not.toBeInTheDocument()
  })

  // ── Seat stepper interaction ────────────────────────────

  it('increments seat count when add button clicked', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    const addButton = screen.getByLabelText('Add seat')
    fireEvent.click(addButton)
    // After clicking, the seat counter span should show 1
    // The counter is in a span with tabular-nums class between - and + buttons
    const seatDisplay = screen.getByLabelText('Add seat').previousElementSibling
    expect(seatDisplay?.textContent?.trim()).toBe('1')
  })

  it('decrements seat count when remove button clicked', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly&seats=3')
    render(<CheckoutPage />)
    const removeButton = screen.getByLabelText('Remove seat')
    fireEvent.click(removeButton)
    // After clicking, the seat counter should show 2
    const addButton = screen.getByLabelText('Add seat')
    const seatDisplay = addButton.previousElementSibling
    expect(seatDisplay?.textContent?.trim()).toBe('2')
  })

  it('max additional seats is 13 for professional plan', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly&seats=13')
    render(<CheckoutPage />)
    const addButton = screen.getByLabelText('Add seat')
    expect(addButton).toBeDisabled()
  })

  // ── Promo code input ────────────────────────────────────

  it('renders promo code input', () => {
    render(<CheckoutPage />)
    expect(screen.getByLabelText('Promo Code')).toBeInTheDocument()
  })

  it('accepts MONTHLY20 for monthly interval', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    const input = screen.getByPlaceholderText('Enter code')
    fireEvent.change(input, { target: { value: 'MONTHLY20' } })
    const applyBtn = screen.getByRole('button', { name: 'Apply' })
    fireEvent.click(applyBtn)
    // Should show the applied code
    expect(screen.getByText('MONTHLY20')).toBeInTheDocument()
  })

  it('rejects ANNUAL10 for monthly interval', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    const input = screen.getByPlaceholderText('Enter code')
    fireEvent.change(input, { target: { value: 'ANNUAL10' } })
    const applyBtn = screen.getByRole('button', { name: 'Apply' })
    fireEvent.click(applyBtn)
    // Should show error
    expect(screen.getByRole('alert')).toBeInTheDocument()
  })

  // ── Price breakdown ─────────────────────────────────────

  it('shows base price in breakdown', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Price Breakdown')).toBeInTheDocument()
    expect(screen.getByText('Professional plan')).toBeInTheDocument()
  })

  it('shows seat cost in breakdown when seats added', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly&seats=3')
    render(<CheckoutPage />)
    expect(screen.getByText(/3 additional seats/)).toBeInTheDocument()
  })

  // ── CTA button ──────────────────────────────────────────

  it('shows "Continue to Checkout" button', () => {
    render(<CheckoutPage />)
    expect(screen.getByRole('button', { name: 'Continue to Checkout' })).toBeInTheDocument()
  })

  // ── Invalid plan param → error state ────────────────────

  it('shows error for invalid plan param', () => {
    mockSearchParams = new URLSearchParams('plan=platinum&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Invalid Plan')).toBeInTheDocument()
  })

  // ── Missing plan param → error state ────────────────────

  it('shows error when plan param is missing', () => {
    mockSearchParams = new URLSearchParams('interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText('Invalid Plan')).toBeInTheDocument()
  })

  // ── URL params parsed correctly ─────────────────────────

  it('parses interval param from URL', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=annual')
    render(<CheckoutPage />)
    const priceElements = screen.getAllByText('$1,000/yr')
    expect(priceElements.length).toBeGreaterThanOrEqual(1)
  })

  it('parses seats param from URL', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly&seats=5')
    render(<CheckoutPage />)
    // Verify seats are parsed by checking the seat counter display
    const addButton = screen.getByLabelText('Add seat')
    const seatDisplay = addButton.previousElementSibling
    expect(seatDisplay?.textContent?.trim()).toBe('5')
  })

  // ── Annual savings copy ─────────────────────────────────

  it('shows annual savings info for annual plans', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=annual')
    render(<CheckoutPage />)
    expect(screen.getByText(/Annual billing saves ~17%/)).toBeInTheDocument()
  })

  // ── API error display ───────────────────────────────────

  it('displays API error when present', () => {
    mockUseBilling.error = 'Something went wrong'
    render(<CheckoutPage />)
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')
  })

  // ── Stripe redirect text ────────────────────────────────

  it('shows Stripe redirect notice', () => {
    render(<CheckoutPage />)
    expect(screen.getByText(/redirected to our secure payment partner, Stripe/)).toBeInTheDocument()
  })

  // ── Back to plans link ──────────────────────────────────

  it('has "Back to Plans" link', () => {
    render(<CheckoutPage />)
    expect(screen.getByText('Back to Plans')).toBeInTheDocument()
  })

  // ── Seats included display ──────────────────────────────

  it('shows base seats included for professional plan', () => {
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText(/7 seats included/)).toBeInTheDocument()
  })

  it('shows base seat included for solo plan', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.getByText(/1 seat included/)).toBeInTheDocument()
  })

  // Sprint 842: trial + auto-renewal terms before the card is collected
  it('discloses card required, the charge amount and the charge date', () => {
    jest.useFakeTimers().setSystemTime(new Date('2026-10-24T12:00:00Z'))
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    const box = screen.getByTestId('trial-disclosure')
    expect(box).toHaveTextContent(/A card is required/)
    expect(box).toHaveTextContent(/October 31, 2026/)
    expect(box).toHaveTextContent(/\$100/)
    expect(box).toHaveTextContent(/every month until you cancel/)
    jest.useRealTimers()
  })

  it('existing subscribers are told there is no trial (PR #234 review)', () => {
    // Even if the account never trialled, a live subscription gets no trial.
    mockUseBilling.subscription = { id: 9, tier: 'solo', status: 'active', trial_eligible: true, trial_days: 7 }
    mockSearchParams = new URLSearchParams('plan=professional&interval=monthly')
    render(<CheckoutPage />)
    const box = screen.getByTestId('trial-disclosure')
    expect(box).toHaveTextContent(/there is no free trial/)
    expect(box).not.toHaveTextContent(/won.t be charged today/)
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  // Sprint 997 (6A): one trial per account. Someone who used it, cancelled and buys
  // again is charged at once, so the screen must not promise a trial.
  it('an account that used its trial and then cancelled is not promised a trial', () => {
    mockUseBilling.subscription = { id: 4, tier: 'solo', status: 'canceled', trial_eligible: false, trial_days: 0 }
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    const box = screen.getByTestId('trial-disclosure')
    expect(box).toHaveTextContent(/already used its free trial/)
    expect(box).toHaveTextContent(/is charged today/)
    expect(box).not.toHaveTextContent(/won.t be charged today/)
    expect(box).not.toHaveTextContent(/day free trial/)
    expect(screen.getByRole('heading', { name: 'Charge and renewal' })).toBeInTheDocument()
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  it('a used trial with no subscription record is not promised a trial either', () => {
    mockUseBilling.subscription = { tier: 'free', status: 'active', trial_eligible: false, trial_days: 0 }
    render(<CheckoutPage />)
    expect(screen.getByTestId('trial-disclosure')).not.toHaveTextContent(/won.t be charged today/)
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  it("dates the first charge from the server's trial length", () => {
    jest.useFakeTimers().setSystemTime(new Date('2026-10-24T12:00:00Z'))
    mockUseBilling.subscription = { ...NEW_ACCOUNT, trial_days: 14 }
    render(<CheckoutPage />)
    const box = screen.getByTestId('trial-disclosure')
    expect(box).toHaveTextContent(/14-day free trial/)
    expect(box).toHaveTextContent(/November 7, 2026/)
    mockUseBilling.subscription = NEW_ACCOUNT
    jest.useRealTimers()
  })

  it('shows nothing definite while the subscription is loading', () => {
    mockUseBilling.subscription = null
    render(<CheckoutPage />)
    expect(screen.getByTestId('trial-disclosure')).toHaveTextContent(/Checking your billing terms/)
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  it('keeps Continue disabled until the terms load (council 2026-11-25 D-3)', () => {
    mockUseBilling.subscription = null
    render(<CheckoutPage />)
    expect(screen.getByRole('button', { name: 'Continue to Checkout' })).toBeDisabled()
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  it('offers a retry and sign-in when the terms cannot load (council 2026-11-25 D-3)', async () => {
    mockUseBilling.subscription = null
    mockUseBilling.fetchSubscription = jest.fn().mockResolvedValue(null)
    render(<CheckoutPage />)
    const failed = await screen.findByTestId('terms-load-failed')
    expect(failed).toHaveTextContent(/checkout is paused/)
    expect(screen.getByRole('button', { name: 'Continue to Checkout' })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(mockUseBilling.fetchSubscription).toHaveBeenCalledTimes(2))
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login')
    mockUseBilling.subscription = NEW_ACCOUNT
  })

  it('enables Continue once the terms have loaded', () => {
    render(<CheckoutPage />)
    expect(screen.getByRole('button', { name: 'Continue to Checkout' })).toBeEnabled()
  })

  it('states the annual renewal interval', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=annual')
    render(<CheckoutPage />)
    expect(screen.getByTestId('trial-disclosure')).toHaveTextContent(/every year until you cancel/)
  })
})

describe('PricingLaunchCheckout — sales-only plans (Sprint 858)', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockTeamTiersOn = false
    mockUseBilling.error = null
  })

  it.each(['professional', 'enterprise'])('plan=%s shows Contact us instead of a checkout', (plan) => {
    mockSearchParams = new URLSearchParams(`plan=${plan}&interval=monthly`)
    render(<CheckoutPage />)
    expect(screen.getByTestId('sales-only-plan')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Contact us' })).toHaveAttribute('href', '/contact?inquiry=Organization')
    expect(screen.queryByRole('button', { name: /Continue to Checkout/i })).not.toBeInTheDocument()
    expect(mockCreateCheckoutSession).not.toHaveBeenCalled()
  })

  it('plan=solo still offers checkout', () => {
    mockSearchParams = new URLSearchParams('plan=solo&interval=monthly')
    render(<CheckoutPage />)
    expect(screen.queryByTestId('sales-only-plan')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Continue to Checkout/i })).toBeInTheDocument()
  })
})
