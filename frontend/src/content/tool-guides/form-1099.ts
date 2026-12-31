import type { ToolGuide } from './types'

/** 1099 Vendor Threshold Review — reviewed against `backend/form_1099_engine.py`, `components/form1099/*` and METHODOLOGY_SOURCES. */
export const FORM_1099_GUIDE: ToolGuide = {
  toolKey: 'form_1099',
  steps: {
    load: 'Drop in the vendor master and the year\'s payments as two CSV files, and choose the tax year. Templates are on the page.',
    generate: 'Payments are totalled per payee for the year, exempt payees and card payments are set aside, and each form\'s threshold is applied.',
    interpret: 'Read the filing candidates and the W-9 queue, then the data-quality list and the payees just below the threshold.',
  },
  whatItDoes: [
    'You upload your vendor master and the payments made in the year. Paciolus totals the payments for each payee, sets aside payments that are generally not reportable by you — to corporations, governments and tax-exempt organisations, and by credit card or PayPal — and applies the reporting thresholds for the tax year you choose.',
    'You get the payees that meet a threshold for Form 1099-NEC, 1099-MISC or 1099-INT, the payees between $600 and the year\'s threshold listed separately for review, a W-9 collection queue for candidates without a valid TIN, a data-quality list of incomplete vendor records, and the thresholds applied with their source.',
  ],
  whyItMatters: {
    intro: 'A business that pays a non-employee for services, rent, royalties, interest and certain other items in the course of its trade or business must report those payments to the IRS and to the payee once they reach the statutory thresholds. Missing a form, or filing one with a wrong or missing TIN, can lead to IRS penalties.',
    standards: [
      { code: 'IRC §6041', why: 'Requires information returns for payments of rents, compensation and other fixed or determinable income at or above the threshold. The exemptions for corporations, governments and tax-exempt payees come from the regulations under it.' },
      { code: 'IRC §6041A', why: 'Requires information returns for payments to non-employees for services — the basis of Form 1099-NEC.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Vendors file: vendor ID and vendor name',
      'Payments file: vendor ID and amount paid',
      'The tax year, chosen on the page',
      'Who pays any interest, chosen on the page: a business in the course of its trade (the default), or a bank or similar payer',
    ],
    optional: [
      { column: 'TIN (EIN or SSN)', usedFor: 'combining vendor records that share a TIN, and the W-9 queue' },
      { column: 'Entity type', usedFor: 'the corporation, government and tax-exempt exemptions — a blank is treated as unknown and not exempted' },
      { column: 'Address, city, state and ZIP', usedFor: 'the address completeness check' },
      { column: 'Payment category', usedFor: 'the right form and box: rents, royalties, medical, attorney fees, legal gross proceeds, interest, other — a blank is read as nonemployee compensation' },
      { column: 'Payment method', usedFor: 'the card and PayPal exclusion — a blank is read as check' },
      { column: 'Payment date', usedFor: 'leaving out payments made in another year — undated payments count as in the year' },
    ],
    notes: [
      'Thresholds are applied for the tax year you choose. The list shows the years with figures built in; a year awaiting sign-off is shown but cannot be chosen, and each figure links to the IRS document it was read from. Later years are refused until their figures are added.',
      'The thresholds are statutory. Combining vendors by TIN and counting undated payments in the year are Paciolus conventions.',
    ],
  },
  checks: {
    '1099-NEC threshold': 'Payees paid nonemployee compensation, including attorney fees, at or above the year\'s threshold become 1099-NEC candidates; those between $600 and the threshold are listed separately.',
    '1099-MISC rents, medical, other income': 'A 1099-MISC is needed when rents, other income or medical payments to a payee each reach the year\'s threshold on their own; the boxes are not added together.',
    '1099-MISC royalties': 'Royalties to a payee of $10 or more need a 1099-MISC.',
    '1099-MISC attorney gross proceeds': 'Gross proceeds paid to an attorney, such as a settlement paid through the attorney, of $600 or more need a 1099-MISC.',
    '1099-INT threshold': 'Interest a business pays in the course of its trade needs a 1099-INT from the year\'s general threshold ($600 through 2025, $2,000 for 2026, $2,100 for 2027). Interest paid by a bank, broker, insurer or similar payer, or on publicly offered or registered debt, needs one from $10. You choose which payer it is.',
    'Corporate payee exemption': 'Payments to corporations are left out, except medical payments and payments to attorneys, which stay reportable.',
    'Government and tax-exempt payees': 'Payments to governments and tax-exempt organisations are left out.',
    'Card and third-party network payments': 'Payments by credit card or PayPal are left out because the payment processor reports them on Form 1099-K.',
    'Payee aggregation and payment year': 'Payments are totalled per payee, combining vendor records that share a TIN, and only payments dated in the tax year count.',
    'Data quality and W-9 list': 'Vendors with a missing or badly formatted TIN, an incomplete address or an unknown entity type are flagged, and candidates without a valid TIN go on the W-9 list.',
  },
  reading: {
    quick: [
      'Start with any notice about the thresholds applied, then the filing candidates. Each shows the form, the reportable total and the amount set aside.',
      'Then work the W-9 collection queue and the data-quality list. A candidate without a valid TIN cannot be filed cleanly.',
      'A candidate is a payee to review, not a filing decision. How each payment is classified is your judgment.',
    ],
    sections: [
      {
        heading: 'Filing candidates and the Review column',
        body: 'Each candidate shows the vendor, the form, the total reportable, the number of payments and the amount excluded (card or PayPal payments, and exempt payments). The Review column gives the reasons to look again: records combined by TIN, a missing or badly formatted TIN, an incomplete address, or an unknown entity type.',
      },
      {
        heading: 'Below the threshold, and the thresholds applied',
        body: 'Payees that reached $600 but not the year\'s threshold are listed separately. They are not required, but they show what changed when the threshold rose. Under the results, the table of thresholds applied lists each form and box with its figure and basis.',
      },
    ],
    caution: {
      title: 'A candidate is a payee to review, not a filing obligation.',
      body: 'A vendor recorded with an unknown entity type is not exempted, so a consulting firm that is in fact a corporation appears as a 1099-NEC candidate until its W-9 confirms the classification. What matters is whether the payee and the payment category are classified correctly.',
    },
  },
  nextSteps: [
    { title: 'W-9 collection queue', body: 'You may consider requesting a Form W-9 from each listed vendor before filing, and recording the entity type and TIN it shows in the vendor master.' },
    { title: 'Unknown entity types', body: 'You may consider confirming each vendor\'s tax classification, since a corporation is generally exempt and an individual or partnership is not.' },
    { title: 'Payment categories', body: 'You may consider reviewing payments to attorneys and medical providers, which stay reportable for corporations, and confirming whether each attorney payment is a fee or gross proceeds.' },
    { title: 'Payments outside the file', body: 'You may consider confirming that the payments file covers every disbursement account used in the year, including payments made outside accounts payable.' },
  ],
  limits: [
    'It does not prepare or file 1099s, and it is not tax advice.',
    'It does not match TINs with the IRS. It checks the format only.',
    'It does not cover every 1099 box or form, backup withholding, or state filing requirements.',
    'Treating every PayPal payment as reported on Form 1099-K is a Paciolus simplification; personal transfers through PayPal are not reported that way.',
    'It does not keep your files. They are read in your browser; only the rows are sent for analysis, processed in memory and not kept after analysis.',
  ],
}
