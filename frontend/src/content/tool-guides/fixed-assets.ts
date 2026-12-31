import { riskTierBands } from './riskTierBands'
import { testCountFor } from '../tool-ledger'
import { DATES_AND_AMOUNTS_NOTE } from './fileReading'
import type { ToolGuide } from './types'

/** Fixed Assets — matches `backend/services/audit/fixed_asset_testing/analysis.py`,
 * `backend/routes/fixed_asset_testing.py` and METHODOLOGY_SOURCES. */
export const FIXED_ASSETS_GUIDE: ToolGuide = {
  toolKey: 'fixed_asset_testing',
  steps: {
    load: 'Drop in your fixed asset register. Start from the template if your columns are unclear.',
    generate: `Up to ${testCountFor('fixed_asset_testing')} tests run over every asset. A test that needs an optional column you did not supply is shown as not run.`,
    interpret: 'Read the risk tier, then the flagged assets. The reference guide explains every test.',
  },
  whatItDoes: [
    `You upload a fixed asset register. Paciolus runs ${testCountFor('fixed_asset_testing')} tests over every asset and flags records worth a closer look: assets fully depreciated but still on the register, depreciation above cost, unusual useful lives and residual values, likely duplicates, possible leases, and depreciation that does not agree with a recalculation.`,
    'You get a composite score with a risk tier, the flagged assets with the test that flagged each one, and a testing memo with a roll-forward that you can file.',
  ],
  whyItMatters: {
    intro: 'Property, plant and equipment is often a large balance, and much of it rests on estimates: useful lives, residual values and the depreciation that follows from them. The standards ask the auditor to evaluate those estimates and to obtain evidence that the register supports the balance.',
    standards: [
      { code: 'ISA 540', why: 'Sets out how the auditor evaluates accounting estimates. Useful life, residual value and depreciation are estimates, and several tests point at unusual ones.' },
      { code: 'ISA 500', why: 'Requires sufficient appropriate audit evidence. The flagged assets show where to look for it: invoices, disposal records and the assets themselves.' },
      { code: 'ASC 360', why: 'Governs how property, plant and equipment is measured and depreciated under US GAAP. The recalculation uses straight-line and declining-balance methods, which it accepts.' },
      { code: 'IAS 16', why: 'The IFRS counterpart for property, plant and equipment, including depreciation and the review of useful lives and residual values.' },
    ],
  },
  whatYouNeed: {
    required: ['Cost', 'Asset ID or description'],
    optional: [
      { column: 'Accumulated depreciation', usedFor: 'fully depreciated assets, depreciation above cost, and the recalculation comparison' },
      { column: 'Acquisition date', usedFor: 'asset age concentration and depreciation recalculation' },
      { column: 'Useful life', usedFor: 'useful life outliers and depreciation recalculation' },
      { column: 'Depreciation method', usedFor: 'depreciation recalculation (straight-line or declining balance)' },
      { column: 'Residual value', usedFor: 'residual value anomalies; also used in the recalculation' },
      { column: 'Description', usedFor: 'lease indicators and duplicate matching' },
    ],
    notes: [
      'Depreciation and asset age are measured to the engagement period end when you run the tool inside an engagement. Otherwise they are measured to the date of the run, so a later run expects more depreciation.',
      'Cost outliers need at least 10 assets with a non-zero cost. That minimum is a Paciolus convention.',
      'A register that holds accumulated depreciation as a negative number will be flagged under negative values (FA-03).',
      DATES_AND_AMOUNTS_NOTE,
    ],
  },
  checks: {
    'FA-01 Fully Depreciated Assets': 'Assets still on the register with a net book value of zero or less.',
    'FA-02 Missing Required Fields': 'Assets with no identifier, no cost, or no acquisition date.',
    'FA-03 Negative Cost or Accumulated Depreciation': 'Assets recorded with a negative cost or negative accumulated depreciation.',
    'FA-04 Depreciation Exceeds Cost': 'Assets whose accumulated depreciation is more than their cost, beyond rounding.',
    'FA-05 Useful Life Outliers': 'Useful lives that are very short (under half a year) or very long (over 50 years).',
    'FA-06 Cost Z-Score Outliers': 'Assets whose cost is far from the typical cost on the register.',
    'FA-07 Asset Age Concentration': 'One acquisition year holding more than half of total cost, which can indicate bulk capitalisation.',
    'FA-08 Duplicate Assets': 'Assets with the same cost, description and acquisition date as another asset.',
    'FA-09 Residual Value Anomalies': 'Residual values that are negative or a large share of cost.',
    'FA-10 Lease Indicators': 'Descriptions with lease words such as "leased", "right-of-use" or "finance lease", so the lease accounting can be confirmed.',
    'FA-T11 Depreciation Recalculation': 'Accumulated depreciation that differs from a straight-line or declining-balance recalculation by more than a tolerance.',
    'Composite score': 'One 0–100 score that summarises the tests. Tests that did not run are left out of the score. Any high-severity asset lifts it to at least Moderate.',
  },
  reading: {
    quick: [
      'Start with the risk tier. It summarises how much was flagged and how serious it is — not whether anything is wrong.',
      'Then open the tests with the most high-severity flags, starting with depreciation above cost and the recalculation. Each one says what it looked for.',
      'A flag is a prompt for follow-up, not a misstatement. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'The composite score',
        body: 'Tests that did not run are left out of the score. Each test\'s flag rate is weighted by severity (high 3, medium 2, low 1) and combined into a score from 0 to 100. Assets flagged by three or more tests push it up. High-severity assets set a minimum: any one gives at least 11; at least 1% of assets (and at least 2) gives at least 26; at least 5% (and at least 5) gives at least 51. When a minimum applies, the score card says so under "Why this score". The score places the register in one of four tiers:',
        bands: riskTierBands({
          low: 'Few or minor flags. Usual follow-up on what was flagged.',
          moderate: 'Some patterns worth a closer look.',
          elevated: 'Several tests flag the same assets.',
          high: 'Widespread or severe flags. Plan the follow-up first.',
        }),
        footnote: 'The weights, minimums and tier boundaries are Paciolus conventions. The score ranks where to look first; it is not your assessment of the risk of material misstatement.',
      },
      {
        heading: 'The depreciation recalculation',
        body: 'For assets with cost, useful life, method and acquisition date, the tool recalculates expected accumulated depreciation and compares it with the register. Straight-line assets are flagged above a 5% difference and declining-balance assets above 15%; both tolerances are Paciolus conventions. Each flag shows the expected and recorded figures. Assets with an unrecognised method, a future acquisition date, or well past their useful life are skipped.',
      },
      {
        heading: 'Severity',
        body: 'Each flagged asset is high, medium or low. Severity usually rises with cost or with the size of the difference, and the exact bands for every test are under "Exact rule" in section 4. Severity orders your follow-up; it does not measure misstatement.',
      },
    ],
    caution: {
      title: 'A flag is a prompt for follow-up, not a misstatement.',
      body: 'Fully depreciated tools still in daily use, or ten identical laptops bought on the same day, are expected. What matters is whether each flag can be explained from your understanding of the entity and its asset records.',
    },
  },
  nextSteps: [
    { title: 'Fully depreciated assets', body: 'The auditor may consider obtaining a listing of fully depreciated assets still in productive use, and evaluating whether management\'s useful life estimates remain reasonable (ISA 540).' },
    { title: 'Depreciation above cost', body: 'The auditor may consider investigating over-depreciation for calculation errors or improper adjustments.' },
    { title: 'Lease indicators', body: 'The auditor may consider establishing whether flagged assets are right-of-use assets under ASC 842, and checking the lease classification, the amortization schedule, and whether the asset is in the entity\'s lease schedule.' },
    { title: 'Cost outliers', body: 'The auditor may consider obtaining supporting documentation for statistically unusual asset costs, and checking whether they reflect actual purchase prices and proper capitalization treatment.' },
  ],
  limits: [
    'It does not measure impairment or inspect assets.',
    'It does not classify leases. A lease keyword only suggests that the lease accounting is worth confirming.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It tests the file you upload. Completeness of the register is for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
