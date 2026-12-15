import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Segregation of Duties — Reference guide',
  description: 'What Segregation of Duties does, why it matters, and how to read its results.',
}

export default function SegregationOfDutiesGuidePage() {
  return <ToolGuidePage toolKey="sod_checker" />
}
