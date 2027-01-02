'use client'

import { useId, useState } from 'react'
import { ModalShell } from '@/components/ui/ModalShell'
import { TOOL_LEDGER } from '@/content/tool-ledger'
import { TOOL_WALKTHROUGHS } from '@/content/tool-walkthroughs'
import { ToolGuideLink } from './ToolGuidance'

/**
 * The small play button in a tool's header, and the walkthrough video it opens.
 *
 * Nothing downloads until the button is pressed. The video then starts by itself, because the
 * person asked for it, and has the browser's own controls. The guide link comes after the video so
 * the keyboard can move through the video's controls before the dialog's focus wraps round.
 */
export function ToolWalkthroughButton({ toolKey }: { toolKey: string }) {
  const [open, setOpen] = useState(false)
  const titleId = useId()
  const walkthrough = TOOL_WALKTHROUGHS[toolKey]
  const name = TOOL_LEDGER.find(t => t.id === toolKey)?.name
  if (!walkthrough || !name) return null
  const label = `Watch the ${name} walkthrough (${walkthrough.seconds} seconds)`

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={label}
        aria-haspopup="dialog"
        title={label}
        className="inline-flex items-center justify-center w-11 h-11 rounded-xs border border-sage-700 text-sage-700 hover:bg-sage-50 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
      >
        <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M10 8.5v7l5.5-3.5z" fill="currentColor" />
        </svg>
      </button>
      {open && (
        <ModalShell
          onClose={() => setOpen(false)}
          labelledBy={titleId}
          panelClassName="max-w-4xl p-5 sm:p-6 max-h-[calc(100vh-2rem)] overflow-y-auto"
          testId="tool-walkthrough"
        >
          <div className="flex items-center justify-between gap-4 mb-4">
            <h2 id={titleId} className="m-0 font-serif font-bold text-xl text-content-primary">
              {name} walkthrough
            </h2>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close"
              className="inline-flex items-center justify-center w-11 h-11 rounded-xs text-content-secondary hover:bg-surface-card-secondary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" aria-hidden="true">
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </div>
          {/* eslint-disable-next-line jsx-a11y/media-has-caption -- no speech; the captions are drawn into the picture and repeated as text below */}
          <video
            className="block w-full aspect-video bg-obsidian-900"
            src={`${walkthrough.file}.mp4`}
            poster={`${walkthrough.file}.webp`}
            controls
            autoPlay
            playsInline
            tabIndex={0}
            aria-label={`${name} walkthrough video`}
          />
          <div className="flex flex-wrap items-start justify-between gap-4 mt-4">
            <ol className="m-0 pl-5 list-decimal font-sans text-sm text-content-secondary">
              {walkthrough.steps.map(step => (
                <li key={step} className="mt-1 first:mt-0">{step}</li>
              ))}
            </ol>
            <ToolGuideLink toolKey={toolKey} />
          </div>
          <p className="m-0 mt-3 font-sans text-xs text-content-secondary">All data shown is made up.</p>
        </ModalShell>
      )}
    </>
  )
}
