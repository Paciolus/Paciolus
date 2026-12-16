#!/usr/bin/env node
/**
 * Capture the marketing product frames from a LOCAL build (Sprint 967).
 *
 * Every image in `src/content/marketing-images.ts` that shows the app is a real
 * frame of the Trial Balance Diagnostics tool run on the synthetic sample trial
 * balance. When the app's look changes, run this to retake them at the same
 * sizes, as PNG + WebP, into `public/marketing/`. The memo PDF frames
 * (f3-memo-p4, je-memo-proof-summary) are not captured here: the PDFs are not
 * restyled with the app.
 *
 * Never point this at production or use a real password. It needs:
 *   - a local production build:  NEXT_PUBLIC_API_URL=http://localhost:8000 npm run build, then npx next start -p 3000
 *     (it warns about output: standalone but serves; node .next/standalone/server.js also works)
 *   - a local backend on a scratch SQLite database (DATABASE_URL=sqlite:///...)
 *   - a local test account, e.g. from scripts/seed_e2e_user.py:
 *       CAPTURE_USER=e2e-ci@example.com CAPTURE_PASS='E2e-Local-Only-1!'
 *   - the synthetic sample trial balance (43 accounts, 4 material findings;
 *     no real company), passed as the first argument.
 * The duplicate-upload guard refuses the same file within 5 minutes: run it
 * once per fresh database, or clear the `upload_dedup` table first.
 *
 * Usage (from frontend/):
 *   CAPTURE_USER=... CAPTURE_PASS=... node scripts/capture-marketing-frames.mjs path/to/sample_tb.xlsx [outDir]
 * Env: CAPTURE_BASE (default http://localhost:3000), CAPTURE_MATERIALITY (default 25000).
 */
import fs from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'

const BASE = process.env.CAPTURE_BASE ?? 'http://localhost:3000'
const USER = process.env.CAPTURE_USER
const PASS = process.env.CAPTURE_PASS
const MATERIALITY = process.env.CAPTURE_MATERIALITY ?? '25000'
const [tbPath, outArg] = process.argv.slice(2)
const OUT = path.resolve(outArg ?? 'public/marketing')

if (!tbPath || !USER || !PASS) {
  console.error('usage: CAPTURE_USER=... CAPTURE_PASS=... node scripts/capture-marketing-frames.mjs <sample_tb.xlsx> [outDir]')
  process.exit(2)
}
if (!/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(BASE)) {
  console.error(`refusing: CAPTURE_BASE must be a local URL, got ${BASE}`)
  process.exit(2)
}

let sharp
try {
  sharp = (await import('sharp')).default
} catch {
  console.error('sharp is not installed (it comes with next); cannot write WebP')
  process.exit(2)
}

/** Hide dev overlays and the floating sonification toggle. */
const HIDE_CSS = 'nextjs-portal{display:none!important} .fixed.bottom-4.right-4{display:none!important}'
const written = []
/** Where the key blocks sit in each 1920x1080 frame, for fitting ProductFrame crops. */
const boxes = {}
async function logBox(frame, label, locator) {
  const b = await locator.boundingBox()
  if (b) (boxes[frame] ??= {})[label] = { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }
}

async function save(name, buffer) {
  const png = path.join(OUT, `${name}.png`)
  fs.writeFileSync(png, buffer)
  await sharp(buffer).webp({ quality: 88 }).toFile(path.join(OUT, `${name}.webp`))
  const { width, height } = await sharp(buffer).metadata()
  written.push({ name, width, height })
  console.log(`saved ${name} ${width}x${height}`)
}

async function scrollTo(page, y) {
  await page.evaluate(v => window.scrollTo(0, v), Math.max(0, y))
  await page.waitForTimeout(600)
}
const topOf = locator => locator.evaluate(el => el.getBoundingClientRect().top + window.scrollY)

/** Clip a fixed-size frame whose top-left is the element's top-left (page coordinates). */
async function clipAt(page, locator, width, height, dy = 0) {
  await locator.scrollIntoViewIfNeeded()
  await page.waitForTimeout(400)
  const box = await locator.boundingBox()
  const scrollY = await page.evaluate(() => window.scrollY)
  return page.screenshot({ fullPage: true, clip: { x: Math.max(0, box.x), y: Math.max(0, box.y + scrollY + dy), width, height } })
}

/** Trigger whileInView reveals by walking down the page once. */
async function revealAll(page) {
  for (let y = 0; y < 20000; y += 700) await scrollTo(page, y)
}

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1, baseURL: BASE })
await ctx.addInitScript(css => {
  try { localStorage.setItem('paciolus_onboarding_complete', 'true') } catch { /* private mode */ }
  document.addEventListener('DOMContentLoaded', () => {
    const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s)
  })
}, HIDE_CSS)
const page = await ctx.newPage()

