'use client'

import { useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { HeritageTimeline } from '@/components/history'
import { PageMasthead } from '@/components/ui/ledger'
import { useActivityHistory } from '@/hooks'
import type { AuditActivity } from '@/types/history'

/**
 * History Page - Heritage Timeline View
 *
 * Sprint 18: Diagnostic Fidelity & Batch Intelligence
 *
 * Displays diagnostic history with data-handling reassurance.
 * - Authenticated users: Fetches from backend API
 * - Anonymous users: Falls back to localStorage
 *
 * Features:
 * - Heritage Timeline component with ledger aesthetic
 * - Data-handling banner
 * - Quick Re-Run navigation (requires re-upload)
 * - Empty state for new users
 *
 * Sprint 18 Terminology: "Audit History" → "Diagnostic History"
 *
 * See: skills/theme-factory/themes/oat-and-obsidian.md
 */
export default function HistoryPage() {
  const router = useRouter()
  const { activities, isLoading } = useActivityHistory({ pageSize: 50 })

  // Handle Re-Run action
  const handleReRun = useCallback((activity: AuditActivity) => {
    // Pass threshold as URL param (numeric, non-PII — no browser storage needed)
    const threshold = activity.materialityThreshold
    router.push(`/?rerun=true${threshold != null ? `&threshold=${threshold}` : ''}`)
  }, [router])

  // Page fade-in animation
  const pageVariants = {
    initial: { opacity: 0 },
    animate: {
      opacity: 1,
      transition: {
        duration: 0.4,
        ease: 'easeOut' as const,
      },
    },
  } as const

  return (
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      className="min-h-screen bg-surface-page"
    >
      {/* Page Header */}
      <div className="max-w-[1200px] mx-auto px-5 sm:px-10 pt-10">
        <PageMasthead title="Diagnostic History">View and manage your past analyses</PageMasthead>
      </div>

      {/* Main Content */}
      <div className="max-w-[1200px] mx-auto px-5 sm:px-10 py-8">
        {isLoading ? (
          // Loading state
          <div className="flex flex-col items-center justify-center py-16">
            <div className="w-8 h-8 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
            <p className="text-content-tertiary font-sans text-sm mt-4">
              Loading history...
            </p>
          </div>
        ) : (
          <HeritageTimeline
            activities={activities}
            onReRun={handleReRun}
          />
        )}
      </div>

      {/* Footer */}
      <footer className="mt-auto">
        <div className="max-w-[1200px] mx-auto px-5 sm:px-10 py-6">
          <div className="flex flex-wrap gap-2 items-center justify-between text-xs font-sans text-content-secondary border-t border-obsidian-800 pt-4">
            <span>Paciolus — trial balance and ledger testing for audit teams</span>
            <span>Summaries only — uploaded files are not kept</span>
          </div>
        </div>
      </footer>
    </motion.main>
  )
}
