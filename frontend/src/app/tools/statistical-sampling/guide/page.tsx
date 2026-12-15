import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Statistical Sampling — Reference guide',
  description: 'What Statistical Sampling does, why it matters, and how to read its results.',
}

export default function StatisticalSamplingGuidePage() {
  return <ToolGuidePage toolKey="statistical_sampling" />
}
