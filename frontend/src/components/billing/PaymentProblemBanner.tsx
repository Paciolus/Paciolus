'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useBilling } from '@/hooks/useBilling'

/**
 * Tells the person who pays that a renewal failed, on every signed-in page.
 *
 * Paid access continues while the card is retried, so nothing else in the app shows the problem. Firm
 * members who cannot open the payment portal are not shown it. The billing page has its own notice beside
 * the payment button. A lookup that fails shows nothing.
 */
export function PaymentProblemBanner() {
  const { user, isAuthenticated } = useAuthSession()
  const { subscription, fetchSubscription } = useBilling()
  const pathname = usePathname()
  const paid = isAuthenticated && !!user?.tier && user.tier !== 'free'

  useEffect(() => {
    if (paid) void fetchSubscription()
  }, [paid, fetchSubscription])

  if (!paid || pathname === '/settings/billing' || subscription?.status !== 'past_due' || !subscription.can_manage_payment) return null

  return (
    <div role="status" className="mx-6 mt-4 border-l-4 border-clay-700 bg-oatmeal-100 px-4 py-3 text-sm font-sans text-content-primary">
      Your last payment did not go through. Your plan stays active while we try the card again. Update your card to keep it.
      {' '}
      <Link href="/settings/billing" className="ledger-link font-bold">Update payment details</Link>
    </div>
  )
}
