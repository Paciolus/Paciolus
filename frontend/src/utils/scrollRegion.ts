/**
 * Props for a container that scrolls sideways (a wide table on a phone).
 *
 * WCAG 2.1.1 / axe `scrollable-region-focusable`: keyboard users must be able
 * to reach and scroll it, so it takes focus (tabIndex 0) and is named as a
 * region. jsx-a11y's `no-noninteractive-tabindex` cannot tell a scroll
 * container from static content, which is why these props come from this one
 * documented helper rather than being written inline (Sprint 955).
 */
export function scrollRegion(label: string) {
  return { tabIndex: 0, role: 'region', 'aria-label': label } as const
}
