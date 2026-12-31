import type { ToolGuide } from './types'

/** Statistical Sampling — reviewed against `backend/sampling_engine.py`, the tool page and METHODOLOGY_SOURCES. */
export const STATISTICAL_SAMPLING_GUIDE: ToolGuide = {
  toolKey: 'statistical_sampling',
  steps: {
    load: 'Design: upload the population and set your parameters. Evaluate: upload the tested sample with audited amounts.',
    generate: 'Design sizes and selects the sample. Evaluate projects the errors and computes the upper error limit.',
    interpret: 'Read the sample size and selection; after testing, compare the upper error limit with tolerable misstatement.',
  },
  whatItDoes: [
    'The tool works in two stages. In Design, you upload the population, for example a list of receivable balances, and set the confidence level, tolerable misstatement and expected misstatement. Paciolus computes the sample size and selects the items by monetary unit sampling (MUS) or simple random selection, with optional 100% testing of high-value items.',
    'You then test the selected items and record the audited amount for each one in the downloaded selection file. In Evaluate, you upload that file. Paciolus computes each misstatement, projects the misstatements to the population, and compares the upper error limit with your tolerable misstatement.',
  ],
  whyItMatters: {
    intro: 'When the auditor tests less than the whole population, the standards ask for a sample designed so its result can be projected, and for sampling risk to be considered when the result is evaluated.',
    standards: [
      { code: 'ISA 530', why: 'Governs the design, size and selection of audit samples and the evaluation of their results, including projecting misstatements to the population.' },
      { code: 'AS 2315', why: 'The PCAOB standard on audit sampling, covering the same ground in audits of issuers.' },
      { code: 'AU-C 530', why: 'The US standard on audit sampling for audits of non-public entities.' },
      { code: 'AICPA Audit Sampling Guide', why: 'The source of the MUS reliability and expansion factors Paciolus uses, and of the rule that overstatements and understatements are evaluated separately.' },
      { code: 'ISA 450', why: 'Deals with evaluating the misstatements identified during the audit. Projected misstatement from a sample is part of what the auditor accumulates and evaluates.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Design: one row per item, with its recorded (book) amount',
      'Evaluate: the selection file, with the recorded and audited amount for each sampled item',
    ],
    optional: [
      { column: 'Item ID', usedFor: 'traceable selections and an error list by item' },
      { column: 'Description', usedFor: 'a description beside each selected item' },
      { column: 'Stratification threshold', usedFor: '100% testing of items at or above the amount you set' },
      { column: 'Sample size override (random selection)', usedFor: 'your own sample size instead of the computed one' },
    ],
    notes: [
      'Confidence, tolerable misstatement and expected misstatement are your judgments. Paciolus computes from them; it does not set them.',
      'At least 5 non-zero items are needed; zero-amount items are left out. That minimum is a Paciolus convention.',
      'Negative balances are left out of MUS selection and reported, so you can test them as a separate group.',
      'After a design, Proceed to Evaluation carries your parameters to the Evaluate tab, with the threshold and the high-value total. If you evaluate a stratified sample without a design, enter both; the selection CSV shows them.',
    ],
  },
  checks: {
    'Confidence levels': 'The confidence level you choose, from the supported levels (95% by default). An unsupported level is refused, not approximated.',
    'MUS sample size': 'The sampling interval and sample size, from tolerable misstatement, expected misstatement and the confidence level.',
    'MUS selection': 'One item every interval of dollars, from a random start, so larger items are more likely to be picked.',
    'High-value stratum': 'Items at or above the threshold you set are all tested; the rest are sampled. In the evaluation, misstatements in the high-value items are added as found, and only those in the sampled items are projected, to the value of the rest.',
    'Random selection sample size': 'For random selection, the sample size you enter, or one computed with the MUS formula.',
    'Minimum population': 'Populations with fewer than 5 non-zero items are declined, with a suggestion to use other procedures.',
    'Misstatement and tainting': 'Each item\'s misstatement (recorded minus audited) and its tainting, the misstatement as a share of the recorded amount. Rows with no readable audited amount are counted as unassessed, not as errors.',
    'MUS evaluation (upper error limit)': 'The upper error limit: basic precision, plus the projected misstatement, plus an allowance for sampling risk. PASS when it does not exceed tolerable misstatement.',
    'Zero-error samples': 'A sample with no errors still reports basic precision, the sampling risk that remains.',
    'Overstatements and understatements': 'Overstatements and understatements are bounded separately and never netted against each other.',
    'Random selection evaluation': 'For random selection, the misstatement is projected by ratio to the population (to the remainder, if the sample is stratified) and a precision allowance is added. PASS when the total does not exceed tolerable misstatement.',
  },
  reading: {
    quick: [
      'Design: read the sample size, the sampling interval (MUS) and any high-value items selected in full.',
      'Evaluate: compare the upper error limit with tolerable misstatement. PASS means neither the overstatement nor the understatement limit exceeds it.',
      'PASS or FAIL is an input to your evaluation, not a conclusion on the population. Concluding is your judgment.',
    ],
    sections: [
      {
        heading: 'The design summary',
        body: 'It shows the population size and value, the sample size, the method, the confidence level, tolerable misstatement and, for MUS, the sampling interval. With a stratification threshold, a table splits the population into the high-value stratum, tested in full, and the remainder, which is sampled. Download the selection as CSV: it has a blank Audited Amount column for your results, and the figures the evaluation asks for, such as the sampling interval.',
      },
      {
        heading: 'The evaluation',
        body: 'Say how the sample was selected; for MUS, enter the sampling interval it was selected with. Without one, the interval is the value sampled divided by the number of items sampled, and the result says so. The summary shows errors found, total misstatement, projected misstatement, basic precision and, for MUS, the incremental allowance. Together these make the upper error limit. When understatements are present, a separate limit is shown for them. For a stratified sample, a table shows what was tested, found and projected in each stratum. The error table lists each item\'s recorded and audited amounts, misstatement and tainting.',
        bands: [
          { range: 'upper limit ≤ tolerable', label: 'PASS', meaning: 'Neither limit exceeds tolerable misstatement. Weigh the result with your other evidence.', tone: 'low' },
          { range: 'upper limit > tolerable', label: 'FAIL', meaning: 'At least one limit exceeds tolerable misstatement. The auditor may consider expanding the sample or other procedures.', tone: 'high' },
        ],
        footnote: 'Comparing the upper error limit with tolerable misstatement follows ISA 530 and the AICPA guide. The label does not conclude on the population.',
      },
    ],
    caution: {
      title: 'A PASS does not mean the population is free of misstatement.',
      body: 'With no errors at all, the upper error limit still equals basic precision, the sampling risk that remains. And one large error in a small item can lead to a FAIL. What matters is the nature and cause of each error, and the other evidence you hold.',
    },
  },
  nextSteps: [
    { title: 'Errors in the sample', body: 'The auditor may consider obtaining, for each exception identified in the sample, the source document and management explanation, and evaluating whether the exception represents an isolated error or a systematic control deviation.' },
    { title: 'Projected misstatement', body: 'The auditor may consider evaluating the projected misstatement against tolerable misstatement. Where projected misstatement approaches or exceeds tolerable misstatement, it may also consider expanding the sample or performing alternative procedures.' },
    { title: 'Unassessed items', body: 'The auditor may consider completing the audited amount for every selected item before relying on the evaluation. A warning appears when more than 10% of rows are unassessed, a Paciolus convention.' },
    { title: 'Negative balances', body: 'The auditor may consider testing the negative-balance items left out of MUS selection as a separate group.' },
  ],
  limits: [
    'It does not set confidence, tolerable misstatement or expected misstatement. Those are your judgments.',
    'It does not conclude on the population. PASS or FAIL is an input to your evaluation.',
    'It does not test the selected items. Obtaining evidence for each one is your work.',
    'The random-selection evaluation is a simplified ratio projection chosen by Paciolus, not the classical-variables method.',
    'It does not keep your file. Uploaded files are processed in memory and not kept after analysis.',
  ],
}
