/**
 * Sprint 910 — unexported-results guard (Sprint 906 UX-2, optional part).
 */
import { renderHook } from '@testing-library/react'
import { downloadBlob } from '@/utils/downloadAdapter'
import { currentExportSequence, markResultsExported, useUnexportedResultsGuard } from '@/lib/unexportedResults'

/** Dispatch a cancelable beforeunload and report whether the page asked to stay. */
function unloadIsBlocked(): boolean {
  const event = new Event('beforeunload', { cancelable: true }) as BeforeUnloadEvent
  window.dispatchEvent(event)
  return event.defaultPrevented
}

describe('useUnexportedResultsGuard', () => {
  it('does nothing while no result is shown', () => {
    renderHook(() => useUnexportedResultsGuard(null))
    expect(unloadIsBlocked()).toBe(false)
  })

  it('asks before unloading while a result is shown and nothing was downloaded', () => {
    const { unmount } = renderHook(() => useUnexportedResultsGuard({ id: 1 }))
    expect(unloadIsBlocked()).toBe(true)
    unmount()
  })

  it('stops asking once a file is downloaded', () => {
    const { unmount } = renderHook(() => useUnexportedResultsGuard({ id: 1 }))
    markResultsExported()
    expect(unloadIsBlocked()).toBe(false)
    unmount()
  })

  it('asks again for a new result shown after the download', () => {
    const { rerender, unmount } = renderHook(({ r }) => useUnexportedResultsGuard(r), {
      initialProps: { r: { id: 1 } as object | null },
    })
    markResultsExported()
    expect(unloadIsBlocked()).toBe(false)
    rerender({ r: { id: 2 } })
    expect(unloadIsBlocked()).toBe(true)
    unmount()
  })

  it('stops asking when the result is cleared or the page unmounts', () => {
    const { rerender, unmount } = renderHook(({ r }) => useUnexportedResultsGuard(r), {
      initialProps: { r: { id: 1 } as object | null },
    })
    rerender({ r: null })
    expect(unloadIsBlocked()).toBe(false)
    rerender({ r: { id: 3 } })
    unmount()
    expect(unloadIsBlocked()).toBe(false)
  })

  it('counts a download through downloadBlob as an export', () => {
    const createObjectURL = jest.fn(() => 'blob:test')
    const revokeObjectURL = jest.fn()
    Object.assign(window.URL, { createObjectURL, revokeObjectURL })
    jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    const before = currentExportSequence()
    downloadBlob(new Blob(['x']), 'memo.pdf')
    expect(currentExportSequence()).toBe(before + 1)
  })
})
