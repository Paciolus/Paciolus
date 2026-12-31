import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Revenue Testing — reviewed against `backend/services/audit/revenue_testing/analysis.py` and METHODOLOGY_SOURCES. */
export const REVENUE_TESTING_GUIDE: ToolGuide = {
  toolKey: 'revenue_testing',
  steps: {
    load: 'Drop in your revenue ledger extract. Add contract columns if you have them. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('revenue_testing')} tests run over every entry. The contract tests need contract columns.`,
    interpret: 'Read the risk tier, then the flagged entries. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload the revenue entries from the general ledger. Paciolus runs up to ${testCountFor('revenue_testing')} tests over every entry and flags patterns often associated with error or with improper revenue recognition: large manual entries, revenue bunched at period end, entries with the wrong sign, duplicates, and digit patterns that depart from Benford's Law.`,
    'If your file carries contract data (contract ID, performance obligation, recognition method and similar), further tests check that data for gaps and inconsistencies. You get a composite score with a risk tier, the flagged entries with the test that flagged each one, and a testing memo you can file.',
  ],
  whyItMatters: {
    intro: 'Revenue is where the auditing standards presume a risk of fraud. Revenue recorded too early, revenue that does not exist, and manual entries that bypass the billing system are the patterns the standards point to. This tool helps you respond to that presumed risk. It does not test compliance with the revenue standards by itself.',
    standards: [
      { code: 'ISA 240', why: 'Presumes a risk of fraud in revenue recognition, which the auditor may rebut only with reason. Testing the revenue ledger is one response to that risk.' },
      { code: 'AS 2401', why: 'The PCAOB equivalent: the auditor should ordinarily presume a fraud risk relating to revenue recognition.' },
      { code: 'ASC 606', why: 'Recognises revenue when (or as) a performance obligation is satisfied. The contract-aware tests look at the data behind that: obligations, satisfaction dates, modifications and allocation.' },
      { code: 'IFRS 15', why: 'The IFRS counterpart of ASC 606, built on the same five-step model. The contract-aware tests apply to either framework.' },
    ],
  },
  whatYouNeed: {
    required: ['Date', 'Amount, or Debit and Credit (read as credit less debit)', 'Account name or account number'],
    optional: [
      { column: 'Entry type (manual / system)', usedFor: 'large manual entries rated by source; without it, large entries are flagged as source unknown' },
      { column: 'Description', usedFor: 'better recognition of returns, refunds and other contra-revenue entries' },
      { column: 'Contract ID and performance obligation ID', usedFor: 'missing obligation linkage, contract data completeness' },
      { column: 'Obligation satisfaction date', usedFor: 'revenue recorded before the obligation was satisfied' },
      { column: 'Contract modification', usedFor: 'modification treatment mismatch' },
      { column: 'Allocation basis', usedFor: 'allocation inconsistency' },
      { column: 'Recognition method', usedFor: 'exempts over-time revenue from the satisfaction-date test' },
    ],
    notes: [
      'You can enter the period start and end under Run details. Otherwise the period is read from the file: it starts on the first day of the month of the earliest entry and ends on the last day of the month of the latest entry. The year-end and cut-off tests measure from those dates.',
      'The trend test (RT-07) compares with a prior-period revenue total you enter under Run details. Without one, RT-07 shows as skipped.',
      'Benford\'s Law needs at least 50 amounts spanning two orders of magnitude. That minimum is a Paciolus convention, and results on small files are less reliable.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'Tool framing: presumed fraud risk in revenue recognition': 'Why the tool exists: the standards presume a fraud risk in revenue, and these tests help you respond to it.',
    'RT-01 Large Manual Revenue Entries': 'Large revenue entries that were keyed in by hand rather than posted by the billing system.',
    'RT-02 Year-End Revenue Concentration': 'Whether an unusually large share of the period\'s revenue falls in its last week.',
    'RT-03 Round Amount Revenue Entries': 'Revenue entries of $10,000 or more that are exact multiples of $100,000, $50,000, $25,000 or $10,000, which are often estimates.',
    'RT-04 Revenue Sign Anomalies': 'Entries with the opposite sign to normal revenue that are not labelled as returns, refunds, discounts or similar.',
    'RT-05 Unclassified Revenue Entries': 'Entries with no account name and no account number.',
    'RT-06 Revenue Z-Score Outliers': 'Entries far larger or smaller than the typical entry in the file.',
    'RT-07 Revenue Trend Variance': 'A large change in total revenue against the prior period, when a prior-period total is supplied.',
    'RT-08 Revenue Concentration Risk': 'One account carrying more than half of all revenue.',
    'RT-09 Cut-Off Risk (period end)': 'Entries in the last few days of the period, where revenue can be recorded too early.',
    'RT-09b Prior-Period Timing (period start)': 'Entries in the first few days of the period, which may be last period\'s revenue booked late.',
    'RT-10 Benford\'s Law (first digit)': 'Whether the leading digits of the amounts follow the pattern expected of naturally occurring numbers.',
    'RT-11 Duplicate Revenue Entries': 'Entries with the same amount, date and account as another entry.',
    'RT-12 Contra-Revenue Anomalies': 'Returns, allowances and discounts that are a large share of gross revenue.',
    'RT-13 Recognition Before Obligation Satisfaction (contract-aware)': 'Revenue recorded before the date the client\'s data says the performance obligation was satisfied.',
    'RT-14 Missing Obligation Linkage (contract-aware)': 'Entries with a contract ID but no performance obligation, or the other way round.',
    'RT-15 Modification Treatment Mismatch (contract-aware)': 'Contracts whose entries record modifications in more than one way.',
    'RT-16 Allocation Inconsistency (contract-aware)': 'Contracts whose entries use more than one basis for allocating the price, or record it only on some entries.',
    'RT-17 Contract Data Completeness': 'Entries whose contract data is incomplete, such as a contract with no obligation, or point-in-time revenue with no satisfaction date.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Any high-severity entry lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags, starting with cut-off and large manual entries. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test that ran contributes its flag rate, weighted by severity (high 3, medium 2, low 1), and the result is a score from 0 to 100. Entries flagged by three or more tests push it up. High-severity entries set a minimum: any one gives at least 11; at least 1% of entries (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. When a minimum applies, the score card says so under "Why this score". The score places the file in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same entries or accounts.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'Contract data',
        body: 'When the file has any of the six contract columns, a badge above the results says how much contract data was found. With none, the four contract-aware tests (RT-13 to RT-16) show as skipped. Each contract test also skips when its own columns are missing.',
        bands: [
          { range: 'all 6 columns', label: 'Full Contract Data', meaning: 'Every contract-aware test can run at full confidence.', tone: 'low' },
          { range: 'contract ID + 1 more', label: 'Partial Contract Data', meaning: 'Tests whose columns are present run, with reduced confidence.', tone: 'neutral' },
          { range: 'any 1 column', label: 'Minimal Contract Data', meaning: 'Tests whose columns are present run, with confidence reduced further.', tone: 'raised' },
        ],
        footnote: 'The levels and confidence reductions are Paciolus conventions. A contract flag points at missing or inconsistent data, not at non-compliance with ASC 606 or IFRS 15.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged entry is high, medium or low. Severity usually rises with the amount or the share of revenue, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'A retailer\'s holiday season, or annual renewals invoiced in the last week of the year, put a large share of revenue at period end for ordinary reasons. What matters is whether each flag can be explained from your understanding of the entity and its controls.',
    },
  },
  nextSteps: [
    { title: 'Large manual entries', body: 'The auditor may consider obtaining preparer identification and approval documentation for each large manual revenue entry, and checking whether it was reviewed by a supervisor and supported by a contract or binding commitment.' },
    { title: 'Cut-off', body: 'The auditor may consider inspecting the contract or delivery documentation for each flagged entry and establishing whether the performance obligation was satisfied before the period end. Where that evidence is missing, it may also consider whether the entry belongs in the next period.' },
    { title: 'Sign anomalies', body: 'The auditor may consider investigating debit entries in revenue accounts, establishing whether each is a legitimate return, allowance or contra-revenue entry or a misposting, and obtaining supporting documentation for each.' },
    { title: 'Recognition before satisfaction', body: 'The auditor may consider obtaining contract documentation for each flagged entry, identifying the performance obligations it relates to, and establishing the satisfaction date.' },
  ],
  limits: [
    'It does not conclude that fraud or error occurred.',
    'It does not test compliance with ASC 606 or IFRS 15. The contract tests look for missing or inconsistent contract data.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It tests the file you upload. Completeness of the extract is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
