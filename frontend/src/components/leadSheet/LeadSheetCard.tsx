'use client'

/**
 * LeadSheetCard - Sprint 50 Lead Sheet Grouping Card
 *
 * Displays a single lead sheet grouping with account list,
 * totals, and drill-down capability.
 *
 * Features:
 * - Collapsible account list
 * - Section colour coding (Sprint 982: assets/liabilities/equity/revenue/expenses)
 * - Debit/Credit totals and net balance, shown in full (never abbreviated or cut)
 * - Expanded account list grows with its content (no fixed max-height)
 * - Oat & Obsidian theme compliance
 *
 * DATA HANDLING:
 * - Display component only, no data persistence
 */

import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import type { LeadSheetSummary } from '@/types/leadSheet'
import { SECTION_STYLES, sectionOf } from './leadSheetSections'

interface LeadSheetCardProps {
  /** Lead sheet summary data */
  summary: LeadSheetSummary
  /** Animation index for staggered entrance */
  index?: number
}

/**
 * Format an amount in full. Sprint 982: the card totals used to be abbreviated
 * ($1.2M), which hid the figure an auditor ties to the trial balance.
 */
function formatFullCurrency(value: number): string {
  const num = typeof value === 'number' ? value : Number(value) || 0
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num)
}

/**
 * LeadSheetCard Component
 */
export function LeadSheetCard({ summary, index = 0 }: LeadSheetCardProps) {
  const [isExpanded, setIsExpanded] = useState(false)
  const section = sectionOf(summary.category)
  const styles = SECTION_STYLES[section]

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05, duration: 0.3 }}
      data-section={section}
      className={`
        min-w-0 border-t-4 ${styles.rule} bg-transparent
        hover:bg-oatmeal-50 transition-colors duration-200
      `}
    >
      {/* Header */}
      <div
        className="py-3 cursor-pointer select-none"
        onClick={() => setIsExpanded(!isExpanded)}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setIsExpanded(!isExpanded) } }}
        role="button"
        tabIndex={0}
        aria-expanded={isExpanded}
      >
        <div className="flex items-start justify-between gap-3 mb-3">
          {/* Lead Sheet Letter Badge */}
          <div className="flex items-center gap-3 min-w-0">
            <div
              data-testid="lead-sheet-badge"
              className={`
                w-10 h-10 shrink-0 rounded-xs flex items-center justify-center
                ${styles.badge} font-mono font-bold text-lg
              `}
            >
              {summary.lead_sheet}
            </div>
            <div className="min-w-0">
              <h4 className="font-serif text-sm font-bold text-content-primary">
                {summary.lead_sheet_name}
              </h4>
              <p className="text-xs text-content-tertiary capitalize">
                {summary.category}
              </p>
            </div>
          </div>

          {/* Account Count */}
          <div className="text-right shrink-0">
            <div className="text-xs text-content-tertiary">Accounts</div>
            <div className="font-mono text-lg font-bold text-content-primary">
              {summary.account_count}
            </div>
          </div>
        </div>

        {/* Totals: one row each, amounts in full. A long amount wraps under its
            label instead of being cut off (Sprint 982). */}
        <dl className="border-t border-oatmeal-300 divide-y divide-oatmeal-300">
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 py-1.5">
            <dt className="text-[10px] uppercase tracking-wider text-content-secondary">Debits</dt>
            <dd className="ml-auto font-mono tabular-nums text-sm text-right whitespace-nowrap text-sage-700">
              {formatFullCurrency(summary.total_debit)}
            </dd>
          </div>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 py-1.5">
            <dt className="text-[10px] uppercase tracking-wider text-content-secondary">Credits</dt>
            <dd className="ml-auto font-mono tabular-nums text-sm text-right whitespace-nowrap text-clay-700">
              {formatFullCurrency(summary.total_credit)}
            </dd>
          </div>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 py-1.5">
            <dt className="text-[10px] uppercase tracking-wider text-content-secondary">Net</dt>
            <dd className={`ml-auto font-mono tabular-nums text-sm font-medium text-right whitespace-nowrap ${
              summary.net_balance >= 0 ? 'text-sage-700' : 'text-clay-700'
            }`}>
              {formatFullCurrency(summary.net_balance)}
            </dd>
          </div>
        </dl>

        {/* Expand indicator */}
        <div className="flex justify-center mt-3">
          <motion.span
            animate={{ rotate: isExpanded ? 180 : 0 }}
            transition={{ duration: 0.2 }}
            className="text-xs text-content-tertiary"
          >
            ▼
          </motion.span>
        </div>
      </div>

      {/* Expanded Account List */}
      <AnimatePresence>
        {isExpanded && summary.accounts.length > 0 && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="border-t border-theme overflow-hidden"
          >
            {/* Sprint 982: no max-height here — the list grows with its accounts
                rather than clipping them. A very narrow card scrolls sideways. */}
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="border-b border-obsidian-800">
                  <tr className="text-content-secondary uppercase tracking-wider">
                    <th className="text-left p-2 font-medium">Account</th>
                    <th className="text-right p-2 font-medium">Debit</th>
                    <th className="text-right p-2 font-medium">Credit</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.accounts.map((account, idx) => (
                    <tr
                      key={`${account.account}-${idx}`}
                      className="border-t border-oatmeal-300 hover:bg-oatmeal-50 transition-colors"
                    >
                      <td className="p-2 text-content-primary break-words">
                        {account.account}
                      </td>
                      <td className="p-2 text-right font-mono tabular-nums whitespace-nowrap text-sage-700">
                        {account.debit > 0 ? formatFullCurrency(account.debit) : '-'}
                      </td>
                      <td className="p-2 text-right font-mono tabular-nums whitespace-nowrap text-clay-700">
                        {account.credit > 0 ? formatFullCurrency(account.credit) : '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}

export default LeadSheetCard
