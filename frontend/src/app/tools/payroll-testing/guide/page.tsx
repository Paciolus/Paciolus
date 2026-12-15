import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Payroll Testing — Reference guide',
  description: 'What Payroll Testing does, why it matters, and how to read its results.',
}

export default function PayrollTestingGuidePage() {
  return <ToolGuidePage toolKey="payroll_testing" />
}
