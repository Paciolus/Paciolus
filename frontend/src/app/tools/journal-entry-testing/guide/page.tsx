import type { Metadata } from 'next'
import { ToolGuidePage } from '@/components/toolGuide'

export const metadata: Metadata = {
  title: 'Journal Entry Testing — Reference guide',
  description: 'What Journal Entry Testing does, why it matters in an audit, and how to read its results.',
}

export default function JournalEntryTestingGuidePage() {
  return <ToolGuidePage toolKey="journal_entry_testing" />
}
