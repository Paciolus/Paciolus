import { METHODOLOGY_SOURCES, type MethodologyRule } from '@/content/methodology-sources'

/**
 * Sprint 984: which Sources & Methodology rule each test result applies.
 *
 * The rule text, its kind of basis and its sources are the catalog's
 * (`methodology-sources.ts`), shown beside each result so every finding names the
 * rule it applies. Keys are the engines' `test_key` values; values are catalog
 * `test` names for that tool. `__tests__/RuleBasis.test.tsx` and `backend/tests/test_sprint984_rule_basis.py` check every name resolves.
 * One test can apply two catalog rules (JE month-end clustering).
 */
export const TEST_RULE_REFS: Readonly<Record<string, Readonly<Record<string, readonly string[]>>>> = {
  journal_entry_testing: {
    unbalanced_entries: ['T1 Unbalanced Entries'],
    missing_fields: ['T2 Missing Fields'],
    duplicate_entries: ['T3 Duplicate Entries'],
    round_amounts: ['T4 Round Dollar Amounts'],
    unusual_amounts: ['T5 Unusual Amounts'],
    benford_law: ['T6 Benford\'s Law'],
    weekend_postings: ['T7 Weekend Postings'],
    month_end_clustering: [
      'T8 Month-End Clustering (volume ratio)',
      'T8 Month-End Clustering (comparison with the client\'s own months)',
    ],
    single_user_high_volume: ['T9 Single-User High Volume'],
    after_hours_postings: ['T10 After-Hours Postings'],
    numbering_gaps: ['T11 Sequential Numbering Gaps'],
    backdated_entries: ['T12 Backdated Entries'],
    suspicious_keywords: ['T13 Suspicious Keywords'],
    reciprocal_entries: ['T14 Reciprocal Entries'],
    just_below_threshold: ['T15 Just-Below-Threshold'],
    account_frequency_anomaly: ['T16 Account Frequency Anomaly'],
    description_length_anomaly: ['T17 Description Length Anomaly'],
    unusual_account_combinations: ['T18 Unusual Account Combinations'],
    holiday_postings: ['T19 Holiday Postings'],
  },
  ap_testing: {
    exact_duplicate_payments: ['AP-T1 Exact Duplicate Payments'],
    missing_critical_fields: ['AP-T2 Missing Critical Fields'],
    check_number_gaps: ['AP-T3 Check Number Gaps'],
    round_dollar_amounts: ['AP-T4 Round Dollar Amounts'],
    payment_before_invoice: ['AP-T5 Payment Before Invoice'],
    fuzzy_duplicate_payments: ['AP-T6 Fuzzy Duplicate Payments'],
    invoice_number_reuse: ['AP-T7 Invoice Number Reuse'],
    unusual_payment_amounts: ['AP-T8 Unusual Payment Amounts'],
    weekend_payments: ['AP-T9 Weekend Payments'],
    high_frequency_vendors: ['AP-T10 High-Frequency Vendors'],
    vendor_name_variations: ['AP-T11 Vendor Name Variations'],
    just_below_threshold: ['AP-T12 Just-Below-Threshold'],
    suspicious_descriptions: ['AP-T13 Suspicious Descriptions'],
    invoice_without_po: ['AP-T14 Invoice Without PO'],
  },
  payroll_testing: {
    'PR-T1': ['PR-T1 Duplicate Employee IDs'],
    'PR-T2': ['PR-T2 Missing Critical Fields'],
    'PR-T3': ['PR-T3 Round Salary Amounts'],
    'PR-T4': ['PR-T4 Pay After Termination'],
    'PR-T5': ['PR-T5 Check Number Gaps'],
    'PR-T6': ['PR-T6 Unusual Pay Amounts'],
    'PR-T7': ['PR-T7 Pay Frequency Anomalies'],
    'PR-T8': ['PR-T8 Benford\'s Law on Gross Pay'],
    'PR-T9': ['PR-T9 Ghost Employee Indicators'],
    'PR-T10': ['PR-T10 Duplicate Bank Accounts / Addresses'],
    'PR-T11': ['PR-T11 Duplicate Tax IDs'],
    'PR-T12': ['PR-T12 Duplicate Employee Names'],
    'PR-T13': ['PR-T13 Gross-to-Net Reconciliation'],
  },
  revenue_testing: {
    large_manual_entries: ['RT-01 Large Manual Revenue Entries'],
    year_end_concentration: ['RT-02 Year-End Revenue Concentration'],
    round_revenue_amounts: ['RT-03 Round Amount Revenue Entries'],
    sign_anomalies: ['RT-04 Revenue Sign Anomalies'],
    unclassified_entries: ['RT-05 Unclassified Revenue Entries'],
    zscore_outliers: ['RT-06 Revenue Z-Score Outliers'],
    trend_variance: ['RT-07 Revenue Trend Variance'],
    concentration_risk: ['RT-08 Revenue Concentration Risk'],
    cutoff_risk: ['RT-09 Cut-Off Risk (period end)'],
    prior_period_timing: ['RT-09b Prior-Period Timing (period start)'],
    benford_law: ['RT-10 Benford\'s Law (first digit)'],
    duplicate_entries: ['RT-11 Duplicate Revenue Entries'],
    contra_revenue_anomalies: ['RT-12 Contra-Revenue Anomalies'],
    recognition_before_satisfaction: ['RT-13 Recognition Before Obligation Satisfaction (contract-aware)'],
    missing_obligation_linkage: ['RT-14 Missing Obligation Linkage (contract-aware)'],
    modification_treatment_mismatch: ['RT-15 Modification Treatment Mismatch (contract-aware)'],
    allocation_inconsistency: ['RT-16 Allocation Inconsistency (contract-aware)'],
    contract_validity: ['RT-17 Contract Data Completeness'],
  },
  ar_aging: {
    ar_sign_anomalies: ['AR-01 AR Balance Sign Anomalies (trial balance)'],
    ar_sl_negative_invoice: ['AR-01b Sub-ledger Negative Invoice'],
    missing_allowance: ['AR-02 Missing Allowance (contra-AR) Account'],
    negative_aging: ['AR-03 Negative Aging'],
    unreconciled_detail: ['AR-04 Unreconciled AR Detail'],
    bucket_concentration: ['AR-05 Aging Bucket Concentration'],
    past_due_concentration: ['AR-06 Past-Due Concentration'],
    allowance_adequacy: ['AR-07 Allowance Adequacy Ratio'],
    customer_concentration: ['AR-08 Customer Concentration'],
    dso_trend: ['AR-09 DSO Trend Variance'],
    rollforward_reconciliation: ['AR-10 Roll-Forward Reconciliation'],
    credit_limit_breaches: ['AR-11 Credit Limit Breaches'],
  },
  fixed_asset_testing: {
    fully_depreciated: ['FA-01 Fully Depreciated Assets'],
    missing_fields: ['FA-02 Missing Required Fields'],
    negative_values: ['FA-03 Negative Cost or Accumulated Depreciation'],
    over_depreciation: ['FA-04 Depreciation Exceeds Cost'],
    useful_life_outliers: ['FA-05 Useful Life Outliers'],
    cost_zscore_outliers: ['FA-06 Cost Z-Score Outliers'],
    age_concentration: ['FA-07 Asset Age Concentration'],
    duplicate_assets: ['FA-08 Duplicate Assets'],
    residual_value_anomalies: ['FA-09 Residual Value Anomalies'],
    lease_indicators: ['FA-10 Lease Indicators'],
    depreciation_recalc: ['FA-T11 Depreciation Recalculation'],
  },
  inventory_testing: {
    missing_fields: ['IN-01 Missing Required Fields'],
    negative_values: ['IN-02 Negative Quantities or Costs'],
    value_mismatch: ['IN-03 Extended Value Mismatch'],
    unit_cost_outliers: ['IN-04 Unit Cost Outliers'],
    quantity_outliers: ['IN-05 Quantity Outliers'],
    slow_moving: ['IN-06 Slow-Moving Inventory'],
    category_concentration: ['IN-07 Category Concentration'],
    duplicate_items: ['IN-08 Duplicate Items'],
    zero_value_items: ['IN-09 Zero-Value Items'],
    lcm_nrv_indicator: ['IN-T10 Lower of Cost and NRV Indicator'],
  },
}

/** The catalog rule named `test` for `toolKey`, or undefined. */
export function methodologyRule(toolKey: string, test: string): MethodologyRule | undefined {
  return METHODOLOGY_SOURCES.find(t => t.toolKey === toolKey)?.rules.find(r => r.test === test)
}

/** The catalog rules a test result applies (empty when the test is not mapped). */
export function rulesForTest(toolKey: string, testKey: string): MethodologyRule[] {
  const refs = TEST_RULE_REFS[toolKey]?.[testKey] ?? []
  return refs.map(test => methodologyRule(toolKey, test)).filter((r): r is MethodologyRule => r !== undefined)
}
