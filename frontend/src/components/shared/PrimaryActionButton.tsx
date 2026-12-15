'use client'

/**
 * PrimaryActionButton — the one main action on a tool screen (Sprint 940).
 *
 * CEO 2026-12-12: the button that produces results must never blend in with
 * optional controls. It is solid sage when ready, and stays recognisably sage
 * (tinted, outlined) while not ready, with a short hint saying what is missing
 * — a grey disabled pill read as just another optional control.
 *
 * Optional actions beside it use `.btn-secondary` or text links.
 *
 * Sprint 962 (E2 "Annual Report" look): sage-700 fill, 2px corners, no shadow;
 * hover darkens to obsidian. The not-ready state keeps its dashed sage outline.
 */

import { useId, type ReactNode } from 'react'

interface PrimaryActionButtonProps {
  children: ReactNode
  onClick?: () => void
  /** Not ready to run (missing input). Renders the sage outline state and the hint. */
  disabled?: boolean
  /** Running. Keeps the solid style, blocks clicks, sets aria-busy. */
  busy?: boolean
  /** One line shown under the button while disabled, e.g. "Upload both periods to compare". */
  hint?: string
  type?: 'button' | 'submit'
  fullWidth?: boolean
  className?: string
  'data-testid'?: string
}

const BASE =
  'inline-flex items-center justify-center gap-2 px-7 py-3 rounded-xs font-sans font-bold text-base transition-colors ' +
  'focus:outline-hidden focus-visible:ring-2 focus-visible:ring-sage-700 focus-visible:ring-offset-2'
const READY = 'bg-sage-700 text-oatmeal-50 hover:bg-obsidian-800'
const BUSY = 'bg-sage-700 text-oatmeal-50 opacity-90 cursor-wait'
const NOT_READY = 'bg-sage-50 text-sage-700 border-2 border-dashed border-sage-400 cursor-not-allowed'

export function PrimaryActionButton({
  children,
  onClick,
  disabled = false,
  busy = false,
  hint,
  type = 'button',
  fullWidth = false,
  className = '',
  'data-testid': testId,
}: PrimaryActionButtonProps) {
  const hintId = useId()
  const showHint = disabled && !busy && Boolean(hint)
  const state = busy ? BUSY : disabled ? NOT_READY : READY

  return (
    <div className={`${fullWidth ? 'w-full' : 'inline-flex'} flex-col items-center gap-1.5`}>
      <button
        type={type}
        onClick={onClick}
        disabled={disabled || busy}
        aria-busy={busy || undefined}
        aria-describedby={showHint ? hintId : undefined}
        data-testid={testId}
        className={`${BASE} ${state} ${fullWidth ? 'w-full' : ''} ${className}`}
      >
        {children}
      </button>
      {showHint && (
        <p id={hintId} className="text-xs font-sans text-content-secondary text-center">
          {hint}
        </p>
      )}
    </div>
  )
}

export default PrimaryActionButton
