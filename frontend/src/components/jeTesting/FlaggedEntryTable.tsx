'use client'

import { FlaggedEntriesTable, type ColumnDef } from '@/components/shared/testing/FlaggedEntriesTable'
import { NO_EXCEPTIONS_FLAGGED } from '@/content/disclaimers'
import type { JETestResult, JournalEntryData } from '@/types/jeTesting'

interface FlaggedEntryTableProps {
  results: JETestResult[]
}

const columns: ColumnDef<JournalEntryData>[] = [
  {
    field: 'account',
    label: 'Account',
    render: (fe) => (
      <>
        <span className="font-sans text-sm text-content-primary">
          {fe.entry.account || '\u2014'}
        </span>
        {fe.entry.entry_id && (
          <span className="font-mono text-xs text-content-tertiary ml-2">#{fe.entry.entry_id}</span>
        )}
      </>
    ),
    sortValue: (fe) => fe.entry.account || '',
  },
  {
    field: 'date',
    label: 'Date',
    render: (fe) => (
      <span className="font-mono text-xs text-content-tertiary">
        {fe.entry.posting_date || fe.entry.entry_date || '\u2014'}
      </span>
    ),
    sortValue: (fe) => fe.entry.posting_date || fe.entry.entry_date || '',
  },
  {
    field: 'amount',
    label: 'Amount',
    render: (fe) => {
      const amt = fe.entry.debit || fe.entry.credit || 0
      return (
        <span className="font-mono text-sm text-content-primary text-right block">
          ${Math.abs(amt).toLocaleString(undefined, { minimumFractionDigits: 2 })}
        </span>
      )
    },
    sortValue: (fe) => Math.abs(fe.entry.debit || fe.entry.credit || 0),
  },
  {
    // Sprint 1003: a reciprocal row's partner count and the pair group that lists them.
    field: 'partners',
    label: 'Partners',
    render: (fe) => {
      const partners = fe.details?.partner_count
      if (typeof partners !== 'number') return <span className="font-mono text-xs text-content-tertiary">{'\u2014'}</span>
      return (
        <span className="font-mono text-xs text-content-primary text-right block">
          {partners.toLocaleString()} <span className="text-content-tertiary">({String(fe.details?.pair_group ?? '')})</span>
        </span>
      )
    },
    sortValue: (fe) => (typeof fe.details?.partner_count === 'number' ? fe.details.partner_count : -1),
  },
]

const SEARCH_FIELDS = ['account', 'description', 'entry_id', 'issue']

export function FlaggedEntryTable({ results }: FlaggedEntryTableProps) {
  return (
    <FlaggedEntriesTable
      results={results}
      columns={columns}
      searchFields={SEARCH_FIELDS}
      searchPlaceholder="Search account, description, entry ID..."
      emptyMessage={NO_EXCEPTIONS_FLAGGED}
      entityLabel="entries"
    />
  )
}
