'use client'

/**
 * Internal Admin Console Layout
 *
 * Superadmin-only layout. Redirects non-superadmin users to dashboard.
 */

import { AuthenticatedShell } from '@/components/shell'

export default function InternalAdminLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return <AuthenticatedShell>{children}</AuthenticatedShell>
}
