'use client'

import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { LedgerTable, RuledSection } from '@/components/ui/ledger'
import type { AuditActivity } from '@/types/history'
import { STORED_METADATA, NOT_STORED } from '@/types/history'
import { ActivityEntry } from './ActivityEntry'

interface HeritageTimelineProps {
  activities: AuditActivity[]
  onReRun: (activity: AuditActivity) => void
}

/**
 * HeritageTimeline - Professional History View
 *
 * Vertical timeline inspired by traditional accounting ledgers.
 * Uses Oat & Obsidian theme with "Premium Restraint" design.
 *
 * Features:
 * - Data-handling banner (top)
 * - Staggered entry animations via framer-motion
 * - Ledger-style ruled lines and columns
 * - Empty state with encouraging CTA
 *
 * Sprint 963 (E2 "Annual Report" look): the runs are rows of a ledger table
 * under a ruled heading; the "What History Keeps" note is a ruled aside.
 *
 * See: skills/theme-factory/themes/oat-and-obsidian.md
 */
export function HeritageTimeline({ activities, onReRun }: HeritageTimelineProps) {
  const [showStorageInfo, setShowStorageInfo] = useState(false)


  // Empty State Component
  if (activities.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 px-6">
        {/* Empty state illustration */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.5, ease: 'easeOut' }}
          className="w-20 h-20 border-y-4 border-obsidian-800 flex items-center justify-center mb-6"
        >
          <svg
            aria-hidden="true"
            className="w-10 h-10 text-obsidian-800"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1.5}
              d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
            />
          </svg>
        </motion.div>

        <motion.h3
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="text-content-primary font-serif font-bold text-xl mb-2"
        >
          No Diagnostic History Yet
        </motion.h3>

        <motion.p
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="text-content-tertiary font-sans text-sm text-center max-w-sm mb-6"
        >
          Your completed diagnostics will appear here. Upload a trial balance
          to begin your first analysis.
        </motion.p>

        <motion.a
          href="/"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
          className="btn-primary flex items-center gap-2 text-sm no-underline"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
          </svg>
          <span>Start Your First Diagnostic</span>
        </motion.a>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Data-handling banner */}
      <div
        className="relative border-y border-obsidian-800 py-4"
      >
        <div className="flex items-start gap-3">
          {/* Shield icon */}
          <div className="flex-shrink-0 w-6 h-6 flex items-center justify-center">
            <svg aria-hidden="true" className="w-5 h-5 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>

          <div className="flex-1">
            <h3 className="text-content-primary font-serif font-bold text-sm">
              What History Keeps
            </h3>
            <p className="text-content-secondary font-sans text-sm mt-1">
              Your uploaded files were not kept. History holds a summary of each run.
            </p>
          </div>

          {/* Info toggle button */}
          <motion.button
            onClick={() => setShowStorageInfo(!showStorageInfo)}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.95 }}
            className="
              flex-shrink-0 w-8 h-8 rounded-xs
              border border-oatmeal-400 hover:border-obsidian-800
              flex items-center justify-center
              text-content-secondary hover:text-content-primary
              transition-colors
            "
            aria-label="Toggle storage details"
            aria-expanded={showStorageInfo}
          >
            <motion.svg
              animate={{ rotate: showStorageInfo ? 180 : 0 }}
              transition={{ duration: 0.2 }}
              className="w-4 h-4"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </motion.svg>
          </motion.button>
        </div>

        {/* Expandable storage details */}
        <AnimatePresence>
          {showStorageInfo && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.3, ease: 'easeInOut' }}
              className="overflow-hidden"
            >
              <div className="pt-4 mt-4 border-t border-oatmeal-300 grid md:grid-cols-2 gap-4">
                {/* What IS stored */}
                <div>
                  <h4 className="text-content-primary font-sans font-bold text-xs uppercase tracking-wide mb-2 flex items-center gap-1.5">
                    <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                    </svg>
                    Stored (Metadata Only)
                  </h4>
                  <ul className="space-y-1">
                    {STORED_METADATA.map((item) => (
                      <li key={item} className="text-content-tertiary text-xs font-sans flex items-start gap-1.5">
                        <span className="text-content-secondary mt-0.5">-</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>

                {/* What is NOT stored */}
                <div>
                  <h4 className="text-content-primary font-sans font-bold text-xs uppercase tracking-wide mb-2 flex items-center gap-1.5">
                    <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                    </svg>
                    Not Kept
                  </h4>
                  <ul className="space-y-1">
                    {NOT_STORED.map((item) => (
                      <li key={item} className="text-content-tertiary text-xs font-sans flex items-start gap-1.5">
                        <span className="text-content-secondary mt-0.5">-</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* History ledger */}
      <RuledSection
        title="Diagnostic History"
        action={
          <span className="text-content-secondary font-sans text-sm">
            {activities.length} diagnostic{activities.length !== 1 ? 's' : ''}
          </span>
        }
      >
        <LedgerTable aria-label="Diagnostic history">
          <thead>
            <tr>
              <th scope="col">Run</th>
              <th scope="col" className="ledger-num">Records</th>
              <th scope="col" className="ledger-num">Debits</th>
              <th scope="col" className="ledger-num">Credits</th>
              <th scope="col" className="ledger-num">Threshold</th>
              <th scope="col">Result</th>
              <th scope="col"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {activities.map((activity, index) => (
              <ActivityEntry
                key={activity.id}
                activity={activity}
                index={index}
                onReRun={onReRun}
              />
            ))}
          </tbody>
        </LedgerTable>
      </RuledSection>

      {/* Footer note */}
      <div className="pt-2">
        <p className="text-content-secondary text-xs font-sans">
          History is saved to your account, not your browser. Deleting your account (Settings &rarr; Profile &rarr; Your Data) deletes it.
        </p>
      </div>
    </div>
  )
}

export default HeritageTimeline
