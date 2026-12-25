'use client'

/**
 * Billing Settings Page — Sprint 373.
 *
 * Subscription management: current plan, usage meters, upgrade/cancel actions,
 * Stripe portal link for payment method management.
 */

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { CancelModal } from '@/components/billing/CancelModal'
import { PlanCard } from '@/components/billing/PlanCard'
import { UpgradeModal } from '@/components/billing/UpgradeModal'
import { UsageMeter } from '@/components/shared/UsageMeter'
import { PageMasthead } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import { useBilling } from '@/hooks/useBilling'
import { isSelfServePlan, SALES_CONTACT_HREF, SALES_CONTACT_LABEL } from '@/domain/pricing'

export default function BillingSettingsPage() {
  const router = useRouter()
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const {
    subscription,
    usage,
    isLoading,
    error,
    fetchSubscription,
    fetchUsage,
    cancelSubscription,
    reactivateSubscription,
    getPortalUrl,
    addSeats,
    removeSeats,
  } = useBilling()
  const [showUpgradeModal, setShowUpgradeModal] = useState(false)
  const [showCancelModal, setShowCancelModal] = useState(false)
  const [portalLoading, setPortalLoading] = useState(false)
  const [reactivateLoading, setReactivateLoading] = useState(false)
  const [seatLoading, setSeatLoading] = useState(false)

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login')
    }
  }, [authLoading, isAuthenticated, router])

  useEffect(() => {
    if (isAuthenticated) {
      fetchSubscription()
      fetchUsage()
    }
  }, [isAuthenticated, fetchSubscription, fetchUsage])

  const tier = subscription?.tier ?? user?.tier ?? 'free'
  const status = subscription?.status ?? (tier === 'free' ? 'active' : 'canceled')
  const isFree = tier === 'free'
  const isTrialing = status === 'trialing'
  const isPaid = !isFree && (status === 'active' || status === 'trialing')
  const isPastDue = status === 'past_due'
  // Sprint 997 (6A): trial copy follows the server (one trial per account).
  const hasLiveSubscription = !!subscription?.id && status !== 'canceled'
  const trialEligible = subscription?.trial_eligible === true && !hasLiveSubscription
  // Sprint 997 (6B): reaching the payment portal is separate from having paid
  // features — a past-due owner needs it most. The server says when it would open.
  const canManagePayment = subscription?.can_manage_payment === true

  async function handlePortalClick() {
    setPortalLoading(true)
    const url = await getPortalUrl()
    if (url) {
      window.location.href = url
    }
    setPortalLoading(false)
  }

  async function handleReactivate() {
    setReactivateLoading(true)
    await reactivateSubscription()
    await fetchSubscription()
    setReactivateLoading(false)
  }

  if (authLoading) {
    return (
      <div className="min-h-screen bg-surface-page flex flex-col items-center justify-center gap-4">
        <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
        <span className="text-content-secondary font-sans text-sm">Loading billing...</span>
      </div>
    )
  }

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      {/* Main Content */}
      <div className="pt-10 pb-16 px-5 sm:px-10">
        <div className="max-w-2xl mx-auto">
          {/* Breadcrumb + Header — Sprint 973 (E2): masthead */}
          <PageMasthead
            className="mb-8"
            eyebrow={
              <span className="inline-flex flex-wrap items-center gap-2">
                <Link href="/" className="hover:text-obsidian-800 hover:underline transition-colors">Home</Link>
                <span aria-hidden="true">/</span>
                <Link href="/settings" className="hover:text-obsidian-800 hover:underline transition-colors">Settings</Link>
                <span aria-hidden="true">/</span>
                <span className="text-content-secondary" aria-current="page">Billing</span>
              </span>
            }
            title="Billing & Subscription"
          >
            <span className="text-base">Manage your plan, view usage, and update payment details.</span>
          </PageMasthead>

          {/* Error Banner */}
          {error && (
            <div className="border-y border-clay-700 text-clay-700 py-3 mb-6 text-sm font-sans" role="alert">
              {error}
            </div>
          )}

          {/* Current Plan */}
          <Reveal className="mb-10">
            <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Current Plan
            </h2>
            {isLoading ? (
              <div className="ledger-panel pt-4">
                <div className="animate-pulse space-y-3">
                  <div className="h-6 bg-oatmeal-200 rounded-sm w-1/3" />
                  <div className="h-4 bg-oatmeal-200 rounded-sm w-1/2" />
                </div>
              </div>
            ) : (
              <PlanCard
                tier={tier}
                status={status}
                interval={subscription?.billing_interval ?? null}
                periodEnd={subscription?.current_period_end ?? null}
                cancelAtPeriodEnd={subscription?.cancel_at_period_end ?? false}
              />
            )}

            {/* Plan Actions */}
            <div className="flex flex-wrap gap-3 mt-4">
              {isFree && (
                <button
                  onClick={() => setShowUpgradeModal(true)}
                  className="btn-primary px-5 py-2.5"
                >
                  {trialEligible ? 'Start Free Trial' : 'Choose a Plan'}
                </button>
              )}
              {isPaid && !subscription?.cancel_at_period_end && (
                <>
                  {!isTrialing && (
                    <button
                      onClick={() => setShowUpgradeModal(true)}
                      className="btn-primary px-5 py-2.5"
                    >
                      Change Plan
                    </button>
                  )}
                  <button
                    onClick={() => setShowCancelModal(true)}
                    className="px-5 py-2.5 border border-oatmeal-400 rounded-xs font-sans font-bold text-sm text-content-secondary hover:border-obsidian-800 hover:text-obsidian-800 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                  >
                    {isTrialing ? 'Cancel Trial' : 'Cancel Subscription'}
                  </button>
                </>
              )}
              {isPaid && subscription?.cancel_at_period_end && (
                <button
                  onClick={handleReactivate}
                  disabled={reactivateLoading}
                  className="btn-primary px-5 py-2.5 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {reactivateLoading ? 'Reactivating...' : 'Reactivate Subscription'}
                </button>
              )}
            </div>
          </Reveal>

          {/* Usage */}
          <Reveal delay={0.08} className="mb-10">
            <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Usage
            </h2>
            {isLoading ? (
              <div className="animate-pulse space-y-4">
                <div className="h-4 bg-oatmeal-200 rounded-sm w-full" />
                <div className="h-4 bg-oatmeal-200 rounded-sm w-full" />
              </div>
            ) : usage ? (
              <div className="space-y-5">
                <UsageMeter
                  label="Diagnostics this month"
                  used={usage.diagnostics_used}
                  limit={usage.diagnostics_limit}
                />
                <UsageMeter
                  label="Clients"
                  used={usage.clients_used}
                  limit={usage.clients_limit}
                />
              </div>
            ) : (
              <p className="text-sm text-content-secondary font-sans">Usage data unavailable.</p>
            )}
          </Reveal>

          {/* Seat Management — only for multi-seat plans */}
          {isPaid && subscription && subscription.total_seats > 1 && (
            <Reveal delay={0.12} className="mb-10">
              <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
                Seats
              </h2>
              <div className="flex items-baseline gap-2 mb-1">
                <span className="text-2xl font-mono font-semibold text-content-primary">
                  {subscription.total_seats}
                </span>
                <span className="text-sm text-content-secondary font-sans">
                  total seats
                </span>
              </div>
              <p className="text-sm text-content-secondary font-sans mb-4">
                {subscription.seat_count} included &middot; {subscription.additional_seats} additional
              </p>
              {!subscription.cancel_at_period_end && (
                <div className="flex gap-3">
                  {/* Sprint 858: seat add-ons are sales-only (backend refuses them) until Sprint 853. */}
                  {!isSelfServePlan(tier) ? (
                    <Link
                      href={SALES_CONTACT_HREF}
                      className="btn-primary px-4 py-2 text-sm"
                    >
                      {SALES_CONTACT_LABEL} to add seats
                    </Link>
                  ) : (
                  <button
                    onClick={async () => {
                      setSeatLoading(true)
                      await addSeats(1)
                      await fetchSubscription()
                      setSeatLoading(false)
                    }}
                    disabled={seatLoading}
                    className="btn-primary px-4 py-2 text-sm disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {seatLoading ? 'Updating...' : 'Add Seat'}
                  </button>
                  )}
                  {subscription.additional_seats > 0 && (
                    <button
                      onClick={async () => {
                        setSeatLoading(true)
                        await removeSeats(1)
                        await fetchSubscription()
                        setSeatLoading(false)
                      }}
                      disabled={seatLoading}
                      className="px-4 py-2 border border-oatmeal-400 rounded-xs font-sans text-sm font-bold text-content-secondary hover:border-obsidian-800 hover:text-obsidian-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                    >
                      Remove Seat
                    </button>
                  )}
                </div>
              )}
            </Reveal>
          )}

          {/* DPA Acceptance — Professional + Enterprise */}
          {isPaid && (tier === 'professional' || tier === 'enterprise') && (
            <Reveal delay={0.16} className="mb-10">
              <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
                Data Processing Addendum
              </h2>
              {subscription?.dpa_accepted_at ? (
                <div className="space-y-1">
                  <p className="text-sm text-sage-700 font-sans font-bold">
                    ✓ DPA accepted
                  </p>
                  <p className="text-sm text-content-secondary font-sans">
                    {subscription.dpa_version ? `Version ${subscription.dpa_version} accepted` : 'Accepted'} on{' '}
                    {new Date(subscription.dpa_accepted_at).toLocaleDateString('en-US', {
                      year: 'numeric',
                      month: 'long',
                      day: 'numeric',
                    })}
                  </p>
                </div>
              ) : (
                <p className="text-sm text-content-secondary font-sans">
                  No Data Processing Addendum is on record for this account. Contact us to request one for your organization.
                </p>
              )}
            </Reveal>
          )}

          {/* Payment Method */}
          {canManagePayment && (
            <Reveal delay={0.2}>
              <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
                Payment Method
              </h2>
              {isPastDue && (
                <p className="text-clay-700 font-sans text-sm font-bold mb-2" data-testid="past-due-notice">
                  Your last payment didn&apos;t go through. Update your payment details so the next retry succeeds.
                </p>
              )}
              <p className="text-content-secondary font-sans text-sm mb-4">
                Manage your payment method, view invoices, and update billing information through our secure payment partner.
              </p>
              <button
                onClick={handlePortalClick}
                disabled={portalLoading}
                className="btn-primary px-5 py-2.5 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {portalLoading ? 'Opening...' : 'Manage Payment Details'}
              </button>
            </Reveal>
          )}
        </div>
      </div>

      {/* Modals */}
      <UpgradeModal
        currentTier={tier}
        trialEligible={trialEligible}
        trialDays={subscription?.trial_days ?? 0}
        isOpen={showUpgradeModal}
        onClose={() => setShowUpgradeModal(false)}
      />
      <CancelModal
        isOpen={showCancelModal}
        periodEnd={subscription?.current_period_end ?? null}
        status={subscription?.status}
        onConfirm={async () => {
          const ok = await cancelSubscription()
          if (ok) await fetchSubscription()
          return ok
        }}
        onClose={() => setShowCancelModal(false)}
      />
    </main>
  )
}
