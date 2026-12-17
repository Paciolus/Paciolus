/**
 * Sprint 919: the mobile menu opened at 0px tall on every phone.
 *
 * The toolbar <nav> has backdrop-blur (backdrop-filter), which makes it the
 * containing block for `position: fixed` descendants. With the drawer inside
 * it, `top: 56px; bottom: 0` resolved against the 56px bar. jsdom does no
 * layout, so the guard is structural: the drawer must not sit inside any
 * element that carries a backdrop-filter, transform or filter class.
 */
import React from 'react'
import { UnifiedToolbar } from '@/components/shared/UnifiedToolbar/UnifiedToolbar'
import { fireEvent, render, screen } from '@/test-utils'

jest.mock('framer-motion', () => {
  const strip = (Tag: string) =>
    ({ initial, animate, exit, transition, variants, children, ...rest }: any) =>
      React.createElement(Tag, rest, children)
  return {
    motion: { div: strip('div'), nav: strip('nav') },
    AnimatePresence: ({ children }: any) => <>{children}</>,
  }
})

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

jest.mock('next/image', () => ({
  __esModule: true,
  default: ({ priority, alt, ...rest }: any) => <img alt={alt} {...rest} />,
}))

jest.mock('next/navigation', () => ({
  usePathname: () => '/tools/trial-balance',
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({
    user: { email: 'cpa@example.com' },
    isAuthenticated: true,
    isLoading: false,
    logout: jest.fn(),
  }),
}))

jest.mock('@/hooks/useCommandPalette', () => ({
  useCommandPalette: () => ({ openPalette: jest.fn() }),
}))

jest.mock('@/components/auth/ProfileDropdown', () => ({
  ProfileDropdown: () => <div data-testid="profile-dropdown" />,
}))

jest.mock('@/components/shared/UnifiedToolbar/MegaDropdown', () => ({
  MegaDropdown: () => null,
}))

const CONTAINING_BLOCK_CLASS = /(^|\s)(backdrop-blur|backdrop-filter|transform|filter|blur|will-change)/

describe('UnifiedToolbar mobile drawer (Sprint 919)', () => {
  it('opens a drawer that is not inside the blurred primary nav', () => {
    render(<UnifiedToolbar />)
    const button = screen.getByRole('button', { name: 'Open menu' })
    fireEvent.click(button)

    const drawer = screen.getByRole('navigation', { name: 'Mobile navigation' })
    const primary = screen.getByRole('navigation', { name: 'Primary navigation' })
    expect(primary.contains(drawer)).toBe(false)
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(button).toHaveAttribute('aria-controls', drawer.id)

    for (let el = drawer.parentElement; el; el = el.parentElement) {
      expect(el.className || '').not.toMatch(CONTAINING_BLOCK_CLASS)
    }
  })

  it('shows the account links and the signed-in email in the drawer', () => {
    render(<UnifiedToolbar />)
    fireEvent.click(screen.getByRole('button', { name: 'Open menu' }))
    const drawer = screen.getByRole('navigation', { name: 'Mobile navigation' })
    expect(drawer).toHaveTextContent('cpa@example.com')
    expect(drawer).toHaveTextContent('Sign Out')
  })

  it('marks only the current page link with aria-current (Sprint 973, D-19)', () => {
    render(<UnifiedToolbar />)
    const primary = screen.getByRole('navigation', { name: 'Primary navigation' })
    for (const link of primary.querySelectorAll('a')) {
      expect(link).not.toHaveAttribute('aria-current')
    }
    fireEvent.click(screen.getByRole('button', { name: 'Open menu' }))
    const drawer = screen.getByRole('navigation', { name: 'Mobile navigation' })
    const current = drawer.querySelectorAll('a[aria-current="page"]')
    expect(current).toHaveLength(1)
    expect(current[0]).toHaveAttribute('href', '/tools/trial-balance')
  })

  it('closes again from the same button', () => {
    render(<UnifiedToolbar />)
    fireEvent.click(screen.getByRole('button', { name: 'Open menu' }))
    fireEvent.click(screen.getByRole('button', { name: 'Close menu' }))
    expect(screen.queryByRole('navigation', { name: 'Mobile navigation' })).not.toBeInTheDocument()
  })
})
