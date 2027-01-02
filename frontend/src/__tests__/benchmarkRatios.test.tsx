/**
 * Benchmark units: the analysis gives rates in percent, the benchmark tables hold fractions.
 */
import { BenchmarkCard } from '@/components/benchmark/BenchmarkCard'
import { BenchmarkSection } from '@/components/benchmark/BenchmarkSection'
import type { BenchmarkComparisonResponse, BenchmarkComparisonResult } from '@/hooks/useBenchmarks'
import type { Analytics } from '@/types/mapping'
import { benchmarkRatioName, ratiosForBenchmark } from '@/lib/benchmarkRatios'
import { render, screen } from '@/test-utils'

const ratio = (value: number | null, is_calculable = true) => ({ value, is_calculable })

const GROSS_MARGIN: BenchmarkComparisonResult = {
  ratio_name: 'gross_margin',
  client_value: 0.4,
  percentile: 73,
  percentile_label: '73rd percentile',
  vs_median: 0.25,
  vs_mean: 0.2,
  position: 'Above Average',
  interpretation: 'Gross margin is above the median.',
  health_indicator: 'positive',
  benchmark_median: 0.32,
  benchmark_mean: 0.33,
} as BenchmarkComparisonResult

describe('ratiosForBenchmark', () => {
  it('turns percent rates into fractions and leaves the other ratios alone', () => {
    const analytics = {
      ratios: {
        gross_margin: ratio(40),
        return_on_assets: ratio(5.5),
        current_ratio: ratio(1.65),
        dso: ratio(45),
        quick_ratio: ratio(null, false),
      },
    } as unknown as Analytics
    const ratios = ratiosForBenchmark(analytics)
    expect(ratios.gross_margin).toBeCloseTo(0.4)
    expect(ratios.return_on_assets).toBeCloseTo(0.055)
    expect(ratios.current_ratio).toBe(1.65)
    expect(ratios.dso).toBe(45)
    expect(ratios).not.toHaveProperty('quick_ratio')
    expect(ratiosForBenchmark(undefined)).toEqual({})
  })
})

it('names the abbreviated ratios', () => {
  expect(['roa', 'dso', 'current_ratio'].map(benchmarkRatioName)).toEqual(['ROA', 'Days Sales Outstanding', 'Current Ratio'])
})

it('shows a 40% margin as 40%, not 4,000%', () => {
  render(<BenchmarkCard comparison={GROSS_MARGIN} />)
  expect(screen.getByText('40.0%')).toBeInTheDocument()
})

it('lists the ratios left out of the score, with the reason', () => {
  const data = {
    industry: 'retail',
    fiscal_year: 2025,
    comparisons: [GROSS_MARGIN],
    not_compared: [{ ratio_name: 'debt_to_equity', reason: 'Equity is negative, so the ratio is not a measure of leverage.' }],
    overall_score: 73,
    overall_health: 'strong',
    source_attribution: 'Source',
    generated_at: '2026-01-01T00:00:00Z',
    disclaimer: 'For comparison only.',
  } as unknown as BenchmarkComparisonResponse
  render(<BenchmarkSection data={data} industryDisplay="Retail" />)
  expect(screen.getByText(/Debt To Equity: Equity is negative/)).toBeInTheDocument()
})
