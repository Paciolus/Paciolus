'use client';

import { useState, useCallback, useEffect } from 'react';
import Link from 'next/link';
import { motion, AnimatePresence } from 'framer-motion';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import type { Client, ClientEngagementSummary } from '@/types/client';
import { INDUSTRY_LABELS, formatFiscalYearEnd } from '@/types/client';
import { ENGAGEMENT_STATUS_LABELS, type Engagement } from '@/types/engagement';
import { fetchAllPages } from '@/utils/fetchAllPages';
import { fadeUp } from '@/lib/motion';

/**
 * ClientCard — Unified Portfolio + Workspaces
 *
 * Shows engagement summary and an expandable workspace list.
 *
 * A ruled entry, not a boxed card — a 2px obsidian rule on top, serif name, neutral industry label,
 * sage-700 outline on the Workspaces toggle.
 *
 * DATA HANDLING: Displays metadata only, no financial data.
 */

interface ClientCardProps {
  client: Client;
  index: number;
  engagementSummary?: ClientEngagementSummary | null;
  onEdit?: (client: Client) => void;
  onDelete?: (client: Client) => void;
  onCreateWorkspace?: (clientId: number) => void;
}

function getFiscalYearStatus(fiscalYearEnd: string): { label: string; color: string } {
  const [month = 0, day = 1] = fiscalYearEnd.split('-').map(Number);
  // Calendar days: on the year-end date itself it is 0 days away, not a year.
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const fyeDate = new Date(today.getFullYear(), month - 1, day);

  if (fyeDate < today) {
    fyeDate.setFullYear(today.getFullYear() + 1);
  }

  // Rounded: a day is 23 or 25 hours long when the clocks change.
  const daysUntil = Math.round((fyeDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));

  if (daysUntil <= 30) {
    return { label: 'FYE Soon', color: 'text-clay-700 font-bold' };
  } else if (daysUntil <= 90) {
    return { label: 'Q4', color: 'text-content-primary' };
  }
  return { label: formatFiscalYearEnd(fiscalYearEnd), color: 'text-content-tertiary' };
}

function formatPeriod(start: string, end: string): string {
  const s = new Date(start);
  const e = new Date(end);
  return `${s.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })} \u2013 ${e.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}`;
}

