import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Bank Reconciliation — Reference guide',
  description: 'What Bank Reconciliation does, why it matters, and how to read its results.',
}

export default function BankReconciliationGuidePage() {
  return <ToolGuidePage toolKey="bank_reconciliation" />
}
