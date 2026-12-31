import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** AP Payment Testing — reviewed against `backend/services/audit/ap_testing/analysis.py` and METHODOLOGY_SOURCES. */
export const AP_TESTING_GUIDE: ToolGuide = {
  toolKey: 'ap_testing',
  steps: {
    load: 'Drop in your AP payments register. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('ap_testing')} tests run over every payment. A test that needs an optional column you did not supply is shown as not run.`,
    interpret: 'Read the risk tier, then the flagged payments. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload a register of payments to vendors. Paciolus runs ${testCountFor('ap_testing')} tests over every payment and flags patterns often associated with error or misuse: the same invoice paid twice, payments made before the invoice, vendor names that look alike, and amounts just under an approval limit.`,
    'You get a composite score with a risk tier, the flagged payments with the test that flagged each one, and a testing memo you can file.',
  ],
  whyItMatters: {
    intro: 'Payments are where money leaves the entity. Duplicate payments, payments to vendors that do not exist, and payments split to avoid approval are common ways disbursements go wrong. The auditing standards ask the auditor to consider these fraud risks and to obtain evidence for what was paid.',
    standards: [
      { code: 'ISA 240', why: 'Requires the auditor to identify and respond to risks of material misstatement due to fraud, which include misappropriation of assets such as paying for goods or services that were not received.' },
      { code: 'AS 2401', why: 'The PCAOB equivalent: the auditor considers fraud risks from both fraudulent financial reporting and misappropriation of assets.' },
      { code: 'ISA 500', why: 'Requires sufficient appropriate audit evidence. The flagged payments show where to look for it: invoices, approvals and bank records.' },
      { code: 'ACFE 2026', why: 'A survey of reported fraud cases that describes billing schemes. It does not prescribe tests or thresholds.' },
    ],
  },
  whatYouNeed: {
    required: ['Payment date', 'Vendor name', 'Amount'],
    optional: [
      { column: 'Invoice number', usedFor: 'invoice-number reuse across vendors; also part of the exact-duplicate match' },
      { column: 'Invoice date', usedFor: 'payments made before the invoice' },
      { column: 'Check number', usedFor: 'check-number gaps' },
      { column: 'Description', usedFor: 'suspicious descriptions' },
      { column: 'PO number', usedFor: 'large invoices paid without a purchase order' },
    ],
    notes: [
      'Unusual payment amounts are measured only for vendors with at least 5 payments. That minimum is a Paciolus convention.',
      'The approval limits used for just-below-threshold payments ($5,000 to $100,000) are Paciolus defaults, not the client\'s own limits. Compare them with the client\'s authorization matrix.',
      'Some thresholds can be changed in this tool\'s saved settings. The results say which settings were applied.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'AP-T1 Exact Duplicate Payments': 'Payments that repeat another payment exactly: same vendor, invoice number, amount and date.',
    'AP-T2 Missing Critical Fields': 'Payments with no vendor name, no date, or a zero amount.',
    'AP-T3 Check Number Gaps': 'Missing numbers in the check sequence, when the file has check numbers.',
    'AP-T4 Round Dollar Amounts': 'Payments of $10,000 or more that are exact multiples of $100,000, $50,000, $25,000 or $10,000, which are often estimates rather than invoiced amounts.',
    'AP-T5 Payment Before Invoice': 'Payments dated before the invoice they pay.',
    'AP-T6 Fuzzy Duplicate Payments': 'Two payments to the same vendor for the same amount a few weeks apart. Regular fixed payments such as rent are left out.',
    'AP-T7 Invoice Number Reuse': 'The same invoice number paid to two or more different vendors.',
    'AP-T8 Unusual Payment Amounts': 'Payments far above or below what the same vendor is normally paid.',
    'AP-T9 Weekend Payments': 'Payments dated on a Saturday or Sunday.',
    'AP-T10 High-Frequency Vendors': 'Vendors paid many times on the same day, which can indicate a split invoice.',
    'AP-T11 Vendor Name Variations': 'Pairs of vendor names that are almost the same, which can indicate a duplicate or fictitious vendor.',
    'AP-T12 Just-Below-Threshold': 'Payments just under a common approval limit, and same-day payments to one vendor that together pass one.',
    'AP-T13 Suspicious Descriptions': 'Descriptions that match a fixed list of keywords associated with payments made outside the normal purchasing process.',
    'AP-T14 Invoice Without PO': 'Large payments with no purchase-order number, when the file has a PO column.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Any high-severity payment lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags, starting with the duplicate-payment tests. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test\'s flag rate is weighted by severity (high 3, medium 2, low 1) and combined into a score from 0 to 100. Payments flagged by three or more tests push it up. High-severity payments set a minimum: any one gives at least 11; at least 1% of payments (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. When a minimum applies, the score card says so under "Why this score". The score places the file in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same payments or vendors.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'Duplicate payments',
        body: 'Two tests look for duplicates. Exact duplicates (AP-T1) match vendor, invoice number, amount and date. Near duplicates (AP-T6) are the same vendor and amount on different dates no more than 30 days apart; that window is a Paciolus convention. A payment can appear in both. The testing memo adds a duplicate-payment summary.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged payment is high, medium or low. Severity usually rises with the amount, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'Two deliveries from one supplier at the same price in the same month, or weekend payments released by a scheduled ACH run, are expected. What matters is whether each flag can be explained from your understanding of the entity and its controls.',
    },
  },
  nextSteps: [
    { title: 'Duplicate payments', body: 'The auditor may consider pulling the original invoices and payment documentation for both payments, and establishing whether the duplicate was identified and recovered.' },
    { title: 'Vendor name variations', body: 'The auditor may consider obtaining vendor master records for each flagged pair, establishing whether the names represent the same entity, a legitimate subsidiary or a potential ghost vendor, and checking address, tax ID and bank details for each.' },
    { title: 'Just-below-threshold payments', body: 'The auditor may consider obtaining approval documentation for each payment, and comparing the approval threshold in the current AP policy with the threshold applied in the payment system.' },
    { title: 'Payment before invoice', body: 'The auditor may consider obtaining management\'s explanation for each prepayment, and establishing whether it was authorized under AP policy and supported by a contract or purchase order.' },
  ],
  limits: [
    'It does not conclude that fraud or error occurred.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It does not search for unrecorded liabilities or confirm balances with vendors.',
    'It tests the file you upload. Completeness of the extract is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
