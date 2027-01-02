'use client'

import { type ReactNode, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { RuleBasis, type RuleParameter } from '@/components/shared/RuleBasis'
import { LedgerTable } from '@/components/ui/ledger'
import { rulesForTest } from '@/content/rule-refs'
import type { FlagListing, RepresentativeGroup, TestingSeverity, TestingTestTier } from '@/types/testingShared'
import { cutListing, listingShownText } from '@/utils/flagListing'

// ─── Shared Constants ────────────────────────────────────────────────────────

const TIER_LABELS: Record<TestingTestTier, string> = {
  structural: 'Structural',
  statistical: 'Statistical',
  advanced: 'Advanced',
  contract: 'Contract',
}

// ─── Types ───────────────────────────────────────────────────────────────────

/** Minimal shape each flagged entry must satisfy. */
export interface FlaggedEntryBase {
  entry: Record<string, unknown>
  issue: string
}

/** Minimal shape each test result must satisfy. */
export interface TestResultBase<TFlagged extends FlaggedEntryBase = FlaggedEntryBase> {
  test_name: string
  test_key: string
  test_tier: TestingTestTier
  entries_flagged: number
  total_entries: number
  flag_rate: number
  severity: TestingSeverity
  description: string
  flagged_entries: TFlagged[]
  /** Whether this test did not run (every testing tool sends it) */
  skipped?: boolean
  /** Why the test did not run */
  skip_reason?: string | null
  /** Present when the flagged list was cut at its cap */
  listing?: FlagListing | null
  /** Groups of which only the largest few entries are flagged */
  representative?: RepresentativeGroup[] | null
  /** Thresholds this test ran with, from the run's config (JE today). */
  parameters?: RuleParameter[]
}

export interface TierSection {
  tier: TestingTestTier
  label: string
}

export interface TestResultGridProps<TFlagged extends FlaggedEntryBase, TResult extends TestResultBase<TFlagged>> {
  results: TResult[]
  /** Render a single flagged entry row (domain-specific field access) */
  entryRenderer: (flagged: TFlagged) => ReactNode
  /** Label used in "Showing first N flagged {expandedLabel}:" */
  expandedLabel: string
  /** Ordered tier sections with display labels (e.g., "Structural Tests") */
  tierSections: TierSection[]
  /** Override tier label in badge (e.g., AP/Payroll use "Fraud Indicators" for advanced) */
  tierLabelOverrides?: Partial<Record<TestingTestTier, string>>
  /** Catalog tool key; each test then names its rule, threshold and source. */
  toolKey?: string
}

// ─── Row Component ───────────────────────────────────────────────────────────
//
// Each tier is a ruled ledger table, one row per test. The test name is the button that opens the
// first flagged entries in a full-width row underneath.

function TestResultRow<TFlagged extends FlaggedEntryBase>({
  result,
  entryRenderer,
  expandedLabel,
  tierLabelOverrides,
  toolKey,
}: {
  result: TestResultBase<TFlagged>
  entryRenderer: (flagged: TFlagged) => ReactNode
  expandedLabel: string
  tierLabelOverrides?: Partial<Record<TestingTestTier, string>>
  toolKey?: string
}) {
  const [expanded, setExpanded] = useState(false)
  const hasFlags = result.entries_flagged > 0
  const isSkipped = result.skipped === true
  // A list cut at its cap says how many it shows of how many.
  const listing = cutListing(result)
  const listedTotal = listing ? listing.flagged : result.flagged_entries.length

  const tierLabel = tierLabelOverrides?.[result.test_tier] ?? TIER_LABELS[result.test_tier]
  const rules = toolKey ? rulesForTest(toolKey, result.test_key) : []

  return (
    <>
      <tr className={isSkipped ? 'text-content-secondary' : ''} data-severity={result.severity}>
        <td className="w-[70%]">
          <button
            onClick={() => !isSkipped && setExpanded(!expanded)}
            aria-expanded={hasFlags && !isSkipped ? expanded : undefined}
            className={`w-full text-left ${isSkipped ? 'cursor-default' : 'group cursor-pointer'}`}
          >
            <span className="flex items-center gap-2 mb-0.5">
              <span className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary">
                {tierLabel}
              </span>
              {isSkipped && (
                <span className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary border border-oatmeal-400 px-1.5">
                  Skipped
                </span>
              )}
            </span>
            <h4 className={`font-sans font-bold text-[15px] text-content-primary mb-0.5 ${hasFlags && !isSkipped ? 'group-hover:underline underline-offset-4' : ''}`}>
              {result.test_name}
              {hasFlags && !isSkipped && (
                <span aria-hidden="true" className={`inline-block ml-1.5 text-content-secondary transition-transform ${expanded ? 'rotate-90' : ''}`}>&rsaquo;</span>
              )}
            </h4>
            <p className="font-sans text-xs text-content-secondary line-clamp-2">
              {isSkipped ? result.skip_reason : result.description}
            </p>
          </button>
          {toolKey && rules.length > 0 && (
            <RuleBasis toolKey={toolKey} items={rules.map(rule => ({ rule }))} parameters={result.parameters} />
          )}
        </td>
        <td className="ledger-num align-top whitespace-nowrap">
          {isSkipped ? (
            <span className="text-content-secondary">&mdash;</span>
          ) : hasFlags ? (
            <span className={`font-bold ${'text-clay-700'}`}>{result.entries_flagged}</span>
          ) : (
            <span className="text-content-primary">0</span>
          )}
        </td>
        <td className="text-right align-top whitespace-nowrap">
          {isSkipped ? null : hasFlags ? (
            <>
              <span className="font-mono text-xs text-content-secondary">{(result.flag_rate * 100).toFixed(1)}% flagged</span>
              {listing && (
                <span className="block font-sans text-[11px] text-content-secondary">{listingShownText(listing)}</span>
              )}
              {result.representative?.map(g => (
                <span key={g.group} className="block font-sans text-[11px] text-content-secondary whitespace-normal">
                  Flags {g.text}
                </span>
              ))}
            </>
          ) : (
            <span className="font-sans text-xs font-bold text-sage-700">No exceptions flagged</span>
          )}
        </td>
      </tr>
      {expanded && hasFlags && (
        <tr>
          <td colSpan={3} className="bg-oatmeal-50/60">
            <AnimatePresence>
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.2 }}
              >
                <p className="text-content-secondary text-xs font-sans mb-2">
                  Showing first {Math.min(result.flagged_entries.length, 5)} flagged {expandedLabel}:
                </p>
                <ul className="m-0 p-0 list-none">
                  {result.flagged_entries.slice(0, 5).map((fe, i) => (
                    <li key={i} className="py-2 border-t border-oatmeal-300 first:border-t-0">
                      {entryRenderer(fe)}
                    </li>
                  ))}
                </ul>
                {listedTotal > 5 && (
                  <p className="text-content-secondary text-xs font-sans mt-2">
                    + {listedTotal - 5} more {expandedLabel}
                    {listing && <> ({listingShownText(listing)}: {listing.selection})</>}
                  </p>
                )}
              </motion.div>
            </AnimatePresence>
          </td>
        </tr>
      )}
    </>
  )
}

