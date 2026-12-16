'use client'

/**
 * ModalShell — the one frame every app overlay uses (Sprint 969, council D-12).
 *
 * Gives each overlay what WCAG 2.1 asks of a modal dialog:
 *   - role="dialog" (or "alertdialog" for destructive confirmations), aria-modal,
 *     and an accessible name from the overlay's own heading (aria-labelledby);
 *   - focus moved inside on open, Tab/Shift+Tab trapped, focus restored on close;
 *   - Escape closes (useFocusTrap);
 *   - a backdrop that closes on click unless the overlay holds unsaved input.
 *
 * E2 look (light app pages): overlays stay boxed — paper-white card, 1px
 * obsidian border, 2px corners. Callers pass their own content and widths.
 */

import type { ReactNode } from 'react'
import { useFocusTrap } from '@/hooks'

interface ModalShellProps {
  onClose: () => void
  /** id of the heading inside the panel that names the dialog. */
  labelledBy: string
  describedBy?: string
  /** "alertdialog" for confirmations of destructive actions. */
  role?: 'dialog' | 'alertdialog'
  /** Clicking the backdrop closes the overlay (default). Off for forms with unsaved input. */
  closeOnBackdrop?: boolean
  /** Width / padding / overflow of the panel, e.g. "max-w-sm p-6". */
  panelClassName?: string
  testId?: string
  children: ReactNode
}

export function ModalShell({
  onClose,
  labelledBy,
  describedBy,
  role = 'dialog',
  closeOnBackdrop = true,
  panelClassName = 'max-w-lg',
  testId,
  children,
}: ModalShellProps) {
  const focusTrapRef = useFocusTrap(true, onClose)

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-obsidian-900/60"
        aria-hidden="true"
        data-testid={testId ? `${testId}-backdrop` : undefined}
        onClick={closeOnBackdrop ? onClose : undefined}
      />
      <div
        ref={focusTrapRef}
        role={role}
        aria-modal="true"
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
        data-testid={testId}
        className={`relative w-full bg-surface-card border border-obsidian-800 rounded-xs shadow-theme-elevated ${panelClassName}`}
      >
        {children}
      </div>
    </div>
  )
}
