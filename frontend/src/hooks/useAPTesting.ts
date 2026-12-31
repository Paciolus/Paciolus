/**
 * useAPTesting Hook
 *
 * Thin wrapper around createTestingHook for AP Payment Testing.
 * data-handling: file processed on backend, results ephemeral.
 */

import type { APTestingResult } from '@/types/apTesting'
import type { UploadStatus } from '@/types/shared'
import { createTestingHook } from './createTestingHook'

export interface UseAPTestingReturn {
  status: UploadStatus
  result: APTestingResult | null
  error: string
  runTests: (file: File) => Promise<void>
  reset: () => void
}

const useBase = createTestingHook<APTestingResult>({ endpoint: '/audit/ap-payments', toolName: 'AP tests' })

export function useAPTesting(): UseAPTestingReturn {
  const { run, ...rest } = useBase()
  return { ...rest, runTests: run as (file: File) => Promise<void> }
}