// ─── Grid Component ──────────────────────────────────────────────────────────

export function TestResultGrid<TFlagged extends FlaggedEntryBase, TResult extends TestResultBase<TFlagged>>({
  results,
  entryRenderer,
  expandedLabel,
  tierSections,
  tierLabelOverrides,
  toolKey,
}: TestResultGridProps<TFlagged, TResult>) {
  return (
    <div className="space-y-8">
      {tierSections.map(({ tier, label }) => {
        const filtered = results.filter(r => r.test_tier === tier)
        if (filtered.length === 0) return null
        return (
          <div key={tier}>
            <h3 className="font-serif font-bold text-base text-content-primary mb-0 pb-2 border-b-4 border-obsidian-800">{label}</h3>
            <LedgerTable aria-label={label}>
              <thead>
                <tr>
                  <th scope="col">Test</th>
                  <th scope="col" className="ledger-num">Flagged</th>
                  <th scope="col" className="ledger-num">Rate</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <TestResultRow
                    key={r.test_key}
                    result={r}
                    entryRenderer={entryRenderer}
                    expandedLabel={expandedLabel}
                    tierLabelOverrides={tierLabelOverrides}
                    toolKey={toolKey}
                  />
                ))}
              </tbody>
            </LedgerTable>
          </div>
        )
      })}
    </div>
  )
}
