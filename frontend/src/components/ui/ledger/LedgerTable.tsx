'use client'

import { useEffect, useRef, useState, type ReactNode, type TableHTMLAttributes } from 'react'

/**
 * LedgerTable — Sprint 962 (E2 "Annual Report" look).
 *
 * A thin wrapper for `.ledger-table` (globals.css): 1px obsidian rule under the
 * header, oatmeal-300 hairline rows, and a `tfoot` total with a single rule
 * above and a double underline. Wide tables scroll sideways inside their own
 * box, never the page. Amount cells use `.ledger-num` (right-aligned,
 * `font-mono`).
 *
 * Sprint 968: the scroll box is `relative`, so absolutely positioned content
 * (an `sr-only` header) is clipped by it instead of widening the page; and it
 * takes keyboard focus only while it actually scrolls (WCAG 2.1.1, axe
 * `scrollable-region-focusable`), so short tables add no tab stop.
 */

interface LedgerTableProps extends TableHTMLAttributes<HTMLTableElement> {
  children: ReactNode
  /** Classes for the scroll wrapper. */
  wrapperClassName?: string
}

export function LedgerTable({ children, className = '', wrapperClassName = '', ...rest }: LedgerTableProps) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const [scrolls, setScrolls] = useState(false)

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const measure = () => setScrolls(el.scrollWidth > el.clientWidth + 1)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const label = rest['aria-label']
  return (
    <div
      ref={wrapRef}
      className={`ledger-table-wrap relative overflow-x-auto ${wrapperClassName}`}
      {...(scrolls
        ? { tabIndex: 0, role: 'region', 'aria-label': label ? `${label} (scrolls sideways)` : 'Table (scrolls sideways)' }
        : {})}
    >
      <table className={`ledger-table ${className}`} {...rest}>
        {children}
      </table>
    </div>
  )
}

export default LedgerTable