export function ClientCard({ client, index, engagementSummary, onEdit, onDelete, onCreateWorkspace }: ClientCardProps) {
  const { token } = useAuthSession();
  const fyeStatus = getFiscalYearStatus(client.fiscal_year_end);
  const [expanded, setExpanded] = useState(false);
  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [engagementsLoading, setEngagementsLoading] = useState(false);
  const [engagementsFailed, setEngagementsFailed] = useState(false);

  const buttonVariants = {
    rest: { y: 0 },
    hover: { y: -2 },
    tap: { y: 0, scale: 0.98 },
  } as const;

  // Lazy-load engagements while expanded. Also reload when the workspace count changes, so a
  // workspace created from this card appears in the open list.
  const activeWorkspaceCount = engagementSummary?.active_count ?? 0;
  useEffect(() => {
    if (!expanded || !token) return;
    let cancelled = false;
    setEngagementsLoading(true);
    fetchAllPages<Engagement>('/engagements', token, { client_id: String(client.id) })
      .then(({ data, ok }) => {
        if (cancelled) return;
        setEngagementsFailed(!ok);
        if (ok && data) setEngagements(data.items);
      })
      .catch(() => {
        if (!cancelled) setEngagementsFailed(true);
      })
      .finally(() => {
        if (!cancelled) setEngagementsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [expanded, activeWorkspaceCount, token, client.id]);

  const handleToggleExpand = useCallback(() => {
    setExpanded(prev => !prev);
  }, []);

  // Workspace summary line
  const summaryParts: string[] = [];
  if (engagementSummary) {
    if (engagementSummary.active_count > 0) {
      summaryParts.push(`${engagementSummary.active_count} active workspace${engagementSummary.active_count === 1 ? '' : 's'}`);
    }
    if (engagementSummary.tool_run_count > 0) {
      summaryParts.push(`${engagementSummary.tool_run_count} tool run${engagementSummary.tool_run_count === 1 ? '' : 's'}`);
    }
  }
  const workspaceSummary = summaryParts.length > 0 ? summaryParts.join(' \u00B7 ') : 'No workspaces yet';

  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      className="group relative"
    >
      <div className="relative border-t-2 border-obsidian-800">
        <div className="relative pt-4 pb-2">
          {/* Header: Name + Industry Badge */}
          <div className="flex items-start justify-between gap-3 mb-3">
            <div className="min-w-0 flex-1">
              <h3 className="font-serif font-bold text-lg text-content-primary truncate">
                {client.name}
              </h3>
              <p className="text-content-tertiary text-sm font-sans mt-0.5">
                Client since {new Date(client.created_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
              </p>
            </div>
            <span className="eyebrow pt-1.5 text-right">
              {INDUSTRY_LABELS[client.industry] || 'Other'}
            </span>
          </div>

          {/* Metadata Row: Workspace Summary + FYE */}
          <div className="flex items-center gap-4 text-sm font-sans mb-4">
            <div className="flex items-center gap-1.5">
              <svg className="w-4 h-4 text-content-tertiary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6z" />
              </svg>
              <span className="text-content-secondary">{workspaceSummary}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <svg className="w-4 h-4 text-content-tertiary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <span className={fyeStatus.color}>{fyeStatus.label}</span>
            </div>
          </div>

          <div className="h-px bg-oatmeal-300 mb-4" />

          {/* Action Buttons */}
          <div className="flex items-center gap-2">
            {/* Expand Workspaces toggle */}
            <motion.button
              variants={buttonVariants}
              initial="rest"
              whileHover="hover"
              whileTap="tap"
              onClick={handleToggleExpand}
              aria-expanded={expanded}
              className="flex-1 px-4 py-2.5 border border-sage-700 rounded-xs text-sage-700 text-sm font-sans font-bold hover:bg-sage-50 transition-colors flex items-center justify-center gap-2"
            >
              <span>Workspaces</span>
              <svg
                className={`w-4 h-4 transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </motion.button>

            {/* Edit */}
            {onEdit && (
              <motion.button
                variants={buttonVariants}
                initial="rest"
                whileHover="hover"
                whileTap="tap"
                onClick={() => onEdit(client)}
                className="p-2.5 border border-oatmeal-400 rounded-xs text-content-secondary hover:border-obsidian-800 hover:text-content-primary transition-colors"
                aria-label="Edit client"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                </svg>
              </motion.button>
            )}

            {/* Delete */}
            {onDelete && (
              <motion.button
                variants={buttonVariants}
                initial="rest"
                whileHover="hover"
                whileTap="tap"
                onClick={() => onDelete(client)}
                className="p-2.5 border border-oatmeal-400 rounded-xs text-content-secondary hover:border-clay-600 hover:text-clay-700 transition-colors"
                aria-label="Delete client"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </motion.button>
            )}
          </div>

          {/* Expandable Workspaces Section */}
          <AnimatePresence>
            {expanded && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
                className="overflow-hidden"
              >
                <div className="pt-3 mt-4 border-t border-obsidian-800">
                  {engagementsLoading ? (
                    <div className="space-y-2">
                      {[1, 2].map(i => (
                        <div key={i} className="h-10 bg-oatmeal-200/50 animate-pulse" />
                      ))}
                    </div>
                  ) : engagementsFailed ? (
                    <p role="alert" className="text-clay-700 text-xs font-sans text-center py-2">
                      The workspaces could not be loaded. Close this list and open it again to retry.
                    </p>
                  ) : engagements.length === 0 ? (
                    <p className="text-content-tertiary text-xs font-sans text-center py-2">
                      No workspaces created for this client yet.
                    </p>
                  ) : (
                    <div>
                      {engagements.map(eng => (
                        <Link
                          key={eng.id}
                          href={`/portfolio/${client.id}/workspace/${eng.id}`}
                          className="flex items-center justify-between px-1 py-2 border-b border-oatmeal-300 hover:bg-oatmeal-100/60 transition-colors group/row"
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                              eng.status === 'active' ? 'bg-obsidian-800' : 'bg-oatmeal-400'
                            }`} />
                            <span className="text-xs font-sans text-content-primary truncate">
                              {formatPeriod(eng.period_start, eng.period_end)}
                            </span>
                            <span className={`text-[10px] font-sans font-medium px-1.5 py-0.5 rounded-xs border ${
                              eng.status === 'active'
                                ? 'text-obsidian-800 border-obsidian-800'
                                : 'text-content-secondary border-oatmeal-400'
                            }`}>
                              {ENGAGEMENT_STATUS_LABELS[eng.status]}
                            </span>
                          </div>
                          <svg className="w-3.5 h-3.5 text-content-tertiary group-hover/row:text-obsidian-800 transition-colors flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                          </svg>
                        </Link>
                      ))}
                    </div>
                  )}

                  {/* New Workspace button */}
                  {onCreateWorkspace && (
                    <button
                      onClick={() => onCreateWorkspace(client.id)}
                      className="mt-3 w-full px-3 py-2 rounded-xs border border-dashed border-sage-700 text-xs font-sans font-bold text-sage-700 hover:bg-sage-50 transition-colors flex items-center justify-center gap-1.5"
                    >
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                      </svg>
                      New Workspace
                    </button>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}

export default ClientCard;
