import type { ToolGuide } from './types'

/** Segregation of Duties — reviewed against `backend/sod_engine.py`, `components/sod/*` and METHODOLOGY_SOURCES. */
export const SOD_GUIDE: ToolGuide = {
  toolKey: 'sod_checker',
  steps: {
    load: 'Drop in two CSV files: users with their roles, and roles with their permissions. Templates are on the page.',
    generate: 'Every user is checked against the eleven conflict rules, using all the permissions from all of their roles.',
    interpret: 'Read the user risk tiers, then each conflict and the roles that cause it. The reference guide explains every rule.',
  },
  whatItDoes: [
    'You upload two exports from your access system: which roles each user holds, and which permissions each role grants. Paciolus combines them into each user\'s full set of permissions and checks it against eleven pairs of duties that are usually kept apart, such as creating vendors and entering their invoices, or creating and posting journal entries.',
    'You get a list of users with a conflict count and a risk tier, every conflict with the permissions and roles that trigger it, a suggested mitigating control for each rule, and a list of permissions that no rule recognised.',
  ],
  whyItMatters: {
    intro: 'When one person can both start and finish a transaction, an error or an irregular item can pass without anyone else seeing it. Keeping incompatible duties apart is a basic control activity, and the auditor\'s understanding of internal control includes how access is granted.',
    standards: [
      { code: 'COSO 2013', why: 'The internal control framework most US entities use. It treats segregation of incompatible duties as part of the control activities an entity selects and develops.' },
      { code: 'ISA 315', why: 'Requires the auditor to obtain an understanding of the entity\'s system of internal control, including control activities, as part of identifying and assessing the risks of material misstatement.' },
      { code: 'SOC 1', why: 'Reports on controls at a service organization often cover logical access and segregation of duties. This analysis can support that work; it is not a procedure SOC 1 requires.' },
      { code: 'ISA 265', why: 'Sets out how the auditor communicates deficiencies in internal control. Deciding whether a conflict is a deficiency, and how serious it is, stays with the auditor.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Users file: user ID, user name, and every role the user holds (separated by |)',
      'Roles file: role code, and every permission the role grants (separated by |)',
    ],
    notes: [
      'The rules look for specific permission codes, such as vendor_create, ap_invoice_create or je_post. Upper case and spaces are normalised, but other spellings (for example AP-INVOICE-CREATE) are not recognised. Map your system\'s permission names to these codes before you upload; the template shows the format.',
      'A user listed on several rows is treated as one person holding all of those roles.',
    ],
  },
  checks: {
    'AP-01 Vendor master + invoice': 'One user can set up a vendor and also enter or post that vendor\'s invoices.',
    'AP-02 Invoice + payment release': 'One user can enter a supplier invoice and also release or post the payment for it.',
    'AP-03 Payment + bank reconciliation': 'One user can release payments and also reconcile the bank account those payments come out of.',
    'JE-01 Create + post/approve': 'One user can create a journal entry and also post or approve it without anyone else reviewing it.',
    'JE-02 Post + period close': 'One user can post journal entries and also run the period close.',
    'PR-01 Employee master + payroll payment': 'One user can add an employee and also release payroll payments.',
    'PR-02 Rate change + payroll payment': 'One user can change pay rates and also release payroll payments.',
    'REV-01 Customer create + credit memo': 'One user can set up a customer and also issue or approve credit memos.',
    'REV-02 Invoice + cash application': 'One user can raise customer invoices and also apply the cash received against them.',
    'INV-01 Custody + inventory adjustment': 'One user has physical custody of inventory and can also adjust counts or write stock off.',
    'ADM-01 User admin + transactions': 'A system administrator who also holds transaction permissions such as entering invoices, creating journal entries, releasing payroll or issuing credit memos.',
    'Effective permissions': 'Each user is checked on everything they can do across all their roles, and any permission no rule mentions is listed so a naming mismatch is not mistaken for a result with no conflicts.',
    'User risk tier': 'Each user gets a score from their conflicts and a tier of High, Moderate or Low; any high-severity conflict makes the user High.',
  },
  reading: {
    quick: [
      'First check the list of permissions not recognised by any rule. If it is long, fix the naming and run again before reading anything else.',
      'Then read the per-user tiers. High means at least one high-severity conflict or three or more medium ones.',
      'A conflict shows that the access exists, not that it was misused or that the control has failed. Concluding is your judgment.',
    ],
    sections: [
      {
        heading: 'The user risk tier',
        body: 'Each conflict carries the severity of its rule. A user\'s score is 3 for each high, 2 for each medium and 1 for each low conflict. The score places the user in one of three tiers:',
        bands: [
          { range: 'any HIGH conflict, or 6+', label: 'High', meaning: 'At least one high-severity combination, or three or more medium ones.', tone: 'high' },
          { range: '3 – 5', label: 'Moderate', meaning: 'Two medium-severity combinations.', tone: 'raised' },
          { range: 'below 3', label: 'Low', meaning: 'No conflict, or a single medium-severity one. Read Low users\' conflicts too.', tone: 'low' },
        ],
        footnote: 'The rule library, the severities, the weights and the tier cut-offs are Paciolus conventions. COSO 2013 prescribes none of them. All eleven built-in rules are high or medium severity.',
      },
      {
        heading: 'Each conflict',
        body: 'Every conflict names the rule, the user, the permissions that trigger it and the roles they come from. Fixing the role usually fixes the conflict for every user who holds it. Each conflict also carries a suggested mitigating control. The suggestion is a starting point; the tool does not test whether such a control exists or operates.',
      },
      {
        heading: 'Permissions not recognised',
        body: 'Permissions in your files that no rule mentions are listed above the results. They were not tested. If they are spelled differently from the rule codes, a user with a real conflict can appear clean.',
      },
    ],
    caution: {
      title: 'A conflict is an indicator, not a deficiency.',
      body: 'In a small finance team the controller may hold both create and post rights on journal entries because there is no one else, with the CFO reviewing every manual entry each month. What matters is whether a compensating control addresses the risk, and that is for you to evaluate.',
    },
  },
  nextSteps: [
    { title: 'High-tier users', body: 'The auditor may consider inquiring why the access was granted, whether it is still needed, and whether a compensating control such as an independent review exists and operates.' },
    { title: 'Conflicts that come from one role', body: 'You may consider reviewing the role design with the client, since removing a permission from one role can clear the conflict for every user who holds it.' },
    { title: 'Testing access in use', body: 'The auditor may consider comparing the conflicts with activity in the period, for example whether a user with create and post rights actually posted their own journal entries.' },
    { title: 'Permissions not recognised', body: 'You may consider mapping the client\'s permission names to the rule codes and running the analysis again before relying on a result with no conflicts.' },
  ],
  limits: [
    'It does not evaluate compensating controls or test whether the suggested mitigations exist or operate.',
    'It does not classify control deficiencies. Under ISA 265 that is the auditor\'s judgment.',
    'It does not show whether access was used. It reads permissions, not transactions or system logs.',
    'It tests the files you upload. Whether they are a complete and current export of the access system is for you to establish.',
    'It does not keep your files. They are read in your browser; only the rows are sent for analysis, processed in memory and not kept after analysis.',
  ],
}
