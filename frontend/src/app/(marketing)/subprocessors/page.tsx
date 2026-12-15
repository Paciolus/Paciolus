import type { Metadata } from 'next'
import { PolicyDocument } from '@/components/marketing/legal'
import { SUBPROCESSOR_LIST_MD } from '@/content/policies.generated'

/**
 * Subprocessor List — Sprint 862. Rendered from docs/04-compliance/ via
 * scripts/sync_policy_docs.py; edit the markdown, not this page.
 * Sprint 954: shown in the shared legal layout (components/marketing/legal).
 */
export const metadata: Metadata = {
  title: 'Subprocessor List — Paciolus',
  description: 'The third parties that process data for Paciolus, what each one processes, and where.',
}

export default function Page() {
  return (
    <main id="main-content" className="ps-legal">
      <PolicyDocument href="/subprocessors" markdown={SUBPROCESSOR_LIST_MD} />
    </main>
  )
}
