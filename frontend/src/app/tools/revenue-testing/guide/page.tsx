import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Revenue Testing — Reference guide',
  description: 'What Revenue Testing does, why it matters, and how to read its results.',
}

export default function RevenueTestingGuidePage() {
  return <ToolGuidePage toolKey="revenue_testing" />
}
