'use client'

/**
 * The inputs behind the result on screen.
 *
 * A form stays editable after a run, and its export is computed again from the inputs it is
 * sent. Exporting the remembered inputs keeps the file equal to the result the user is reading.
 */

import { useCallback, useRef } from 'react'
import { useToast } from '@/contexts/ToastContext'

export interface ResultInputs<T> {
  /** Call with the inputs when their result is shown, and with null when it is cleared. */
  remember: (inputs: T | null) => void
  /**
   * The inputs to export: those of the result on screen, or the current form when there is no
   * result. Tells the user when the form has changed since the run.
   */
  forExport: (current: T) => T
}

export function useResultInputs<T>(): ResultInputs<T> {
  const inputsRef = useRef<T | null>(null)
  const toast = useToast()

  const remember = useCallback((inputs: T | null) => {
    inputsRef.current = inputs
  }, [])

  const forExport = useCallback((current: T): T => {
    const inputs = inputsRef.current
    if (inputs === null) return current
    if (JSON.stringify(inputs) !== JSON.stringify(current)) {
      toast.info(
        'The file matches the results on screen',
        'You changed the inputs after that run. Run it again to export the changes.',
      )
    }
    return inputs
  }, [toast])

  return { remember, forExport }
}
