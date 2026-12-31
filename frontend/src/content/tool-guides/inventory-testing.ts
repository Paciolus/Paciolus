import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Inventory Testing — reviewed against `backend/services/audit/inventory_testing/analysis.py`, `backend/routes/inventory_testing.py` and METHODOLOGY_SOURCES. */
export const INVENTORY_TESTING_GUIDE: ToolGuide = {
  toolKey: 'inventory_testing',
  steps: {
    load: 'Drop in your inventory listing. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('inventory_testing')} tests run over every item. A test that needs an optional column you did not supply is shown as not run.`,
    interpret: 'Read the risk tier, then the flagged items. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload an inventory listing. Paciolus runs ${testCountFor('inventory_testing')} tests over every item and flags records worth a closer look: negative quantities or costs, extended values that do not equal quantity times cost, unusual costs and quantities, likely duplicates, stock that has not moved for months, and items whose cost is close to or above their selling price.`,
    'You get a composite score with a risk tier, the flagged items with the test that flagged each one, and a testing memo you can file.',
  ],
  whyItMatters: {
    intro: 'Inventory is measured at the lower of cost and net realisable value, so slow-moving, obsolete and low-margin stock can be overstated. Its valuation often rests on estimates. The standards ask the auditor to obtain evidence for the balance and to evaluate the estimates behind it.',
    standards: [
      { code: 'ISA 500', why: 'Requires sufficient appropriate audit evidence. The flagged items show where to look for it: purchase records, price lists and the stock itself.' },
      { code: 'ISA 540', why: 'Sets out how the auditor evaluates accounting estimates, such as allowances for slow-moving and obsolete stock. The slow-moving test gives you data for that work.' },
      { code: 'IAS 2', why: 'Measures inventory at the lower of cost and net realisable value. The margin test and the slow-moving test point at items that may need a write-down.' },
      { code: 'ASC 330', why: 'The US GAAP standard for inventory: lower of cost and net realisable value for most cost methods, and lower of cost or market for LIFO and the retail method.' },
    ],
  },
  whatYouNeed: {
    required: ['Quantity', 'Unit cost or extended value', 'Item ID or description'],
    optional: [
      { column: 'Last movement date', usedFor: 'slow-moving inventory' },
      { column: 'Category', usedFor: 'category concentration' },
      { column: 'Location', usedFor: 'the same item recorded twice at one location' },
      { column: 'Selling price or NRV', usedFor: 'the lower of cost and NRV indicator' },
    ],
    notes: [
      'Days without movement are counted to the engagement period end when you run the tool inside an engagement. Otherwise they are counted to the date of the run.',
      'Unit cost and quantity outliers need at least 10 items with a non-zero value. That minimum is a Paciolus convention.',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'IN-01 Missing Required Fields': 'Items with no identifier, no quantity, or no cost or value.',
    'IN-02 Negative Quantities or Costs': 'Items with a negative quantity, unit cost or extended value.',
    'IN-03 Extended Value Mismatch': 'Items where quantity times unit cost does not equal the recorded extended value.',
    'IN-04 Unit Cost Outliers': 'Items whose unit cost is far from the typical unit cost on the listing.',
    'IN-05 Quantity Outliers': 'Items whose quantity is far from the typical quantity on the listing.',
    'IN-06 Slow-Moving Inventory': 'Items with no movement for more than 180 days.',
    'IN-07 Category Concentration': 'One category holding more than half of total inventory value.',
    'IN-08 Duplicate Items': 'One item entered under two IDs (same description and unit cost), or the same ID recorded twice at one location.',
    'IN-09 Zero-Value Items': 'Items with a quantity on hand but no cost and no value.',
    'IN-T10 Lower of Cost and NRV Indicator': 'Items whose unit cost is close to or above their selling price, when the file has a selling price or NRV column.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Any high-severity item lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags, starting with slow-moving stock and the cost-versus-selling-price indicator. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test\'s flag rate is weighted by severity (high 3, medium 2, low 1) and combined into a score from 0 to 100. Items flagged by three or more tests push it up. High-severity items set a minimum: any one gives at least 11; at least 1% of items (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. When a minimum applies, the score card says so under "Why this score". The score places the listing in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same items or categories.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score summarises the tests; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'Slow-moving stock',
        body: 'The slow-moving test counts the days from each item\'s last movement date. Its severity follows the age:',
        bands: [
          { range: '181–270 days', label: 'Low', meaning: 'No movement for more than six months.', tone: 'neutral' },
          { range: '271–365 days', label: 'Medium', meaning: 'No movement for more than nine months.', tone: 'raised' },
          { range: 'over 365 days', label: 'High', meaning: 'No movement for more than a year.', tone: 'high' },
        ],
        footnote: 'The 180, 270 and 365-day bands are Paciolus conventions. An item\'s age is an indicator for the valuation estimate; it does not determine obsolescence or net realisable value.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged item is high, medium or low. Severity usually rises with value or age, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'Seasonal stock held for next year\'s peak, or spare parts kept for long-lived equipment, can sit unmoved for months. What matters is whether each flag can be explained from your understanding of the entity and its business.',
    },
  },
  nextSteps: [
    { title: 'Slow-moving items', body: 'The auditor may consider evaluating slow-moving items for obsolescence indicators and potential NRV write-down, and comparing management\'s obsolescence reserve method with the items identified.' },
    { title: 'Extended value mismatches', body: 'The auditor may consider recalculating extended values and investigating discrepancies with source pricing data.' },
    { title: 'Unit cost outliers', body: 'The auditor may consider obtaining supporting documentation for statistically unusual unit costs, and checking pricing against purchase orders, supplier contracts or standard cost records.' },
    { title: 'Zero-value items', body: 'The auditor may consider evaluating items with quantity but zero value for potential write-down or pricing gaps.' },
  ],
  limits: [
    'It does not count stock or attend the physical count.',
    'It does not measure net realisable value or set a write-down. The margin test treats selling price as NRV without deducting costs to complete or sell.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It tests the file you upload. Completeness of the listing is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
