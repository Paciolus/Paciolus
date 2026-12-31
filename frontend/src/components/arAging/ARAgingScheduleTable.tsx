import { LedgerTable } from '@/components/ui/ledger'
import type { ARAgingResult } from '@/types/arAging'
import { formatCurrency } from '@/utils/formatting'

/** The sub-ledger by age. A "Not aged" row holds items whose age could not be read, so the total is the ledger's. */
export function ARAgingScheduleTable({ schedule }: { schedule: NonNullable<ARAgingResult['aging_schedule']> }) {
  const count = schedule.reduce((sum, row) => sum + row.count, 0)
  const amount = schedule.reduce((sum, row) => sum + row.amount, 0)
  const notAged = schedule.find(row => row.bucket === 'Not aged')

  return (
    <div className="ledger-panel rounded-xs p-6">
      <LedgerTable aria-label="Aging schedule">
        <thead>
          <tr>
            <th scope="col">Days</th>
            <th scope="col" className="ledger-num">Items</th>
            <th scope="col" className="ledger-num">Amount</th>
            <th scope="col" className="ledger-num">Share</th>
          </tr>
        </thead>
        <tbody>
          {schedule.map(row => (
            <tr key={row.bucket}>
              <th scope="row" className="text-left font-normal">{row.bucket}</th>
              <td className="ledger-num">{row.count.toLocaleString()}</td>
              <td className="ledger-num">{formatCurrency(row.amount)}</td>
              <td className="ledger-num">{row.percentage.toFixed(1)}%</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className="text-left">Total</th>
            <td className="ledger-num">{count.toLocaleString()}</td>
            <td className="ledger-num">{formatCurrency(amount)}</td>
            <td className="ledger-num" />
          </tr>
        </tfoot>
      </LedgerTable>
      {notAged && (
        <p className="font-sans text-sm text-content-secondary mt-3">
          Not aged: the file gives no due date, days or aging bucket that could be read for these items. They are in the total
          and are not counted as past due.
        </p>
      )}
    </div>
  )
}
