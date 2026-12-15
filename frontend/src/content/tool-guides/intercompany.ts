import type { ToolGuide } from './types'

/** Intercompany Elimination — reviewed against `backend/intercompany_elimination_engine.py`, `components/intercompany/*` and METHODOLOGY_SOURCES. */
export const INTERCOMPANY_GUIDE: ToolGuide = {
  toolKey: 'intercompany_elimination',
  steps: {
    load: 'Drop in one CSV with the trial balances of every entity in the group, one row per account. Start from the template.',
    generate: 'Intercompany accounts are found, matched entity to entity, and elimination entries are proposed for the pairs that agree.',
    interpret: 'Read the mismatches first, then the proposed entries and the consolidation worksheet.',
  },
  whatItDoes: [
    'You upload the trial balances of two or more entities in one file. Paciolus finds the intercompany accounts — balances due to and from other group entities, intercompany revenue and expense, management fees — and matches each one with the other entity\'s side.',
    'Where both sides agree within your tolerance, it proposes an elimination entry. Where they do not, it lists the pair as a mismatch for you to reconcile. You get a consolidation worksheet showing entity totals, eliminations and consolidated totals.',
  ],
  whyItMatters: {
    intro: 'Consolidated financial statements present the group as one economic entity, so balances and transactions between group entities must be removed in full. If the two sides of an intercompany balance do not agree, the elimination cannot be made cleanly, and the difference needs to be explained before the consolidation is final.',
    standards: [
      { code: 'ASC 810', why: 'The US GAAP consolidation standard. It requires intercompany balances and transactions to be eliminated in preparing consolidated financial statements.' },
      { code: 'IFRS 10', why: 'The IFRS equivalent. It requires intragroup assets, liabilities, income, expenses and cash flows to be eliminated in full on consolidation.' },
      { code: 'ISA 600', why: 'Covers audits of group financial statements, including the auditor\'s work on the consolidation process. Unreconciled intercompany balances are one of the matters the group engagement team may follow up.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Entity ID and entity name (at least two entities)',
      'Account name or code',
      'Debit and credit balances',
    ],
    optional: [
      { column: 'Counterparty entity', usedFor: 'states which entity the other side of an account is, instead of reading it from the account name' },
    ],
    notes: [
      'Without a counterparty column, accounts are found by name: phrases such as "due from", "due to", "intercompany receivable", "IC AP", "management fee" or "investment in subsidiary". Generic phrases such as "due to" also need another entity\'s name or ID in the account name. Account names that use none of these phrases are treated as third-party accounts.',
      'You can set the reconciliation tolerance on the page. The default of $1.00 is a Paciolus convention that allows for small cut-off residuals.',
    ],
  },
  checks: {
    'Full elimination of intercompany balances': 'Balances and transactions between group entities are removed: receivables against payables, revenue against expense.',
    'Identifying intercompany accounts': 'An account counts as intercompany when its name uses an intercompany phrase and, for generic phrases, names another entity in the file — or when you fill in its counterparty.',
    'Pair matching': 'Each intercompany line is matched with one line on the other entity\'s side: first pairs that agree, then pairs that do not; anything left over is reported as missing its other side or booked in the wrong direction.',
    'Reconciliation tolerance': 'A pair agrees when the two sides net to within the tolerance you set, $1.00 by default.',
    'Elimination entries': 'One proposed entry for each pair that agrees, reversing both sides; pairs that do not agree get no entry and are listed for you to reconcile.',
  },
  reading: {
    quick: [
      'Start with the mismatch count. Every mismatch is a balance that has no elimination entry yet.',
      'Then review the proposed elimination entries. Each one reverses a pair that agreed within your tolerance.',
      'The worksheet shows the effect of the proposed entries only. Whether the consolidation is complete is your judgment.',
    ],
    sections: [
      {
        heading: 'The three kinds of mismatch',
        body: 'No Reciprocal: one entity booked an intercompany balance and no matching account was found on the other side, or the counterparty is not one of the entities in the file. Amount Mismatch: both sides are booked, but they differ by more than the tolerance. Direction Mismatch: both sides are booked in the same direction, for example both as a receivable.',
      },
      {
        heading: 'Elimination entries and the worksheet',
        body: 'Each proposed entry debits and credits the two intercompany accounts of a matched pair, for the smaller of the two amounts. The worksheet then shows, for each entity and in total, the debits and credits before elimination, the eliminations, and the consolidated amounts.',
      },
    ],
    caution: {
      title: 'A mismatch is a reconciling item, not an error.',
      body: 'A parent that recorded a $12,000 management fee on 31 December while the subsidiary booked it on 2 January shows an Amount Mismatch at year end. Goods or cash in transit, and balances held in different currencies, produce the same pattern. What matters is whether each difference can be explained and resolved.',
    },
  },
  nextSteps: [
    { title: 'Amount mismatches', body: 'You may consider obtaining intercompany confirmations or statements from both entities and identifying the reconciling items, such as cut-off, in-transit items or exchange differences.' },
    { title: 'No reciprocal balance', body: 'You may consider checking whether the other entity recorded the item under a name the tool did not recognise, and adding the counterparty column if so.' },
    { title: 'Direction mismatches', body: 'You may consider reviewing the underlying entries on both sides to establish which entity should carry the receivable and which the payable.' },
    { title: 'Before relying on the worksheet', body: 'The auditor may consider whether all group entities and all intercompany accounts are included, and whether investment, equity and other consolidation entries have been made separately.' },
  ],
  limits: [
    'It does not decide which entities belong in the group or whether control exists.',
    'It does not compute investment-in-subsidiary, equity, goodwill or non-controlling interest eliminations, and does not assert that the consolidation is complete.',
    'It does not translate foreign-currency balances. Amounts are used as you enter them.',
    'It does not post or resolve mismatches. Pairs outside the tolerance get no entry until you reconcile them.',
    'It does not keep your file. It is read in your browser; only the rows are sent for analysis, processed in memory and not kept after analysis.',
  ],
}
