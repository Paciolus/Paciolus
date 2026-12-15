import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Book-to-Tax Reconciliation — Reference guide',
  description: 'What Book-to-Tax Reconciliation does, why it matters, and how to read its results.',
}

export default function BookToTaxReconciliationGuidePage() {
  return <ToolGuidePage toolKey="book_to_tax" />
}
