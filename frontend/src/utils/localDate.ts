/**
 * The calendar date where the user is, as `YYYY-MM-DD`.
 *
 * `toISOString()` gives the UTC date, which is already tomorrow in the evening in US time zones.
 */
export function localIsoDate(date: Date = new Date()): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}
