import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Fixed Assets — Reference guide',
  description: 'What Fixed Assets does, why it matters, and how to read its results.',
}

export default function FixedAssetsGuidePage() {
  return <ToolGuidePage toolKey="fixed_asset_testing" />
}
