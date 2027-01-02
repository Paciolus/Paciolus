import { batteryFor } from '@/content/tool-ledger'

/**
 * Names the checks an engine left out of its results because the upload lacked
 * the input they need (order 23). Payroll omits such checks rather than
 * returning a skipped result; this compares the returned keys with the
 * registry's declared battery so the page identifies them.
 */
export function OmittedChecksNotice({ toolId, results }: { toolId: string; results: readonly { test_key: string }[] }) {
  const returned = new Set(results.map(r => r.test_key))
  const omitted = batteryFor(toolId).filter(t => t.whenUnavailable === 'omitted' && !returned.has(t.key))
  if (omitted.length === 0) return null
  return (
    <div className="ledger-panel rounded-xs p-4" data-testid="omitted-checks-notice">
      <p className="font-sans text-xs text-content-secondary">
        <span className="font-medium">
          {omitted.length} {omitted.length === 1 ? 'check' : 'checks'} not run
        </span>{' '}
        &mdash; the file has no column they need:
      </p>
      <ul className="mt-1 font-sans text-xs text-content-secondary space-y-0.5">
        {omitted.map(t => (
          <li key={t.key}>
            {t.name} (needs a {t.requires})
          </li>
        ))}
      </ul>
    </div>
  )
}
