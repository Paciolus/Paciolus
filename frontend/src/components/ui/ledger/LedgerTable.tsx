import type { ReactNode, TableHTMLAttributes } from 'react'

/**
 * LedgerTable — Sprint 962 (E2 "Annual Report" look).
 *
 * A thin wrapper for `.ledger-table` (globals.css): 1px obsidian rule under the
 * header, oatmeal-300 hairline rows, and a `tfoot` total with a single rule
 * above and a double underline. Wide tables scroll sideways inside their own
 * box, never the page. Amount cells use `.ledger-num` (right-aligned,
 * `font-mono`).
 */

interface LedgerTableProps extends TableHTMLAttributes<HTMLTableElement> {
  children: ReactNode
  /** Classes for the scroll wrapper. */
  wrapperClassName?: string
}

export function LedgerTable({ children, className = '', wrapperClassName = '', ...rest }: LedgerTableProps) {
  return (
    <div className={`ledger-table-wrap overflow-x-auto ${wrapperClassName}`}>
      <table className={`ledger-table ${className}`} {...rest}>
        {children}
      </table>
    </div>
  )
}

export default LedgerTable
