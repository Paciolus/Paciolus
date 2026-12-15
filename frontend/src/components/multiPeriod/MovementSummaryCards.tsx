import { memo } from 'react'
import { motion } from 'framer-motion'
import type { MovementSummaryResponse } from '@/hooks'
import { fadeIn, stagger } from './constants'

const CARDS = [
  { key: 'new_account', label: 'New Accounts', icon: '+', color: 'sage' },
  { key: 'closed_account', label: 'Closed Accounts', icon: '-', color: 'clay' },
  { key: 'sign_change', label: 'Sign Changes', icon: '~', color: 'clay' },
  { key: 'increase', label: 'Increases', icon: '\u2191', color: 'sage' },
  { key: 'decrease', label: 'Decreases', icon: '\u2193', color: 'clay' },
  { key: 'unchanged', label: 'Unchanged', icon: '=', color: 'oatmeal' },
] as const

const BORDER_ACCENT_MAP: Record<string, string> = {
  sage: 'border-l-4 border-l-sage-500',
  clay: 'border-l-4 border-l-clay-500',
  oatmeal: 'border-l-4 border-l-oatmeal-400',
}

export const MovementSummaryCards = memo(function MovementSummaryCards({ comparison }: { comparison: MovementSummaryResponse }) {
  return (
    <motion.div className="grid grid-cols-3 md:grid-cols-6 gap-3" variants={stagger} initial="hidden" animate="visible">
      {CARDS.map(({ key, label, icon, color }) => (
        <motion.div
          key={key}
          className={`ledger-panel p-3 text-center ${BORDER_ACCENT_MAP[color]}`}
          variants={fadeIn}
        >
          <div className="text-content-tertiary text-xs font-mono mb-1">{icon}</div>
          <div className={`text-2xl font-mono font-bold ${color === 'sage' ? 'text-sage-700' : color === 'clay' ? 'text-clay-700' : 'text-content-secondary'}`}>
            {comparison.movements_by_type[key] || 0}
          </div>
          <div className="text-xs font-sans text-content-tertiary mt-1">{label}</div>
        </motion.div>
      ))}
    </motion.div>
  )
})
