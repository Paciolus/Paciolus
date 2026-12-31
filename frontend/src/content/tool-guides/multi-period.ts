import type { ToolGuide } from './types'

/** Multi-Period Comparison — reviewed against `backend/multi_period_comparison.py`, the tool page and METHODOLOGY_SOURCES. */
export const MULTI_PERIOD_GUIDE: ToolGuide = {
  toolKey: 'multi_period',
  steps: {
    load: 'Drop in the prior and current trial balances, and a budget if you have one. Enter materiality.',
    generate: 'Accounts are matched across the files, and every movement is measured and rated.',
    interpret: 'Read the material and significant movements first, then the lead-sheet view.',
  },
  whatItDoes: [
    'You upload two trial balances, prior and current, and optionally a budget or forecast. Paciolus matches the accounts by name across the files and measures each account\'s change in dollars and in percent.',
    'Each movement gets a type (new, closed, sign change, increase, decrease or unchanged) and a rating of Material, Significant or Minor. The results are also grouped by lead sheet. With a budget, you also see favourable and unfavourable variances against it.',
  ],
  whyItMatters: {
    intro: 'Comparing balances with the prior period and with budgets is one of the most common analytical procedures. It points the auditor to accounts that moved more, or less, than expected.',
    standards: [
      { code: 'ISA 520', why: 'Covers analytical procedures used as substantive procedures and near the end of the audit. The comparison supplies the movements; developing the expectation and evaluating the differences stay with the auditor.' },
      { code: 'AS 2305', why: 'The PCAOB standard on substantive analytical procedures, which rest on the auditor\'s own expectations. The comparison shows the movements those expectations are tested against.' },
    ],
  },
  whatYouNeed: {
    required: [
      'A prior-period trial balance',
      'A current-period trial balance',
      'Each with account names and Debit and Credit columns, as for Trial Balance Diagnostics',
    ],
    optional: [
      { column: 'A budget or forecast file', usedFor: 'the three-way view, with favourable and unfavourable budget variances' },
    ],
    notes: [
      'Accounts are matched by name, so the same account should carry the same name in every file.',
      'Materiality starts at $500 on this page. Enter your own figure before you compare.',
      'When you enter materiality, a change smaller than a clearly-trivial floor is rated Minor. The floor is the linked engagement\'s clearly-trivial amount, or otherwise 5% of the materiality you entered — a Paciolus convention.',
    ],
  },
  checks: {
    'Account matching': 'Accounts are paired across the files by name. Rows that end up with the same name are added together, in the budget as well. When names written differently in one file are combined this way, they are listed above the results, in the memo and in the CSV. Rows with exactly the same name are added together when the file is read.',
    'Variance formula': 'The change in dollars, and the change as a percentage of the prior balance. Each account is read on its own balance: sales returns or accumulated depreciation that grew are shown as an increase. No percentage is shown when the prior balance is zero.',
    'Material movement': 'A change at or above the materiality you enter.',
    'Significant movement': 'Below materiality, a change of $10,000 or more, or of 10% or more. Anything smaller is Minor.',
    'New, closed and sign-change accounts': 'Accounts that appear, disappear, or flip between debit and credit. They are rated at least Significant, and Material when the change reaches materiality.',
    'Dormant accounts': 'Accounts with a zero balance in both periods, listed so you can confirm whether they are still needed.',
    'Budget variance direction': 'With a budget, income and expense variances are marked favourable or unfavourable by the nature of the account. Balance-sheet variances are neutral.',
    'Comparison as an analytical procedure': 'Movements are grouped by lead sheet, so you can compare them with your expectations area by area.',
  },
  reading: {
    quick: [
      'Start with the counts of material and significant movements next to the download buttons.',
      'Then filter the table to Material and Significant, and read new, closed and sign-change accounts first.',
      'A large movement is a prompt for inquiry, not a misstatement. Your expectation decides what is unusual.',
    ],
    sections: [
      {
        heading: 'Significance',
        body: 'Every movement is rated on its absolute change:',
        bands: [
          { range: 'at or above materiality', label: 'Material', meaning: 'The change reaches the materiality you entered.', tone: 'high' },
          { range: '$10,000 or 10% and above', label: 'Significant', meaning: 'Below materiality, but large in dollars or in percent.', tone: 'raised' },
          { range: 'below both', label: 'Minor', meaning: 'Small in dollars and in percent, or under the clearly-trivial floor.', tone: 'neutral' },
        ],
        footnote: 'Materiality is your input. The 10% and $10,000 levels and the clearly-trivial floor are Paciolus conventions.',
      },
      {
        heading: 'Movement types',
        body: 'Each account is New (only in the current period), Closed (only in the prior period), Sign Change (flipped between debit and credit), Increase, Decrease or Unchanged. In the three-way view, Budget Only marks a budget line with no actual balance in either period. The header also counts dormant accounts, and accounts whose type differs between the two files.',
      },
      {
        heading: 'Out-of-balance periods',
        body: 'If a file\'s debits and credits differ by a cent or more, a banner above the results says so. Movements drawn from an out-of-balance file need extra care.',
      },
    ],
    caution: {
      title: 'A movement is a prompt for inquiry, not a misstatement.',
      body: 'A new loan account after a refinancing, or higher revenue after an acquisition, will show as large movements. What matters is whether each movement agrees with what you expected from your understanding of the entity.',
    },
  },
  nextSteps: [
    { title: 'Significant movements', body: 'The auditor may consider obtaining management\'s explanation for significant period-over-period balance changes and corroborating explanations with supporting documentation (contracts, invoices, board minutes).' },
    { title: 'New accounts', body: 'The auditor may consider investigating accounts appearing for the first time, checking for proper chart-of-accounts authorization, and checking whether the underlying transactions are properly classified.' },
    { title: 'Closed accounts', body: 'The auditor may consider investigating accounts with prior-period balances that are now zero and establishing whether the elimination reflects legitimate business changes or potential reclassification errors.' },
    { title: 'Sign changes', body: 'The auditor may consider investigating the sign change and establishing whether the change represents a legitimate reclassification, a correcting entry, or an error.' },
  ],
  limits: [
    'It does not set expectations. It shows the movements; deciding what was expected is the auditor\'s work.',
    'It matches accounts by name only. An account renamed between periods shows as one closed and one new account.',
    'It does not conclude that a misstatement or fraud occurred.',
    'It compares the files you upload. Completeness and accuracy of each trial balance are for you to establish.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
