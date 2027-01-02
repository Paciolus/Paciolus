/**
 * The short video walkthrough of each tool, opened from the play button in the tool's header.
 *
 * Each video is the real app on made-up data, with its captions drawn into the picture. `steps`
 * repeats those captions as text, for people who cannot see or play the video.
 *
 * The files are cached for a year (`next.config.js`): a new render needs a new version in `VERSION`.
 */

export interface ToolWalkthrough {
  /** Path without extension; the video is `.mp4`, its still `.webp`. */
  file: string
  seconds: number
  steps: readonly string[]
}

const VERSION = 'v1'
const walkthrough = (slug: string, steps: readonly string[], seconds = 16): ToolWalkthrough => ({
  file: `/marketing/video/${slug}-${VERSION}`,
  seconds,
  steps,
})

/** Keyed by `TOOL_LEDGER` id. */
export const TOOL_WALKTHROUGHS: Readonly<Record<string, ToolWalkthrough>> = {
  trial_balance: walkthrough('trial-balance', [
    'Upload any trial balance, in Excel or CSV.',
    'It is checked and balanced, and accounts are flagged. Every flag says why.',
    'Lead sheets and financial statements are built from it.',
    'Export a memo. The conclusions stay yours.',
  ], 45),
  multi_period: walkthrough('multi-period', [
    'Drop in two trial balances. Add a budget if you have one.',
    'Every account is compared, and every movement is rated.',
    'A suspense account that jumped is easy to spot.',
  ]),
  statistical_sampling: walkthrough('statistical-sampling', [
    'Upload the population and set your tolerable misstatement.',
    'Sample size, interval and high-value items, worked out for you.',
    'Then the exact items to pull.',
  ]),
  journal_entry_testing: walkthrough('journal-entry-testing', [
    'Upload the general ledger. Up to 19 tests run on it.',
    'First digits are compared with Benford’s Law.',
    'An entry posted on Independence Day is flagged, with the reason.',
  ]),
  ap_testing: walkthrough('ap-testing', [
    'Upload the payment register. Up to 14 tests run on it.',
    '14 tests across 437 payments.',
    'One invoice that appears to have been paid twice.',
  ]),
  payroll_testing: walkthrough('payroll-testing', [
    'Upload the payroll register. Up to 13 tests run on it.',
    'A payment dated 32 days after the employee left.',
    'Two employees sharing one bank account.',
  ]),
  revenue_testing: walkthrough('revenue-testing', [
    'Upload the revenue ledger, with contract columns if you have them.',
    'Two identical entries on the same day.',
    'A large manual entry on the last day of the year.',
  ]),
  ar_aging: walkthrough('ar-aging', [
    'Upload the trial balance and the receivables sub-ledger.',
    'Past-due balances, with how late each one is.',
    'And a customer who is over their credit limit.',
  ]),
  fixed_asset_testing: walkthrough('fixed-assets', [
    'Upload the fixed asset register. Up to 11 tests run on it.',
    'A vehicle depreciated past what it cost.',
    'Two identical assets that may be the same one.',
  ]),
  inventory_testing: walkthrough('inventory-testing', [
    'Upload the inventory listing. Up to 10 tests run on it.',
    'Quantity times cost doesn’t match the recorded value.',
    'Two items that cost more than they sell for.',
  ]),
  bank_reconciliation: walkthrough('bank-rec', [
    'Upload the bank statement and the cash ledger.',
    'Matching items pair up. What’s left is listed.',
    'The bridge explains the difference, line by line.',
  ]),
  three_way_match: walkthrough('three-way-match', [
    'Upload purchase orders, invoices and receipts.',
    'Most documents match. The ones that don’t stand out.',
    'Invoiced for more than was ordered, with the difference worked out.',
  ]),
  intercompany_elimination: walkthrough('intercompany', [
    'Upload one file covering every entity.',
    'Balances that agree become proposed elimination entries.',
    'A $7,500 difference between two entities is flagged.',
  ]),
  sod_checker: walkthrough('sod', [
    'Upload users with their roles, and roles with their permissions.',
    'Every user is checked against 11 conflict rules.',
    'One person can enter an invoice and release its payment.',
  ]),
  w2_reconciliation: walkthrough('w2-reconciliation', [
    'Upload payroll, the draft W-2s and the quarterly 941 figures.',
    'A draft W-2 that doesn’t match, box by box.',
    'The quarterly 941 totals are checked too.',
  ]),
  form_1099: walkthrough('form-1099', [
    'Upload the vendor list and the year’s payments.',
    'Filing candidates, measured against the year’s thresholds.',
    'A missing tax ID is flagged before you file.',
  ]),
  book_to_tax: walkthrough('book-to-tax', [
    'Enter book income and pick the standard adjustments.',
    'A draft Schedule M-1, line by line.',
    'With a draft tax provision alongside.',
  ]),
  cash_flow_projector: walkthrough('cash-flow-projector', [
    'Enter opening cash, receivables, payables and regular payments.',
    'Three scenarios from the same figures.',
    'Under stress, this company runs out of cash.',
  ]),
}
