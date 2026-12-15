import type { Metadata } from 'next'
import { PolicyDocument } from '@/components/marketing/legal'
import { SECURITY_POLICY_MD } from '@/content/policies.generated'

/**
 * Security Policy — Sprint 862. Rendered from docs/04-compliance/ via
 * scripts/sync_policy_docs.py; edit the markdown, not this page.
 * Sprint 954: shown in the shared legal layout (components/marketing/legal).
 */
export const metadata: Metadata = {
  title: 'Security Policy — Paciolus',
  description: 'What is in place to protect your data, stated so you can rely on every sentence: certifications we do not hold, controls, backups and incident handling.',
}

export default function Page() {
  return (
    <main id="main-content" className="ps-legal">
      <PolicyDocument href="/security" markdown={SECURITY_POLICY_MD} />
    </main>
  )
}
