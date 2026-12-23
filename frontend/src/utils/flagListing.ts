/**
 * Capped flag lists say how many they show of how many were flagged (Sprint 1015,
 * pre-launch order 21, item 10A / decision 5).
 *
 * The round-amount tests count every round amount but list only the most severe
 * (50 by default; a firm can change the cap). A test whose list was cut carries a
 * `listing`; this builds the one wording the screen uses. The memo and the CSV build
 * the same text in `backend/shared/flag_listing.py` (`shown_text`); a backend test
 * pins the two to the same words.
 */

import type { FlagListing } from '@/types/testingShared'

export type { FlagListing }

const COUNT = new Intl.NumberFormat('en-US')

/** The listing of a test whose list was cut, or null. */
export function cutListing(result: { listing?: FlagListing | null }): FlagListing | null {
  const listing = result.listing
  if (!listing || listing.flagged <= listing.shown) return null
  return listing
}

/** "50 of 812 shown" */
export function listingShownText(listing: FlagListing): string {
  return `${COUNT.format(listing.shown)} of ${COUNT.format(listing.flagged)} shown`
}
