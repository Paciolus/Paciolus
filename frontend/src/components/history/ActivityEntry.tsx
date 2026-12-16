'use client'

import { motion } from 'framer-motion'
import type { AuditActivity } from '@/types/history'
import { formatDateTime, formatNumber, formatCurrency } from '@/utils'

interface ActivityEntryProps {
  activity: AuditActivity
  index: number
  onReRun: (activity: AuditActivity) => void
}

/**
 * ActivityEntry — one row of the history ledger.
 *
 * Sprint 963 (E2 "Annual Report" look): was a boxed timeline card with a
 * coloured left border; now a `<tr>` in the `LedgerTable` that
 * `HeritageTimeline` renders. Amounts stay `font-mono`; "Balanced" and
 * "No anomalies" are the only green text (sage-700), unbalanced and anomaly
 * counts are clay-700.
 */
export function ActivityEntry({ activity, index, onReRun }: ActivityEntryProps) {
  const isBalanced = activity.balanced

  return (
    <motion.tr
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25, delay: Math.min(index, 10) * 0.04 }}
      className="group"
    >
      <td className="whitespace-nowrap">
        <span className="block font-mono text-[13px]">{formatDateTime(activity.timestamp)}</span>
        <span className="block font-mono text-xs text-content-secondary mt-0.5 tracking-tight">
          {activity.filenameHash}...
        </span>
      </td>
      <td className="ledger-num whitespace-nowrap">{formatNumber(activity.rowCount)} rows</td>
      <td className="ledger-num whitespace-nowrap">{formatCurrency(activity.totalDebits)}</td>
      <td className="ledger-num whitespace-nowrap">{formatCurrency(activity.totalCredits)}</td>
      <td className="ledger-num whitespace-nowrap">{formatCurrency(activity.materialityThreshold)}</td>
      <td className="whitespace-nowrap">
        <span className={`block font-bold ${isBalanced ? 'text-sage-700' : 'text-clay-700'}`}>
          {isBalanced ? 'Balanced' : 'Unbalanced'}
        </span>
        <span className="block text-xs mt-0.5">
          {activity.anomalyCount > 0 ? (
            <span className="text-content-secondary">
              {activity.anomalyCount} anomal{activity.anomalyCount === 1 ? 'y' : 'ies'}
              {activity.materialCount > 0 && (
                <span className="text-clay-700 font-bold ml-1">({activity.materialCount} material)</span>
              )}
            </span>
          ) : (
            <span className="text-sage-700 font-bold">No anomalies</span>
          )}
          {/* Multi-sheet indicator */}
          {activity.isConsolidated && activity.sheetCount && activity.sheetCount > 1 && (
            <span className="text-content-secondary ml-2">{activity.sheetCount} sheets</span>
          )}
        </span>
      </td>
      <td className="text-right">
        {/* Quick Re-Run Button */}
        <button
          onClick={() => onReRun(activity)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xs text-xs font-sans font-bold text-sage-700 border border-sage-700 hover:bg-sage-50 transition-colors"
          title="Re-upload Required"
        >
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span>Re-Run</span>
        </button>
      </td>
    </motion.tr>
  )
}

export default ActivityEntry
