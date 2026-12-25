'use client'

import type { JETestResult } from '@/types/jeTesting'

/**
 * Sprint 1003: the reciprocal entries test's pair groups. Each group of rows of
 * one amount is listed once with the rule that pairs them, so every pair can be
 * rebuilt; the flagged entries table shows each row once with its partner count.
 */

/** Row numbers as ranges ("2-6, 9, 12-20"). */
export function compressRows(rows: number[]): string {
  const sorted = [...rows].sort((a, b) => a - b)
  const parts: string[] = []
  let i = 0
  while (i < sorted.length) {
    let j = i
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j]! + 1) j++
    parts.push(i === j ? String(sorted[i]) : `${sorted[i]}-${sorted[j]}`)
    i = j + 1
  }
  return parts.join(', ')
}

function formatAmount(value: number): string {
  return `$${Math.abs(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function PairGroupsTable({ results }: { results: JETestResult[] }) {
  const test = results.find((r) => r.test_key === 'reciprocal_entries')
  const groups = test?.pair_groups ?? []
  if (!test || groups.length === 0) return null
  const pairTotal = groups.reduce((sum, g) => sum + g.pair_count, 0)

  return (
    <div className="ledger-panel p-4" data-testid="je-pair-groups">
      <h3 className="font-serif text-sm text-content-primary mb-1">Reciprocal pair groups</h3>
      <p className="font-sans text-xs text-content-secondary mb-3">
        <span className="font-mono">{test.entries_flagged.toLocaleString()}</span> entries,{' '}
        <span className="font-mono">{pairTotal.toLocaleString()}</span> pairs in{' '}
        <span className="font-mono">{groups.length.toLocaleString()}</span> {groups.length === 1 ? 'group' : 'groups'}.{' '}
        {groups[0]!.rule}
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs font-sans">
          <thead>
            <tr className="text-left text-content-secondary">
              <th className="font-medium py-1">Group</th>
              <th className="font-medium py-1 text-right">Amount</th>
              <th className="font-medium py-1">Dates</th>
              <th className="font-medium py-1">Debit rows</th>
              <th className="font-medium py-1">Credit rows</th>
              <th className="font-medium py-1 text-right">Pairs</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => {
              const debitRows = g.members.filter((m) => m.side !== 'credit').map((m) => m.row_number)
              const creditRows = g.members.filter((m) => m.side !== 'debit').map((m) => m.row_number)
              const dates = g.dates.length > 1 ? `${g.dates[0]} to ${g.dates[g.dates.length - 1]}` : (g.dates[0] ?? '')
              return (
                <tr key={g.group_id} className="border-t border-theme align-top">
                  <td className="py-1 font-mono text-content-primary">{g.group_id}</td>
                  <td className="py-1 text-right font-mono text-content-primary">{formatAmount(g.amount)}</td>
                  <td className="py-1 font-mono text-content-secondary">{dates}</td>
                  <td className="py-1 font-mono text-content-secondary break-words">{compressRows(debitRows)}</td>
                  <td className="py-1 font-mono text-content-secondary break-words">{compressRows(creditRows)}</td>
                  <td className="py-1 text-right font-mono text-content-primary">{g.pair_count.toLocaleString()}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
