import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Three-Way Match — Reference guide',
  description: 'What Three-Way Match does, why it matters, and how to read its results.',
}

export default function ThreeWayMatchGuidePage() {
  return <ToolGuidePage toolKey="three_way_match" />
}
