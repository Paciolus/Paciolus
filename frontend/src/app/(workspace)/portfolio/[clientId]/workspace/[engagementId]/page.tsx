'use client';

/**
 * Workspace Detail Page
 *
 * Shows the tabbed engagement detail: Status, Follow-Up, Expectations, SUM,
 * Workpapers, Convergence.
 *
 * Masthead and ruled panels; the tab strip is a
 * WAI-ARIA tablist with arrow-key movement.
 * Accessed from Portfolio ClientCard → engagement row click.
 *
 * DATA HANDLING: Displays engagement metadata only, no financial data.
 */

import { useState, useEffect, useCallback, useRef, type KeyboardEvent } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import { useToast } from '@/contexts/ToastContext';
import { useWorkspaceContext } from '@/contexts/WorkspaceContext';
import {
  ToolStatusGrid,
  FollowUpItemsTable,
  WorkpaperIndex,
  ConvergenceTable,
  AnalyticalExpectationsPanel,
  SumSchedulePanel,
} from '@/components/engagement';
import { PageMasthead } from '@/components/ui/ledger';
import { ModalShell } from '@/components/ui/ModalShell';
import { useAnalyticalExpectations } from '@/hooks/useAnalyticalExpectations';
import { useFollowUpItems } from '@/hooks/useFollowUpItems';
import { useUncorrectedMisstatements } from '@/hooks/useUncorrectedMisstatements';
import { MARKETING_AUDIT_TOOL_COUNT } from '@/content/tool-catalog.generated'
import { ENGAGEMENT_STATUS_LABELS } from '@/types/engagement';
import type { Engagement, ToolRun, MaterialityCascade, WorkpaperIndex as WorkpaperIndexType, ConvergenceResponse } from '@/types/engagement';
import { deliverDownload } from '@/utils/deliverDownload';
import { formatCurrency } from '@/utils/formatting';
import { completedMarketedToolCount } from '@/utils/toolCoverage'
import { apiDownload, apiGet } from '@/utils';

const DISCLAIMER_TEXT =
  'DIAGNOSTIC WORKSPACE \u2014 NOT AN AUDIT ENGAGEMENT. ' +
  'This workspace organizes data analytics procedures. It does not track audit ' +
  'procedures, assurance engagements, or compliance with ISA/PCAOB standards. ' +
  'The practitioner is solely responsible for all audit planning, execution, and conclusions.';

const WORKSPACE_TABS = ['tools', 'follow-up', 'expectations', 'sum', 'workpaper', 'convergence'] as const;
type WorkspaceTab = (typeof WORKSPACE_TABS)[number];

const WORKSPACE_TAB_LABELS: Record<WorkspaceTab, string> = {
  tools: 'Status',
  'follow-up': 'Follow-Up',
  expectations: 'Expectations',
  sum: 'SUM',
  workpaper: 'Workpapers',
  convergence: 'Convergence',
};

