import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Payroll Testing — reviewed against `backend/services/audit/payroll_testing/analysis.py` and METHODOLOGY_SOURCES. */
export const PAYROLL_TESTING_GUIDE: ToolGuide = {
  toolKey: 'payroll_testing',
  steps: {
    load: 'Drop in your payroll register. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('payroll_testing')} tests run over every payroll entry. A test that needs an optional column you did not supply is shown as not run.`,
    interpret: 'Read the risk tier, then the flagged employees. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload a payroll register. Paciolus runs up to ${testCountFor('payroll_testing')} tests over every entry and flags patterns often associated with error or misuse: one employee ID under two names, pay after a termination date, employees who share a bank account or tax ID, net pay that does not follow from gross pay, and signs of a ghost employee.`,
    'You get a composite score with a risk tier, the flagged employees with the test that flagged each one, and a testing memo you can file.',
  ],
  whyItMatters: {
    intro: 'Payroll is often one of the largest costs an entity has, and it can be misused through ghost employees, pay after someone has left, or altered pay. The auditing standards ask the auditor to consider fraud risks, including misappropriation of assets, and to obtain evidence for what was paid.',
    standards: [
      { code: 'ISA 240', why: 'Requires the auditor to identify and respond to risks of material misstatement due to fraud, which include misappropriation of assets. Payments to people who are not genuine employees are one form it can take.' },
      { code: 'AS 2401', why: 'The PCAOB equivalent: the auditor considers fraud risks from both fraudulent financial reporting and misappropriation of assets.' },
      { code: 'ISA 500', why: 'Requires sufficient appropriate audit evidence. The flagged employees show where to look for it: HR records, authorizations and bank details.' },
    ],
  },
  whatYouNeed: {
    required: ['Employee name', 'Pay date', 'Gross pay'],
    optional: [
      { column: 'Employee ID', usedFor: 'one ID under two names, one name under two IDs' },
      { column: 'Department', usedFor: 'unusual pay measured within each department; an employee with no department counts toward ghost-employee indicators' },
      { column: 'Termination date', usedFor: 'pay after termination' },
      { column: 'Check number', usedFor: 'check-number gaps' },
      { column: 'Net pay and deductions', usedFor: 'gross-to-net reconciliation' },
      { column: 'Bank account or address', usedFor: 'shared bank accounts and similar addresses' },
      { column: 'Tax ID', usedFor: 'shared tax IDs' },
    ],
    notes: [
      'Benford\'s Law on gross pay needs at least 500 amounts spanning two orders of magnitude. That minimum is a Paciolus convention.',
      'Unusual pay is measured only in departments with at least 5 pay entries, also a Paciolus convention.',
      'Some thresholds can be changed in this tool\'s saved settings. The results say which settings were applied.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'PR-T1 Duplicate Employee IDs': 'One employee ID that appears with two or more different names.',
    'PR-T2 Missing Critical Fields': 'Entries with no employee name, no pay date, or zero gross pay.',
    'PR-T3 Round Salary Amounts': 'Gross pay of $10,000 or more that is an exact multiple of $100,000, $50,000, $25,000 or $10,000, which can be an estimate or placeholder.',
    'PR-T4 Pay After Termination': 'Payments dated after the employee\'s termination date.',
    'PR-T5 Check Number Gaps': 'Missing numbers in the payroll check sequence.',
    'PR-T6 Unusual Pay Amounts': 'Pay far above or below what others in the same department receive.',
    'PR-T7 Pay Frequency Anomalies': 'Employees paid much more or less often than the usual pay cycle.',
    'PR-T8 Benford\'s Law on Gross Pay': 'Whether the leading digits of gross pay follow the pattern expected of naturally occurring numbers.',
    'PR-T9 Ghost Employee Indicators': 'Employees with signs of not being genuine: no department, a single payment, or pay only at the start or end of the period.',
    'PR-T10 Duplicate Bank Accounts / Addresses': 'Different employees paid into the same bank account, or living at very similar addresses.',
    'PR-T11 Duplicate Tax IDs': 'One tax ID shared by two or more employee names.',
    'PR-T12 Duplicate Employee Names': 'One employee name that appears under two or more employee IDs.',
    'PR-T13 Gross-to-Net Reconciliation': 'Entries where gross pay less deductions does not equal net pay.',
    'Composite score': 'One 0–100 score that summarises the tests, measured against the number of payroll entries. Tests that did not run are left out of the score. Any high-severity entry lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags, starting with the duplicate-identity tests and pay after termination. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. For payroll this changes nothing: a test that did not run raises no flags. Every flag is weighted by severity (high 3, medium 2, low 1). Payroll divides that total by the number of payroll entries, where the other testing tools average each test\'s flag rate. Entries flagged by three or more tests push the score up, and it is capped at 100. High-severity entries set a minimum: any one gives at least 11; at least 1% of entries (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. When a minimum applies, the score card says so under "Why this score". The score places the file in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same employees.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'The Benford result',
        body: 'Benford\'s test reports the mean absolute deviation (MAD) between the leading digits of gross pay and the expected pattern. The bands are Nigrini\'s:',
        bands: [
          { range: 'below 0.006', label: 'Close conformity', meaning: 'No digit flags.', tone: 'low' },
          { range: '0.006 – 0.012', label: 'Acceptable conformity', meaning: 'No digit flags.', tone: 'neutral' },
          { range: '0.012 – 0.015', label: 'Marginally acceptable', meaning: 'Entries in the over-represented digits are flagged.', tone: 'raised' },
          { range: '0.015 and above', label: 'Nonconformity', meaning: 'Entries in the over-represented digits are flagged.', tone: 'high' },
        ],
        footnote: 'Pay tends to cluster by pay grade, so a Benford result on a payroll register is weaker evidence than one on a general ledger.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged entry is high, medium or low. Duplicate IDs, duplicate names and shared tax IDs are always high; for the other tests the exact bands are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'Two family members who both work for the entity can share an address and a bank account, and a final paycheck a few days after termination is normal. What matters is whether each flag can be explained from your understanding of the entity and its controls.',
    },
  },
  nextSteps: [
    { title: 'Ghost employee indicators', body: 'The auditor may consider tracing flagged employees to HR records and requesting a headcount reconciliation between the HR and payroll systems. Where physical verification of existence is performed, it is ordinarily performed by the engagement team, not delegated to management.' },
    { title: 'Pay after termination', body: 'The auditor may consider cross-referencing the termination date in HR records to the last paycheck date and, for payments after termination, obtaining documentation of final pay obligations such as accrued PTO or severance.' },
    { title: 'Shared bank accounts, addresses and tax IDs', body: 'The auditor may consider checking employees who share bank accounts or addresses for proper documentation and business justification, and investigating shared tax IDs for data entry errors.' },
    { title: 'Gross-to-net differences', body: 'The auditor may consider recomputing net pay from gross pay and the recorded deductions for the flagged entries, and comparing the deductions with the withholdings in the payroll register and their remittance records.' },
  ],
  limits: [
    'It does not conclude that fraud or error occurred.',
    'It does not confirm that employees exist. Existence procedures are yours.',
    'It does not recompute payroll taxes or test payroll filings.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It tests the file you upload. Completeness of the register is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
