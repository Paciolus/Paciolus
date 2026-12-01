/**
 * Sprint 906 (UX-6): every testing tool says which columns its file needs,
 * worded from the engine's column detection.
 */
import { readFileSync } from 'fs'
import { join } from 'path'

const PAGES = [
  'journal-entry-testing',
  'ap-testing',
  'revenue-testing',
  'ar-aging',
  'payroll-testing',
  'fixed-assets',
  'inventory-testing',
]

describe('testing tools state their required columns', () => {
  it.each(PAGES)('%s', page => {
    const source = readFileSync(join(__dirname, '..', 'app', 'tools', page, 'page.tsx'), 'utf8')
    expect(source.includes('Your file needs:') || /\bneeds: '/.test(source)).toBe(true)
  })
})
