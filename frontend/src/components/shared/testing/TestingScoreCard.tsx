'use client'

import { type ReactNode } from 'react'
import { motion } from 'framer-motion'
import type { TestingRiskTier } from '@/types/testingShared'
import { TESTING_RISK_TIER_LABELS } from '@/types/testingShared'
import { CountUp } from '@/utils/marketingMotion'
import { TIMING, EASE } from '@/utils/motionTokens'

/**
 * Sprint 964 (E2 "Annual Report" look): the risk tier is the one large serif on
 * a tool page — clay for every tier above Low, obsidian for Low (green is kept
 * for buttons, links and "no flags"). The score and counts stay `font-mono`.
 */
const TIER_TEXT: Record<TestingRiskTier, string> = {
  low: 'text-obsidian-800',
  elevated: 'text-clay-700',
  moderate: 'text-clay-700',
  high: 'text-clay-800',
}

export interface TestingScoreCardProps {
  score: number
  risk_tier: TestingRiskTier
  tests_run: number
  total_entries: number
  total_flagged: number
  flag_rate: number
  flags_by_severity: { high: number; medium: number; low: number }
  top_findings: string[]
  /** Sprint 831: reasons a severity floor raised the score */
  score_basis?: string[]
  entity_label: string
  title?: string
  extra_content?: ReactNode
  /** Override the subtitle line below the title */
  subtitle_override?: ReactNode
  /** Override the 3-column stats grid */
  stats_override?: ReactNode
  /** Custom renderer for top findings (e.g. Payroll structured findings) */
  findings_renderer?: (findings: string[]) => ReactNode
}

export function TestingScoreCard({
  score,
  risk_tier,
  tests_run,
  total_entries,
  total_flagged,
  flag_rate,
  flags_by_severity,
  top_findings,
  score_basis = [],
  entity_label,
  title = 'Composite Diagnostic Score',
  extra_content,
  subtitle_override,
  stats_override,
  findings_renderer,
}: TestingScoreCardProps) {
  const tierText = TIER_TEXT[risk_tier]

  const isHighRisk = risk_tier === 'high'

  return (
    <motion.div
      role="region"
      aria-label={title}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={isHighRisk
        ? { duration: TIMING.settle, ease: EASE.emphasis }
        : { duration: 0.4, ease: 'easeOut' as const }
      }
      className="relative border-t-4 border-obsidian-800"
      data-tier={risk_tier}
    >
      <div className="flex flex-col md:flex-row md:items-end gap-6 md:gap-10 pt-4 pb-5 border-b border-oatmeal-300">
        {/* Risk tier — large serif, with the score under it */}
        <div className="flex-shrink-0 min-w-[12rem]">
          <p className="eyebrow mb-2">{title}</p>
          <p className={`m-0 font-serif font-black text-[40px] sm:text-[46px] leading-none ${tierText}`}>
            {TESTING_RISK_TIER_LABELS[risk_tier]}
          </p>
          <p className="mt-2 mb-0 flex items-baseline gap-1.5">
            <motion.span
              className="font-mono text-2xl font-bold text-content-primary"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.3 }}
            >
              {/* Sprint 886: one decimal, as in the memo and CSV */}
              <CountUp target={Number(score.toFixed(1))} decimals={1} />
            </motion.span>
            <span className="text-content-secondary text-sm font-mono">/ 100</span>
          </p>
        </div>

        {/* Details */}
        <div className="flex-1 min-w-0">
          {subtitle_override ?? (
            <p className="font-sans text-content-secondary text-sm mb-3">
              {tests_run} tests analyzed {total_entries.toLocaleString()} {entity_label}
            </p>
          )}

          {stats_override ?? (
            <div className="grid grid-cols-1 sm:grid-cols-3 border-t border-obsidian-800">
              <div className="py-3 sm:pr-4 border-b sm:border-b-0 border-oatmeal-300">
                <span className="type-num text-content-primary">{total_flagged.toLocaleString()}</span>
                {/* Sprint 886: distinct items; the severity counts and CSV count flags */}
                <p className="text-content-secondary text-xs font-sans">{entity_label} flagged (distinct)</p>
              </div>
              <div className="py-3 sm:px-4 sm:border-l border-b sm:border-b-0 border-oatmeal-300">
                <span className="type-num text-content-primary">{(flag_rate * 100).toFixed(1)}%</span>
                <p className="text-content-secondary text-xs font-sans">Flag Rate</p>
              </div>
              <div className="py-3 sm:pl-4 sm:border-l border-oatmeal-300">
                <span className="type-num text-clay-700">{flags_by_severity.high}</span>
                <span className="type-num-sm text-content-secondary"> / {flags_by_severity.medium}</span>
                <span className="type-num-sm text-content-secondary"> / {flags_by_severity.low}</span>
                <p className="text-content-secondary text-xs font-sans">Flags H / M / L (one per flag)</p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Extra content slot (before findings) */}
      {extra_content}

      {/* Sprint 831: why the score is what it is */}
      {score_basis.length > 0 && (
        <div className="pt-4 pb-4 border-b border-oatmeal-300">
          <h4 className="eyebrow mb-2">Why this score</h4>
          <ul className="space-y-1.5">
            {score_basis.map((reason, i) => (
              <li key={i} className="font-sans text-sm text-content-primary">{reason}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Top findings */}
      {top_findings.length > 0 && (
        <div className="pt-4 pb-4 border-b border-oatmeal-300">
          <h4 className="eyebrow mb-2">Top flagged items</h4>
          {findings_renderer ? (
            findings_renderer(top_findings)
          ) : (
            <ol className="m-0 p-0 list-none">
              {top_findings.slice(0, 3).map((finding, i) => (
                <li key={i} className="font-sans text-sm text-content-primary py-1">
                  <span className="font-mono text-content-secondary mr-2">{i + 1}.</span>
                  {finding}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
      <p className="mt-3 mb-0 font-sans text-xs text-content-secondary">
        The composite score and its tiers are a Paciolus triage convention, not a measure prescribed by any auditing
        standard. Use them alongside your own risk assessment.
      </p>
    </motion.div>
  )
}
