import { INTERBANK_TRANSFER } from '../engine-wording.generated'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import { riskTierBands } from './riskTierBands'
import type { ToolGuide } from './types'

/** Bank Reconciliation — reviewed against `backend/bank_reconciliation.py`, the tool page and METHODOLOGY_SOURCES. */
export const BANK_REC_GUIDE: ToolGuide = {
  toolKey: 'bank_reconciliation',
  steps: {
    load: 'Drop in the bank statement and the general-ledger cash detail. Enter materiality if you have it.',
    generate: 'Bank and ledger items are matched, then the reconciliation tests run over what is left open.',
    interpret: 'Read the reconciling difference and the diagnostic tier, then the open items and their age.',
  },
  whatItDoes: [
    'You upload the bank statement transactions and the cash-account detail from the general ledger. Paciolus pairs each bank item with a ledger item of the same amount on the same date, largest amounts first. It then tries to match what is left as splits: one bank item against two to four ledger items.',
    'Whatever stays unmatched becomes a bank-only item (for example a bank charge not yet recorded) or a ledger-only item (an outstanding check or a deposit in transit). You see a reconciliation from the bank total to the ledger total, the reconciliation tests, the aging of open items and a 0–100 diagnostic score.',
  ],
  whyItMatters: {
    intro: 'Cash moves through every part of the business. Comparing the entity\'s own bank and ledger records shows whether they agree, and which items explain any difference.',
    standards: [
      { code: 'ISA 500', why: 'Deals with what makes audit evidence sufficient and appropriate. An auditor may use a bank reconciliation in obtaining evidence about cash; what the result supports is the auditor\'s decision.' },
      { code: 'ISA 505', why: 'Covers confirming balances directly with the bank. That is a separate procedure, which this tool does not perform.' },
      { code: 'AS 2310', why: 'The PCAOB standard on confirmation, with the same place in audits of issuers. It too is a separate procedure from this reconciliation.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Bank statement: a date for each transaction, and one Amount column or two (Debit and Credit, or Withdrawals and Deposits)',
      'Ledger cash detail: a date for each entry, and one Amount column or two (Debit and Credit, or Payments and Receipts)',
    ],
    optional: [
      { column: 'Description', usedFor: 'returned-item (NSF) detection and suggested journal entries' },
      { column: 'Reference', usedFor: 'suggested journal entries matched on the reference' },
      { column: 'Materiality and performance materiality (run settings)', usedFor: 'your own figures for the reconciling-difference and high-value tests, instead of the $50,000 default' },
    ],
    notes: [
      'Two amount columns are read as one amount with money in positive and money out negative. On the bank statement a Debit is money out; in the ledger a Debit is money in. If the money-out column holds only negative amounts and the money-in column has none, the amounts are read as money out, and the results say so. If you use one Amount column, use the same signs in both files.',
      'A match needs the same date on both sides and amounts within $0.01. These are Paciolus conventions, so an item that cleared the bank a day after it was recorded stays open.',
      'Ages of open items are measured to the latest date in the bank statement.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'One-to-one matching': 'Each bank item is paired with one ledger item of the same amount and the same date, largest amounts first.',
    'Split matching (one bank item to several ledger items)': 'An unmatched bank item is matched to two to four ledger items that add up to it, such as one deposit covering several receipts.',
    'Reconciling difference': 'The total of the bank items minus the total of the ledger items.',
    'Stale deposits in transit': 'Deposits recorded in the books but not yet on the bank statement, dated more than 10 days before the latest statement date.',
    'Stale outstanding checks': 'Payments recorded in the books but not yet cleared at the bank, dated more than 90 days before the latest statement date.',
    'NSF / returned items': 'Items whose description points to a returned or dishonoured payment, such as "NSF", "returned" or "chargeback".',
    'Same-day transfer pairs': `A debit and a credit on the same day, each ${INTERBANK_TRANSFER.scope}. Most are transfers between the entity's own accounts; the pattern is also one used in check kiting.`,
    'High-value transactions': 'Single bank or ledger items at or above materiality.',
    'Suggested journal entries': 'Proposed entries for bank-only items such as bank fees, interest and returned items, for you to review — never posted for you.',
    'Diagnostic score': 'One 0–100 score that adds points for each kind of exception found.',
  },
  reading: {
    quick: [
      'Start with the difference between the bank and ledger totals. A difference of zero shows as Fully Reconciled.',
      'Then read the diagnostic tier, the tests that flagged items, and the aging of open items.',
      'An open or flagged item is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The diagnostic score',
        body: 'Points are added for each kind of exception: a reconciling difference (15, or 25 above performance materiality), a large number of open items, stale deposits or checks, returned items, same-day transfer pairs and high-value items. The total, capped at 100, places the run in one of four tiers:',
        bands: riskTierBands({
          low: 'Few kinds of exception. Review any flagged items.',
          moderate: 'Some exceptions worth a closer look.',
          elevated: 'Several kinds of exception at once.',
          high: 'Many kinds of exception. Plan the follow-up first.',
        }),
        footnote: 'The points and tier boundaries are Paciolus conventions. The score counts kinds of exception; a Low tier does not mean no item was flagged.',
      },
      {
        heading: 'Matched, bank-only and ledger-only items',
        body: 'Matched items agree on both sides. Bank-only items are on the statement but not in the books, such as bank charges, interest, direct credits and returned items. Ledger-only items are in the books but not yet at the bank, such as outstanding checks and deposits in transit. The reconciliation bridge adjusts each side for them. If a split search stopped at its cap of 20 candidates, a notice says so, because a valid split may have been missed.',
      },
    ],
    caution: {
      title: 'An open item is a prompt for follow-up, not a misstatement.',
      body: 'A deposit made on the last day of the month that the bank credits two days later is a normal timing difference. What matters is whether each open item clears after the period end and can be supported.',
    },
  },
  nextSteps: [
    { title: 'Reconciling difference', body: 'The auditor may consider investigating the reconciling difference, establishing whether the variance represents a bank error, a GL recording omission or a timing item not captured in the matching window, and documenting the resolution with supporting evidence.' },
    { title: 'Stale deposits in transit', body: 'The auditor may consider obtaining supporting documentation for outstanding deposits older than 10 days, and checking deposit slips and bank confirmation of receipt.' },
    { title: 'Stale outstanding checks', body: 'The auditor may consider reviewing checks outstanding more than 90 days for stale-dated items, obtaining void confirmations or reissue documentation, and assessing escheatment obligations under applicable unclaimed property laws.' },
    { title: 'Same-day transfer pairs', body: 'The auditor may consider obtaining management\'s explanation and the business purpose of each transfer, and checking whether both sides of the transfer are recorded in the correct period.' },
  ],
  limits: [
    'It is not a bank confirmation. It compares the entity\'s own bank and ledger records; confirming balances directly with the bank is a separate procedure.',
    'It does not post journal entries. Suggested entries are for you to review.',
    'It does not apply state unclaimed-property rules to stale checks.',
    'It does not conclude that a misstatement or fraud occurred.',
    'It reconciles the files you upload. Completeness of the bank statement and ledger detail is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
