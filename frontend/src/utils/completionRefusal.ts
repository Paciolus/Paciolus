/**
 * Why the server would not complete an engagement (`ENGAGEMENT_NOT_READY`).
 *
 * The answer counts what is still open; the words are ours, so no server text reaches the page.
 */
function open(count: unknown, unit: string, lacks: string): string | null {
  if (typeof count !== 'number' || count < 1) return null
  return `${count.toLocaleString('en-US')} ${unit}${count === 1 ? ' has' : 's have'} ${lacks}.`
}

/** The message for an ENGAGEMENT_NOT_READY error detail, or null for any other error. */
export function completionRefusal(detail: unknown): string | null {
  if (!detail || typeof detail !== 'object') return null
  const d = detail as Record<string, unknown>
  if (d.code !== 'ENGAGEMENT_NOT_READY') return null
  return [
    'This engagement cannot be completed yet.',
    open(d.follow_ups, 'follow-up item', 'not been reviewed'),
    open(d.expectations, 'analytical expectation', 'no result'),
    open(d.misstatements, 'uncorrected misstatement', 'no disposition'),
    d.reasons_missing === true
      ? 'Uncorrected misstatements add up to more than overall materiality, and none has a note with your reasons.'
      : null,
  ].filter(Boolean).join(' ')
}
