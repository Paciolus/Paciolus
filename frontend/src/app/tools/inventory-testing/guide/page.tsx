import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Inventory Testing — Reference guide',
  description: 'What Inventory Testing does, why it matters, and how to read its results.',
}

export default function InventoryTestingGuidePage() {
  return <ToolGuidePage toolKey="inventory_testing" />
}
