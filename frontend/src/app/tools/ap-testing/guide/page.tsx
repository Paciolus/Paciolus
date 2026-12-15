import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'AP Payment Testing — Reference guide',
  description: 'What AP Payment Testing does, why it matters, and how to read its results.',
}

export default function ApPaymentTestingGuidePage() {
  return <ToolGuidePage toolKey="ap_testing" />
}
