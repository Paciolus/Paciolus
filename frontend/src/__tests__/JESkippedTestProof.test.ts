/**
 * Sprint 998 (pre-launch prompt 7, item 7A): a JE test that did not run is not
 * counted as run and clear by the proof panel.
 *
 * T18 Unusual Account Combinations needs 300 distinct journal IDs. At 299 the
 * API now returns it with `skipped: true` and a reason, and `tests_run` counts
 * only the tests that ran. Before, the result had no `skipped` field, so the
 * panel showed it as clear and counted it in "Tests".
 */
import { extractAPProof, extractJEProof, extractPayrollProof } from '@/components/shared/proof/proofAdapters'
import type { APTestingResult } from '@/types/apTesting'
import type { JETestingResult } from '@/types/jeTesting'
import type { PayrollTestingResult } from '@/types/payrollTesting'

const T18 = 'unusual_account_combinations'

function jeResult(distinctIds: number): JETestingResult {
  const skipT18 = distinctIds < 300
  const tests = Array.from({ length: 19 }, (_, i) => {
    const key = i === 18 ? T18 : `t${i + 1}`
    const skipped = key === T18 && skipT18
    return {
      test_name: key === T18 ? 'Unusual Account Combinations' : `Test ${i + 1}`,
      test_key: key,
      test_tier: 'advanced',
      entries_flagged: i === 0 ? 2 : 0,
      total_entries: distinctIds * 2,
      flag_rate: i === 0 ? 2 / (distinctIds * 2) : 0,
      severity: 'low',
      description: skipped ? 'Population too small: needs at least 300 journal entries with an entry ID; found 299.' : 'ran',
      flagged_entries: [],
      skipped,
      skip_reason: skipped ? 'Population too small: needs at least 300 journal entries with an entry ID; found 299.' : null,
    }
  })
  return {
    composite_score: { score: 2, risk_tier: 'low', tests_run: skipT18 ? 18 : 19, total_entries: distinctIds * 2, total_flagged: 2, flag_rate: 0, flags_by_severity: {}, top_findings: [] },
    test_results: tests,
    data_quality: { completeness_score: 100, total_rows: distinctIds * 2 },
    column_detection: { overall_confidence: 1 },
  } as unknown as JETestingResult
}

describe('JE proof panel with a skipped test', () => {
  it('299 distinct journal IDs: T18 is skipped, not clear, and not in the count', () => {
    const proof = extractJEProof(jeResult(299))
    const t18 = proof.testDetails.find(t => t.testKey === T18)
    expect(t18?.status).toBe('skipped')
    expect(proof.testCoverage.displayValue).toBe('17/18')
    expect(proof.scopeDescription).toBe('18 tests on 598 GL lines')
  })

  it('300 distinct journal IDs: T18 ran and is clear', () => {
    const proof = extractJEProof(jeResult(300))
    expect(proof.testDetails.find(t => t.testKey === T18)?.status).toBe('clear')
    expect(proof.testCoverage.displayValue).toBe('18/19')
    expect(proof.scopeDescription).toBe('19 tests on 600 GL lines')
  })
})

describe('AP and payroll proof panels read the same flag', () => {
  const base = (skipped: boolean) => ({
    composite_score: { tests_run: skipped ? 1 : 2, total_entries: 10, total_flagged: 0 },
    test_results: [
      { test_name: 'A', test_key: 'a', entries_flagged: 0, skipped: false },
      { test_name: 'B', test_key: 'b', entries_flagged: 0, skipped, skip_reason: skipped ? 'Test disabled.' : null },
    ],
    data_quality: { completeness_score: 100 },
    column_detection: { overall_confidence: 1 },
  })

  it('AP: a disabled test is not counted clear', () => {
    expect(extractAPProof(base(true) as unknown as APTestingResult).testCoverage.displayValue).toBe('1/1')
    expect(extractAPProof(base(false) as unknown as APTestingResult).testCoverage.displayValue).toBe('2/2')
  })

  it('Payroll: a disabled test is not counted clear', () => {
    expect(extractPayrollProof(base(true) as unknown as PayrollTestingResult).testCoverage.displayValue).toBe('1/1')
  })
})
