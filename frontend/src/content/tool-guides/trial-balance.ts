import type { ToolGuide } from './types'

/**
 * Trial Balance Diagnostics — reviewed against `backend/audit/pipeline.py`, `backend/preflight_engine.py`,
 * `backend/going_concern_engine.py`, the results panel and METHODOLOGY_SOURCES.
 */
export const TRIAL_BALANCE_GUIDE: ToolGuide = {
  toolKey: 'trial_balance',
  steps: {
    load: 'Enter materiality, then drop in your trial balance. A data-quality pre-flight check runs first.',
    generate: 'Proceed from the pre-flight summary and every diagnostic runs over the whole trial balance.',
    interpret: 'Check Balanced or Out of Balance, then the material findings. The reference guide explains every check.',
  },
  whatItDoes: [
    'You upload a trial balance. Paciolus first runs a pre-flight check on the file: which columns it found, blank and duplicate rows, sign conventions, and whether debits equal credits. It gives the file a readiness score, and you then proceed to the full analysis.',
    'The analysis confirms the trial balance balances, classifies every account, and flags balances that run the wrong way, round-number balances, suspense accounts, concentrations, related-party names and other patterns. It computes 17 ratios, maps accounts to lettered lead sheets, builds draft financial statements, and lists going-concern, lease and cut-off indicators.',
  ],
  whyItMatters: {
    intro: 'The trial balance is where the audit starts. Analysing it early helps the auditor understand the entity, see where the risks may sit, and plan where to look.',
    standards: [
      { code: 'ISA 315', why: 'Requires the auditor to identify and assess the risks of material misstatement, and includes analytical procedures among the risk assessment procedures. Trial balance diagnostics are one input to that assessment.' },
      { code: 'ISA 520', why: 'Covers analytical procedures, including those performed near the end of the audit. The ratios and their comparisons are analytical procedures the auditor can draw on.' },
      { code: 'ISA 570', why: 'Requires the auditor to consider events or conditions that may cast doubt on the entity\'s ability to continue as a going concern. The going-concern indicators list such conditions visible in the trial balance.' },
    ],
  },
  whatYouNeed: {
    required: ['Account (number or name)', 'Debit and Credit columns, or one balance column beside a Dr/Cr column'],
    optional: [
      { column: 'Account type', usedFor: 'classification from your own column instead of name keywords, for the abnormal-balance and related checks' },
      { column: 'Account name beside an account number', usedFor: 'the checks that read account names (suspense, related-party, lease, cut-off) on files keyed by number' },
      { column: 'Numeric account numbers', usedFor: 'account number gaps and the numbering checks in the classification validator' },
    ],
    notes: [
      'Enter materiality before you upload. At the default of 0 there is no material or immaterial split. You can change it after the run, and the results recalculate.',
      'If Paciolus cannot tell which column is which, it asks you to map them. For a workbook with several sheets, you choose which sheets to analyse.',
      'If every credit is written with a minus sign and no debit is negative, the credits are read as positive credits, and the results say so. Otherwise a negative amount is a reversal.',
      'An amount that cannot be read as a number counts as zero. The results list how many there were, and anything else decided while reading the file.',
      'A totals row equal to the sum of the account rows is left out of the totals, and the results say so.',
    ],
  },
  checks: {
    'Materiality threshold': 'Every finding is labelled material or immaterial against the dollar materiality you enter for the run.',
    'Trial balance in balance': 'Whether total debits equal total credits, to the cent.',
    'Balance sheet equation': 'Whether assets equal liabilities plus equity, with the size of any difference graded.',
    'Abnormal balance direction': 'Accounts whose balance sits on the wrong side for their type, such as an asset with a credit balance. Contra accounts are recognised and left out.',
    'Round-number balances': 'Balances of $10,000 or more that are exact multiples of $10,000, $50,000 or $100,000, which are often estimates. Account types where round balances are normal, such as loans, are rated lower.',
    'Suspense and clearing accounts': 'Accounts whose names, or the form of the name, mark them as suspense or clearing accounts, and that still carry a balance.',
    'Category concentration': 'A single account holding a quarter or more of its category total — assets, liabilities, revenue or expenses.',
    'Revenue and expense concentration': 'A single revenue account that is 30% or more of total revenue, or a single expense account that is 40% or more of total expenses.',
    'Related-party accounts': 'Accounts whose names point to related parties, so you can consider the disclosures.',
    'Intercompany imbalance (single TB)': 'Intercompany receivables and payables in the same trial balance that should offset by counterparty but do not.',
    'Equity signals': 'A retained-earnings deficit alongside declared dividends.',
    'Account number gaps': 'Large gaps in the numeric account sequence, which can mean accounts are missing from the extract.',
    'Classification validator': 'Chart-of-accounts problems: duplicate numbers, orphan or unclassified accounts, numbering gaps, inconsistent names and sign anomalies.',
    'Lead sheet mapping': 'Each account is grouped into a lettered lead sheet (A to Z) by its type and name.',
    'Financial ratios': 'Seventeen standard ratios — liquidity, leverage, margins, returns, turnover and working-capital days — computed from the balances. The quick ratio is current assets less inventory; operating margin and interest coverage use income before interest, investment gains and losses, and income tax.',
    'Ratio interpretation bands': 'Each ratio is labelled against fixed bands, for example a current ratio of 2.0 as strong and 0.5 as a warning sign.',
    'DuPont decomposition': 'Return on equity split into profit margin, asset turnover and leverage, and checked against the ROE figure.',
    'Industry benchmarks': 'Selected ratios placed on a percentile scale for the industry you choose. A ratio that is not meaningful, such as debt-to-equity when equity is negative, is listed as not compared and is left out of the score.',
    'Going concern indicators': 'Conditions the going-concern standard gives as examples, such as net liabilities, a working-capital deficit, losses and high leverage.',
    'Lease account diagnostics': 'Whether lease accounts are complete: a right-of-use asset with a lease liability, both current and non-current portions, and a lease expense or amortisation account.',
    'Cut-off risk indicators': 'Accrual, prepaid and deferred-revenue balances that are exact thousands, have dropped to zero, or moved more than threefold, which can point to estimates or omissions at period end.',
  },
  reading: {
    quick: [
      'Start with Balanced or Out of Balance and the totals. An out-of-balance file affects every other result.',
      'Then read Material Risks: findings that are high severity or at or above your materiality. Minor Observations and Notes sit below.',
      'A finding is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The pre-flight readiness score',
        body: 'Before the analysis, the pre-flight check scores the file from 0 to 100 for data quality: balance, column detection, blank values, duplicates, encoding, mixed signs, zero balances and category coverage. It places the file in one of three bands:',
        bands: [
          { range: '80 and above', label: 'Ready', meaning: 'Few or minor data problems, none of high severity. Proceed to the analysis.', tone: 'low' },
          { range: '50 to below 80, or any high-severity issue', label: 'Review Recommended', meaning: 'Some data problems. Read the listed issues before relying on the results.', tone: 'neutral' },
          { range: 'below 50', label: 'Issues Found', meaning: 'Several serious data problems. Consider fixing the file before relying on the results.', tone: 'raised' },
        ],
        footnote: 'The weights behind the score and the band boundaries are Paciolus conventions. The score describes the file, not the entity.',
      },
      {
        heading: 'Severity and materiality',
        body: 'Each finding is high, medium or low, and labelled material or immaterial against your materiality. Many checks rate a finding high when it is material. The Risk Dashboard groups them: Material Risks (high severity or material), Minor Observations (below materiality, collapsed at first) and Notes (context that is not counted as a risk). The display setting switches between material only, material and minor, and everything. If an account was classified wrongly, change its type on the finding and run the analysis again.',
      },
      {
        heading: 'Ratios, benchmarks and indicators',
        body: 'Each ratio carries a label from fixed bands that are Paciolus conventions and are not industry-specific. Industry benchmarks place selected ratios on a percentile scale for the industry you choose; treat them as indicative. Going-concern indicators appear in the diagnostic PDF memo. They describe conditions and draw no going-concern conclusion. When unclassified balances exceed materiality, the going-concern indicators are withheld rather than evaluated on incomplete totals.',
      },
    ],
    caution: {
      title: 'A finding is a prompt for follow-up, not a misstatement.',
      body: 'A credit balance in a cash account may simply be an overdraft, and a round-thousand accrual may be booked that way by policy. What matters is whether each finding can be explained from your understanding of the entity.',
    },
  },
  nextSteps: [
    { title: 'Abnormal balance direction', body: 'The auditor may consider obtaining management\'s explanation for accounts with abnormal balance directions and establishing whether the balance represents a reclassification, offset, or posting error.' },
    { title: 'Round-number balances', body: 'The auditor may consider evaluating round-dollar balances for estimates, accruals, or manual entries that may indicate placeholder amounts rather than actual transactions.' },
    { title: 'Suspense and clearing accounts', body: 'The auditor may consider obtaining the transaction detail supporting outstanding suspense balances, establishing whether items represent unresolved reconciling differences or reclassifications in progress, and assessing the age of outstanding items.' },
    { title: 'Concentration', body: 'The auditor may consider evaluating whether disproportionate balance concentration in a single account reflects the entity\'s business model or potential classification anomalies.' },
  ],
  limits: [
    'It does not set materiality. The threshold is your input.',
    'It does not conclude on going concern. The indicators describe conditions; evaluating them under ISA 570 is the auditor\'s judgment.',
    'It does not conclude that a misstatement or fraud occurred, and it does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'Account classification comes from your account-type column or from name keywords, and can be wrong. Review it, and override an account\'s type where needed.',
    'It analyses the trial balance you upload. Completeness and accuracy of the extract are for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
