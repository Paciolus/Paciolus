/**
 * Billing Component Tests — Phase LIX billing refresh.
 *
 * Tests PlanCard, CancelModal, UpgradeModal rendering by tier/status/interval,
 * trial messaging, cancel-at-period-end copy, and upgrade CTA destinations.
 */
import React from 'react'
import { CancelModal } from '@/components/billing/CancelModal'
import { PlanCard } from '@/components/billing/PlanCard'
import { UpgradeModal } from '@/components/billing/UpgradeModal'
import { render, screen, fireEvent } from '@/test-utils'

// ── Mocks ─────────────────────────────────────────────────────────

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

jest.mock('@/lib/motion', () => ({
  fadeScale: { hidden: {}, visible: {}, exit: {} },
  fadeUp: { hidden: {}, visible: {} },
  staggerContainer: { hidden: {}, visible: {} },
  staggerContainerTight: { hidden: {}, visible: {} },
  useMotionPreference: () => ({ prefersReducedMotion: false }),
}))

// ── PlanCard ──────────────────────────────────────────────────────

describe('PlanCard', () => {
  const futureDate = '2026-04-15T12:00:00Z'

  // ── Tier display names ──────────────────────────────────────

  it('renders "Free" for free tier', () => {
    render(
      <PlanCard tier="free" status="active" interval={null} periodEnd={null} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Free')
  })

  it('renders "Solo" for solo tier', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Solo')
  })

  it('renders "Professional" for professional tier', () => {
    render(
      <PlanCard tier="professional" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Professional')
  })

  it('renders "Enterprise" for enterprise tier', () => {
    render(
      <PlanCard tier="enterprise" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Enterprise')
  })

  // ── Status badges ───────────────────────────────────────────

  it('shows "Active" badge for active status', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Active')).toBeInTheDocument()
  })

  it('shows "Trialing" badge for trialing status', () => {
    render(
      <PlanCard tier="professional" status="trialing" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Trialing')).toBeInTheDocument()
  })

  it('shows "Past Due" badge for past_due status', () => {
    render(
      <PlanCard tier="solo" status="past_due" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Past Due')).toBeInTheDocument()
  })

  it('shows "Canceled" badge for canceled status', () => {
    render(
      <PlanCard tier="solo" status="canceled" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Canceled')).toBeInTheDocument()
  })

  // ── Billing interval ───────────────────────────────────────

  it('shows "Billed monthly" for monthly interval', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Billed monthly')).toBeInTheDocument()
  })

  it('shows "Billed annually" for annual interval', () => {
    render(
      <PlanCard tier="professional" status="active" interval="annual" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Billed annually')).toBeInTheDocument()
  })

  it('does not show billing interval for free tier', () => {
    render(
      <PlanCard tier="free" status="active" interval={null} periodEnd={null} cancelAtPeriodEnd={false} />
    )
    expect(screen.queryByText(/Billed/)).not.toBeInTheDocument()
  })

  // ── Trial messaging ────────────────────────────────────────

  it('shows trial conversion message when trialing', () => {
    render(
      <PlanCard tier="professional" status="trialing" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText(/7-day free trial converts to a paid subscription/)).toBeInTheDocument()
    expect(screen.getByText('April 15, 2026')).toBeInTheDocument()
  })

  it('does not show trial conversion message when active', () => {
    render(
      <PlanCard tier="professional" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.queryByText(/7-day free trial/)).not.toBeInTheDocument()
  })

  it('shows next billing date when active (not trialing)', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.getByText('Next billing date:')).toBeInTheDocument()
  })

  it('does not show next billing date when trialing (trial block replaces it)', () => {
    render(
      <PlanCard tier="professional" status="trialing" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={false} />
    )
    expect(screen.queryByText('Next billing date:')).not.toBeInTheDocument()
  })

  // ── Cancel-at-period-end messaging ─────────────────────────

  it('shows cancel-at-period-end warning with date', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={true} />
    )
    expect(screen.getByText(/subscription will end on/)).toBeInTheDocument()
    expect(screen.getByText(/lose access to paid features/)).toBeInTheDocument()
  })

  it('does not contain "revert to the Free plan" in cancel warning', () => {
    const { container } = render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={true} />
    )
    expect(container.textContent).not.toMatch(/revert to the Free plan/i)
    expect(container.textContent).not.toMatch(/revert to Free/i)
  })

  it('does not show next billing date when cancel_at_period_end is true', () => {
    render(
      <PlanCard tier="solo" status="active" interval="monthly" periodEnd={futureDate} cancelAtPeriodEnd={true} />
    )
    expect(screen.queryByText('Next billing date:')).not.toBeInTheDocument()
  })
})

