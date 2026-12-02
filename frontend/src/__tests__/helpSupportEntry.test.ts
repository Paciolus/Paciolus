/** Sprint 906 (UX-4): support is reachable from inside the app. */
import { ACCOUNT_NAV } from '@/components/shared/UnifiedToolbar/toolbarConfig'
import { COMMAND_HREFS } from '@/lib/commandRegistry'

describe('Help & support', () => {
  it('is in the account menu and the command palette, pointing at the support form', () => {
    expect(ACCOUNT_NAV.find(i => i.label === 'Help & support')?.href).toBe('/contact?inquiry=Support')
    expect(COMMAND_HREFS['nav:help']).toBe('/contact?inquiry=Support')
  })
})
