import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Trial Balance Diagnostics — Reference guide',
  description: 'What Trial Balance Diagnostics does, why it matters, and how to read its results.',
}

export default function TrialBalanceDiagnosticsGuidePage() {
  return <ToolGuidePage toolKey="trial_balance" />
}