// ── CancelModal ───────────────────────────────────────────────────

describe('CancelModal', () => {
  const futureDate = '2026-04-15T12:00:00Z'
  const onConfirm = jest.fn().mockResolvedValue(true)
  const onClose = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
    onConfirm.mockResolvedValue(true)
  })

  // ── Active subscription cancel ─────────────────────────────

  it('shows "Cancel Subscription" heading for active status', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Cancel Subscription')
  })

  it('shows period-end access message for active subscription', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByText(/continue to have access/)).toBeInTheDocument()
    expect(screen.getByText('April 15, 2026')).toBeInTheDocument()
  })

  it('does not contain "revert to the Free plan" messaging', () => {
    const { container } = render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(container.textContent).not.toMatch(/revert to the Free plan/i)
    expect(container.textContent).not.toMatch(/revert to Free/i)
  })

  it('shows "lose access to paid features" instead of Free revert', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByText(/lose access to paid features/)).toBeInTheDocument()
  })

  it('shows "Keep Plan" and "Cancel Subscription" buttons for active', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByRole('button', { name: 'Keep Plan' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cancel Subscription' })).toBeInTheDocument()
  })

  // ── Trial cancel ───────────────────────────────────────────

  it('shows "Cancel Trial" heading for trialing status', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="trialing" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Cancel Trial')
  })

  it('shows trial-specific copy mentioning no charge', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="trialing" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByText(/cancel your free trial/)).toBeInTheDocument()
    expect(screen.getAllByText(/will not be charged/).length).toBeGreaterThan(0)
  })

  it('says a cancelled trial keeps access until the trial ends (council 2026-11-25 D-4)', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="trialing" onConfirm={onConfirm} onClose={onClose} />
    )
    // The backend cancels at period end, trials included — access is not lost immediately.
    expect(screen.getByText(/keep access to paid features until your trial ends/)).toBeInTheDocument()
    expect(screen.queryByText(/immediately/)).not.toBeInTheDocument()
  })

  it('is a labelled modal dialog that closes on Escape (council 2026-11-25 D-5)', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    const dialog = screen.getByRole('dialog', { name: 'Cancel Subscription' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onClose).toHaveBeenCalled()
  })

  it('does not show period-end access block for trial cancel', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="trialing" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.queryByText(/continue to have access/)).not.toBeInTheDocument()
  })

  it('shows "Keep Trial" and "Cancel Trial" buttons for trialing', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="trialing" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(screen.getByRole('button', { name: 'Keep Trial' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cancel Trial' })).toBeInTheDocument()
  })

  // ── Interaction ────────────────────────────────────────────

  it('calls onConfirm when confirm button clicked', async () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Cancel Subscription' }))
    expect(onConfirm).toHaveBeenCalledTimes(1)
  })

  it('calls onClose when keep button clicked', () => {
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Keep Plan' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('shows error when onConfirm returns false', async () => {
    onConfirm.mockResolvedValue(false)
    render(
      <CancelModal isOpen={true} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    fireEvent.click(screen.getByRole('button', { name: 'Cancel Subscription' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(/Failed to cancel/)
  })

  // ── Closed state ───────────────────────────────────────────

  it('renders nothing when isOpen is false', () => {
    const { container } = render(
      <CancelModal isOpen={false} periodEnd={futureDate} status="active" onConfirm={onConfirm} onClose={onClose} />
    )
    expect(container.textContent).toBe('')
  })
})

// ── UpgradeModal ──────────────────────────────────────────────────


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

describe('UpgradeModal', () => {
  const onClose = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
    mockTeamTiersOn = true
  })

  // ── Tier card rendering ────────────────────────────────────

  it('renders 3 tier cards: Solo, Professional, Enterprise', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const headings = screen.getAllByRole('heading', { level: 3 })
    const names = headings.map(h => h.textContent)
    expect(names).toContain('Solo')
    expect(names).toContain('Professional')
    expect(names).toContain('Enterprise')
  })

  it('shows "7-day free trial" feature for each tier', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const trialItems = screen.getAllByText('7-day free trial')
    expect(trialItems).toHaveLength(3)
  })

  // ── CTA labels for free users (trial eligible) ─────────────

  it('shows "Start Free Trial" CTAs when current tier is free', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const trialLinks = screen.getAllByRole('link', { name: 'Start Free Trial' })
    expect(trialLinks.length).toBe(3) // Solo, Professional, Enterprise
  })

  // ── Sprint 997 (6A): the trial promise follows the server ──

  it('promises no trial to an account that used its trial and cancelled', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible={false} trialDays={0} />)
    expect(screen.queryByText(/free trial/i)).not.toBeInTheDocument()
    expect(screen.queryAllByRole('link', { name: 'Start Free Trial' })).toHaveLength(0)
    expect(screen.getAllByRole('link', { name: 'Upgrade' })).toHaveLength(3)
  })

  it('promises no trial when the server answer is absent', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} />)
    expect(screen.queryByText(/free trial/i)).not.toBeInTheDocument()
  })

  it("states the server's trial length", () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={14} />)
    expect(screen.getAllByText('14-day free trial')).toHaveLength(3)
  })

  // ── CTA labels for paid users (upgrade, not trial) ─────────

  it('shows "Upgrade" CTAs when current tier is solo', () => {
    render(<UpgradeModal currentTier="solo" isOpen={true} onClose={onClose} />)
    const upgradeLinks = screen.getAllByRole('link', { name: 'Upgrade' })
    expect(upgradeLinks.length).toBe(2) // Professional, Enterprise
  })

  // ── CTA checkout destinations ──────────────────────────────

  it('Solo CTA links to /checkout?plan=solo&interval=monthly', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const links = screen.getAllByRole('link', { name: 'Start Free Trial' })
    const hrefs = links.map(l => l.getAttribute('href'))
    expect(hrefs).toContain('/checkout?plan=solo&interval=monthly')
  })

  it('Professional CTA links to /checkout?plan=professional&interval=monthly', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const links = screen.getAllByRole('link', { name: 'Start Free Trial' })
    const hrefs = links.map(l => l.getAttribute('href'))
    expect(hrefs).toContain('/checkout?plan=professional&interval=monthly')
  })

  it('annual toggle changes CTA links to annual interval', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    fireEvent.click(screen.getByRole('button', { name: /Annual/ }))
    const links = screen.getAllByRole('link', { name: 'Start Free Trial' })
    const hrefs = links.map(l => l.getAttribute('href'))
    expect(hrefs).toContain('/checkout?plan=solo&interval=annual')
    expect(hrefs).toContain('/checkout?plan=professional&interval=annual')
    expect(hrefs).toContain('/checkout?plan=enterprise&interval=annual')
  })

  // ── Current plan badge ─────────────────────────────────────

  it('shows "Current" badge on current tier', () => {
    render(<UpgradeModal currentTier="solo" isOpen={true} onClose={onClose} />)
    expect(screen.getByText('Current')).toBeInTheDocument()
  })

  it('shows "Active" text on current tier card', () => {
    render(<UpgradeModal currentTier="solo" isOpen={true} onClose={onClose} />)
    expect(screen.getByText('Active')).toBeInTheDocument()
  })

  // ── Downgrade prevention ───────────────────────────────────

  it('shows upgrade link only for higher tiers', () => {
    render(<UpgradeModal currentTier="professional" isOpen={true} onClose={onClose} />)
    // Solo is below professional (no link), Professional is current, Enterprise is above (upgrade link)
    expect(screen.queryAllByRole('link', { name: 'Upgrade' })).toHaveLength(1)
  })

  // ── Seat pricing visibility ────────────────────────────────

  it('shows seat pricing info for Professional and Enterprise tiers (monthly)', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    expect(screen.getAllByText(/\$65\/seat\/mo/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/\$45\/seat\/mo/).length).toBeGreaterThan(0)
  })

  it('shows seat pricing info for annual interval', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    fireEvent.click(screen.getByRole('button', { name: /Annual/ }))
    expect(screen.getAllByText(/\$650\/seat\/yr/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/\$450\/seat\/yr/).length).toBeGreaterThan(0)
  })

  // ── Billing toggle pricing ─────────────────────────────────

  it('shows monthly prices by default', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    expect(screen.getByText('$100/mo')).toBeInTheDocument()
    expect(screen.getByText('$500/mo')).toBeInTheDocument()
    expect(screen.getByText('$1,000/mo')).toBeInTheDocument()
  })

  it('shows annual prices after toggle', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    fireEvent.click(screen.getByRole('button', { name: /Annual/ }))
    expect(screen.getByText('$1,000/yr')).toBeInTheDocument()
    expect(screen.getByText('$5,000/yr')).toBeInTheDocument()
    expect(screen.getByText('$10,000/yr')).toBeInTheDocument()
  })

  // ── Compare link ───────────────────────────────────────────

  it('has link to /pricing for plan comparison', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const compareLink = screen.getByRole('link', { name: /Compare all plans/ })
    expect(compareLink).toHaveAttribute('href', '/pricing')
  })

  // ── Closed state ───────────────────────────────────────────

  it('renders nothing when isOpen is false', () => {
    const { container } = render(
      <UpgradeModal currentTier="free" isOpen={false} onClose={onClose} />
    )
    expect(container.textContent).toBe('')
  })
})

