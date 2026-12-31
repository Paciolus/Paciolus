'use client'

/**
 * EngagementBanner — Tool-Engagement Integration
 *
 * Thin bar displayed at top of tool pages when an engagement is active.
 * Shows client name + period range + Unlink button.
 *
 * Guardrail: "Linked to Diagnostic Workspace" — never "Audit Engagement"
 */

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import { useClients } from '@/hooks/useClients'
import type { Engagement } from '@/types/engagement'

interface EngagementBannerProps {
  activeEngagement: Engagement | null
  onUnlink: () => void
}

export function EngagementBanner({ activeEngagement, onUnlink }: EngagementBannerProps) {
  const { getClient } = useClients({ autoFetch: false })
  const [clientName, setClientName] = useState<string | null>(null)

  useEffect(() => {
    if (!activeEngagement?.client_id) {
      setClientName(null)
      return
    }

    let cancelled = false
    getClient(activeEngagement.client_id).then((client) => {
      if (!cancelled && client) {
        setClientName(client.name)
      }
    })
    return () => { cancelled = true }
  }, [activeEngagement?.client_id, getClient])

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString('en-US', {
        month: 'short',
        year: 'numeric',
      })
    } catch {
      return dateStr
    }
  }

  const isClosed = activeEngagement !== null && activeEngagement.status !== 'active'

  return (
    <AnimatePresence>
      {activeEngagement && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: 0.2, ease: 'easeOut' as const }}
          className="overflow-hidden"
        >
          <div className="h-10 bg-sage-50 border-b border-sage-200 flex items-center justify-between px-4">
            <div className="flex items-center gap-2 text-sm font-sans">
              <div className="w-2 h-2 bg-sage-500 rounded-full" />
              <span className="text-sage-700 font-medium">Linked to Diagnostic Workspace</span>
              <span className="text-content-tertiary">—</span>
              <span className="text-content-secondary">
                {clientName || `Client #${activeEngagement.client_id}`}
              </span>
              <span className="text-content-tertiary text-xs">
                {formatDate(activeEngagement.period_start)} to {formatDate(activeEngagement.period_end)}
              </span>
            </div>
            <button
              onClick={onUnlink}
              className="text-xs font-sans text-content-tertiary hover:text-content-secondary transition-colors px-2 py-1 rounded-sm hover:bg-surface-card-secondary"
            >
              Unlink
            </button>
          </div>
          {isClosed && (
            <div role="alert" className="bg-oatmeal-100 border-b border-clay-700 px-4 py-2 text-sm font-sans text-content-primary">
              {activeEngagement.status === 'completed'
                ? 'This engagement is completed, so new runs cannot be linked to it. Unlink it to run this tool on its own, or '
                : 'This engagement is archived, so new runs cannot be linked to it. Unlink it to run this tool on its own.'}
              {activeEngagement.status === 'completed' && (
                <>
                  <Link
                    href={`/portfolio/${activeEngagement.client_id}/workspace/${activeEngagement.id}`}
                    className="ledger-link"
                  >
                    open the engagement
                  </Link>
                  {' to reopen it.'}
                </>
              )}
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  )
}