export default function WorkspaceDetailPage() {
  const params = useParams();
  const engagementId = Number(params.engagementId);
  const clientId = Number(params.clientId);

  const { user, token } = useAuthSession();
  // A failed PDF download says so.
  const toast = useToast();
  const {
    clients,
    getToolRuns,
    getMateriality,
    getConvergence,
    downloadConvergenceCsv,
    archiveEngagement,
    reopenEngagement,
    completeEngagement,
  } = useWorkspaceContext();

  const {
    items: followUpItems,
    isLoading: followUpLoading,
    error: followUpError,
    fetchItems: fetchFollowUpItems,
    updateItem: updateFollowUpItem,
    deleteItem: deleteFollowUpItem,
  } = useFollowUpItems();

  const {
    items: expectations,
    isLoading: expectationsLoading,
    error: expectationsError,
    fetchItems: fetchExpectations,
    createItem: createExpectation,
    updateItem: updateExpectation,
    archiveItem: archiveExpectation,
  } = useAnalyticalExpectations();

  const {
    schedule: sumSchedule,
    isLoading: sumLoading,
    error: sumError,
    fetchSchedule: fetchSumSchedule,
    createItem: createMisstatement,
    updateItem: updateMisstatement,
    archiveItem: archiveMisstatement,
  } = useUncorrectedMisstatements();

  const [engagement, setEngagement] = useState<Engagement | null>(null);
  const [toolRuns, setToolRuns] = useState<ToolRun[]>([]);
  const [materiality, setMateriality] = useState<MaterialityCascade | null>(null);
  const [workpaperIndex, setWorkpaperIndex] = useState<WorkpaperIndexType | null>(null);
  const [convergenceData, setConvergenceData] = useState<ConvergenceResponse | null>(null);
  const [convergenceExporting, setConvergenceExporting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('tools');
  const [confirmReopen, setConfirmReopen] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const [archiveFailed, setArchiveFailed] = useState(false);
  const [confirmComplete, setConfirmComplete] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [completeRefusal, setCompleteRefusal] = useState<string | null>(null);
  const [reopening, setReopening] = useState(false);
  const [reopenFailed, setReopenFailed] = useState(false);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  // Left/Right (and Home/End) move between tabs and select
  // the new tab; the roving tabindex keeps a single tab stop in the strip.
  const handleTabKeyDown = useCallback((e: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const last = WORKSPACE_TABS.length - 1;
    let next: number;
    if (e.key === 'ArrowRight') next = index === last ? 0 : index + 1;
    else if (e.key === 'ArrowLeft') next = index === 0 ? last : index - 1;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = last;
    else return;
    e.preventDefault();
    setActiveTab(WORKSPACE_TABS[next]!);
    tabRefs.current[next]?.focus();
  }, []);

  // Load engagement data
  useEffect(() => {
    if (!token || !engagementId) return;

    setLoading(true);

    const load = async () => {
      try {
        // Fetch engagement detail
        const { data: eng } = await apiGet<Engagement>(
          `/engagements/${engagementId}`,
          token,
        );
        if (eng) setEngagement(eng);

        // Fetch tool runs + materiality in parallel
        const [runs, mat] = await Promise.all([
          getToolRuns(engagementId),
          getMateriality(engagementId),
        ]);
        setToolRuns(runs);
        setMateriality(mat);

        // Background: follow-ups, workpapers, convergence, expectations, SUM schedule
        fetchFollowUpItems(engagementId);
        fetchExpectations(engagementId);
        fetchSumSchedule(engagementId);
        getConvergence(engagementId).then(conv => { if (conv) setConvergenceData(conv); });
        apiGet<WorkpaperIndexType>(
          `/engagements/${engagementId}/workpaper-index`,
          token,
          { skipCache: true },
        ).then(({ data }) => { if (data) setWorkpaperIndex(data); });
      } finally {
        setLoading(false);
      }
    };

    load();
  }, [token, engagementId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleArchive = useCallback(async () => {
    if (!engagement) return;
    setArchiving(true);
    setArchiveFailed(false);
    const success = await archiveEngagement(engagement.id);
    setArchiving(false);
    if (success) {
      setEngagement(prev => prev ? { ...prev, status: 'archived' as const } : null);
      setConfirmArchive(false);
    } else {
      setArchiveFailed(true);
    }
  }, [engagement, archiveEngagement]);

  const handleReopen = useCallback(async () => {
    if (!engagement) return;
    setReopening(true);
    setReopenFailed(false);
    const reopened = await reopenEngagement(engagement.id);
    setReopening(false);
    if (reopened) {
      setEngagement(reopened);
      setConfirmReopen(false);
    } else {
      setReopenFailed(true);
    }
  }, [engagement, reopenEngagement]);

  const handleComplete = useCallback(async () => {
    if (!engagement) return;
    setCompleting(true);
    setCompleteRefusal(null);
    const { engagement: completed, refusal } = await completeEngagement(engagement.id);
    setCompleting(false);
    if (completed) {
      setEngagement(completed);
      setConfirmComplete(false);
    } else {
      setCompleteRefusal(refusal);
    }
  }, [engagement, completeEngagement]);

  const clientName = clients.find(c => c.id === clientId)?.name || `Client #${clientId}`;

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
          <p className="text-content-secondary font-sans">Loading workspace...</p>
        </div>
      </div>
    );
  }

  if (!engagement) {
    return (
      <div className="max-w-6xl mx-auto px-6 pt-8">
        <p className="text-content-secondary font-sans">Workspace not found.</p>
        <Link href="/portfolio" className="ledger-link text-sm mt-2 inline-block">
          Back to Portfolio
        </Link>
      </div>
    );
  }

  // The server refuses changes to a completed or archived engagement; the page does not offer them.
  const readOnly = engagement.status !== 'active';
  const tabError = { 'follow-up': followUpError, expectations: expectationsError, sum: sumError }[activeTab as string];

  const renderPanel = (tab: WorkspaceTab) => {
    switch (tab) {
      case 'tools':
        return <ToolStatusGrid toolRuns={toolRuns} />;

      case 'follow-up':
        return (
          <div>
            <div className="mb-4 py-3 border-y border-oatmeal-300">
              <p className="text-xs font-sans text-content-secondary leading-relaxed">
                <span className="font-semibold">Follow-Up Items Tracker &mdash; Data Anomalies Only.</span>{' '}
                This tracker documents data anomalies requiring investigation. Items listed
                here are NOT findings or control deficiencies until the practitioner completes
                additional procedures and reaches a conclusion.
              </p>
            </div>
            <FollowUpItemsTable
              items={followUpItems}
              isLoading={followUpLoading}
              onUpdateItem={updateFollowUpItem}
              onDeleteItem={deleteFollowUpItem}
              currentUserId={user?.id ?? null}
              readOnly={readOnly}
            />
          </div>
        );

      case 'expectations':
        return (
          <AnalyticalExpectationsPanel
            engagementId={engagementId}
            items={expectations}
            isLoading={expectationsLoading}
            onCreate={createExpectation}
            onUpdate={updateExpectation}
            onArchive={archiveExpectation}
            readOnly={readOnly}
            onDownload={async () => {
              if (!token) return;
              const res = await apiDownload(
                `/engagements/${engagementId}/export/analytical-expectations`,
                token,
                { method: 'POST' },
              );
              deliverDownload(res, 'analytical_expectations.pdf', 'expectations PDF', toast);
            }}
          />
        );

      case 'sum':
        return (
          <SumSchedulePanel
            engagementId={engagementId}
            schedule={sumSchedule}
            isLoading={sumLoading}
            onCreate={createMisstatement}
            onUpdate={updateMisstatement}
            onArchive={archiveMisstatement}
            readOnly={readOnly}
            onDownload={async () => {
              if (!token) return;
              const res = await apiDownload(
                `/engagements/${engagementId}/export/sum-schedule`,
                token,
                { method: 'POST' },
              );
              deliverDownload(res, 'sum_schedule.pdf', 'SUM schedule PDF', toast);
            }}
          />
        );

      case 'workpaper':
        return workpaperIndex ? (
          <WorkpaperIndex index={workpaperIndex} />
        ) : (
          <div className="ledger-panel text-center py-12">
            <p className="text-content-secondary font-sans text-sm">Loading workpaper index...</p>
          </div>
        );

      case 'convergence':
        return convergenceData ? (
          <ConvergenceTable
            data={convergenceData}
            onExportCsv={async () => {
              setConvergenceExporting(true);
              await downloadConvergenceCsv(engagementId);
              setConvergenceExporting(false);
            }}
            isExporting={convergenceExporting}
          />
        ) : (
          <div className="ledger-panel text-center py-12">
            <p className="text-content-secondary font-sans text-sm">Loading convergence index...</p>
          </div>
        );
    }
  };

  const activeTabIndex = WORKSPACE_TABS.indexOf(activeTab);

  return (
    <div className="pb-16 px-6">
      {/* Disclaimer (Guardrail 5) */}
      <div className="bg-oatmeal-50 border-b border-oatmeal-300 -mx-6">
        <p className="text-[11px] font-sans text-content-secondary text-center py-1.5 px-4 leading-relaxed">
          {DISCLAIMER_TEXT}
        </p>
      </div>

      <div className="max-w-6xl mx-auto pt-6 space-y-8">
        {/* Back link */}
        <Link
          href="/portfolio"
          className="inline-flex items-center gap-2 text-sm font-sans text-content-secondary hover:text-obsidian-800 transition-colors rounded-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          Back to Portfolio
        </Link>

        {/* Engagement header: masthead, no boxed card */}
        <div>
          <PageMasthead
            title={clientName}
            actions={
              engagement.status === 'active' ? (
                <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={() => { setCompleteRefusal(null); setConfirmComplete(true); }}
                  className="btn-primary px-4 py-2 text-sm"
                >
                  Complete engagement
                </button>
                <button
                  type="button"
                  onClick={() => { setArchiveFailed(false); setConfirmArchive(true); }}
                  className="inline-flex items-center gap-2 px-4 py-2 text-sm font-sans font-bold text-content-secondary hover:text-clay-700 border border-oatmeal-400 hover:border-clay-700 rounded-xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 8h14M5 8a2 2 0 110-4h14a2 2 0 110 4M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4" />
                  </svg>
                  Archive
                </button>
                </div>
              ) : engagement.status === 'completed' ? (
                <button
                  type="button"
                  onClick={() => { setReopenFailed(false); setConfirmReopen(true); }}
                  className="btn-secondary px-4 py-2 text-sm"
                >
                  Reopen engagement
                </button>
              ) : undefined
            }
          >
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <span className="text-sm font-mono text-content-secondary">
                {new Date(engagement.period_start).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
                {' \u2013 '}
                {new Date(engagement.period_end).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
              </span>
              <span className={`inline-flex items-center px-2 py-0.5 rounded-xs border border-oatmeal-400 text-xs font-sans font-bold ${
                engagement.status === 'active' ? 'text-sage-700' : 'text-content-secondary'
              }`}>
                {ENGAGEMENT_STATUS_LABELS[engagement.status]}
              </span>
              <span className="inline-flex items-center gap-1.5 text-xs font-mono text-content-secondary">
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                </svg>
                {completedMarketedToolCount(toolRuns)}/{MARKETING_AUDIT_TOOL_COUNT} tools
              </span>
            </div>
          </PageMasthead>

          {readOnly && (
            <p role="status" className="mt-4 mb-0 border-l-4 border-obsidian-800 bg-oatmeal-100 px-4 py-3 text-sm font-sans text-content-primary">
              {engagement.status === 'completed' ? (
                <>
                  This engagement was completed
                  {engagement.completed_at && (
                    <> on <span className="font-mono">{new Date(engagement.completed_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}</span></>
                  )}
                  . Its details, follow-up items, workpapers and linked runs cannot be changed until it is reopened.
                </>
              ) : (
                'This engagement is archived. It can be read and exported, not changed.'
              )}
            </p>
          )}

          {/* Materiality cascade */}
          {materiality && (
            <div className="ledger-panel mt-6 pt-4 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <p className="text-xs font-sans text-content-secondary mb-1">Overall Materiality</p>
                <p className="text-lg font-mono font-semibold text-content-primary">
                  {formatCurrency(materiality.overall_materiality)}
                </p>
              </div>
              <div>
                <p className="text-xs font-sans text-content-secondary mb-1">Performance Materiality</p>
                <p className="text-lg font-mono font-semibold text-content-primary">
                  {formatCurrency(materiality.performance_materiality)}
                </p>
              </div>
              <div>
                <p className="text-xs font-sans text-content-secondary mb-1">Trivial Threshold</p>
                <p className="text-lg font-mono font-semibold text-content-primary">
                  {formatCurrency(materiality.trivial_threshold)}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Tab navigation: WAI-ARIA tabs, roving tabindex,
            arrow-key movement, underline + weight for the active tab, and
            horizontal scroll on narrow screens. */}
        <div
          role="tablist"
          aria-label="Workspace sections"
          className="flex overflow-x-auto border-b border-oatmeal-300"
          data-testid="workspace-tablist"
        >
          {WORKSPACE_TABS.map((tab, index) => {
            const isActive = activeTab === tab;
            return (
              <button
                key={tab}
                ref={el => { tabRefs.current[index] = el; }}
                type="button"
                role="tab"
                id={`workspace-tab-${tab}`}
                aria-selected={isActive}
                aria-controls={`workspace-panel-${tab}`}
                tabIndex={isActive ? 0 : -1}
                onClick={() => setActiveTab(tab)}
                onKeyDown={e => handleTabKeyDown(e, activeTabIndex)}
                className={`shrink-0 whitespace-nowrap px-4 py-2.5 text-sm font-sans transition-colors border-b-2 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-sage-700 ${
                  isActive
                    ? 'text-sage-700 font-bold border-sage-700'
                    : 'text-content-secondary font-normal border-transparent hover:text-obsidian-800'
                }`}
              >
                {WORKSPACE_TAB_LABELS[tab]}
                {tab === 'follow-up' && followUpItems.length > 0 && (
                  <span className="ml-1.5 inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-xs text-[10px] font-mono bg-oatmeal-100 text-content-secondary">
                    {followUpItems.length}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Tab panels — only the active one renders its content */}
        {WORKSPACE_TABS.map(tab => (
          <div
            key={tab}
            role="tabpanel"
            id={`workspace-panel-${tab}`}
            aria-labelledby={`workspace-tab-${tab}`}
            hidden={activeTab !== tab}
            tabIndex={activeTab === tab ? 0 : -1}
            className="focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-sage-700"
          >
            {activeTab === tab && tabError && (
              <p role="alert" className="mb-4 border-l-4 border-clay-700 bg-clay-50 px-4 py-2 text-sm font-sans text-clay-700">
                {tabError}
              </p>
            )}
            {activeTab === tab && renderPanel(tab)}
          </div>
        ))}
      </div>

      {confirmArchive && (
        <ModalShell
          role="alertdialog"
          labelledBy="archive-title"
          describedBy="archive-description"
          onClose={() => setConfirmArchive(false)}
          panelClassName="max-w-md p-6"
        >
          <h3 id="archive-title" className="text-lg font-serif font-bold text-content-primary mb-3">
            Archive this engagement?
          </h3>
          <p id="archive-description" className="text-sm font-sans text-content-secondary mb-4">
            An archived engagement cannot be reopened. It can still be read and exported, not changed. If the work is
            finished, use Complete engagement instead: that can be undone.
          </p>
          {archiveFailed && (
            <p role="alert" className="text-sm font-sans text-clay-700 mb-4">
              The engagement was not archived. Reload the page to see its current status, then try again.
            </p>
          )}
          <div className="flex gap-3">
            <button type="button" onClick={() => setConfirmArchive(false)} disabled={archiving} className="btn-secondary flex-1">
              Cancel
            </button>
            <button type="button" onClick={handleArchive} disabled={archiving} className="btn-primary flex-1 px-3 text-sm whitespace-nowrap">
              {archiving ? 'Archiving…' : 'Archive permanently'}
            </button>
          </div>
        </ModalShell>
      )}
      {confirmComplete && (
        <ModalShell
          role="alertdialog"
          labelledBy="complete-title"
          describedBy="complete-description"
          onClose={() => setConfirmComplete(false)}
          panelClassName="max-w-md p-6"
        >
          <h3 id="complete-title" className="text-lg font-serif font-bold text-content-primary mb-3">
            Complete this engagement?
          </h3>
          <p id="complete-description" className="text-sm font-sans text-content-secondary mb-4">
            Its details, follow-up items, workpapers and linked runs can then be read and exported, not changed. You can
            reopen it later. The completion is recorded with your account and the time. Completing it is not an audit
            opinion or a conclusion by Paciolus.
          </p>
          {completeRefusal && (
            <p role="alert" className="text-sm font-sans text-clay-700 mb-4">
              {completeRefusal}
            </p>
          )}
          <div className="flex gap-3">
            <button type="button" onClick={() => setConfirmComplete(false)} disabled={completing} className="btn-secondary flex-1">
              Cancel
            </button>
            <button type="button" onClick={handleComplete} disabled={completing} className="btn-primary flex-1 px-3 text-sm whitespace-nowrap">
              {completing ? 'Completing…' : 'Complete engagement'}
            </button>
          </div>
        </ModalShell>
      )}
      {confirmReopen && (
        <ModalShell
          role="alertdialog"
          labelledBy="reopen-title"
          describedBy="reopen-description"
          onClose={() => setConfirmReopen(false)}
          panelClassName="max-w-md p-6"
        >
          <h3 id="reopen-title" className="text-lg font-serif font-bold text-content-primary mb-3">
            Reopen this engagement?
          </h3>
          <p id="reopen-description" className="text-sm font-sans text-content-secondary mb-4">
            It becomes active again, and its details, follow-up items, workpapers and linked runs can be changed.
            The reopening is recorded with your account and the time.
          </p>
          {reopenFailed && (
            <p role="alert" className="text-sm font-sans text-clay-700 mb-4">
              The engagement was not reopened. Reload the page to see its current status, then try again.
            </p>
          )}
          <div className="flex gap-3">
            <button type="button" onClick={() => setConfirmReopen(false)} disabled={reopening} className="btn-secondary flex-1">
              Cancel
            </button>
            <button type="button" onClick={handleReopen} disabled={reopening} className="btn-primary flex-1 px-3 text-sm whitespace-nowrap">
              {reopening ? 'Reopening…' : 'Reopen engagement'}
            </button>
          </div>
        </ModalShell>
      )}
    </div>
  );
}
