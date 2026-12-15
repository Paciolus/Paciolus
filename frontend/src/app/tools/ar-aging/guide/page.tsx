import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'AR Aging — Reference guide',
  description: 'What AR Aging does, why it matters, and how to read its results.',
}

export default function ArAgingGuidePage() {
  return <ToolGuidePage toolKey="ar_aging" />
}
