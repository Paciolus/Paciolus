import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Intercompany Elimination — Reference guide',
  description: 'What Intercompany Elimination does, why it matters, and how to read its results.',
}

export default function IntercompanyEliminationGuidePage() {
  return <ToolGuidePage toolKey="intercompany_elimination" />
}
