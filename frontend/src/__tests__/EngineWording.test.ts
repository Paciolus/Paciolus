/**
 * Sprint 999 (pre-launch prompt 8): the published risk-tier bands, the bank
 * transfer pair threshold and the round-amount minimum say what the engines do.
 * The bands and the transfer threshold come from engine-wording.generated.ts
 * (written from the backend by scripts/generate_engine_wording_ts.py).
 */
import { JE_THRESHOLDS, AP_THRESHOLDS, PAYROLL_THRESHOLDS } from '@/components/settings/testingConfigFields'
import { INTERBANK_TRANSFER, RISK_TIER_BANDS, RISK_TIER_SCALE_TEXT } from '@/content/engine-wording.generated'
import { METHODOLOGY_SOURCES } from '@/content/methodology-sources'
import { TOOL_GUIDES } from '@/content/tool-guides'

const allRules = METHODOLOGY_SOURCES.flatMap(t => t.rules.map(r => ({ toolKey: t.toolKey, ...r })))

describe('risk-tier bands', () => {
  it('cover the scale without gaps', () => {
    expect(RISK_TIER_BANDS.map(b => b.range)).toEqual([
      '0 through 10',
      'above 10 through 25',
      'above 25 through 50',
      'above 50 through 100',
    ])
    RISK_TIER_BANDS.forEach((band, i) => {
      if (i > 0) expect(band.range.startsWith(`above ${RISK_TIER_BANDS[i - 1]!.upper} `)).toBe(true)
    })
  })

  it('every methodology tier statement uses the generated scale', () => {
    const tierRules = allRules.filter(r => /Tiers:|Low: 0 through/.test(r.rule))
    expect(tierRules).toHaveLength(8)
    for (const rule of tierRules) expect(rule.rule).toContain(RISK_TIER_SCALE_TEXT)
    for (const rule of allRules) expect(rule.rule).not.toMatch(/11-25|26-50|51-100/)
  })

  it('every guide that shows tier bands shows the generated ones', () => {
    const guidesWithTiers = TOOL_GUIDES.filter(g =>
      g.reading.sections.some(s => s.bands?.some(b => b.label === 'Elevated')),
    )
    expect(guidesWithTiers).toHaveLength(8)
    for (const guide of guidesWithTiers) {
      const bands = guide.reading.sections.find(s => s.bands?.some(b => b.label === 'Elevated'))!.bands!
      expect(bands.map(b => [b.range, b.label])).toEqual(RISK_TIER_BANDS.map(b => [b.range, b.label]))
      expect(bands.every(b => b.meaning.length > 0)).toBe(true)
    }
  })
})

describe('bank transfer pairs', () => {
  it('state the inclusive threshold and the tolerance', () => {
    expect(INTERBANK_TRANSFER.scope).toBe('at or above $10,000, with the two amounts agreeing within $1.00')
    const rule = allRules.find(r => r.toolKey === 'bank_reconciliation' && r.test === 'Same-day transfer pairs')!
    expect(rule.rule).toContain('each at or above $10,000, with the two amounts agreeing within $1.00')
    expect(rule.note).toContain('The $10,000 threshold and $1.00 tolerance are Paciolus defaults.')
    const guide = TOOL_GUIDES.find(g => g.toolKey === 'bank_reconciliation')!
    expect(guide.checks['Same-day transfer pairs']).toContain('each at or above $10,000')
  })
})

describe('round-amount minimum', () => {
  it('is described as inclusive', () => {
    for (const fields of [JE_THRESHOLDS, AP_THRESHOLDS, PAYROLL_THRESHOLDS]) {
      const field = fields.find(f => f.key === 'round_amount_threshold')!
      expect(field.description).toMatch(/at or above this$/)
    }
  })
})
