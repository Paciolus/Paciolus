import { RISK_TIER_BANDS, type RiskTierKey } from '../engine-wording.generated'
import type { BandTone, GuideBand } from './types'

const TONE: Record<RiskTierKey, BandTone> = {
  low: 'low',
  moderate: 'neutral',
  elevated: 'raised',
  high: 'high',
}

/**
 * Sprint 999: the composite-score tier rows for a guide. The ranges and labels
 * come from the engine's own band definition (`RISK_TIER_BANDS`, generated from
 * backend/shared/testing_enums.py), so every score has exactly one published
 * band. Each guide supplies only what a tier means for its tool.
 */
export function riskTierBands(meanings: Record<RiskTierKey, string>): GuideBand[] {
  return RISK_TIER_BANDS.map(band => ({
    range: band.range,
    label: band.label,
    meaning: meanings[band.tier],
    tone: TONE[band.tier],
  }))
}
