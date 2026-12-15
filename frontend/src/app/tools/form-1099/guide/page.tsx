import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: '1099 Vendor Threshold Review — Reference guide',
  description: 'What 1099 Vendor Threshold Review does, why it matters, and how to read its results.',
}

export default function Form1099VendorThresholdReviewGuidePage() {
  return <ToolGuidePage toolKey="form_1099" />
}
