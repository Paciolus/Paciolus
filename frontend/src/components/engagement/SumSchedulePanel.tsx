'use client';

/**
 * SumSchedulePanel (ISA 450).
 *
 * Displays the Summary of Uncorrected Misstatements: items grouped by
 * classification, materiality bucket box (driven by aggregate / overall
 * materiality), per-row disposition controls, and three-variant capture
 * form (passed AJE / sample projection / known error).
 *
 * Bucket color treatment per design mandate: sage for trivial/immaterial,
 * clay (reduced opacity) for approaching, clay for material. No yellow
 * token in Oat & Obsidian.
 */

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import type {
  UncorrectedMisstatement,
  UncorrectedMisstatementCreateInput,
  UncorrectedMisstatementUpdateInput,
  SumScheduleResponse,
  MisstatementSourceType,
  MisstatementClassification,
  MisstatementDisposition,
  MaterialityBucket,
} from '@/types/uncorrected-misstatements';
import {
  SOURCE_TYPE_LABELS,
  CLASSIFICATION_LABELS,
  DISPOSITION_LABELS,
  BUCKET_LABELS,
  BUCKET_TONE,
} from '@/types/uncorrected-misstatements';
import { formatCurrency } from '@/utils/formatting';
import { CreateMisstatementModal } from './CreateMisstatementModal';

interface Props {
  engagementId: number;
  schedule: SumScheduleResponse | null;
  isLoading: boolean;
  onCreate: (
    engagementId: number,
    data: UncorrectedMisstatementCreateInput,
  ) => Promise<UncorrectedMisstatement | null>;
  onUpdate: (
    misstatementId: number,
    data: UncorrectedMisstatementUpdateInput,
  ) => Promise<UncorrectedMisstatement | null>;
  onArchive: (misstatementId: number) => Promise<boolean>;
  onDownload: () => void;
  /** The engagement is closed: misstatements can be read and downloaded, not changed. */
  readOnly?: boolean;
}

const DISPOSITIONS: MisstatementDisposition[] = [
  'not_yet_reviewed',
  'auditor_proposes_correction',
  'auditor_accepts_as_immaterial',
];

function bucketBoxClasses(bucket: MaterialityBucket): string {
  const tone = BUCKET_TONE[bucket];
  // Ruled band, no tinted box. sage-700 = below the line,
  // clay-700 = flagged; the material bucket keeps an oatmeal fill.
  if (tone === 'sage') {
    return 'border-obsidian-800 text-sage-700';
  }
  if (tone === 'clay-soft') {
    return 'border-clay-700 text-clay-700';
  }
  return 'bg-oatmeal-100 border-clay-700 text-clay-700';
}

