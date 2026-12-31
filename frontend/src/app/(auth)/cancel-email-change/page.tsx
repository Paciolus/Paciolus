'use client'

import { Suspense, useState, useRef } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { motion } from 'framer-motion'
import { apiPost } from '@/utils/apiClient'
import { fadeUp } from '@/lib/motion'

/**
 * Cancel Email Change Page
 *
 * URL: /cancel-email-change?token=... (from the message sent to the account's current address)
 * Token is stripped from the URL on load (same pattern as reset-password).
 *
 * The change is cancelled by the button, not by opening the page: mail scanners open links.
 */

type CancelState = 'confirm' | 'cancelled' | 'failed'

const LINK_NOT_VALID = 'This link is not valid. Open the link from the email again.'

function CancelEmailChangeContent() {
  const searchParams = useSearchParams()

  const tokenRef = useRef<string | null>(null)
  if (tokenRef.current === null) {
    tokenRef.current = searchParams.get('token')
  }
  const hasStripped = useRef(false)
  if (!hasStripped.current && typeof window !== 'undefined') {
    hasStripped.current = true
    window.history.replaceState(null, '', '/cancel-email-change')
  }

  const [state, setState] = useState<CancelState>(tokenRef.current ? 'confirm' : 'failed')
  const [errorMessage, setErrorMessage] = useState(LINK_NOT_VALID)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleCancel = async () => {
    setIsSubmitting(true)
    const result = await apiPost<{ message: string }>('/auth/cancel-email-change', null, { token: tokenRef.current })
    setIsSubmitting(false)
    if (result.ok) {
      setState('cancelled')
    } else {
      setErrorMessage(result.error || 'The email change could not be cancelled. Please try again.')
      setState('failed')
    }
  }

  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      custom={0}
      className="bg-obsidian-800 border border-obsidian-700 rounded-2xl p-8 shadow-vault text-center"
    >
      {state === 'confirm' && (
        <>
          <h1 className="text-2xl font-serif text-oatmeal-200 mb-4">Cancel the Email Change?</h1>
          <p className="text-oatmeal-400 font-sans mb-8">
            Your account will keep its current email address, and the link sent to the new address will stop working.
          </p>
          <button
            type="button"
            onClick={handleCancel}
            disabled={isSubmitting}
            className={`w-full py-3 rounded-xl font-sans font-bold transition-colors ${
              isSubmitting
                ? 'bg-obsidian-600 text-oatmeal-500 cursor-not-allowed'
                : 'bg-sage-700 text-oatmeal-50 hover:bg-sage-600'
            }`}
          >
            {isSubmitting ? 'Cancelling...' : 'Cancel the Email Change'}
          </button>
        </>
      )}

      {state === 'cancelled' && (
        <div role="status">
          <h1 className="text-2xl font-serif text-oatmeal-200 mb-4">Email Change Cancelled</h1>
          <p className="text-oatmeal-400 font-sans mb-8">
            Your account keeps its current email address. If you did not ask for the change, set a new password now.
          </p>
          <Link
            href="/forgot-password"
            className="block w-full py-3 rounded-xl font-sans font-bold bg-sage-700 text-oatmeal-50 hover:bg-sage-600 transition-colors"
          >
            Set a New Password
          </Link>
        </div>
      )}

      {state === 'failed' && (
        <div role="alert">
          <h1 className="text-2xl font-serif text-oatmeal-200 mb-4">Email Change Not Cancelled</h1>
          <p className="text-clay-400 font-sans mb-4">{errorMessage}</p>
          <p className="text-oatmeal-400 font-sans mb-8">
            Setting a new password also cancels an email change that is still waiting to be verified.
          </p>
          <Link
            href="/forgot-password"
            className="block w-full py-3 rounded-xl font-sans font-bold bg-sage-700 text-oatmeal-50 hover:bg-sage-600 transition-colors"
          >
            Set a New Password
          </Link>
        </div>
      )}
    </motion.div>
  )
}

export default function CancelEmailChangePage() {
  return (
    <Suspense
      fallback={
        <div className="bg-obsidian-800 border border-obsidian-700 rounded-2xl p-8 shadow-vault text-center">
          <div className="animate-pulse text-oatmeal-400 font-sans">Loading...</div>
        </div>
      }
    >
      <CancelEmailChangeContent />
    </Suspense>
  )
}
