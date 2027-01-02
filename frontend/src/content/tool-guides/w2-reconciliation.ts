import type { ToolGuide } from './types'

/** W-2 / W-3 Reconciliation — reviewed against `backend/w2_reconciliation_engine.py`, `components/w2Reconciliation/*` and METHODOLOGY_SOURCES. */
export const W2_RECONCILIATION_GUIDE: ToolGuide = {
  toolKey: 'w2_reconciliation',
  steps: {
    load: 'Drop in the payroll year-to-date CSV, and the draft W-2 and Form 941 CSVs if you have them. Choose the tax year.',
    generate: 'Each employee\'s draft W-2 is compared with payroll and with the year\'s statutory limits; the 941 quarters are totalled and compared.',
    interpret: 'Read the checks not run first, then the employee discrepancies and the Form 941 mismatches.',
  },
  whatItDoes: [
    'You upload payroll year-to-date totals for each employee. Paciolus compares them with the draft W-2s box by box, recomputes Social Security and Medicare tax from the wages, and checks wages and contributions against the statutory limits for the tax year you choose.',
    'If you add the four quarterly Forms 941, their total is compared with payroll and with the W-3 totals of the draft W-2s. You get the W-3 totals, a list of employee discrepancies with the expected and actual amounts, a list of Form 941 mismatches, and a list of checks that could not run.',
  ],
  whyItMatters: {
    intro: 'Employers must give each employee a Form W-2 and send copies to the Social Security Administration with a Form W-3. The W-2s, the W-3 and the four quarterly Forms 941 should all agree with payroll. Differences found before filing avoid corrected forms later; for an auditor, the same comparison is evidence about payroll expense and the related liabilities.',
    standards: [
      { code: 'IRC §6051', why: 'The Internal Revenue Code section that requires an employer to furnish each employee a written statement of wages and taxes withheld — the Form W-2.' },
      { code: 'Form W-2', why: 'The statement itself. Its boxes 1 to 6 and the box 12 codes are what the tool compares with payroll.' },
      { code: 'Form W-3', why: 'The transmittal that totals all of an employer\'s W-2s. The tool computes it as the sum of your draft W-2s.' },
      { code: 'Form 941', why: 'The employer\'s quarterly federal tax return. The four quarters together should agree with the year\'s payroll and with the W-3.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Payroll file: employee ID and name, with year-to-date federal wages, federal withholding, Social Security wages and tax, and Medicare wages and tax',
      'The tax year, chosen on the page',
    ],
    optional: [
      { column: 'Draft W-2 file', usedFor: 'box-by-box comparison with payroll, and the W-3 totals' },
      { column: 'Form 941 file (four quarters)', usedFor: 'comparison of the year\'s 941 totals with payroll and the W-3' },
      { column: 'Age at year end', usedFor: 'the age-based catch-up limits for 401(k), SIMPLE IRA and HSA contributions' },
      { column: 'HSA contributions and coverage tier', usedFor: 'the HSA contribution limit' },
      { column: '401(k) or SIMPLE IRA deferrals and plan type', usedFor: 'the elective deferral limits' },
    ],
    notes: [
      'Statutory limits are applied for the tax year you choose. The list shows the years with figures built in; a year awaiting sign-off is shown but cannot be chosen. Every figure it applies links to the document it was read from. Another year is refused rather than run on the wrong figures.',
      'Without draft W-2s, the limit checks still run on the payroll figures, but there is no W-3 and no box-by-box comparison.',
    ],
  },
  checks: {
    'Statutory limits by tax year': 'Every limit is taken from the tax year you choose; a year without signed-off figures is refused rather than run on another year\'s limits.',
    'Social Security wage base': 'Social Security wages in box 3 must not exceed the year\'s wage base, a statutory figure set each year.',
    'Social Security and Medicare tax': 'Box 4 and box 6 are recomputed from the wages at the statutory rates, including the Additional Medicare Tax on wages over $200,000.',
    'Draft W-2 versus payroll': 'Boxes 1 to 6 and box 12 codes D, S and W on each draft W-2 are compared with the employee\'s payroll year-to-date figures.',
    'Difference tolerance and severity': 'Differences within your tolerance ($1.00 by default) are ignored; larger ones are medium, and those over 100 times the tolerance are high.',
    '401(k) elective deferral limit': '401(k) deferrals above the year\'s statutory limit, plus any age-based catch-up the employee qualifies for, are flagged.',
    'SIMPLE IRA deferral limit': 'SIMPLE IRA deferrals above the year\'s statutory limit are flagged; the catch-up part is reported as not run when its figure or the employee\'s age is missing.',
    'HSA contribution limit': 'HSA contributions above the year\'s statutory limit for the employee\'s coverage tier are flagged; the age-55 catch-up is reported as not run when it cannot be applied, and the whole check when contributions have no coverage tier.',
    'Form 941 quarters versus payroll and the W-3': 'The four quarterly 941s are added up and compared with payroll and the W-3; this runs only with exactly one 941 for each quarter. Payroll Social Security wages are capped at the wage base for each employee first, as the 941 is.',
  },
  reading: {
    quick: [
      'Start with "Checks Not Run". It says which comparisons could not be made and why, so a short list of discrepancies is not mistaken for full coverage.',
      'Then read the employee discrepancies, high severity first. Each shows the expected amount, the actual amount and the difference.',
      'A discrepancy is a difference to explain before filing, not a filing error. Concluding on it is your judgment.',
    ],
    sections: [
      {
        heading: 'Severity',
        body: 'Each discrepancy and each Form 941 mismatch is ranked by the size of the difference against your tolerance:',
        bands: [
          { range: 'within tolerance', label: 'Not shown', meaning: 'Treated as rounding. Default tolerance $1.00.', tone: 'low' },
          { range: 'up to 100× tolerance', label: 'Medium', meaning: 'A difference worth explaining. Up to $100 at the default tolerance.', tone: 'raised' },
          { range: 'over 100× tolerance', label: 'High', meaning: 'A larger difference. Above $100 at the default tolerance.', tone: 'high' },
        ],
        footnote: 'The tolerance and the 100× boundary are Paciolus conventions. Amounts over a statutory limit are flagged high whatever their size. A low-severity line notes that an employee crossed the Additional Medicare threshold; it is information, not a difference.',
      },
      {
        heading: 'The W-3 totals and the Form 941 mismatches',
        body: 'The W-3 totals are the sum of your draft W-2s. The Form 941 mismatches compare the four-quarter total of each 941 figure with payroll and, when you supplied drafts, with the W-3. A figure that one quarter leaves blank is not compared, and a missing or duplicated quarter stops the comparison and is reported under Checks Not Run.',
      },
    ],
    caution: {
      title: 'A discrepancy is a difference to explain, not an error.',
      body: 'Draft W-2s prepared before the last December pay run will differ from a payroll export taken after it, for every employee paid in that run. The difference is timing, and it disappears when both come from the same cut-off. What matters is which side is correct at filing.',
    },
  },
  nextSteps: [
    { title: 'Box differences', body: 'You may consider tracing the employee\'s figures to the payroll register and pay-period detail to establish which side is correct before the W-2 is filed.' },
    { title: 'Contributions over a limit', body: 'You may consider confirming the employee\'s age and coverage, and discussing with the plan administrator whether a corrective distribution or withdrawal is needed.' },
    { title: 'Form 941 mismatches', body: 'You may consider reconciling each quarter\'s 941 to the payroll register for that quarter, to find which quarter carries the difference.' },
    { title: 'Payroll audit procedures', body: 'The auditor may consider using agreed totals as evidence for payroll expense and withholding liabilities, alongside other payroll procedures.' },
  ],
  limits: [
    'It does not prepare or file W-2s, W-3s, Forms 941 or corrected forms, and it is not tax advice.',
    'It does not decide which figure is correct when payroll and a draft W-2 disagree.',
    'It does not check state or local wages and taxes, or box 12 codes other than D, S and W.',
    'It uses the statutory limits for the tax years built in. Verify each figure against its source before relying on it.',
    'It does not keep your files. They are read in your browser; only the rows are sent for analysis, processed in memory and not kept after analysis.',
  ],
}
