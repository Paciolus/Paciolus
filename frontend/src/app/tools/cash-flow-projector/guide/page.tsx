import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Cash Flow Projector — Reference guide',
  description: 'What Cash Flow Projector does, why it matters, and how to read its results.',
}

export default function CashFlowProjectorGuidePage() {
  return <ToolGuidePage toolKey="cash_flow_projector" />
}