describe('UpgradeModal — sales-only plans (Sprint 858)', () => {
  const onClose = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
    mockTeamTiersOn = false
  })

  it('Professional and Enterprise show Contact us; Solo keeps its checkout CTA', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    const contact = screen.getAllByRole('link', { name: 'Contact us' })
    expect(contact).toHaveLength(2)
    contact.forEach((link) => expect(link).toHaveAttribute('href', '/contact?inquiry=Organization'))
    const checkout = screen.getAllByRole('link', { name: 'Start Free Trial' })
    expect(checkout).toHaveLength(1)
    expect(checkout[0]).toHaveAttribute('href', '/checkout?plan=solo&interval=monthly')
  })

  it('drops the trial promise and seat selector for sales-only plans', () => {
    render(<UpgradeModal currentTier="free" isOpen={true} onClose={onClose} trialEligible trialDays={7} />)
    expect(screen.getAllByText('7-day free trial')).toHaveLength(1)
    expect(screen.queryByText('Additional seats')).not.toBeInTheDocument()
  })

  it('a Solo subscriber sees Contact us for both upgrades', () => {
    render(<UpgradeModal currentTier="solo" isOpen={true} onClose={onClose} />)
    expect(screen.getAllByRole('link', { name: 'Contact us' })).toHaveLength(2)
    expect(screen.queryByRole('link', { name: 'Upgrade' })).not.toBeInTheDocument()
  })
})
