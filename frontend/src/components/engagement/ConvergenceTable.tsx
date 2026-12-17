'use client';

import { motion } from 'framer-motion';
import { TOOL_NAME_LABELS } from '@/types/engagement';
import type { ConvergenceResponse , ToolName } from '@/types/engagement';


interface ConvergenceTableProps {
  data: ConvergenceResponse;
  onExportCsv: () => void;
  isExporting?: boolean;
}

/**
 * Cross-Tool Account Convergence Index — Sprint 288
 *
 * Displays accounts flagged by multiple diagnostic tools within an engagement.
 * Convergence count indicates how many tools flagged each account.
 *
 * Guardrails:
 * - NO composite score, NO risk classification — raw convergence count only
 * - Non-dismissible disclaimer (Guardrail 5)
 * - Oat & Obsidian palette only
 */
export function ConvergenceTable({ data, onExportCsv, isExporting = false }: ConvergenceTableProps) {
  if (data.items.length === 0) {
    return (
      <div className="space-y-4">
        <ConvergenceDisclaimer />
        <div className="ledger-panel text-center py-12">
          <svg className="w-12 h-12 mx-auto text-content-secondary mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
          </svg>
          <p className="text-content-secondary font-sans text-sm">
            No convergence data available. Run diagnostic tools within this workspace to see cross-tool account convergence.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <ConvergenceDisclaimer />

      {/* Header with export */}
      <div className="flex items-center justify-between">
        <p className="text-sm font-sans text-content-secondary">
          {data.total_accounts} account{data.total_accounts === 1 ? '' : 's'} flagged across tools
        </p>
        <button
          onClick={onExportCsv}
          disabled={isExporting}
          className="btn-secondary inline-flex items-center gap-2 px-4 py-2 text-sm disabled:opacity-50"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          {isExporting ? 'Exporting...' : 'Export CSV'}
        </button>
      </div>

      {/* Table */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, type: 'tween' as const }}
      >
        <div className="overflow-x-auto">
          <table className="ledger-table" role="table">
            <thead>
              <tr>
                <th>Account</th>
                <th className="text-center w-32">Convergence Count</th>
                <th>Tools</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.account}>
                  <td className="font-mono text-sm">
                    {item.account}
                  </td>
                  <td className="text-center">
                    <ConvergenceCountBadge count={item.convergence_count} />
                  </td>
                  <td>
                    <div className="flex flex-wrap gap-1.5">
                      {item.tools_flagging_it.map((tool) => (
                        <span
                          key={tool}
                          className="inline-flex items-center px-2 py-0.5 rounded-xs text-xs font-sans bg-oatmeal-100 text-content-secondary border border-oatmeal-300"
                        >
                          {TOOL_NAME_LABELS[tool as ToolName] ?? tool}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </motion.div>
    </div>
  );
}

function ConvergenceCountBadge({ count }: { count: number }) {
  let colorClasses: string;

  if (count >= 3) {
    colorClasses = 'text-clay-700 border-clay-700';
  } else if (count === 2) {
    colorClasses = 'text-content-primary border-obsidian-800';
  } else {
    colorClasses = 'text-content-secondary border-oatmeal-400';
  }

  return (
    <span className={`inline-flex items-center justify-center min-w-[28px] px-2 py-0.5 rounded-xs type-num-xs font-semibold border ${colorClasses}`}>
      {count}
    </span>
  );
}

function ConvergenceDisclaimer() {
  return (
    <div className="py-3 border-y border-oatmeal-300">
      <p className="text-xs font-sans text-content-secondary leading-relaxed">
        <span className="font-semibold">Cross-Tool Convergence Index &mdash; Informational Only.</span>{' '}
        Convergence counts indicate how many diagnostic tools flagged an account.
        This is NOT an audit risk assessment or risk classification. The practitioner is solely
        responsible for evaluating significance and determining appropriate procedures.
      </p>
    </div>
  );
}
