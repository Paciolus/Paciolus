'use client'

/**
 * AuthenticatedShell
 *
 * Unified wrapper for all authenticated pages. Renders the
 * UnifiedToolbar (fixed top) and applies content offset so
 * individual pages don't need padding-top.
 *
 * Also renders VerificationBanner for unverified users and PaymentProblemBanner when a renewal failed.
 */

import { type ReactNode } from 'react'
import { VerificationBanner } from '@/components/auth'
import { PaymentProblemBanner } from '@/components/billing/PaymentProblemBanner'
import { UnifiedToolbar } from '@/components/shared/UnifiedToolbar'

interface AuthenticatedShellProps {
  children: ReactNode
}

export function AuthenticatedShell({ children }: AuthenticatedShellProps) {
  return (
    <>
      <UnifiedToolbar />
      <div style={{ paddingTop: 'var(--toolbar-height, 56px)' }}>
        <VerificationBanner />
        <PaymentProblemBanner />
        {children}
      </div>
    </>
  )
}
