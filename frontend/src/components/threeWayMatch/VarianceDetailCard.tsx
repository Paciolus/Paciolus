'use client'

import type { MatchVarianceData } from '@/types/threeWayMatch'
import { VARIANCE_SEVERITY_COLORS } from '@/types/threeWayMatch'

interface VarianceDetailCardProps {
  variances: MatchVarianceData[]
}

const fmt = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const pct = (n: number) => `${(n * 100).toFixed(1)}%`

const FIELD_LABELS: Record<string, string> = {
  amount: 'Amount Variance',
  quantity: 'Quantity Variance',
  billed_quantity: 'Billed vs Received',
  price: 'Price Variance',
  date: 'Date Variance',
}

const FIELD_ICONS: Record<string, string> = {
  amount: '$',
  quantity: '#',
  billed_quantity: '#',
  price: '¢',
  date: '📅',
}

export function VarianceDetailCard({ variances }: VarianceDetailCardProps) {
  if (variances.length === 0) return null

  // Group by field type
  const grouped = variances.reduce<Record<string, MatchVarianceData[]>>((acc, v) => {
    const key = v.field
    if (!acc[key]) acc[key] = []
    acc[key].push(v)
    return acc
  }, {})

  const countBySeverity = {
    high: variances.filter(v => v.severity === 'high').length,
    medium: variances.filter(v => v.severity === 'medium').length,
    low: variances.filter(v => v.severity === 'low').length,
  }

  return (
 <div className="ledger-panel p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h3 className="font-serif text-sm text-content-primary">Material Variances</h3>
        <div className="flex items-center gap-2">
          {countBySeverity.high > 0 && (
            <span className="px-2 py-0.5 rounded-sm text-xs font-sans bg-clay-50 text-clay-700 border border-clay-200">
              {countBySeverity.high} High
            </span>
          )}
          {countBySeverity.medium > 0 && (
            <span className="px-2 py-0.5 rounded-sm text-xs font-sans bg-oatmeal-100 text-obsidian-500 border border-oatmeal-300">
              {countBySeverity.medium} Medium
            </span>
          )}
          {countBySeverity.low > 0 && (
            <span className="px-2 py-0.5 rounded-sm text-xs font-sans bg-oatmeal-50 text-sage-700 border border-oatmeal-300">
              {countBySeverity.low} Low
            </span>
          )}
        </div>
      </div>

      {/* Variance Groups */}
      <div className="space-y-3">
        {Object.entries(grouped).map(([field, fieldVars]) => (
          <div key={field} className="bg-surface-card-secondary rounded-xs p-4">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-lg">{FIELD_ICONS[field] || '?'}</span>
              <h4 className="font-sans text-sm font-medium text-content-primary">
                {FIELD_LABELS[field] || field} ({fieldVars.length})
              </h4>
            </div>
            <div className="space-y-2">
              {fieldVars.slice(0, 10).map((v, idx) => (
                <div key={idx} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-3">
                    <span className={`inline-block px-1.5 py-0.5 rounded-sm border ${VARIANCE_SEVERITY_COLORS[v.severity]}`}>
                      {v.severity}
                    </span>
                    <span className="font-sans text-content-secondary">
                      {field === 'date'
                        ? `${v.variance_amount.toFixed(0)} days late`
                        : field === 'quantity'
                          ? `PO: ${fmt(v.po_value || 0)} → Rcvd: ${fmt(v.receipt_value || 0)}`
                          : field === 'billed_quantity'
                            ? `Inv: ${fmt(v.invoice_value || 0)} → Rcvd: ${fmt(v.receipt_value || 0)}`
                            : `PO: $${fmt(v.po_value || 0)} → Inv: $${fmt(v.invoice_value || 0)}`
                      }
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-content-primary">
                      {field === 'date'
                        ? `${v.variance_amount.toFixed(0)} days`
                        : field === 'quantity' || field === 'billed_quantity'
                          ? `${fmt(v.variance_amount)} units`
                          : `$${fmt(v.variance_amount)}`
                      }
                    </span>
                    {v.variance_pct > 0 && field !== 'date' && (
                      <span className="font-mono text-content-tertiary">{pct(v.variance_pct)}</span>
                    )}
                  </div>
                </div>
              ))}
              {fieldVars.length > 10 && (
                <p className="text-xs font-sans text-content-tertiary text-center pt-1">
                  + {fieldVars.length - 10} more
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
