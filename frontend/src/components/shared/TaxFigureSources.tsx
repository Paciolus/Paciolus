'use client'

/**
 * TaxFigureSources — where each built-in statutory figure came from (Sprint 860).
 *
 * CEO decision 2026-12-05: every figure the W-2 and 1099 tools apply is shown
 * with its value, the IRS document it was read from (a link) and the sentence
 * that states it, with the year's sign-off. Collapsed by default; a native
 * <details> element, so it opens with the keyboard. Follows the tax year of
 * the latest result, and has its own selector.
 */

import { useId, useState } from 'react'
import { useTaxFigureSources } from '@/hooks/useTaxFigureSources'
import type { TaxFigureTool } from '@/types/taxFigureSources'

interface TaxFigureSourcesProps {
  tool: TaxFigureTool
  /** The tax year of the latest run; the panel follows it. */
  taxYear?: number | null
  className?: string
}

export function TaxFigureSources({ tool, taxYear = null, className = '' }: TaxFigureSourcesProps) {
  const [chosenYear, setChosenYear] = useState<number | null>(taxYear)
  // Follow a new run's tax year (state derived from a prop, adjusted during render).
  const [followedYear, setFollowedYear] = useState<number | null>(taxYear)
  if (taxYear !== followedYear) {
    setFollowedYear(taxYear)
    if (taxYear !== null) setChosenYear(taxYear)
  }

  const { sources, error, loading } = useTaxFigureSources(tool, chosenYear)
  const selectId = useId()
  const years = sources?.built_in_years ?? []
  // Never show one year's figures under another year's request.
  const shown = error || loading ? null : sources
  const usesEarlierTable = shown !== null && shown.figures_from_tax_year !== shown.tax_year

  return (
    <details className={`theme-card p-4 ${className}`} data-testid="tax-figure-sources">
      <summary className="cursor-pointer font-serif text-sm text-content-primary">
        Sources of the statutory figures
      </summary>
      <div className="mt-4 space-y-3">
        <p className="font-sans text-xs text-content-tertiary">
          Each figure this tool applies, the IRS document it was read from, and the sentence in that document that
          states it.
        </p>

        {years.length > 0 && (
          <div className="flex items-center gap-2">
            <label htmlFor={selectId} className="font-sans text-xs text-content-secondary">
              Tax year
            </label>
            <select
              id={selectId}
              value={(shown ?? sources)?.figures_from_tax_year ?? ''}
              onChange={e => setChosenYear(Number.parseInt(e.target.value, 10))}
              className="px-2 py-1 rounded-sm border border-theme bg-surface-card font-mono text-xs text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-500"
            >
              {years.map((year, index) => (
                <option key={year} value={year}>
                  {tool === 'form_1099' && index === 0 ? `${year} and earlier` : year}
                </option>
              ))}
            </select>
          </div>
        )}

        {loading && !shown && <p className="font-sans text-xs text-content-tertiary">Loading sources…</p>}

        {error && (
          <p className="font-sans text-xs text-clay-700" role="alert">
            {error}
          </p>
        )}

        {shown && (
          <>
            {usesEarlierTable && (
              <p className="font-sans text-xs text-content-secondary">
                Tax year <span className="font-mono">{shown.tax_year}</span> uses the{' '}
                <span className="font-mono">{shown.figures_from_tax_year}</span> figures.
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-sans">
                <caption className="sr-only">
                  Statutory figures for tax year {shown.figures_from_tax_year} and their sources
                </caption>
                <thead>
                  <tr className="text-left text-content-secondary border-b border-theme">
                    <th scope="col" className="font-medium py-1.5 pr-3">Figure</th>
                    <th scope="col" className="font-medium py-1.5 pr-3 text-right">Value</th>
                    <th scope="col" className="font-medium py-1.5 pr-3">Document</th>
                    <th scope="col" className="font-medium py-1.5">Quoted sentence</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.figures.map(figure => (
                    <tr key={figure.key} className="align-top border-b border-theme last:border-b-0">
                      <th scope="row" className="py-1.5 pr-3 text-left font-normal text-content-primary">
                        {figure.label}
                      </th>
                      <td className="py-1.5 pr-3 text-right font-mono text-content-primary whitespace-nowrap">
                        {figure.display_value}
                      </td>
                      <td className="py-1.5 pr-3">
                        <a
                          href={figure.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-sage-700 hover:text-obsidian-800 underline dark:text-sage-400"
                        >
                          {figure.citation}
                          <span className="sr-only"> (opens in a new tab)</span>
                        </a>
                      </td>
                      <td className="py-1.5 text-content-secondary">
                        <q className="italic">{figure.excerpt}</q>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="font-sans text-xs text-content-secondary">{shown.sign_off_line}</p>
          </>
        )}
      </div>
    </details>
  )
}
