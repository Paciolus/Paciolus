import type { ToolGuide } from './types'

/** Book-to-Tax Reconciliation — reviewed against `backend/book_to_tax_engine.py`, `components/bookToTax/*` and METHODOLOGY_SOURCES. */
export const BOOK_TO_TAX_GUIDE: ToolGuide = {
  toolKey: 'book_to_tax',
  steps: {
    load: 'Enter book pretax income, total assets, the tax rates and the opening deferred tax balances, then list the adjustments.',
    generate: 'The adjustments are split into permanent and temporary, taxable income is bridged, and the deferred tax and provision are computed.',
    interpret: 'Read the Schedule M-1 bridge, then the deferred tax roll-forward and the provision, including any notes on what is not complete.',
  },
  whatItDoes: [
    'You enter the year\'s book pretax income and each difference between book and tax treatment — meals, fines, tax-exempt interest, depreciation and so on. Pick an item from the built-in list to set its type and direction, or enter your own. Paciolus adds and subtracts the items to reach taxable income, laid out as on Schedule M-1.',
    'From the temporary differences and the federal and state rates you enter, it rolls the deferred tax asset and liability forward. It then computes current federal and state tax, total tax expense and the effective rate, and says whether the entity would file Schedule M-1 or M-3.',
  ],
  whyItMatters: {
    intro: 'A corporation\'s tax return starts from taxable income, not book income, and the return must show how one gets to the other. The financial statements must also carry an income tax provision that includes deferred taxes on temporary differences. The same list of book-tax differences drives both.',
    standards: [
      { code: 'Form 1120 Schedule M-1', why: 'The schedule on the corporate return that reconciles income per books with taxable income. The tool lays its bridge out in this form.' },
      { code: 'Form 1120 Schedule M-3', why: 'The more detailed reconciliation required of corporations with total assets of $10 million or more. The tool tells you which schedule applies; it does not prepare the M-3.' },
      { code: 'ASC 740', why: 'The US GAAP standard on income taxes. It requires current and deferred tax to be recognised, with deferred tax arising from temporary differences between book and tax bases.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Book pretax income',
      'Total assets (decides Schedule M-1 or M-3)',
      'Federal tax rate, entered as a decimal (0.21 for 21%)',
      'Each adjustment: a label, an amount, permanent or temporary, and add or subtract',
    ],
    optional: [
      { column: 'State tax rate', usedFor: 'current state tax, which is deducted before federal tax, and the combined rate for deferred tax' },
      { column: 'Opening deferred tax asset and liability', usedFor: 'a roll-forward from last year\'s balances rather than from zero' },
      { column: 'An item from the built-in list', usedFor: 'its type and usual direction filled in for you; prepaid expenses can go either way, so you choose' },
    ],
    notes: [
      'There is no file to upload. Everything is entered on the page.',
      'The built-in list reflects common Internal Revenue Code treatment. It is a convenience, not a ruling on your facts.',
    ],
  },
  checks: {
    'Schedule M-1 versus M-3': 'An entity with total assets of $10 million or more is labelled an M-3 filer, and a smaller one an M-1 filer.',
    'Taxable income bridge': 'Taxable income is book pretax income plus the additions and minus the subtractions, shown as permanent and temporary items.',
    'Permanent versus temporary catalog': 'A built-in list sorts common items into permanent differences, which never reverse, and temporary differences, which do; a listed item cannot be entered as the opposite type.',
    'Deferred tax roll-forward': 'The net temporary differences times the combined rate, federal + state × (1 − federal), give the year\'s deferred tax movement, which first reduces any deferred tax liability and then builds a deferred tax asset, or the reverse.',
    'Current tax and effective rate': 'State tax is taxable income (never below zero) times the state rate. Federal tax is taxable income less that state tax, times the federal rate. Total tax expense adds the deferred movement, and the effective rate divides it by book pretax income.',
  },
  reading: {
    quick: [
      'Start with the Schedule M-1 bridge: book pretax income, the four groups of adjustments, and taxable income.',
      'Then read the deferred tax roll-forward and the provision. A provision marked "not complete" lists what is missing.',
      'The output is a working-paper draft built from your entries. Whether each item and its treatment are right is your judgment.',
    ],
    sections: [
      {
        heading: 'The Schedule M-1 bridge',
        body: 'The bridge starts from book pretax income, which combines M-1 lines 1 and 2, so the federal income tax line shows zero. On the return, split it into net income and federal income tax per books. The dividends received deduction is not an M-1 item (it is line 29b of the return): when you enter one, a note gives the M-1 line 10 figure before it. Adjustments are grouped as permanent additions, temporary additions, permanent subtractions and temporary subtractions, and the result is taxable income. The Presentation figure above it says whether the entity is an M-1 or an M-3 filer.',
      },
      {
        heading: 'The deferred tax roll-forward and the provision',
        body: 'The roll-forward shows the opening asset and liability, the net temporary differences, the movement at the rate applied, and the closing balances. The provision shows current state tax, taxable income less state tax, current federal tax, the deferred expense, total tax expense and the effective rate. The notes under it say when the provision is not complete, for example in a loss year.',
      },
    ],
    caution: {
      title: 'An effective rate away from the statutory rate is not an error.',
      body: 'A company with $500,000 of book income and $40,000 of tax-exempt interest will show a lower effective rate than the same company without that interest, because the interest is never taxed. Permanent differences, state tax and the simplifications listed below all move the rate. What matters is whether each reconciling item is supported.',
    },
  },
  nextSteps: [
    { title: 'Each adjustment', body: 'You may consider agreeing each amount to its source — the fixed asset tax register, the meals and entertainment accounts, the reserve roll-forwards — and confirming its type on the facts.' },
    { title: 'Items outside the built-in list', body: 'You may consider documenting why each custom item is permanent or temporary, since the tool takes your classification as given.' },
    { title: 'Deferred tax balances', body: 'You may consider computing a valuation allowance assessment, any net operating loss effects, and differences between state and federal temporary differences separately, because the tool does not model them.' },
    { title: 'Audit of the provision', body: 'The auditor may consider comparing the draft with the entity\'s own provision and investigating differences in taxable income, rates and deferred balances.' },
  ],
  limits: [
    'It does not prepare or file a tax return, and it is not tax advice.',
    'It does not prepare Schedule M-3. It says when the entity is an M-3 filer and shows the bridge in the M-1 layout.',
    'It does not model net operating loss carryforwards, credits, valuation allowances, uncertain tax positions or temporary differences that differ between state and federal tax.',
    'It takes each adjustment and its classification as you enter them.',
    'It does not keep your inputs. They are processed in memory and not kept after analysis.',
  ],
}
