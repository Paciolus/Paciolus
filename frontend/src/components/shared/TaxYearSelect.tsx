'use client'

/**
 * TaxYearSelect — the one tax-year control (Sprint 1134).
 *
 * Used on every page where a tax year applies. A year awaiting sign-off is
 * listed but disabled, so a page cannot submit one. The page owns the state
 * (`useBuiltInTaxYear` / `useRecentTaxYear`).
 */

import { useId } from 'react'
import type { TaxYearState } from '@/hooks/useTaxYear'

interface TaxYearSelectProps {
  state: TaxYearState
  disabled?: boolean
  /** Label beside the control, or above it in a form grid. */
  layout?: 'inline' | 'stacked'
}

export function TaxYearSelect({ state, disabled = false, layout = 'inline' }: TaxYearSelectProps) {
  const id = useId()
  const { status, options, year, setYear, retry } = state
  const direction = layout === 'inline' ? 'items-center gap-2' : 'flex-col gap-1'

  if (status === 'error') {
    return (
      <p className="font-sans text-xs text-clay-700" role="alert">
        The tax years could not be loaded.{' '}
        <button type="button" onClick={retry} className="underline hover:text-obsidian-800">
          Try again
        </button>
      </p>
    )
  }

  return (
    <div className={`flex ${direction} text-xs font-sans text-content-secondary`}>
      <label htmlFor={id}>Tax year</label>
      <select
        id={id}
        value={year ?? ''}
        onChange={e => setYear(Number(e.target.value))}
        disabled={disabled || year === null}
        className="px-2 py-1.5 rounded border border-theme bg-surface-card font-mono text-xs text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-500 disabled:opacity-50"
      >
        {year === null && <option value="">{status === 'loading' ? 'Loading…' : 'None available'}</option>}
        {options.map(option => (
          <option key={option.year} value={option.year} disabled={option.disabled}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  )
}
