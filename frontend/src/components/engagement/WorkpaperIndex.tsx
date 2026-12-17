'use client';

import { motion } from 'framer-motion';
import type { WorkpaperIndex as WorkpaperIndexType, WorkpaperEntry } from '@/types/engagement';
import { DISPOSITION_LABELS, FollowUpDisposition } from '@/types/engagement';
import { staggerContainerTight, fadeUp } from '@/lib/motion';

interface WorkpaperIndexProps {
  index: WorkpaperIndexType;
}

function StatusBadge({ status }: { status: 'completed' | 'not_started' }) {
  if (status === 'completed') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-xs text-xs font-sans font-bold text-obsidian-800 border border-obsidian-800">
        Completed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-xs text-xs font-sans text-content-secondary border border-oatmeal-400">
      Not Started
    </span>
  );
}

export function WorkpaperIndex({ index }: WorkpaperIndexProps) {
  const completedTools = index.document_register.filter(e => e.status === 'completed').length;
  const totalTools = index.document_register.length;

  return (
    <div className="space-y-8">
      {/* Header — Sprint 973 (E2): ruled panel, not a boxed card */}
      <div className="border-t-4 border-obsidian-800 pt-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4">
          <div>
            <h2 className="font-serif font-bold text-content-primary text-xl">
              Workpaper Index
            </h2>
            <p className="text-xs font-sans text-content-secondary mt-1">
              {index.client_name} &mdash;{' '}
              <span className="font-mono">
                {new Date(index.period_start).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
                {' \u2013 '}
                {new Date(index.period_end).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
              </span>
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs font-sans text-content-secondary">Tools Completed</p>
            <p className="type-num font-semibold text-content-primary">
              {completedTools} / {totalTools}
            </p>
          </div>
        </div>

        <p className="text-xs font-sans text-content-secondary">
          Generated: {new Date(index.generated_at).toLocaleString('en-US', { dateStyle: 'medium', timeStyle: 'short' })}
        </p>
      </div>

      {/* Document Register */}
      <div>
        <h3 className="font-serif font-bold text-content-primary mb-2">Document Register</h3>
        <div className="overflow-x-auto">
          <table className="ledger-table">
            <thead>
              <tr>
                <th>Tool</th>
                <th>Status</th>
                <th className="ledger-num">Runs</th>
                <th>Last Run</th>
                <th>Lead Sheet Ref</th>
              </tr>
            </thead>
            <tbody>
              {index.document_register.map((entry, i) => (
                <motion.tr
                  key={entry.tool_name}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.04 }}
                >
                  <td className="text-content-primary font-medium">{entry.tool_label}</td>
                  <td><StatusBadge status={entry.status} /></td>
                  <td className="ledger-num type-num-xs">{entry.run_count}</td>
                  <td className="text-content-secondary font-mono text-xs">
                    {entry.last_run_date
                      ? new Date(entry.last_run_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
                      : '\u2014'}
                  </td>
                  <td className="text-content-secondary text-xs">
                    {entry.lead_sheet_refs.join(', ')}
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Follow-Up Summary */}
      {index.follow_up_summary.total_count > 0 && (
        <div>
          <h3 className="font-serif font-bold text-content-primary mb-4">Follow-Up Summary</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-x-8 gap-y-6">
            {/* By Severity */}
            <div className="border-t border-obsidian-800 pt-3">
              <p className="text-xs font-sans font-bold uppercase tracking-[0.1em] text-content-secondary mb-2">By Severity</p>
              <div className="space-y-1.5">
                {Object.entries(index.follow_up_summary.by_severity).map(([sev, count]) => (
                  <div key={sev} className="flex justify-between items-center">
                    <span className="text-sm font-sans text-content-secondary capitalize">{sev}</span>
                    <span className="type-num-sm text-content-primary">{count}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* By Disposition */}
            <div className="border-t border-obsidian-800 pt-3">
              <p className="text-xs font-sans font-bold uppercase tracking-[0.1em] text-content-secondary mb-2">By Disposition</p>
              <div className="space-y-1.5">
                {Object.entries(index.follow_up_summary.by_disposition).map(([disp, count]) => (
                  <div key={disp} className="flex justify-between items-center">
                    <span className="text-sm font-sans text-content-secondary">
                      {DISPOSITION_LABELS[disp as FollowUpDisposition] || disp}
                    </span>
                    <span className="type-num-sm text-content-primary">{count}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* By Tool Source */}
            <div className="border-t border-obsidian-800 pt-3">
              <p className="text-xs font-sans font-bold uppercase tracking-[0.1em] text-content-secondary mb-2">By Tool</p>
              <div className="space-y-1.5">
                {Object.entries(index.follow_up_summary.by_tool_source).map(([src, count]) => (
                  <div key={src} className="flex justify-between items-center">
                    <span className="text-sm font-sans text-content-secondary">{src}</span>
                    <span className="type-num-sm text-content-primary">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Auditor Sign-Off (BLANK by design) */}
      <div className="ledger-panel pt-4">
        <h3 className="font-serif font-bold text-content-primary mb-4">Sign-Off</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
          <div>
            <span className="block text-xs font-sans text-content-secondary mb-1">Prepared By</span>
            <div className="h-8 border-b border-obsidian-800" />
          </div>
          <div>
            <span className="block text-xs font-sans text-content-secondary mb-1">Reviewed By</span>
            <div className="h-8 border-b border-obsidian-800" />
          </div>
          <div>
            <span className="block text-xs font-sans text-content-secondary mb-1">Date</span>
            <div className="h-8 border-b border-obsidian-800" />
          </div>
        </div>
      </div>
    </div>
  );
}
