/**
 * Unexported-results guard — Sprint 910 (Sprint 906 UX-2, the optional part).
 *
 * Paciolus keeps neither the uploaded file nor the full results (see
 * `content/storage-statement.ts`), so a reload or a closed tab loses whatever
 * is on screen. While a result is showing and nothing
 * has been downloaded since it appeared, the browser asks before the page
 * unloads. Browsers show their own generic wording; a custom message is
 * ignored everywhere, so none is set.
 *
 * Scope, on purpose:
 * - Only full page unloads (reload, close, typing a new URL). Next.js client
 *   navigation inside the app does not unload the page, so it is not caught.
 * - "Downloaded" means any file saved through `downloadBlob` after the result
 *   appeared. A new result (a re-run, a moved materiality slider) arms the
 *   guard again, because what is on screen is no longer what was saved.
 * - Nothing is written to storage; the guard is in-memory and per tab.
 */

import { useEffect } from 'react'

/** Bumped on every saved download. A result armed at sequence N is safe once it moves past N. */
let exportSequence = 0

/** Record that a file was saved. Called by `downloadBlob`. */
export function markResultsExported(): void {
  exportSequence += 1
}

/** Test seam: the current sequence (read-only). */
export function currentExportSequence(): number {
  return exportSequence
}

/**
 * Ask before unloading while `result` is on screen and nothing has been
 * downloaded since it appeared. Pass `null`/`undefined` when nothing is shown.
 */
export function useUnexportedResultsGuard(result: unknown): void {
  useEffect(() => {
    if (result === null || result === undefined) return
    const armedAt = exportSequence

    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (exportSequence !== armedAt) return
      event.preventDefault()
      // Chrome < 119 and Safari still need returnValue set to show the prompt.
      event.returnValue = ''
    }

    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [result])
}
