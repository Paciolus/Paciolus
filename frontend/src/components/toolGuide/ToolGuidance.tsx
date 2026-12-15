import Link from 'next/link'
import { getToolGuide, toolGuideHref } from '@/content/tool-guides'

/**
 * Sprint 956 — the three step cards (Load · Generate results · Interpret) and the
 * "Reference guide" link, shown under every tool's hero. CEO 2026-12-15 picked the
 * card style. The active card follows the page's own status.
 */

export type ToolFlowStatus = 'idle' | 'loading' | 'success' | 'error'

const STEP_ICONS = {
  load: 'M12 15V4M7.5 8.5 12 4l4.5 4.5M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  generate: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  interpret: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5l5 5M8 10.5h5M10.5 8v5',
} as const

const CHECK_PATH = 'm5 12 5 5L20 7'
const BOOK_PATH = 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5M9 8h7M9 11.5h5'

/** Which step is current: idle and error → 1 (load again), loading → 2, success → 3. */
export function activeStep(status: ToolFlowStatus): 1 | 2 | 3 {
  if (status === 'loading') return 2
  if (status === 'success') return 3
  return 1
}

export function ToolGuideLink({ toolKey, className = '' }: { toolKey: string; className?: string }) {
  const href = toolGuideHref(toolKey)
  if (!href) return null
  return (
    <Link
      href={href}
      className={`inline-flex items-center gap-2 min-h-[44px] px-4 py-2 rounded-xl border border-sage-500 bg-surface-card text-sage-700 font-sans font-bold text-sm hover:bg-theme-success-bg transition-colors ${className}`}
    >
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d={BOOK_PATH} />
      </svg>
      Reference guide
    </Link>
  )
}

export function ToolGuidance({ toolKey, status }: { toolKey: string; status: ToolFlowStatus }) {
  const guide = getToolGuide(toolKey)
  if (!guide) return null
  const current = activeStep(status)
  const steps = [
    { key: 'load' as const, n: 1, title: 'Load', text: guide.steps.load },
    { key: 'generate' as const, n: 2, title: 'Generate results', text: guide.steps.generate },
    { key: 'interpret' as const, n: 3, title: 'Interpret', text: guide.steps.interpret },
  ]
  return (
    <section aria-label="How this tool works" className="mb-8" data-testid="tool-guidance">
      <div className="flex items-center justify-between gap-4 flex-wrap mb-3">
        <h2 className="font-serif text-base text-content-primary">How this tool works</h2>
        <ToolGuideLink toolKey={toolKey} />
      </div>
      <ol className="grid grid-cols-1 sm:grid-cols-3 gap-3 list-none p-0 m-0">
        {steps.map(step => {
          const state = step.n < current ? 'done' : step.n === current ? 'current' : 'upcoming'
          const cardClass =
            state === 'current'
              ? 'bg-surface-card border-2 border-sage-500'
              : state === 'done'
                ? 'bg-theme-success-bg border border-theme-success-border'
                : 'bg-surface-card-secondary border border-theme'
          const iconClass =
            state === 'upcoming' ? 'bg-surface-card-inset text-content-secondary' : 'bg-sage-600 text-oatmeal-50'
          const label = state === 'current' ? 'You are here' : state === 'done' ? 'Done' : null
          return (
            <li
              key={step.key}
              aria-current={state === 'current' ? 'step' : undefined}
              data-state={state}
              className={`flex gap-3.5 items-start p-4 rounded-2xl ${cardClass}`}
            >
              <span className={`flex-none w-11 h-11 rounded-full flex items-center justify-center ${iconClass}`}>
                <svg className="w-[22px] h-[22px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={state === 'done' ? 2.6 : 1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d={state === 'done' ? CHECK_PATH : STEP_ICONS[step.key]} />
                </svg>
              </span>
              <div className="min-w-0">
                <p className={`font-sans text-xs font-bold uppercase tracking-wider ${state === 'upcoming' ? 'text-content-tertiary' : 'text-sage-700'}`}>
                  Step {step.n}{label ? ` · ${label}` : ''}
                </p>
                <p className="font-serif font-bold text-base text-content-primary mt-0.5 mb-1">{step.title}</p>
                <p className="font-sans text-sm leading-snug text-content-secondary">{step.text}</p>
              </div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

/** Sprint 956 — the "How to read these results" box at the top of a tool's results. */
export function ReadingTheResults({ toolKey }: { toolKey: string }) {
  const guide = getToolGuide(toolKey)
  const href = toolGuideHref(toolKey)
  if (!guide || !href) return null
  return (
    <section
      aria-labelledby={`reading-${toolKey}`}
      className="flex gap-4 items-start p-5 rounded-2xl bg-surface-card border border-theme"
      data-testid="reading-the-results"
    >
      <svg className="flex-none w-6 h-6 mt-0.5 text-sage-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.9V16h5v-.2c0-.8.4-1.5 1-1.9A6 6 0 0 0 12 3z" />
      </svg>
      <div className="min-w-0">
        <h2 id={`reading-${toolKey}`} className="font-serif text-base text-content-primary mb-2">
          How to read these results
        </h2>
        <ol className="list-decimal pl-5 space-y-1 font-sans text-sm leading-relaxed text-content-secondary">
          {guide.reading.quick.map(line => (
            <li key={line}>{line}</li>
          ))}
        </ol>
        <p className="mt-2 font-sans text-sm">
          <Link href={`${href}#reading-results`} className="text-sage-700 underline underline-offset-2 hover:text-sage-600">
            More in the reference guide
          </Link>
        </p>
      </div>
    </section>
  )
}
