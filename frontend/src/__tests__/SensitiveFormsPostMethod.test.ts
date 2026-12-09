/**
 * Sprint 923: a form holding a password, passcode or reset token must declare
 * method="post".
 *
 * A <form> without a method submits as GET when it is sent before React has
 * hydrated (a slow connection, a fast click). The browser then puts every field
 * in the address bar: the password ends up in browser history, server and
 * proxy logs, and any Referer header. Found in the 2026-12-08 checkout
 * rehearsal, where /login?email=…&password=… appeared after a click on a page
 * that had not finished loading.
 */
import { readdirSync, readFileSync, statSync } from 'fs'
import { join, relative } from 'path'

const SRC = join(__dirname, '..')

function sourceFiles(dir: string): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    if (name === '__tests__' || name === 'node_modules') continue
    const full = join(dir, name)
    if (statSync(full).isDirectory()) out.push(...sourceFiles(full))
    else if (name.endsWith('.tsx')) out.push(full)
  }
  return out
}

/** Every `<form ...>` opening tag in a file, with its attribute text. */
function formTags(source: string): string[] {
  return source.match(/<form\b[^>]*>/g) ?? []
}

const SENSITIVE = /type=["']password["']|type=\{?["']password["']|autoComplete=["'](current|new)-password["']|passcode/i

describe('Sprint 923: sensitive forms submit with POST', () => {
  const files = sourceFiles(SRC).filter(f => {
    const s = readFileSync(f, 'utf8')
    return formTags(s).length > 0 && SENSITIVE.test(s)
  })

  it('finds the known sensitive forms (guards against the scan silently matching nothing)', () => {
    const rel = files.map(f => relative(SRC, f).replace(/\\/g, '/'))
    expect(rel).toEqual(
      expect.arrayContaining([
        'app/(auth)/login/page.tsx',
        'app/(auth)/register/page.tsx',
        'app/(auth)/reset-password/page.tsx',
        'app/shared/[token]/page.tsx',
      ]),
    )
  })

  it.each(['app/(auth)/forgot-password/page.tsx'])('%s also posts (email address in the URL otherwise)', f => {
    for (const tag of formTags(readFileSync(join(SRC, f), 'utf8'))) {
      expect(tag).toMatch(/method=["']post["']/)
    }
  })

  it('every <form> in a file with a password or passcode field declares method="post"', () => {
    const missing: string[] = []
    for (const f of files) {
      for (const tag of formTags(readFileSync(f, 'utf8'))) {
        if (!/method=["']post["']/.test(tag)) missing.push(`${relative(SRC, f)}: ${tag.replace(/\s+/g, ' ').slice(0, 80)}`)
      }
    }
    expect(missing).toEqual([])
  })
})
