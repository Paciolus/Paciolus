import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'W-2 / W-3 Reconciliation — Reference guide',
  description: 'What W-2 / W-3 Reconciliation does, why it matters, and how to read its results.',
}

export default function W2W3ReconciliationGuidePage() {
  return <ToolGuidePage toolKey="w2_reconciliation" />
}