// Sign in with the local test account.
await page.goto('/login')
await page.fill('input[type="email"]', USER)
await page.fill('input[type="password"]', PASS)
await page.click('button[type="submit"]')
await page.waitForURL('**/dashboard**', { timeout: 30000 })

// Trial Balance Diagnostics, materiality as in the published frames.
await page.goto('/tools/trial-balance')
await page.waitForLoadState('networkidle')
const materiality = page.locator('input[type="number"]').first()
await materiality.fill(MATERIALITY)
await page.waitForTimeout(500)

// Drop the sample file on the drop zone.
const b64 = fs.readFileSync(tbPath).toString('base64')
const dt = await page.evaluateHandle(({ b64, name }) => {
  const bin = atob(b64); const arr = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i)
  const d = new DataTransfer()
  d.items.add(new File([arr], name, { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
  return d
}, { b64, name: path.basename(tbPath) })
const zone = page.locator('.drop-zone')
await zone.dispatchEvent('dragenter', { dataTransfer: dt })
await zone.dispatchEvent('dragover', { dataTransfer: dt })
await zone.dispatchEvent('drop', { dataTransfer: dt })
const proceed = page.getByRole('button', { name: /proceed to full analysis/i })
await proceed.waitFor({ timeout: 30000 })
await page.waitForTimeout(1500)

// b3: the pre-flight check, with the materiality controls above it.
await scrollTo(page, (await topOf(zone)) - 300)
await logBox('b3-preflight', 'preflight', zone)
await logBox('b3-preflight', 'columns', page.getByText('Column Detection', { exact: true }).first().locator('xpath=..'))
await save('b3-preflight', await page.screenshot())

// tb-upload-columns: Column Detection. Its three-column grid needs a 1024px
// viewport (lg), where the panel is wider than the frame, so the panel is taken
// at the frame's aspect ratio and scaled (only scaled) to 845x395.
await page.setViewportSize({ width: 1024, height: 1080 })
await page.waitForTimeout(600)
const columns = page.getByText('Column Detection', { exact: true }).first()
const panel = columns.locator('xpath=..')
const panelWidth = Math.round((await panel.boundingBox()).width)
const shot = await clipAt(page, panel, panelWidth, Math.round((panelWidth * 395) / 845), 0)
await save('tb-upload-columns', await sharp(shot).resize(845, 395).png().toBuffer())
await page.setViewportSize({ width: 1920, height: 1080 })
await page.waitForTimeout(600)

// Run the analysis.
await proceed.click()
await page.getByText('Balanced', { exact: true }).first().waitFor({ timeout: 60000 })
await page.waitForTimeout(2500)
await revealAll(page)

// c1: results top.
await scrollTo(page, (await topOf(page.getByText('Balanced', { exact: true }).first())) - 175)
await logBox('c1-results', 'balanced', page.getByText('Balanced', { exact: true }).first())
await logBox('c1-results', 'totals', page.getByRole('table', { name: 'Trial balance totals' }))
await save('c1-results', await page.screenshot())

// c2: the flagged accounts.
const riskHeading = page.getByText('Risk Dashboard', { exact: true }).first()
await scrollTo(page, (await topOf(riskHeading)) - 140)
await logBox('c2-findings', 'riskHeading', riskHeading)
await save('c2-findings', await page.screenshot())

// e1: Chart of Accounts Quality, opened.
const coa = page.getByRole('button', { name: /Chart of Accounts Quality/ }).first()
await coa.click()
await page.waitForTimeout(900)
await scrollTo(page, (await topOf(coa)) - 120)
await logBox('e1-classification-quality', 'coa', coa)
await save('e1-classification-quality', await page.screenshot())
await coa.click()
await page.waitForTimeout(500)

// tb-flagged-accounts: the Risk Dashboard at a width where its rows are 722px.
await page.setViewportSize({ width: 802, height: 1080 })
await page.waitForTimeout(800)
const riskBlock = page.getByText('Risk Dashboard', { exact: true }).first().locator('xpath=ancestor::div[contains(@class,"border-t-4")][1]')
await save('tb-flagged-accounts', await clipAt(page, riskBlock, 722, 564, -4))

// d1 / d1b: two finding rows, 448px wide.
await page.setViewportSize({ width: 488, height: 1080 })
await page.waitForTimeout(800)
const row = text => page.locator('[data-severity]', { hasText: text }).first()
await save('d1-related-party-card', await clipAt(page, row('Loan Receivable - Officer'), 448, 136))
await save('d1b-suspense-card', await clipAt(page, row('Suspense - Unreconciled'), 448, 152))

await browser.close()
console.log(JSON.stringify(written))
console.log('boxes', JSON.stringify(boxes))
