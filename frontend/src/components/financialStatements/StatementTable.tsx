import { formatCurrency } from '@/utils'
import type { StatementLineItem } from './types'

/** One colour per amount cell (Sprint 981: a negative line item used to carry two). */
function amountColor(item: StatementLineItem, isSectionHeader: boolean, isLineItem: boolean): string {
  if (isSectionHeader) return 'text-transparent'
  if (item.amount < 0) return 'text-theme-error-text'
  if (isLineItem) return 'text-content-secondary'
  if (item.isSubtotal || item.isTotal) return 'text-content-primary'
  return ''
}

export function StatementTable({ items }: { items: StatementLineItem[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-theme">
            <th className="text-left py-2 px-3 text-content-tertiary text-xs uppercase tracking-wider font-sans font-medium">
              Description
            </th>
            <th className="text-right py-2 px-3 text-content-tertiary text-xs uppercase tracking-wider font-sans font-medium w-40">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item, idx) => {
            const isSectionHeader = item.indentLevel === 0 && !item.isSubtotal && !item.isTotal && item.amount === 0
            const isLineItem = item.indentLevel === 1 && !item.isSubtotal && !item.isTotal

            return (
              <tr
                key={`${item.label}-${idx}`}
                className={`
                  ${item.isTotal ? 'border-t-2 border-double border-theme-hover' : ''}
                  ${item.isSubtotal ? 'border-t border-theme' : ''}
                `}
              >
                <td
                  className={`
                    py-1.5 px-3
                    ${isSectionHeader ? 'font-serif font-semibold text-content-primary pt-4' : ''}
                    ${isLineItem ? 'pl-8 text-content-secondary font-sans' : ''}
                    ${item.isSubtotal ? 'pl-8 font-sans font-medium text-content-primary' : ''}
                    ${item.isTotal ? 'font-serif font-bold text-content-primary' : ''}
                  `}
                >
                  <span>{item.label}</span>
                  {item.leadSheetRef && (
                    <span className="ml-2 text-[10px] text-content-tertiary font-mono">
                      [{item.leadSheetRef}]
                    </span>
                  )}
                </td>
                <td
                  className={`
                    py-1.5 px-3 text-right font-mono
                    ${item.isSubtotal ? 'font-medium border-t border-theme' : ''}
                    ${item.isTotal ? 'font-bold' : ''}
                    ${amountColor(item, isSectionHeader, isLineItem)}
                  `}
                >
                  {isSectionHeader ? '' : formatCurrency(item.amount)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
