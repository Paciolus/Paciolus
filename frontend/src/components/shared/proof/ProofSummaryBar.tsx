'use client'

import { motion } from 'framer-motion'
import type { ProofConfidenceLevel, ProofSummary } from '@/types/proof'
import { EASE } from '@/utils/motionTokens'

// =============================================================================
// Color semantics — calm by default, clay only for problematic metrics
// =============================================================================

// Sprint 964 (E2 "Annual Report" look): a ruled strip, not a tinted box. The
// level shows in the rule and text colour — clay only when insufficient.
const LEVEL_STYLES: Record<ProofConfidenceLevel, { text: string; border: string }> = {
  strong: { text: 'text-content-primary', border: 'border-obsidian-800' },
  adequate: { text: 'text-content-primary', border: 'border-obsidian-800' },
  limited: { text: 'text-content-primary', border: 'border-oatmeal-500' },
  insufficient: { text: 'text-clay-700', border: 'border-clay-600' },
}

const METRIC_TEXT_COLOR: Record<ProofConfidenceLevel, string> = {
  strong: 'text-content-primary',
  adequate: 'text-content-primary',
  limited: 'text-content-secondary',
  insufficient: 'text-clay-700',
}

// =============================================================================
// Component
// =============================================================================

export interface ProofSummaryBarProps {
  proof: ProofSummary
}

export function ProofSummaryBar({ proof }: ProofSummaryBarProps) {
  const style = LEVEL_STYLES[proof.overallLevel]

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: 0.3,
        ease: proof.overallLevel === 'insufficient' ? EASE.emphasis : ('easeOut' as const),
      }}
      className={`border-y ${style.border} py-3`}
      data-level={proof.overallLevel}
      role="region"
      aria-label="Evidence summary"
    >
      {/* Header row */}
      <div className="flex items-center gap-2 mb-2">
        <span className={`font-serif text-base font-bold ${style.text}`}>
          Evidence Summary
        </span>
      </div>

      {/* Metrics strip */}
      <div className="flex items-center gap-4 flex-wrap mb-2">
        <MetricCell metric={proof.dataCompleteness} />
        <Separator />
        <MetricCell metric={proof.columnConfidence} />
        <Separator />
        <MetricCell metric={proof.testCoverage} />
        <Separator />
        <MetricCell metric={proof.unresolvedItems} />
      </div>

      {/* Narrative */}
      <p className="font-sans text-xs text-content-secondary leading-relaxed">
        {proof.narrativeCopy}
      </p>
    </motion.div>
  )
}

// =============================================================================
// Sub-components
// =============================================================================

function MetricCell({ metric }: { metric: { label: string; displayValue: string; level: ProofConfidenceLevel } }) {
  return (
    <div className="flex items-center gap-1.5">
      <span className="font-sans text-xs text-content-secondary">{metric.label}:</span>
      <span className={`type-num-xs font-medium ${METRIC_TEXT_COLOR[metric.level]}`}>
        {metric.displayValue}
      </span>
    </div>
  )
}

function Separator() {
  return <div className="w-px h-3 bg-oatmeal-400" />
}
