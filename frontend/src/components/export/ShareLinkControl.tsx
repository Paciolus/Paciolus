'use client'

/**
 * ShareLinkControl — Sprint 1038 (pre-launch order 36A).
 *
 * One "Share link" control that sits beside a tool's export buttons. Shown only
 * to plans with export sharing (FeatureGate feature="export_sharing", hidden),
 * so every other plan sees the export buttons exactly as before.
 *
 * The control runs the export itself and shares that result: the export token
 * the server puts on the response lasts 15 minutes, so running the export at
 * share time means the token is always fresh, and the user clicks once instead
 * of export-then-share. The file is not downloaded.
 *
 * A dialog offers an optional passcode and single use. On success it shows the
 * link once (<site origin>/shared/<share_token>) with a Copy button and the
 * plan's link lifetime. Closing the dialog drops the link: the server keeps only
 * a hash of the token, so it can't be shown again. The blob, export token,
 * passcode and share token live only in this component's memory — nothing is
 * written to localStorage, sessionStorage, a cookie, a log line or a URL the
 * app requests.
 */

import { useCallback, useId, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { FeatureGate } from '@/components/shared/FeatureGate'
import { Button } from '@/components/ui/Button'
import { ModalShell } from '@/components/ui/ModalShell'
import { useExportSharing } from '@/hooks/useExportSharing'
import { shareLinkHours } from '@/domain/pricing'
import type { ShareFormat } from '@/types/exportSharing'
import type { ApiDownloadResult } from '@/utils/downloadAdapter'

export interface ShareOption {
  format: ShareFormat
  /** What the user is sharing, e.g. "PDF memo" or "Flagged CSV". */
  label: string
}

export interface ShareLinkControlProps {
  /** Tool identifier stored with the share (shown in the shares list). */
  toolName: string
  /** The exports this control can share; the first is preselected. */
  options: ShareOption[]
  /** Runs the export for one format and returns its bytes and export token (no download). */
  runExport: (format: ShareFormat) => Promise<ApiDownloadResult>
  disabled?: boolean
  /** Button size, to sit level with the export buttons beside it. */
  size?: 'sm' | 'md'
}

export function ShareLinkControl(props: ShareLinkControlProps) {
  return (
    <FeatureGate feature="export_sharing" hidden>
      <ShareLinkControlInner {...props} />
    </FeatureGate>
  )
}

export const PASSCODE_RULE = 'Optional. 10 to 128 characters, with at least 3 of: lowercase, uppercase, digit, symbol.'
export const NOT_SHAREABLE_MESSAGE = "This export can't be shared. Export it again, then share it."

function lifetimeText(hours: number): string {
  return hours === 1 ? '1 hour' : `${hours} hours`
}

function ShareLinkControlInner({ toolName, options, runExport, disabled = false, size = 'md' }: ShareLinkControlProps) {
  const { user } = useAuthSession()
  // The hook's error carries the server's refusal (e.g. a weak passcode).
  const { createShare, error: sharingError } = useExportSharing()
  const ids = useId()
  const titleId = `${ids}-title`

  const [open, setOpen] = useState(false)
  // A string, so the dialog's callbacks (and its focus trap) stay stable across parent renders.
  const firstFormat: ShareFormat = options[0]?.format ?? 'pdf'
  const [format, setFormat] = useState<ShareFormat>(firstFormat)
  const [passcode, setPasscode] = useState('')
  const [singleUse, setSingleUse] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [link, setLink] = useState<string | null>(null)
  const [hadPasscode, setHadPasscode] = useState(false)
  const [copied, setCopied] = useState(false)
  const [createRefused, setCreateRefused] = useState(false)

  const hours = shareLinkHours(user?.tier ?? 'free')

  const reset = useCallback(() => {
    setPasscode('')
    setSingleUse(false)
    setBusy(false)
    setError(null)
    setLink(null)
    setHadPasscode(false)
    setCopied(false)
    setCreateRefused(false)
    setFormat(firstFormat)
  }, [firstFormat])

  const close = useCallback(() => {
    setOpen(false)
    reset()
  }, [reset])

  const handleCreate = useCallback(async () => {
    if (busy) return
    setBusy(true)
    setError(null)
    setCreateRefused(false)
    try {
      const exported = await runExport(format)
      if (!exported.ok || !exported.blob) {
        setError(exported.error || 'The export failed. Please try again.')
        return
      }
      if (!exported.exportToken) {
        setError(NOT_SHAREABLE_MESSAGE)
        return
      }
      const created = await createShare(toolName, format, exported.blob, exported.exportToken, {
        passcode: passcode || undefined,
        singleUse,
      })
      if (!created) {
        setCreateRefused(true)
        return
      }
      setHadPasscode(Boolean(passcode))
      setPasscode('')
      setLink(`${window.location.origin}/shared/${created.share_token}`)
    } catch {
      setError('The share link could not be created. Please try again.')
    } finally {
      setBusy(false)
    }
  }, [busy, runExport, format, createShare, toolName, passcode, singleUse])

  const handleCopy = useCallback(async () => {
    if (!link) return
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }, [link])

  return (
    <>
      <Button
        variant="ghost"
        size={size}
        onClick={() => setOpen(true)}
        disabled={disabled}
        aria-haspopup="dialog"
      >
        Share link
      </Button>

      {open && (
        <ModalShell onClose={close} labelledBy={titleId} closeOnBackdrop={!busy && !link} panelClassName="max-w-md p-6" testId="share-link-dialog">
          <h2 id={titleId} className="text-xl font-serif font-semibold text-content-primary mb-1">
            Share link
          </h2>
          {link ? (
            <div className="space-y-4">
              <p className="text-sm font-sans text-content-secondary">
                Anyone with this link can download the file for the next {lifetimeText(hours)}
                {hadPasscode ? ' with the passcode' : ''}.
              </p>
              <div className="flex items-stretch gap-2">
                <label htmlFor={`${ids}-link`} className="sr-only">Share link</label>
                <input
                  id={`${ids}-link`}
                  readOnly
                  value={link}
                  onFocus={e => e.currentTarget.select()}
                  className="flex-1 min-w-0 px-3 py-2 border border-oatmeal-400 rounded-xs bg-surface-input font-mono text-xs text-content-primary"
                />
                <Button variant="primary" size="sm" onClick={handleCopy}>
                  {copied ? 'Copied' : 'Copy'}
                </Button>
              </div>
              <p className="text-sm font-sans text-content-secondary">
                Expires in <span className="font-mono">{lifetimeText(hours)}</span>.
                {hadPasscode ? ' Send the passcode separately.' : ''}
              </p>
              <p className="text-sm font-sans font-bold text-content-primary">
                This link can&apos;t be shown again. Copy it now.
              </p>
              <div className="flex justify-end">
                <Button variant="secondary" onClick={close}>Done</Button>
              </div>
            </div>
          ) : (
            <form
              method="post"
              className="space-y-4"
              onSubmit={e => {
                e.preventDefault()
                void handleCreate()
              }}
            >
              <p className="text-sm font-sans text-content-secondary">
                Creates a download link that ends after {lifetimeText(hours)}. Manage your links under Settings, Export Sharing.
              </p>

              {options.length > 1 && (
                <fieldset>
                  <legend className="block text-sm text-content-primary font-sans font-medium mb-2">File</legend>
                  <div className="space-y-1">
                    {options.map(opt => (
                      <label key={opt.format} className="flex items-center gap-2 text-sm font-sans text-content-primary">
                        <input
                          type="radio"
                          name={`${ids}-format`}
                          value={opt.format}
                          checked={format === opt.format}
                          onChange={() => setFormat(opt.format)}
                          className="accent-sage-700"
                        />
                        {opt.label}
                      </label>
                    ))}
                  </div>
                </fieldset>
              )}

              <div>
                <label htmlFor={`${ids}-passcode`} className="block text-sm text-content-primary font-sans font-medium mb-1">
                  Passcode
                </label>
                <input
                  id={`${ids}-passcode`}
                  type="password"
                  autoComplete="new-password"
                  value={passcode}
                  onChange={e => setPasscode(e.target.value)}
                  aria-describedby={`${ids}-passcode-rule`}
                  className="w-full px-3 py-2 border border-oatmeal-400 rounded-xs bg-surface-input font-sans text-sm text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                />
                <p id={`${ids}-passcode-rule`} className="mt-1 text-xs font-sans text-content-tertiary">
                  {PASSCODE_RULE}
                </p>
              </div>

              <label className="flex items-center gap-2 text-sm font-sans text-content-primary">
                <input
                  type="checkbox"
                  checked={singleUse}
                  onChange={e => setSingleUse(e.target.checked)}
                  className="accent-sage-700"
                />
                Single use: the link stops after one download
              </label>

              {(error || (createRefused && sharingError)) && (
                <p role="alert" className="text-sm font-sans text-clay-700 bg-clay-50 border border-clay-200 rounded-xs px-3 py-2">
                  {error || sharingError}
                </p>
              )}

              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" onClick={close} disabled={busy}>Cancel</Button>
                <Button type="submit" variant="primary" disabled={busy}>
                  {busy ? 'Creating...' : 'Create link'}
                </Button>
              </div>
            </form>
          )}
        </ModalShell>
      )}
    </>
  )
}

export default ShareLinkControl
