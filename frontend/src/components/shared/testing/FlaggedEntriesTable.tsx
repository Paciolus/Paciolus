'use client'

import { useState, useMemo, type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { Reveal } from '@/components/ui/Reveal'
import type { FlagListing, RepresentativeGroup, TestingSeverity } from '@/types/testingShared'
import { cutListing, listingShownText } from '@/utils/flagListing'
import { TIMING, EASE } from '@/utils/motionTokens'

const ITEMS_PER_PAGE = 25

const SEVERITY_ORDER: Record<TestingSeverity, number> = { high: 3, medium: 2, low: 1, informational: 0 }

// Sprint 773c: hoisted from inline literals on motion.tr so the row
// renderer doesn't allocate three fresh objects per row per render.
const ROW_INITIAL = { opacity: 0, x: -2 } as const
const ROW_ANIMATE = { opacity: 1, x: 0 } as const
const ROW_TRANSITION = { duration: TIMING.settle, ease: EASE.emphasis } as const

// ─── Types ───────────────────────────────────────────────────────────────────

export type ColumnDef<TEntry extends Record<string, unknown> = Record<string, unknown>> = {
  field: string
  label: string
  render: (fe: FlatFlaggedEntry<TEntry>) => ReactNode
  sortValue?: (fe: FlatFlaggedEntry<TEntry>) => string | number
}

export type FlatFlaggedEntry<TEntry extends Record<string, unknown> = Record<string, unknown>> = {
  entry: TEntry
  severity: TestingSeverity
  test_name: string
  test_key: string
  issue: string
  confidence: number
  /** Sprint 1003: test-specific detail (a reciprocal row's partner_count and pair_group). */
  details?: Record<string, unknown> | null
}

/** Minimal result shape — compatible with all 7 domain TestResult types. */
export type FlaggedResultInput<TEntry extends Record<string, unknown> = Record<string, unknown>> = {
  test_key: string
  test_name?: string
  entries_flagged: number
  flagged_entries: Array<{
    entry: TEntry
    severity: TestingSeverity
    test_name: string
    test_key: string
    issue: string
    confidence: number
  }>
  skipped?: boolean
  /** Sprint 1015: present when the test's list was cut at its cap */
  listing?: FlagListing | null
  /** Sprint 1019: groups of which only the largest few entries are flagged */
  representative?: RepresentativeGroup[] | null
}

export type FlaggedEntriesTableProps<TEntry extends Record<string, unknown> = Record<string, unknown>> = {
  results: FlaggedResultInput<TEntry>[]
  columns: ColumnDef<TEntry>[]
  searchFields: string[]
  searchPlaceholder: string
  emptyMessage: string
  entityLabel: string
  filterSkipped?: boolean
}

// ─── Severity Badge ──────────────────────────────────────────────────────────

// Sprint 964 (E2 "Annual Report" look): severity is set as text — clay only
// for High (flagged items), obsidian for Medium, secondary for the rest.
const SEVERITY_BADGE_COLORS: Record<TestingSeverity, string> = {
  high: 'text-clay-700 font-bold',
  medium: 'text-obsidian-800 font-bold',
  low: 'text-content-secondary',
  informational: 'text-content-secondary',
}

function severityBadge(severity: TestingSeverity) {
  return (
    <span className={`text-[11px] font-sans tracking-[0.06em] ${SEVERITY_BADGE_COLORS[severity]}`}>
      {severity.toUpperCase()}
    </span>
  )
}

// ─── Component ───────────────────────────────────────────────────────────────

export function FlaggedEntriesTable<TEntry extends Record<string, unknown>>({
  results,
  columns,
  searchFields,
  searchPlaceholder,
  emptyMessage,
  entityLabel,
  filterSkipped = false,
}: FlaggedEntriesTableProps<TEntry>) {
  const [searchQuery, setSearchQuery] = useState('')
  const [severityFilter, setSeverityFilter] = useState<TestingSeverity | 'all'>('all')
  const [testFilter, setTestFilter] = useState<string>('all')
  const [sortField, setSortField] = useState<string>('severity')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(0)
  const [expandedRow, setExpandedRow] = useState<number | null>(null)

  // Flatten all flagged entries
  const allFlagged = useMemo(() => {
    const entries: FlatFlaggedEntry<TEntry>[] = []
    for (const tr of results) {
      if (filterSkipped && tr.skipped) continue
      for (const fe of tr.flagged_entries) {
        entries.push(fe as FlatFlaggedEntry<TEntry>)
      }
    }
    return entries
  }, [results, filterSkipped])

  // Sprint 1015 (10A): tests whose list was cut at its cap ("50 of 812 shown").
  const cutTests = useMemo(() => {
    const out: { key: string; name: string; listing: FlagListing }[] = []
    for (const tr of results) {
      if (filterSkipped && tr.skipped) continue
      const listing = cutListing(tr)
      if (listing) out.push({ key: tr.test_key, name: tr.test_name ?? tr.test_key, listing })
    }
    return out
  }, [results, filterSkipped])

  // Sprint 1019 (10E): tests that flag the largest few entries of a group.
  const selections = useMemo(() => {
    const out: { key: string; text: string }[] = []
    for (const tr of results) {
      if (filterSkipped && tr.skipped) continue
      for (const g of tr.representative ?? []) {
        out.push({ key: `${tr.test_key}:${g.group}`, text: `${tr.test_name ?? tr.test_key}: flags ${g.text}` })
      }
    }
    return out
  }, [results, filterSkipped])

  // Available test keys for filter
  const testKeys = useMemo(() => {
    const keys = new Set<string>()
    for (const tr of results) {
      if (filterSkipped && tr.skipped) continue
      if (tr.entries_flagged > 0) keys.add(tr.test_key)
    }
    return Array.from(keys).sort()
  }, [results, filterSkipped])

  // Filter + sort
  const filtered = useMemo(() => {
    let items = [...allFlagged]

    if (severityFilter !== 'all') {
      items = items.filter(fe => fe.severity === severityFilter)
    }
    if (testFilter !== 'all') {
      items = items.filter(fe => fe.test_key === testFilter)
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      items = items.filter(fe => {
        for (const field of searchFields) {
          if (field === 'issue') {
            if (fe.issue.toLowerCase().includes(q)) return true
          } else {
            const val = fe.entry[field]
            if (val != null && String(val).toLowerCase().includes(q)) return true
          }
        }
        return false
      })
    }

    // Build column lookup for sort
    const colMap = new Map<string, ColumnDef<TEntry>>()
    for (const col of columns) {
      colMap.set(col.field, col)
    }

    items.sort((a, b) => {
      let cmp = 0
      if (sortField === 'severity') {
        cmp = SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity]
      } else if (sortField === 'test') {
        cmp = a.test_name.localeCompare(b.test_name)
      } else {
        const col = colMap.get(sortField)
        if (col?.sortValue) {
          const aVal = col.sortValue(a)
          const bVal = col.sortValue(b)
          if (typeof aVal === 'number' && typeof bVal === 'number') {
            cmp = aVal - bVal
          } else {
            cmp = String(aVal).localeCompare(String(bVal))
          }
        }
      }
      return sortDir === 'desc' ? -cmp : cmp
    })

    return items
  }, [allFlagged, severityFilter, testFilter, searchQuery, sortField, sortDir, searchFields, columns])

  const totalPages = Math.ceil(filtered.length / ITEMS_PER_PAGE)
  const paged = filtered.slice(page * ITEMS_PER_PAGE, (page + 1) * ITEMS_PER_PAGE)

  const handleSort = (field: string) => {
    if (sortField === field) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSortField(field)
      setSortDir('desc')
    }
    setPage(0)
  }

  const sortIndicator = (field: string) =>
    sortField === field ? (sortDir === 'desc' ? ' \u25BC' : ' \u25B2') : ''

  if (allFlagged.length === 0) {
    return (
      <div className="py-8 text-center border-y border-oatmeal-300">
        <p className="font-sans text-content-secondary">{emptyMessage}</p>
      </div>
    )
  }

  // Build header columns: Test + domain columns + Severity + Issue
  const headerColumns = [
    { field: 'test', label: 'Test' },
    ...columns.map(c => ({ field: c.field, label: c.label })),
    { field: 'severity', label: 'Severity' },
  ]

  return (
    <Reveal>
    <div className="space-y-4">
      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 pb-3">
        <input
          type="text"
          placeholder={searchPlaceholder}
          value={searchQuery}
          onChange={e => { setSearchQuery(e.target.value); setPage(0) }}
          className="flex-1 min-w-[200px] bg-surface-input border border-oatmeal-400 rounded-xs px-3 py-2 text-sm font-sans text-content-primary placeholder-content-tertiary focus:outline-hidden focus:border-obsidian-800"
        />
        <select
          value={severityFilter}
          onChange={e => { setSeverityFilter(e.target.value as TestingSeverity | 'all'); setPage(0) }}
          className="bg-surface-input border border-oatmeal-400 rounded-xs px-3 py-2 text-sm font-sans text-content-primary focus:outline-hidden focus:border-obsidian-800"
        >
          <option value="all">All Severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
          <option value="informational">Informational</option>
        </select>
        <select
          value={testFilter}
          onChange={e => { setTestFilter(e.target.value); setPage(0) }}
          className="bg-surface-input border border-oatmeal-400 rounded-xs px-3 py-2 text-sm font-sans text-content-primary focus:outline-hidden focus:border-obsidian-800"
        >
          <option value="all">All Tests</option>
          {testKeys.map(key => (
            <option key={key} value={key}>{key.replace(/_/g, ' ')}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="relative overflow-x-auto">
        <table className="ledger-table">
          <thead>
            <tr>
              {headerColumns.map(col => (
                <th
                  key={col.field}
                  onClick={() => handleSort(col.field)}
                  className="cursor-pointer hover:text-content-primary select-none whitespace-nowrap"
                >
                  {col.label}{sortIndicator(col.field)}
                </th>
              ))}
              <th>Issue</th>
            </tr>
          </thead>
          <tbody>
            {paged.map((fe, i) => {
              const globalIdx = page * ITEMS_PER_PAGE + i
              const isExpanded = expandedRow === globalIdx

              return (
                <motion.tr
                  key={`${fe.test_key}-${String(fe.entry['row_number'] ?? fe.entry['row_index'] ?? i)}-${i}`}
                  initial={ROW_INITIAL}
                  animate={ROW_ANIMATE}
                  transition={ROW_TRANSITION}
                  className={`cursor-pointer transition-colors ${isExpanded ? 'bg-oatmeal-100' : 'hover:bg-oatmeal-50'}`}
                  onClick={() => setExpandedRow(isExpanded ? null : globalIdx)}
                >
                  <td>
                    <span className="font-sans text-xs text-content-secondary">
                      {fe.test_name}
                    </span>
                  </td>
                  {columns.map(col => (
                    <td key={col.field}>
                      {col.render(fe)}
                    </td>
                  ))}
                  <td>{severityBadge(fe.severity)}</td>
                  <td>
                    <span className="font-sans text-xs text-content-secondary line-clamp-1">
                      {fe.issue}
                    </span>
                  </td>
                </motion.tr>
              )
            })}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={headerColumns.length + 1}>
                <span className="font-sans text-sm">
                  {filtered.length} of {allFlagged.length} {entityLabel}
                </span>
                {selections.map(t => (
                  <span key={t.key} className="block font-sans text-xs text-content-secondary">
                    {t.text}
                  </span>
                ))}
                {cutTests.map(t => (
                  <span key={t.key} className="block font-sans text-xs text-content-secondary">
                    {t.name}: {listingShownText(t.listing)} ({t.listing.selection})
                  </span>
                ))}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between">
          <button
            onClick={() => setPage(p => Math.max(0, p - 1))}
            disabled={page === 0}
            className="px-3 py-1.5 border border-oatmeal-400 rounded-xs text-content-primary font-sans text-sm disabled:opacity-30 hover:border-obsidian-800 transition-colors"
          >
            Previous
          </button>
          <span className="font-sans text-xs text-content-secondary">
            Page {page + 1} of {totalPages}
          </span>
          <button
            onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))}
            disabled={page >= totalPages - 1}
            className="px-3 py-1.5 border border-oatmeal-400 rounded-xs text-content-primary font-sans text-sm disabled:opacity-30 hover:border-obsidian-800 transition-colors"
          >
            Next
          </button>
        </div>
      )}
    </div>
    </Reveal>
  )
}
