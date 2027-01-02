import type { Analytics, RatioData } from '@/types/mapping'

/** Benchmark tables hold rates as fractions (0.40); the analysis gives them in percent (40.0). */
const PERCENT_RATIOS = new Set([
  'gross_margin',
  'net_profit_margin',
  'operating_margin',
  'return_on_assets',
  'return_on_equity',
])

/**
 * The analysis's ratios in the benchmarks' units. This is the only place the units are converted: the
 * comparison API and the benchmark cards both work in fractions.
 */
export function ratiosForBenchmark(analytics: Analytics | undefined): Record<string, number> {
  const ratios: Record<string, number> = {}
  for (const [key, ratio] of Object.entries(analytics?.ratios ?? {}) as [string, RatioData | undefined][]) {
    if (!ratio?.is_calculable || ratio.value === null) continue
    ratios[key] = PERCENT_RATIOS.has(key) ? ratio.value / 100 : ratio.value
  }
  return ratios
}

const RATIO_NAMES: Record<string, string> = { roa: 'ROA', roe: 'ROE', dso: 'Days Sales Outstanding' }

/** A ratio's display name from its key. */
export function benchmarkRatioName(key: string): string {
  return (
    RATIO_NAMES[key] ??
    key
      .split('_')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ')
  )
}
