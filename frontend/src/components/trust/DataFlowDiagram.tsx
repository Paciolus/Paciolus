import { SHARE_RETENTION } from '@/content/storage-statement'

/**
 * DataFlowDiagram — Sprint 862 (reports/website-review-2026-11-14.md S-02),
 * redrawn for the Product Stage look in Sprint 952.
 *
 * The two paths customer data can take, drawn as numbered nodes joined by
 * hairline arrows so a reader can cite them ("stage B2"). Path A marks the
 * stages that happen in server memory with a dashed zone; path B tags the
 * share-link retention per plan. Built in HTML (two ordered lists) so it
 * reflows on phones and screen readers read it in order. Styles: the
 * `ps-approach-flow*` classes in `app/(marketing)/approach/approach.css`.
 *
 * Facts (re-check before editing): the preview cache is 10 minutes
 * (`backend/shared/preflight_cache.py`); share retention is per plan
 * (`backend/routes/export_sharing.py`).
 */

interface Stage {
  ref: string
  title: string
  detail: string
  /** Happens in server memory (path A's dashed zone). */
  inMemory?: boolean
  tags?: string[]
}

/** "up to 24 hours (Professional) or 48 hours (Enterprise)…" → ["Professional · 24 h", "Enterprise · 48 h"]. */
export const SHARE_RETENTION_TAGS = Array.from(SHARE_RETENTION.matchAll(/(\d+) hours \(([^)]+)\)/g), m => `${m[2]} · ${m[1]} h`)

export const UPLOAD_PATH: Stage[] = [
  { ref: 'A1', title: 'Upload', detail: 'Your file is sent to us over HTTPS.' },
  { ref: 'A2', title: 'Processed in memory', detail: 'A previewed PDF or workbook can stay in memory for up to 10 minutes so the tool can reuse it.', inMemory: true },
  { ref: 'A3', title: 'Results returned', detail: 'Results go to your browser; a summary is saved to your history.', inMemory: true },
  { ref: 'A4', title: 'Uploaded file discarded', detail: 'The file is not saved to our database or file storage.' },
]

export const SHARE_PATH: Stage[] = [
  { ref: 'B1', title: 'Share link created', detail: 'Professional and Enterprise plans, only when you choose to share a report.' },
  {
    ref: 'B2',
    title: 'Report stored',
    detail: `The complete file is stored with our storage provider for ${SHARE_RETENTION.replace(', then deleted', '')}.`,
    tags: SHARE_RETENTION_TAGS,
  },
  { ref: 'B3', title: 'Deleted', detail: 'The file is deleted when the link expires.' },
]

function Path({ id, letter, label, stages }: { id: string; letter: string; label: string; stages: Stage[] }) {
  const cols = stages.length
  const zoneStart = stages.findIndex(s => s.inMemory)
  const zoneLen = stages.filter(s => s.inMemory).length
  return (
    <div id={id} className="ps-card ps-approach-flow-card">
      <div className="ps-approach-flow-head">
        <span className="ps-approach-flow-letter font-mono" aria-hidden="true">
          {letter}
        </span>
        <h3 className="font-serif">{label}</h3>
      </div>
      <div className="ps-approach-flow" style={{ ['--ps-approach-cols' as string]: cols }}>
        {zoneLen > 0 && (
          <div
            className="ps-approach-zone"
            aria-hidden="true"
            style={{
              left: `calc(${(zoneStart / cols) * 100}% - 18px)`,
              width: `calc(${(zoneLen / cols) * 100}% + 6px)`,
            }}
          >
            <span>Server memory</span>
          </div>
        )}
        <ol>
          {stages.map((stage, i) => {
            const classes = ['ps-approach-node']
            if (i === stages.length - 1) classes.push('ps-approach-node-end')
            if (stage.inMemory) {
              classes.push('ps-approach-node-mem')
              if (i === zoneStart) classes.push('ps-approach-node-mem-first')
              if (i === zoneStart + zoneLen - 1) classes.push('ps-approach-node-mem-last')
            }
            return (
              <li key={stage.ref} className={classes.join(' ')}>
                <span className="ps-approach-node-ic font-mono">{stage.ref}</span>
                <div>
                  <h4 className="font-serif">{stage.title}</h4>
                  <p>{stage.detail}</p>
                  {stage.tags && stage.tags.length > 0 && (
                    <div className="ps-approach-ttl font-mono">
                      {stage.tags.map(tag => (
                        <span key={tag}>{tag}</span>
                      ))}
                    </div>
                  )}
                </div>
              </li>
            )
          })}
        </ol>
      </div>
    </div>
  )
}

export function DataFlowDiagram() {
  return (
    <figure className="ps-approach-flows" aria-label="Data flow: what happens to an upload and to a shared report">
      <Path id="flow-upload" letter="A" label="A file you upload" stages={UPLOAD_PATH} />
      <Path id="flow-share" letter="B" label="A report you share by link" stages={SHARE_PATH} />
      <figcaption className="ps-approach-sep">
        <span className="ps-approach-sep-tag font-mono" aria-hidden="true">
          Our database
        </span>
        <span>
          Separately, your account, client list, analysis summaries and engagement entries are kept in our database,
          and the database is backed up daily (30 daily and 3 monthly copies).
        </span>
      </figcaption>
    </figure>
  )
}
