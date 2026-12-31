import { riskTierBands } from './riskTierBands'
import { batteryFor, testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** AR tests that run from the trial balance alone (registry tests with no `requires`). */
const TB_ONLY_COUNT = batteryFor('ar_aging').filter(t => !t.requires).length

/** AR Aging — reviewed against `backend/services/audit/ar_aging/analysis.py`, `backend/routes/ar_aging.py` and METHODOLOGY_SOURCES. */
export const AR_AGING_GUIDE: ToolGuide = {
  toolKey: 'ar_aging',
  steps: {
    load: 'Drop in your trial balance. Add the AR sub-ledger for the full set of tests. Templates are on the page.',
    generate: `Up to ${testCountFor('ar_aging')} tests run; ${TB_ONLY_COUNT} use the trial balance alone and the rest need the sub-ledger.`,
    interpret: 'Read the risk tier and the mode, then the flagged items. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload a trial balance and, if you have it, the AR sub-ledger (the customer and invoice detail behind the receivable). Paciolus finds the receivable, allowance and revenue accounts, ages the sub-ledger into buckets, and runs up to ${testCountFor('ar_aging')} tests: credit balances, a missing allowance, detail that does not agree to the ledger, concentrations of old or past-due balances, and customers over their credit limit.`,
    'You get a composite score with a risk tier, the flagged items with the test that flagged each one, and a testing memo with an aging schedule. The results support your evaluation of receivables and the credit-loss allowance. They do not decide whether the allowance is sufficient.',
  ],
  whyItMatters: {
    intro: 'Receivables carry two questions for the auditor: does the balance exist, and will it be collected? The allowance for credit losses answers the second, and it is an accounting estimate that management makes. The standards ask the auditor to evaluate that estimate and to obtain evidence for the balance.',
    standards: [
      { code: 'ISA 540', why: 'Sets out how the auditor evaluates accounting estimates. The credit-loss allowance is one, and the aging, past-due and allowance tests give you data for that work.' },
      { code: 'AS 2501', why: 'The PCAOB standard on auditing accounting estimates, which applies to the allowance in the same way.' },
      { code: 'ISA 500', why: 'Requires sufficient appropriate audit evidence. Agreeing the sub-ledger to the ledger balance shows whether the detail you test supports the balance.' },
      { code: 'AS 2310', why: 'The PCAOB standard on confirmation. Confirming receivables with customers is a separate procedure; the concentration results can help you decide which balances to confirm.' },
    ],
  },
  whatYouNeed: {
    required: ['Trial balance: account name or number', 'Trial balance: a balance column, or debit and credit columns'],
    optional: [
      { column: 'AR sub-ledger with an amount and a customer name or ID', usedFor: 'the eight sub-ledger tests: negative invoices, negative aging, reconciliation, aging buckets, past-due share, customer concentration, roll-forward, credit limits' },
      { column: 'Sub-ledger due date', usedFor: 'days past due; without it invoices are aged from the invoice date and not counted as past due' },
      { column: 'Sub-ledger credit limit', usedFor: 'credit limit breaches' },
    ],
    notes: [
      'Receivable, allowance and revenue accounts are found in the trial balance by name, for example "Accounts Receivable", "Allowance for Doubtful Accounts" and "Sales Revenue". An allowance under an unusual name may not be found.',
      'With a sub-ledger, enter an as-of date under Run details (usually the period end). Aging is measured to that date, so the run can be re-performed.',
      'The DSO trend test needs a prior-period DSO, and the roll-forward needs beginning AR and collections for the period. Enter them under Run details; without them the two tests show as skipped.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'Tool framing: allowance as an accounting estimate': 'Why the tool exists: the allowance is management\'s estimate, and these tests give you data to evaluate it.',
    'AR-01 AR Balance Sign Anomalies (trial balance)': 'Receivable accounts in the trial balance with a credit balance.',
    'AR-01b Sub-ledger Negative Invoice': 'Invoices in the sub-ledger with a negative amount, such as credit memos or reversals.',
    'AR-02 Missing Allowance (contra-AR) Account': 'A trial balance with receivables but no account recognised as an allowance for credit losses.',
    'AR-03 Negative Aging': 'Sub-ledger items with negative age and no due date, which points to a date error.',
    'AR-04 Unreconciled AR Detail': 'A sub-ledger total that does not agree with the receivable balance in the trial balance.',
    'AR-05 Aging Bucket Concentration': 'One aging bucket holding most of the receivable balance.',
    'AR-06 Past-Due Concentration': 'Balances more than 30 days past due making up a large share of receivables.',
    'AR-07 Allowance Adequacy Ratio': 'An allowance that is very small or very large compared with gross receivables.',
    'AR-08 Customer Concentration': 'One customer owing a large share of the total.',
    'AR-09 DSO Trend Variance': 'A large change in days sales outstanding against the prior period, when the prior figure is supplied.',
    'AR-10 Roll-Forward Reconciliation': 'Whether beginning receivables plus revenue less collections arrives at ending receivables, when those figures are supplied.',
    'AR-11 Credit Limit Breaches': 'Customers whose balance is above their credit limit.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Items flagged by two or more tests push it up, and any high-severity item lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      `Start with the risk tier and the mode. A trial-balance-only run covers ${TB_ONLY_COUNT} tests; the full run covers up to ${testCountFor('ar_aging')}.`,
      'Then open the tests with the most high-severity flags, starting with reconciliation and past-due concentration. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Whether the allowance is sufficient is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test that ran contributes its flag rate, weighted by severity (high 3, medium 2, low 1), and the result is a score from 0 to 100. Items flagged by two or more tests push it up. Whole-balance tests (reconciliation, allowance ratio, DSO, roll-forward) count as fully flagged or not at all, so one of them can move the score a long way. High-severity items set a minimum: any one gives at least 11; at least 1% of items (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. The score places the run in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same customers or balances.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'Trial balance only, or full',
        body: 'The score card shows the mode. With the trial balance alone, only AR-01, AR-02, AR-07 and AR-09 can run, and a note says how many tests were skipped. With a sub-ledger, items are aged into five buckets: Current (0–30 days), 31–60, 61–90, 91–120 and over 120. The bucket boundaries are Paciolus conventions. An aging bucket column can say, for example, 31-60, 31 to 60 days or Over 120. An item whose age cannot be read is listed as Not aged, so the schedule still adds up to the sub-ledger, and it is not counted as past due. The aging schedule is on screen, in the testing memo and in the CSV.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged item is high, medium or low. Severity rises with the amount or the share of receivables, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'A customer who paid in advance shows a credit balance, and a large customer on agreed 90-day terms makes the past-due share look high. What matters is whether each flag can be explained from your understanding of the entity and its credit terms.',
    },
  },
  nextSteps: [
    { title: 'Past-due balances', body: 'The auditor may consider reviewing past-due accounts for collection activity and assessing recoverability, and evaluating whether the allowance for doubtful accounts calls for adjustment.' },
    { title: 'Allowance ratio', body: 'The auditor may consider performing an independent estimate of the allowance using historical loss rates.' },
    { title: 'Missing allowance account', body: 'The auditor may consider determining how expected credit losses are measured and recognized under IFRS 9 / ASC 326, and where they are recorded if no allowance account is present.' },
    { title: 'Customer concentration', body: 'The auditor may consider evaluating credit risk concentration and expanding confirmation procedures.' },
  ],
  limits: [
    'It does not decide whether the allowance is sufficient. That is your evaluation of management\'s estimate.',
    'It does not confirm balances with customers.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It tests the files you upload. Completeness of the trial balance and sub-ledger is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
