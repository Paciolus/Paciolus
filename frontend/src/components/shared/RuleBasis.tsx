'use client'

import { useId, useState } from 'react'
import Link from 'next/link'
import { SOURCE_KIND_LABELS, type MethodologyRule } from '@/content/methodology-sources'

/** One threshold a test or rule ran with, as the backend formats it. */
export interface RuleParameter {
  label: string
  value: string
}

export interface RuleBasisItem {
  rule: MethodologyRule
  /** Thresholds this rule ran with (TB findings carry them per rule). */
  parameters?: RuleParameter[]
}

interface RuleBasisProps {
  /** Catalog tool key, for the Sources & Methodology link. */
  toolKey: string
  items: RuleBasisItem[]
  /** Thresholds the whole test ran with (testing tools report them per test). */
  parameters?: RuleParameter[]
}

/** The tools whose test thresholds a customer can save without the run reporting them per test. */
const TOOLS_WITH_SAVED_THRESHOLDS: ReadonlySet<string> = new Set(['ap_testing', 'payroll_testing'])

/**
 * "Described by a standard: ISA 240, AS 2401". A convention's sources only frame it, so it reads
 * "Paciolus convention (related standard: ASC 275)": no standard sets our number.
 */
function sourceText(rule: MethodologyRule): string {
  const label = SOURCE_KIND_LABELS[rule.kind].label
  if (rule.sources.length === 0) return label
  const codes = rule.sources.join(', ')
  if (rule.kind !== 'convention') return `${label}: ${codes}`
  return `${label} (related standard${rule.sources.length > 1 ? 's' : ''}: ${codes})`
}

function Parameters({ parameters }: { parameters: RuleParameter[] }) {
  return (
    <div>
      <dt className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary">Threshold this run</dt>
      <dd className="m-0">
        <ul className="m-0 p-0 list-none">
          {parameters.map(p => (
            <li key={p.label} className="font-sans text-xs text-content-primary">
              {p.label}: <span className="font-mono">{p.value}</span>
            </li>
          ))}
        </ul>
      </dd>
    </div>
  )
}

/**
 * Every finding names the rule it applies, the threshold it ran with
 * and where the rule comes from (or that it is a Paciolus convention).
 *
 * The rule, its kind of basis, sources and note are the Sources & Methodology
 * catalog's approved text; the thresholds come from the run. Closed, it shows the
 * basis; opened, the detail. A disclosure button (aria-expanded / aria-controls).
 */
export function RuleBasis({ toolKey, items, parameters }: RuleBasisProps) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  if (items.length === 0) return null

  const kinds = [...new Set(items.map(i => SOURCE_KIND_LABELS[i.rule.kind].label))]
  const showsDefaults =
    TOOLS_WITH_SAVED_THRESHOLDS.has(toolKey) && !parameters?.length && items.some(i => i.rule.configurable)
  const anchor = `tool-${toolKey.replace(/_/g, '-')}`

  return (
    <div className="mt-1.5" data-testid="rule-basis">
      <div className="flex flex-wrap items-center gap-2">
        {kinds.map(k => (
          <span
            key={k}
            className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary border border-oatmeal-400 px-1.5"
          >
            {k}
          </span>
        ))}
        <button
          type="button"
          onClick={() => setOpen(o => !o)}
          aria-expanded={open}
          aria-controls={panelId}
          className="font-sans text-xs text-content-secondary underline underline-offset-4 hover:text-content-primary"
        >
          Rule, threshold and source
          <span aria-hidden="true" className={`inline-block ml-1 transition-transform ${open ? 'rotate-90' : ''}`}>&rsaquo;</span>
        </button>
      </div>
      {open && (
        <div id={panelId} className="mt-2 border-l-2 border-oatmeal-400 pl-3 space-y-2">
          {items.map(({ rule, parameters: ruleParams }) => (
            <dl key={rule.test} className="m-0 space-y-1.5">
              <div>
                <dt className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary">Rule</dt>
                <dd className="m-0 font-sans text-xs text-content-primary">
                  <span className="font-bold">{rule.test}.</span> {rule.rule}
                </dd>
              </div>
              {ruleParams && ruleParams.length > 0 && <Parameters parameters={ruleParams} />}
              <div>
                <dt className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary">Source</dt>
                <dd className="m-0 font-sans text-xs text-content-primary">{sourceText(rule)}</dd>
              </div>
              {rule.note && (
                <div>
                  <dt className="font-sans text-[10px] font-bold uppercase tracking-[0.1em] text-content-secondary">Note</dt>
                  <dd className="m-0 font-sans text-xs text-content-secondary">{rule.note}</dd>
                </div>
              )}
            </dl>
          ))}
          {parameters && parameters.length > 0 && (
            <dl className="m-0">
              <Parameters parameters={parameters} />
            </dl>
          )}
          {showsDefaults && (
            <p className="m-0 font-sans text-xs text-content-secondary">
              These are the default thresholds. Any saved settings you changed are listed above the results.
            </p>
          )}
          <Link href={`/sources#${anchor}`} className="ledger-link font-sans text-xs">
            Sources &amp; Methodology
          </Link>
        </div>
      )}
    </div>
  )
}
