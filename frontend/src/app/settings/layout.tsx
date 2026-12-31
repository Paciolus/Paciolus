'use client'

/**
 * Settings Layout
 *
 * Wraps all /settings/* pages with AuthenticatedShell, which supplies their nav bar.
 */

import { type ReactNode } from 'react'
import { AuthenticatedShell } from '@/components/shell'

export default function SettingsLayout({ children }: { children: ReactNode }) {
  return (
    <AuthenticatedShell>
      {children}
    </AuthenticatedShell>
  )
}
