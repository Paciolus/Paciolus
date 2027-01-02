'use client'

/**
 * Tools Layout — AuthenticatedShell + Engagement integration.
 *
 * Wraps all /tools/* pages with:
 * 1. AuthenticatedShell (UnifiedToolbar + VerificationBanner)
 * 2. EngagementProvider + banner + toast
 * 3. SonificationToggle
 * 4. MappingProvider — the TB tool's Account Type mappings, shared across tools
 *
 * AuthenticatedShell carries the navigation.
 */

import { Suspense, ReactNode } from 'react'
import { EngagementProvider, useEngagementContext } from '@/contexts/EngagementContext'
import { MappingProvider } from '@/contexts/MappingContext'
import { EngagementBanner, ToolLinkToast } from '@/components/engagement'
import { SonificationToggle } from '@/components/shared/SonificationToggle'
import { AuthenticatedShell } from '@/components/shell'

function ToolsLayoutInner({ children }: { children: ReactNode }) {
  const { activeEngagement, clearEngagement, toastMessage, dismissToast } = useEngagementContext()

  return (
    <AuthenticatedShell>
      <EngagementBanner
        activeEngagement={activeEngagement}
        onUnlink={clearEngagement}
      />
      {children}
      <ToolLinkToast
        message={toastMessage}
        onDismiss={dismissToast}
      />
      <div className="fixed bottom-4 right-4 z-10">
        <SonificationToggle />
      </div>
    </AuthenticatedShell>
  )
}

export default function ToolsLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={null}>
      <EngagementProvider>
        {/* Account Type mappings made on the TB tool apply to every period upload. */}
        <MappingProvider>
          <ToolsLayoutInner>
            {children}
          </ToolsLayoutInner>
        </MappingProvider>
      </EngagementProvider>
    </Suspense>
  )
}
