/**
 * 1099 tax-year support messages — Sprint 912 (launch review AE-2 fallback).
 *
 * The 1099 review runs only the tax years the backend lists at
 * `/audit/form-1099/supported-years` (2025 until a practitioner confirms the
 * 2026 $2,000 thresholds). The page reads that list and says so before upload,
 * rather than letting the user find out from an error.
 */

export function unsupported1099TaxYearMessage(taxYear: number, supportedYears: number[]): string {
  const years =
    supportedYears.length === 0
      ? 'no tax year yet'
      : `tax year${supportedYears.length === 1 ? '' : 's'} ${supportedYears.join(', ')}`
  return (
    `Tax year ${taxYear} cannot be reviewed in the app yet. Paciolus runs the 1099 reporting thresholds ` +
    `for ${years} only; a ${taxYear} review opens once that year's figures are confirmed by a practitioner.`
  )
}
