import type { Metadata } from 'next'
import { PolicyDocument } from '@/components/marketing/legal'
import { DATA_HANDLING_ARCHITECTURE_MD } from '@/content/policies.generated'

/**
 * Data Handling Architecture — Sprint 862. Rendered from docs/04-compliance/ via
 * scripts/sync_policy_docs.py; edit the markdown, not this page.
 * Sprint 954: shown in the shared legal layout (components/marketing/legal).
 */
export const metadata: Metadata = {
  title: 'Data Handling Architecture — Paciolus',
  description: 'What happens to a file you upload, every table that stores your data, how long it is kept, and what deletion removes.',
}

export default function Page() {
  return (
    <main id="main-content" className="ps-legal">
      <PolicyDocument href="/data-handling" markdown={DATA_HANDLING_ARCHITECTURE_MD} briefHeading="In one sentence" />
    </main>
  )
}
