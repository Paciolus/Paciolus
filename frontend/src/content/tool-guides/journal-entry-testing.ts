import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Journal Entry Testing — reviewed against `backend/services/audit/je_testing/analysis.py` and METHODOLOGY_SOURCES. */
export const JOURNAL_ENTRY_TESTING_GUIDE: ToolGuide = {
  toolKey: 'journal_entry_testing',
  steps: {
    load: 'Drop in your general-ledger export. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('journal_entry_testing')} tests run over every line of the file. A test that lacks a column it needs, or its minimum population, is shown as not run and is not counted.`,
    interpret: 'Read the risk tier, then the flagged entries. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload a general-ledger extract. Paciolus runs ${testCountFor('journal_entry_testing')} tests over every line and flags entries that show patterns often associated with error or with management override of controls: postings at unusual times, amounts that look estimated, entries that do not balance, and digit patterns that depart from Benford's Law.`,
    'You get a composite score with a risk tier, the flagged entries with the test that flagged each one, a testing memo you can file, and an optional stratified sample of entries to vouch.',
  ],
  whyItMatters: {
    intro: 'Management override of controls is a risk in every entity, and journal entries are one of the main ways it happens. The auditing standards respond to that risk by asking the auditor to test journal entries.',
    standards: [
      { code: 'ISA 240', why: 'Requires the auditor to design and perform procedures to test the appropriateness of journal entries recorded in the general ledger, as a response to the risk of management override.' },
      { code: 'AS 2401', why: 'The PCAOB equivalent: directs the auditor to examine journal entries and other adjustments for evidence of possible material misstatement due to fraud, and describes characteristics of entries that warrant attention.' },
      { code: 'Nigrini 2012', why: 'The source of the conformity bands used in the Benford test. It is a book on the method, not an auditing standard.' },
    ],
  },
  whatYouNeed: {
    required: ['Posting date (or entry date)', 'Account', 'Amount — or separate debit and credit columns'],
    optional: [
      { column: 'Entry ID', usedFor: 'unbalanced-entry grouping, numbering gaps, unusual account combinations' },
      { column: 'Posted by', usedFor: 'single-user high volume' },
      { column: 'Description', usedFor: 'suspicious keywords, description length' },
      { column: 'Posting time', usedFor: 'after-hours postings' },
      { column: 'Entry date beside posting date', usedFor: 'backdated entries' },
    ],
    notes: [
      'Benford\'s Law needs at least 300 eligible amounts. That minimum is a Paciolus convention, not a requirement of the standards.',
      'Unusual account combinations needs at least 300 journal entries with an entry ID. In a smaller ledger almost every pairing is rare, so the test is not run. That minimum is a Paciolus convention.',
      'Holiday postings use US federal holidays. Before you upload, you can exclude holidays the client works and add its own closure days.',
      'With separate debit and credit columns, a negative credit is read as a reversal. If every credit in the file is zero or negative and no debit is negative, the minus sign is taken as the file\'s way of writing credits: -500.00 is read as a credit of 500.00, and the data quality notes say so.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'T1 Unbalanced Entries': 'Entries whose debits and credits do not agree.',
    'T2 Missing Fields': 'Lines with no account, no date, or a zero amount.',
    'T3 Duplicate Entries': 'Lines that repeat another line exactly — same date, account, amounts and description.',
    'T4 Round Dollar Amounts': 'Large amounts that are exact multiples of $10,000, $50,000 or $100,000, which are often estimates.',
    'T5 Unusual Amounts': 'Amounts far above what the same account normally carries.',
    'T6 Benford\'s Law': 'Whether the leading digits of the amounts follow the pattern expected of naturally occurring numbers.',
    'T7 Weekend Postings': 'Lines dated on a Saturday or Sunday.',
    'T8 Month-End Clustering (volume ratio)': 'Months where the last three days carry far more activity than the rest of the month.',
    'T8 Month-End Clustering (comparison with the client\'s own months)': 'Months whose month-end rush is unusual even for this client, so a business that always closes heavily is not flagged every month.',
    'T9 Single-User High Volume': 'One person posting more than a quarter of all lines.',
    'T10 After-Hours Postings': 'Lines posted before 6 am or from 6 pm, when the file has real posting times.',
    'T11 Sequential Numbering Gaps': 'Missing numbers in the entry-ID sequence.',
    'T12 Backdated Entries': 'Lines whose posting date is 30 days or more away from the entry date.',
    'T13 Suspicious Keywords': 'Descriptions that match a fixed list of keywords associated with management override and unusual entries.',
    'T14 Reciprocal Entries': 'A debit and a credit of the same amount posted in separate entries within a week, which can indicate round-tripping.',
    'T15 Just-Below-Threshold': 'Amounts just under a common approval limit, and same-day pieces that together pass one.',
    'T16 Account Frequency Anomaly': 'Months in which an account is used far more often than usual.',
    'T17 Description Length Anomaly': 'Blank descriptions, or descriptions much shorter than the account usually gets.',
    'T18 Unusual Account Combinations': 'Debit-and-credit account pairings that appear only once or twice in the file.',
    'T19 Holiday Postings': 'Lines dated on a US federal holiday.',
    'Stratified sample selection': 'An optional random sample of entries, stratified by account, amount, period or user, with the seed shown in full. The same file, settings and seed select the same entries, so it can be re-performed.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Any unbalanced entry lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags. Each one says what it looked for and what you may consider doing next.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test\'s flag rate is weighted by severity (high 3, medium 2, low 1) and combined into a score from 0 to 100. Entries flagged by three or more tests push it up, and a few serious items cannot be averaged away in a large file. The score places the file in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same entries or accounts.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'The Benford result',
        body: 'Benford\'s test reports the mean absolute deviation (MAD) between the leading digits in the file and the expected pattern. The bands are Nigrini\'s:',
        bands: [
          { range: 'below 0.006', label: 'Close conformity', meaning: 'No digit flags.', tone: 'low' },
          { range: '0.006 – 0.012', label: 'Acceptable conformity', meaning: 'No digit flags.', tone: 'neutral' },
          { range: '0.012 – 0.015', label: 'Marginally acceptable', meaning: 'Lines in up to three over-represented digits are flagged.', tone: 'raised' },
          { range: '0.015 and above', label: 'Nonconformity', meaning: 'Lines in up to three over-represented digits are flagged.', tone: 'high' },
        ],
      },
      {
        heading: 'Severity',
        body: 'Each flagged line is high, medium or low. Severity usually rises with the amount, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'Weekend postings by an automated batch job, or round-dollar accruals booked by policy, are expected. What matters is whether each flag can be explained from your understanding of the entity and its controls.',
    },
  },
  nextSteps: [
    { title: 'Weekend and after-hours postings', body: 'The auditor may consider checking whether the entries were authorized and have a valid business reason, reviewing system access logs if available, and separating automated batch postings from manual ones.' },
    { title: 'Benford\'s Law', body: 'The auditor may consider evaluating the most deviated digits for patterns of manual entry or estimation, and selecting entries that start with those digits for comparison to source documents.' },
    { title: 'Unusual amounts', body: 'The auditor may consider obtaining supporting documentation for statistically unusual amounts and checking whether they reflect invoiced or contracted values rather than estimates.' },
    { title: 'Choosing entries to vouch', body: 'The stratified sample panel under the results selects entries by account, amount, period or user and shows the seed. Enter that seed with the same file and settings to repeat the selection.' },
  ],
  limits: [
    'It does not conclude that fraud or error occurred.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It does not replace your selection of entries for testing, or the evidence you obtain for them.',
    'It tests the file you upload. Completeness of the extract is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
