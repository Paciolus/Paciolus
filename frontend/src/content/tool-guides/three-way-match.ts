import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Three-Way Match — reviewed against `backend/three_way_match_engine.py`, the tool page and METHODOLOGY_SOURCES. */
export const THREE_WAY_MATCH_GUIDE: ToolGuide = {
  toolKey: 'three_way_match',
  steps: {
    load: 'Drop in the purchase-order, invoice and receipt files. Start from the templates if your columns are unclear.',
    generate: 'Documents are linked by PO number, with a fuzzy fallback, and every difference is measured.',
    interpret: 'Read the risk assessment and match rates, then the variances and the unmatched documents.',
  },
  whatItDoes: [
    'You upload three files: purchase orders, vendor invoices and receiving records. Paciolus links them by PO number. For POs it cannot link that way, it tries a fuzzy match on vendor name, amount and dates.',
    'For each match it measures differences in amount, quantity ordered and received, quantity billed and received, unit price and delivery date. It lists every document left unmatched, and summarises the run with match rates and a Low, Medium or High risk assessment.',
  ],
  whyItMatters: {
    intro: 'Paying only for goods that were ordered and received is a basic purchasing control. Agreeing the three documents is evidence about whether recorded purchases and payables are supported.',
    standards: [
      { code: 'ISA 500', why: 'Deals with what makes audit evidence sufficient and appropriate. Agreeing purchase orders, receiving records and invoices is a way of gathering evidence about recorded purchases.' },
      { code: 'AS 1105', why: 'The PCAOB standard on audit evidence, with the same role in audits of issuers.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Purchase orders: PO number, vendor, total amount',
      'Invoices: invoice number, vendor, total amount',
      'Receipts: vendor, quantity received',
    ],
    optional: [
      { column: 'PO number on invoices and receipts', usedFor: 'direct linkage by PO number; without it, only the fuzzy fallback can link them' },
      { column: 'Invoice number on receipts', usedFor: 'linking a receipt through its invoice when the receipt carries no PO number' },
      { column: 'Quantity and unit price', usedFor: 'quantity, billed-quantity and price variances' },
      { column: 'Expected delivery date (PO) and receipt date', usedFor: 'delivery date variance' },
      { column: 'Order date (PO) and invoice date', usedFor: 'date proximity in the fuzzy fallback' },
      { column: 'Line descriptions', usedFor: 'line-by-line pairing on multi-line POs' },
    ],
    notes: [
      'The variance thresholds and the fuzzy-match cut-offs are Paciolus defaults. You can change most of them in the run settings or the tool\'s saved settings, and the results say which settings were applied.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'Phase 1: PO-number match': 'Links each PO line to the invoices and receipts that carry the same PO number. Several receipts against one line are added up as partial deliveries, and several invoices for the same item as part billings. An invoice that repeats the number, quantity and total of another is not added: it stays unmatched, as a possible double billing.',
    'Phase 2: Fuzzy fallback match': 'For POs still unlinked, finds the closest invoice and receipt by vendor name, amount, dates and quantity. A close vendor name and a high combined score are both required.',
    'Amount variance (PO vs invoice)': 'Differences between the PO total and the invoice total of more than $0.01, whatever their size. Severity depends on the difference as a share of the PO total: high above 10%, medium above 5%, otherwise low. Raise the amount tolerance in the run settings to ignore small differences.',
    'Quantity variance (PO vs receipt)': 'Differences between the quantity ordered and the quantity received.',
    'Billed quantity variance (invoice vs receipt)': 'Differences between the quantity invoiced and the quantity received. Billing for more than was received is rated more severely than billing for less.',
    'Price variance (PO vs invoice unit price)': 'Invoice unit prices more than 5% away from the PO unit price.',
    'Delivery date variance (receipt vs PO expected delivery)': 'Goods received more than 30 days from the expected delivery date on the PO.',
    'Unmatched documents': 'POs with no invoice or receipt, invoices with no PO, and receipts with no PO or invoice.',
    'Overall risk assessment': 'A Low, Medium or High summary based on the match rate and the number of material variances.',
  },
  reading: {
    quick: [
      'Start with the risk assessment and the full and partial match rates.',
      'Then read the high-severity variances and the unmatched documents, especially invoices with no PO.',
      'A variance or an unmatched document is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The risk assessment',
        body: 'The match rate counts full matches, plus half of the partial matches, against the largest of the three document counts. Invoices or receipts added up against one PO line count as one document. Material variances are those rated high or medium. Together they place the run on a three-level scale:',
        bands: [
          { range: '90%+ and no material variances', label: 'Low', meaning: 'Nearly all documents agree.', tone: 'low' },
          { range: '70%+ and 5 or fewer material variances', label: 'Medium', meaning: 'Some documents unmatched or some differences to explain.', tone: 'raised' },
          { range: 'anything else', label: 'High', meaning: 'Many unmatched documents or material variances. Plan the follow-up first.', tone: 'high' },
        ],
        footnote: 'The match-rate formula, the half credit for partial matches and the band boundaries are Paciolus conventions.',
      },
      {
        heading: 'Matches and severity',
        body: 'A full match links a PO, an invoice and a receipt. A partial match is missing one of them, for example an invoice with no receipt yet. Each variance is rated high, medium or low by its size. The exact bands for every variance are under "Exact rule" in section 4.',
      },
    ],
    caution: {
      title: 'A variance is a prompt for follow-up, not a misstatement.',
      body: 'A delivery split into two shipments under different PO numbers, or a price change agreed after the PO was raised, will show as variances. What matters is whether each one is supported by a PO amendment, a later receipt or the vendor\'s documents.',
    },
  },
  nextSteps: [
    { title: 'Invoices with no PO', body: 'The auditor may consider investigating unmatched invoices for potential unauthorized purchases, duplicate invoices, or PO-bypass transactions, and obtaining management\'s explanation for them.' },
    { title: 'Amount and price variances', body: 'The auditor may consider obtaining supporting documentation for material variances between PO, invoice, and receiving amounts and establishing whether variances reflect price adjustments, quantity discrepancies, or unauthorized changes.' },
    { title: 'Quantity variances', body: 'The auditor may consider obtaining the receiving record and invoice for each flagged item, establishing whether the quantity discrepancy represents a partial shipment, a receiving error, or billing for undelivered goods, and reconciling quantities to physical count records where available.' },
    { title: 'Receipts with no invoice', body: 'The auditor may consider investigating unmatched receiving documents for goods received but not yet invoiced, and establishing whether an accrual is called for at period end.' },
  ],
  limits: [
    'It does not show that goods physically arrived or that invoices were paid. It compares the records you upload.',
    'It does not conclude that a misstatement or fraud occurred.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It matches the files you upload. Completeness of the purchase, invoice and receiving records is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
