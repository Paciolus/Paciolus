import type { ToolGuide } from './types'

/** Cash Flow Projector — reviewed against `backend/cash_flow_projector_engine.py`, `components/cashFlowProjector/*` and METHODOLOGY_SOURCES. */
export const CASH_FLOW_PROJECTOR_GUIDE: ToolGuide = {
  toolKey: 'cash_flow_projector',
  steps: {
    load: 'Enter opening cash, a start date, the AR and AP aging buckets, and any recurring inflows and outflows.',
    generate: 'Cash is projected day by day for 90 days under base, stress and best scenarios.',
    interpret: 'Read each scenario card for a negative balance or a breach of your minimum, then the 30, 60 and 90-day summary.',
  },
  whatItDoes: [
    'You enter today\'s cash, what customers owe you and what you owe suppliers by age, and regular flows such as payroll, rent or loan payments. Paciolus estimates how much of each aging bucket will be collected or paid, spreads those amounts over the coming days, places the recurring flows on their dates, and tracks the balance for 90 days.',
    'It does this three times — base, stress and best — with different collection and payment assumptions. For each scenario you see whether and when cash goes negative, whether it falls below a minimum you set, the lowest balance and its day, totals at 30, 60 and 90 days, and which receivables and payables to look at first.',
  ],
  whyItMatters: {
    intro: 'A short-term cash forecast shows whether an entity can meet its obligations as they fall due, and how much room it has if customers pay later than expected. It supports liquidity planning and conversations with lenders. No standard prescribes this method; the forecast is an operational tool, and the auditing standards below explain where a forecast like this is relevant.',
    standards: [
      { code: 'ISA 570', why: 'Requires the auditor to evaluate management\'s assessment of the entity\'s ability to continue as a going concern. Cash flow forecasts are often part of that assessment, and the auditor considers whether their assumptions are supported.' },
      { code: 'AU-C 570', why: 'The US equivalent for audits of non-public entities, with the same focus on management\'s plans and the forecasts behind them.' },
    ],
  },
  whatYouNeed: {
    required: [
      'Opening cash balance',
      'Start date of the forecast',
      'AR aging: current, 1–30, 31–60, 61–90 and over 90 days',
      'AP aging: the same five buckets',
    ],
    optional: [
      { column: 'Minimum safe cash', usedFor: 'the breach flag for each scenario' },
      { column: 'Recurring flows', usedFor: 'payroll, rent, debt service or regular receipts on weekly, bi-weekly, monthly or quarterly dates — enter outflows as negative amounts' },
    ],
    notes: [
      'There is no file to upload. Everything is entered on the page.',
      'The collection rates, payment rates and timing for each scenario are Paciolus conventions and cannot be changed. The exact percentages are listed under each check below.',
    ],
  },
  checks: {
    'Forecast horizon': 'A day-by-day cash forecast for 90 days from your start date, summarised at 30, 60 and 90 days, under base, stress and best scenarios.',
    'AR collection rates': 'The share of each receivables aging bucket expected to be collected, lower in the stress scenario and higher in the best one, and lower for older buckets.',
    'AP payment rates': 'The share of each payables aging bucket paid within the 90 days; the stress scenario pays everything on schedule.',
    'Timing of collections and payments': 'Collections and payments from each bucket are spread evenly over a set number of days instead of landing on one date.',
    'Recurring flows': 'Each recurring inflow or outflow you enter is placed on its weekly, bi-weekly, monthly or quarterly dates. The horizon totals count receipts as inflow and payments as outflow, even when both fall on one day.',
    'Liquidity flags': 'For each scenario: the first day the balance goes negative, the lowest balance and its day, and whether it falls below your minimum safe cash.',
    'Collection priorities and AP deferral': 'Receivable buckets are ranked by the amount not expected to be collected, and payables the scenario leaves unpaid on schedule are listed as deferral candidates.',
  },
  reading: {
    quick: [
      'Start with the three scenario cards. "Goes negative" and "Min-safe-cash breach" are the two flags that matter most.',
      'Then read the horizon summary: inflow, outflow, ending balance and lowest balance at 30, 60 and 90 days.',
      'A projection is a sensitivity built from fixed assumptions, not a budget or a prediction. What it means for the entity is your judgment.',
    ],
    sections: [
      {
        heading: 'The three scenarios',
        body: 'Base assumes most current receivables are collected and most payables are paid. Stress collects less and pays all payables on schedule, so it shows the tightest position. Best collects more and pays a smaller share of each payables bucket on schedule. Payables a scenario does not pay on schedule are deferred, not forgiven: they are paid over the 30 days after their scheduled window.',
      },
      {
        heading: 'The flags and the daily detail',
        body: 'Each card shows whether the balance goes negative and on which day, whether it falls below your minimum safe cash, and how many collection priorities and deferral candidates there are. The day-by-day balances are in the CSV download.',
      },
    ],
    caution: {
      title: 'A negative day in the stress case is a sensitivity, not a shortfall.',
      body: 'A company with an unused credit line, or a large customer that always pays on day 31, can show a negative stress balance that never happens. The tool does not know about credit lines, customer-specific terms or planned financing. What matters is how the assumptions compare with what you know about the entity.',
    },
  },
  nextSteps: [
    { title: 'A negative or below-minimum balance', body: 'You may consider identifying the day and the flows that cause it, and what financing, collections or deferrals are available to cover it.' },
    { title: 'Collection priorities', body: 'You may consider focusing collection effort on the buckets with the most cash not expected to be collected, and checking the largest balances in them.' },
    { title: 'Comparing with management\'s forecast', body: 'The auditor may consider using the scenarios as an independent sensitivity when evaluating management\'s own cash flow forecast and its assumptions.' },
    { title: 'Inputs', body: 'You may consider agreeing the opening cash and the aging buckets to the bank reconciliation and the aged ledgers at the start date.' },
  ],
  limits: [
    'It does not assess going concern or conclude on liquidity. Those are management\'s and the auditor\'s judgments.',
    'It does not model credit lines, financing, customer-specific terms, taxes or capital spending unless you enter them as recurring flows.',
    'It does not let you change the scenario rates or timing; they are fixed Paciolus conventions.',
    'It is a forward-looking forecast, not a statement of cash flows under ASC 230.',
    'It does not keep your inputs. They are processed in memory and not kept after analysis.',
  ],
}
