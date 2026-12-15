import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Multi-Period Comparison — Reference guide',
  description: 'What Multi-Period Comparison does, why it matters, and how to read its results.',
}

export default function MultiPeriodComparisonGuidePage() {
  return <ToolGuidePage toolKey="multi_period" />
}