/** The auditor's note on one misstatement: read, added or changed in place. */
function MisstatementNote({ item, readOnly, onSave }: {
  item: UncorrectedMisstatement;
  readOnly: boolean;
  onSave: (notes: string) => Promise<boolean>;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  if (draft === null) {
    return (
      <div className="w-full flex flex-wrap items-baseline gap-x-3 gap-y-1 text-xs font-sans text-content-secondary">
        {item.cpa_notes && <p className="m-0 whitespace-pre-wrap break-words">Note: {item.cpa_notes}</p>}
        {!readOnly && (
          <button
            type="button"
            onClick={() => { setFailed(false); setDraft(item.cpa_notes ?? ''); }}
            className="underline underline-offset-2 hover:text-content-primary rounded-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
            aria-label={`${item.cpa_notes ? 'Edit' : 'Add'} note for misstatement ${item.id}`}
          >
            {item.cpa_notes ? 'Edit note' : 'Add note'}
          </button>
        )}
      </div>
    );
  }

  const save = async () => {
    setSaving(true);
    const saved = await onSave(draft);
    setSaving(false);
    setFailed(!saved);
    if (saved) setDraft(null);
  };

  return (
    <div className="w-full">
      <label className="block text-xs font-sans text-content-secondary mb-1" htmlFor={`note-${item.id}`}>
        Note (your reasons for this disposition)
      </label>
      <textarea
        id={`note-${item.id}`}
        value={draft}
        onChange={e => setDraft(e.target.value)}
        rows={3}
        className="w-full font-sans text-sm border border-oatmeal-400 rounded-xs px-2 py-1.5 focus:outline-none focus:border-obsidian-800"
      />
      {failed && <p role="alert" className="text-xs font-sans text-clay-700 mt-1">The note was not saved. Try again.</p>}
      <div className="flex gap-2 mt-2">
        <button type="button" onClick={save} disabled={saving} className="btn-primary px-3 py-1 text-xs">
          {saving ? 'Saving…' : 'Save note'}
        </button>
        <button type="button" onClick={() => setDraft(null)} disabled={saving} className="btn-secondary px-3 py-1 text-xs">
          Cancel
        </button>
      </div>
    </div>
  );
}

function formatSigned(value: number): string {
  if (value === 0) return '$0.00';
  if (value < 0) return `(${formatCurrency(Math.abs(value))})`;
  return formatCurrency(value);
}

export function SumSchedulePanel({
  engagementId,
  schedule,
  isLoading,
  onCreate,
  onUpdate,
  onArchive,
  onDownload,
  readOnly = false,
}: Props) {
  const [showCreate, setShowCreate] = useState(false);
  const [savingId, setSavingId] = useState<number | null>(null);

  const items = schedule?.items ?? [];

  const handleDispositionChange = async (
    id: number,
    disposition: MisstatementDisposition,
  ) => {
    setSavingId(id);
    await onUpdate(id, { cpa_disposition: disposition });
    setSavingId(null);
  };

  return (
    <div className="space-y-4">
      {/* Header: heading on a 4px rule */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b-4 border-obsidian-800 pb-2.5">
        <div>
          <h2 className="text-xl font-serif font-bold text-content-primary">
            Summary of Uncorrected Misstatements
          </h2>
          <p className="text-xs font-sans text-content-secondary mt-0.5">
            ISA 450 / AU-C 450 workpaper. Capture each identified misstatement, classify it, and record your disposition.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={onDownload}
            disabled={items.length === 0}
            className="btn-secondary inline-flex items-center gap-2 px-3 py-1.5 text-sm disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Download workpaper
          </button>
          {!readOnly && (
            <button
              type="button"
              onClick={() => setShowCreate(true)}
              className="btn-primary inline-flex items-center gap-2 px-3 py-1.5 text-sm"
            >
              + Add Misstatement
            </button>
          )}
        </div>
      </div>

      {/* Bucket + aggregate summary */}
      {schedule && (
        <div
          data-testid="sum-bucket-box"
          className={`border-y-2 px-0 py-4 ${bucketBoxClasses(schedule.bucket)}`}
        >
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <p className="text-xs font-sans font-bold uppercase tracking-wide">
                Materiality bucket
              </p>
              <p className="text-2xl font-serif font-bold mt-0.5">
                {BUCKET_LABELS[schedule.bucket]}
              </p>
              {schedule.bucket === 'material' && (
                <p className="text-xs font-sans mt-2">
                  {schedule.aggregate.driver > schedule.materiality.overall
                    ? 'The aggregate exceeds overall materiality.'
                    : 'At least one misstatement exceeds overall materiality on its own, although others offset it in the aggregate.'}{' '}
                  ISA 450 requires the auditor to determine whether
                  uncorrected misstatements are material. Paciolus asks for a note with your reasons
                  on at least one of them before the engagement can be completed.
                </p>
              )}
            </div>
            <div className="grid grid-cols-[auto_auto] gap-6 text-right shrink-0">
              <div>
                <p className="text-xs font-sans">Net Income</p>
                <p className="text-lg font-mono">
                  {formatSigned(schedule.aggregate.net_income)}
                </p>
              </div>
              <div>
                <p className="text-xs font-sans">Net Assets</p>
                <p className="text-lg font-mono">
                  {formatSigned(schedule.aggregate.net_assets)}
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Materiality cascade reference */}
      {schedule && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-x-6 gap-y-3 text-xs">
          <div className="border-t border-obsidian-800 pt-2">
            <p className="font-sans text-content-secondary">Overall</p>
            <p className="font-mono text-content-primary">
              {formatCurrency(schedule.materiality.overall)}
            </p>
          </div>
          <div className="border-t border-obsidian-800 pt-2">
            <p className="font-sans text-content-secondary">Performance</p>
            <p className="font-mono text-content-primary">
              {formatCurrency(schedule.materiality.performance)}
            </p>
          </div>
          <div className="border-t border-obsidian-800 pt-2">
            <p className="font-sans text-content-secondary">Trivial</p>
            <p className="font-mono text-content-primary">
              {formatCurrency(schedule.materiality.trivial)}
            </p>
          </div>
        </div>
      )}

      {/* Items */}
      {/* A refresh keeps the list on screen: taking it away would discard a note being typed. */}
      {isLoading && !schedule ? (
        <div className="flex items-center justify-center py-8">
          <div className="w-6 h-6 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
        </div>
      ) : items.length === 0 ? (
        <div className="ledger-panel py-6 text-center">
          <p className="text-sm font-sans text-content-secondary">
            No uncorrected misstatements recorded yet.
          </p>
        </div>
      ) : (
        <div>
          <AnimatePresence>
            {items.map(item => (
              <motion.div
                key={item.id}
                layout
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                className="border-b border-oatmeal-300 py-4 first:border-t first:border-t-obsidian-800"
                data-testid={`sum-row-${item.id}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                      <span className="inline-flex items-center px-2 py-0.5 rounded-xs text-[10px] font-sans bg-oatmeal-100 text-content-secondary border border-oatmeal-300">
                        {CLASSIFICATION_LABELS[item.classification]}
                      </span>
                      <span className="inline-flex items-center px-2 py-0.5 rounded-xs text-[10px] font-sans bg-oatmeal-50 text-content-secondary border border-oatmeal-300">
                        {SOURCE_TYPE_LABELS[item.source_type]}
                      </span>
                    </div>
                    <p className="text-sm font-sans text-content-primary">
                      {item.description}
                    </p>
                    <p className="text-xs font-sans text-content-secondary mt-1 italic">
                      {item.source_reference}
                    </p>
                    <div className="grid grid-cols-2 gap-3 mt-2 text-xs">
                      <div>
                        <p className="font-sans text-content-secondary">Net Income Δ</p>
                        <p className="font-mono text-content-primary">
                          {formatSigned(item.fs_impact_net_income)}
                        </p>
                      </div>
                      <div>
                        <p className="font-sans text-content-secondary">Net Assets Δ</p>
                        <p className="font-mono text-content-primary">
                          {formatSigned(item.fs_impact_net_assets)}
                        </p>
                      </div>
                    </div>
                  </div>
                  {!readOnly && <button
                    type="button"
                    onClick={() => onArchive(item.id)}
                    className="text-xs font-sans text-content-secondary hover:text-clay-700 underline underline-offset-2 transition-colors rounded-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                    aria-label={`Remove misstatement ${item.id}`}
                  >
                    Remove
                  </button>}
                </div>

                <div className="mt-3 pt-3 border-t border-oatmeal-300 flex flex-wrap items-center gap-2">
                  <label
                    className="text-xs font-sans text-content-secondary"
                    htmlFor={`disposition-${item.id}`}
                  >
                    Disposition:
                  </label>
                  <select
                    id={`disposition-${item.id}`}
                    value={item.cpa_disposition}
                    disabled={readOnly || savingId === item.id}
                    onChange={e =>
                      handleDispositionChange(
                        item.id,
                        e.target.value as MisstatementDisposition,
                      )
                    }
                    className="font-sans text-xs border border-oatmeal-400 rounded-xs px-2 py-1 focus:outline-none focus:border-obsidian-800"
                  >
                    {DISPOSITIONS.map(d => (
                      <option key={d} value={d}>
                        {DISPOSITION_LABELS[d]}
                      </option>
                    ))}
                  </select>
                  <MisstatementNote
                    item={item}
                    readOnly={readOnly}
                    onSave={async notes => (await onUpdate(item.id, { cpa_notes: notes })) !== null}
                  />
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}

      {showCreate && !readOnly && (
        <CreateMisstatementModal
          engagementId={engagementId}
          onClose={() => setShowCreate(false)}
          onCreate={onCreate}
        />
      )}
    </div>
  );
}

