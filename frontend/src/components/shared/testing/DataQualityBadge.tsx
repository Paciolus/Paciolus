'use client'

import { type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { CountUp } from '@/utils/marketingMotion'

function qualityColor(score: number): string {
  if (score >= 90) return 'text-content-primary'
  if (score >= 70) return 'text-content-primary'
  return 'text-clay-700'
}

function qualityLabel(score: number): string {
  if (score >= 90) return 'Excellent'
  if (score >= 70) return 'Good'
  if (score >= 50) return 'Fair'
  return 'Poor'
}

export interface DataQualityBadgeProps {
  completeness_score: number
  field_fill_rates: Record<string, number>
  detected_issues: string[]
  total_rows: number
  entity_label: string
  extra_stats?: ReactNode
  header_subtitle?: string
}

export function DataQualityBadge({
  completeness_score,
  field_fill_rates,
  detected_issues,
  total_rows,
  entity_label,
  extra_stats,
  header_subtitle,
}: DataQualityBadgeProps) {
  const color = qualityColor(completeness_score)

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.2 }}
      className="border-t-4 border-obsidian-800 pt-4"
    >
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="font-serif font-bold text-base text-content-primary">Data Quality</h3>
          {header_subtitle && (
            <p className="font-sans text-xs text-content-secondary mt-0.5">
              {header_subtitle}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className={`type-num ${color}`}>
            <CountUp target={Math.round(completeness_score)} suffix="%" />
          </span>
          <span className="text-content-secondary text-xs font-sans">
            {qualityLabel(completeness_score)}
          </span>
        </div>
      </div>

      {/* Quality bar */}
      <div className="w-full h-1.5 bg-oatmeal-200 overflow-hidden mb-4">
        <motion.div
          className={`h-full w-full ${completeness_score >= 90 ? 'bg-obsidian-800' : completeness_score >= 70 ? 'bg-oatmeal-500' : 'bg-clay-600'}`}
          initial={{ scaleX: 0 }}
          animate={{ scaleX: completeness_score / 100 }}
          style={{ transformOrigin: 'left' }}
          transition={{ duration: 0.8, ease: 'easeOut' as const }}
        />
      </div>

      {/* Extra stats slot (AR uses this for TB/sub-ledger counts) */}
      {extra_stats}

      {/* Field fill rates */}
      <div className="border-t border-oatmeal-300 pt-3">
        <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
          {Object.entries(field_fill_rates)
            .sort(([, a], [, b]) => b - a)
            .map(([field, rate]) => (
              <div key={field} className="flex items-center justify-between">
                <span className="font-sans text-xs text-content-secondary capitalize">
                  {field.replace(/_/g, ' ')}
                </span>
                <span className={`type-num-xs ${rate >= 0.9 ? 'text-content-primary' : rate >= 0.5 ? 'text-content-secondary' : 'text-clay-700'}`}>
                  {(rate * 100).toFixed(0)}%
                </span>
              </div>
            ))
          }
        </div>
      </div>

      {/* Issues */}
      {detected_issues.length > 0 && (
        <div className="mt-3 pt-3 border-t border-oatmeal-300">
          {detected_issues.map((issue, i) => (
            <p key={i} className="font-sans text-xs text-content-secondary mt-1">
              <span className="text-clay-700 font-bold mr-1">!</span> {issue}
            </p>
          ))}
        </div>
      )}

      <p className="font-sans text-xs text-content-secondary mt-3">
        {total_rows.toLocaleString()} {entity_label} analyzed
      </p>
    </motion.div>
  )
}
