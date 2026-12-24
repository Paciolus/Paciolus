/**
 * Order 23 (ROT-73): the testing pages' information cards read the registry's battery.
 */
import fs from 'fs'
import path from 'path'
import { render, screen } from '@testing-library/react'
import { BatteryInfoCards, upToChecksSentence } from '@/components/shared/testing/BatteryInfoCards'
import { OmittedChecksNotice } from '@/components/shared/testing/OmittedChecksNotice'
import { batteryFor, testCountFor } from '@/content/tool-ledger'

const TESTING_TOOLS: [string, string][] = [
  ['journal_entry_testing', 'journal-entry-testing'],
  ['ap_testing', 'ap-testing'],
  ['revenue_testing', 'revenue-testing'],
  ['ar_aging', 'ar-aging'],
  ['payroll_testing', 'payroll-testing'],
  ['fixed_asset_testing', 'fixed-assets'],
  ['inventory_testing', 'inventory-testing'],
]

describe('BatteryInfoCards', () => {
  it.each(TESTING_TOOLS)('%s: card counts add up to the registry count, tier by tier', (toolId) => {
    render(<BatteryInfoCards toolId={toolId} />)
    const battery = batteryFor(toolId)
    let total = 0
    for (const tier of ['structural', 'statistical', 'advanced', 'contract'] as const) {
      const inTier = battery.filter(t => t.tier === tier)
      const card = screen.queryByTestId(`battery-card-${tier}`)
      if (inTier.length === 0) {
        expect(card).toBeNull()
        continue
      }
      expect(card).toHaveTextContent(`${inTier.length} ${inTier.length === 1 ? 'Test' : 'Tests'}`)
      for (const t of inTier) expect(card).toHaveTextContent(t.name)
      total += inTier.length
    }
    expect(total).toBe(testCountFor(toolId))
  })

  it.each(TESTING_TOOLS)('%s: the "Up to" note appears exactly when a test needs an optional input', (toolId) => {
    render(<BatteryInfoCards toolId={toolId} />)
    const note = screen.queryByTestId('battery-input-note')
    if (batteryFor(toolId).some(t => t.requires)) {
      expect(note).toHaveTextContent(upToChecksSentence(testCountFor(toolId)))
    } else {
      expect(note).toBeNull()
    }
  })

  it('uses the prescribed sentence', () => {
    expect(upToChecksSentence(12)).toBe(
      'Up to 12 checks. Checks requiring unavailable source fields or supporting files are identified separately.',
    )
  })

  it('takes a page-specific tier heading', () => {
    render(<BatteryInfoCards toolId="ap_testing" tierLabels={{ advanced: 'Fraud Indicators' }} />)
    expect(screen.getByTestId('battery-card-advanced')).toHaveTextContent('Fraud Indicators')
  })

  it.each(TESTING_TOOLS)('%s page renders the cards and types no card total', (toolId, dir) => {
    const source = fs.readFileSync(path.join(__dirname, '..', 'app', 'tools', dir, 'page.tsx'), 'utf8')
    expect(source).toContain(`<BatteryInfoCards toolId="${toolId}"`)
    expect(source).not.toMatch(/>\s*\d+ Tests\s*</)
    expect(source).not.toMatch(/\b\d+-test battery/)
  })
})

describe('OmittedChecksNotice', () => {
  const all = batteryFor('payroll_testing').map(t => ({ test_key: t.key }))

  it('names payroll checks left out for a missing column', () => {
    const returned = all.filter(r => r.test_key !== 'PR-T4' && r.test_key !== 'PR-T11')
    render(<OmittedChecksNotice toolId="payroll_testing" results={returned} />)
    const notice = screen.getByTestId('omitted-checks-notice')
    expect(notice).toHaveTextContent('2 checks not run')
    expect(notice).toHaveTextContent('Pay After Termination (needs a termination date column)')
    expect(notice).toHaveTextContent('Duplicate Tax IDs (needs a tax ID column)')
  })

  it('renders nothing when every check ran', () => {
    render(<OmittedChecksNotice toolId="payroll_testing" results={all} />)
    expect(screen.queryByTestId('omitted-checks-notice')).toBeNull()
  })
})
