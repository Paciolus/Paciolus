/**
 * Sprint 1082 (pre-launch order 38, 38E): the Team Dashboard shows a seeded firm's real numbers.
 *
 * scripts/seed_e2e_user.py seeds the firm when E2E_FIRM_USER is set: a Professional owner with
 * three runs (two AP Testing, one of them failed, and one trial balance) and a member with one.
 * One test, one login: logins are limited to 5 a minute per IP and the other specs use four.
 */
import { test, expect } from '@playwright/test'

const FIRM_USER = process.env.SMOKE_FIRM_USER ?? ''
const SMOKE_PASS = process.env.SMOKE_PASS ?? ''

test.describe('Team Dashboard', () => {
  test.skip(!FIRM_USER || !SMOKE_PASS, 'SMOKE_FIRM_USER and SMOKE_PASS env vars required')

  test('shows the firm its uploads and each member their runs', async ({ page }) => {
    await page.goto('/login')
    await page.fill('input[name="email"], input[type="email"]', FIRM_USER)
    await page.fill('input[name="password"], input[type="password"]', SMOKE_PASS)
    await page.click('button[type="submit"]')
    await page.waitForURL('**/dashboard**', { timeout: 15000 })

    await page.goto('/settings/admin-dashboard')
    const main = page.locator('#main-content')

    // Three successful runs count towards the allowance; the failed one doesn't.
    await expect(main.getByText('Uploads this period', { exact: true }).locator('..')).toContainText('3 of 500')
    await expect(main.getByText('Total Members', { exact: true }).locator('..')).toContainText('2')

    const cells = (name: string) => main.getByRole('row').filter({ hasText: name }).getByRole('cell')
    await expect(cells('Olive Owner')).toHaveText(['Olive Owner', '3', 'AP Testing', /\d/])
    await expect(cells('Max Member')).toHaveText(['Max Member', '1', 'TB Diagnostics', /\d/])
    await expect(main.getByText('—', { exact: true })).toHaveCount(0)
  })
})
