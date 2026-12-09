'use client'

/**
 * Sprint 924 (QE-3): checks a picked or dropped file before it is uploaded and keeps the
 * reason it was refused, so the page can say so. Before this, eight tools ignored a file of
 * the wrong type without a word, and a file over the size limit was sent in full before the
 * server answered 413.
 */
import { useCallback, useState } from 'react'
import { getUploadCapabilities, uploadFileProblem } from '@/utils/fileFormats'

export interface UseUploadFileCheckReturn {
  /** Why the last file was refused, or null. */
  problem: string | null
  /** True when the file can be uploaded; otherwise records the reason and returns false. */
  check: (file: File) => boolean
  clear: () => void
}

export function useUploadFileCheck(): UseUploadFileCheckReturn {
  const [problem, setProblem] = useState<string | null>(null)
  const check = useCallback((file: File) => {
    const reason = uploadFileProblem(file, getUploadCapabilities())
    setProblem(reason)
    return reason === null
  }, [])
  const clear = useCallback(() => setProblem(null), [])
  return { problem, check, clear }
}
