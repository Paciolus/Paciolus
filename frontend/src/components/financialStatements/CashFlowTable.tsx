import { formatCurrency } from '@/utils'
import type { CashFlowStatement } from './types'

export function CashFlowTable({ cashFlow }: { cashFlow: CashFlowStatement }) {
  // Sprint 1129: every total needs the changes since a prior period, so without one none is stated.
  const total = (amount: number) => (cashFlow.hasPriorPeriod ? formatCurrency(amount) : 'Not computed')
  const totalColor = (amount: number) =>
    cashFlow.hasPriorPeriod && amount < 0 ? 'text-theme-error-text' : 'text-content-primary'

  return (
    <div className="overflow-x-auto space-y-4">
      {[cashFlow.operating, cashFlow.investing, cashFlow.financing].map(section => (
        <div key={section.label}>
          <div className="font-serif text-content-primary text-sm font-medium mb-2 pt-2">{section.label}</div>
          <table className="w-full text-sm mb-1">
            <tbody>
              {section.items.map((item, idx) => (
                <tr key={`${item.label}-${idx}`}>
                  <td className="py-1 px-3 pl-8 text-content-secondary font-sans">
                    {item.label}
                    {item.source && (
                      <span className="ml-2 text-[10px] text-content-tertiary font-mono">[{item.source}]</span>
                    )}
                  </td>
                  <td className={`py-1 px-3 text-right font-mono w-40 ${item.amount < 0 ? 'text-theme-error-text' : 'text-content-secondary'}`}>
                    {formatCurrency(item.amount)}
                  </td>
                </tr>
              ))}
              <tr className="border-t border-theme">
                <td className="py-1.5 px-3 pl-8 font-sans font-medium text-content-primary">
                  Net {section.label.replace('Cash Flows from ', '')}
                </td>
                <td className={`py-1.5 px-3 text-right font-mono font-medium w-40 ${totalColor(section.subtotal)}`}>
                  {total(section.subtotal)}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      ))}

      {/* Net Change */}
      <div className="border-t-2 border-double border-theme-hover pt-2">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <tbody>
            <tr>
              <td className="py-1.5 px-3 font-serif font-bold text-content-primary">NET CHANGE IN CASH</td>
              <td className={`py-1.5 px-3 text-right font-mono font-bold w-40 ${totalColor(cashFlow.netChange)}`}>
                {total(cashFlow.netChange)}
              </td>
            </tr>
          </tbody>
        </table>
        </div>
      </div>

      {/* Reconciliation */}
      {cashFlow.hasPriorPeriod && (
        <div className="pt-2">
          <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <tbody>
              <tr>
                <td className="py-1 px-3 text-content-secondary font-sans">Beginning Cash</td>
                <td className="py-1 px-3 text-right font-mono text-content-secondary w-40">{formatCurrency(cashFlow.beginningCash)}</td>
              </tr>
              <tr>
                <td className="py-1 px-3 text-content-secondary font-sans">Net Change in Cash</td>
                <td className="py-1 px-3 text-right font-mono text-content-secondary w-40">{formatCurrency(cashFlow.netChange)}</td>
              </tr>
              <tr className="border-t-2 border-double border-theme-hover">
                <td className="py-1.5 px-3 font-serif font-bold text-content-primary">Ending Cash</td>
                <td className="py-1.5 px-3 text-right font-mono font-bold text-content-primary w-40">{formatCurrency(cashFlow.endingCash)}</td>
              </tr>
            </tbody>
          </table>
          </div>

          <div className="mt-3 flex justify-center">
            {cashFlow.isReconciled ? (
              <span className="text-xs font-mono px-3 py-1 rounded-full bg-oatmeal-100 text-sage-700 border border-oatmeal-300">
                RECONCILED
              </span>
            ) : (
              <span className="text-xs font-mono px-3 py-1 rounded-full bg-clay-500/20 text-theme-error-text border border-clay-500/30">
                UNRECONCILED ({formatCurrency(cashFlow.reconciliationDifference)})
              </span>
            )}
          </div>
        </div>
      )}

      {/* Notes */}
      {cashFlow.notes.length > 0 && (
        <div className="pt-2 space-y-1">
          {cashFlow.notes.map((note, idx) => (
            <p key={idx} className="text-xs text-content-tertiary font-sans italic">
              Note: {note}
            </p>
          ))}
        </div>
      )}
    </div>
  )
}
