'use client'

/**
 * UnifiedToolbar — Sprint 499
 *
 * Three-zone toolbar following professional SaaS conventions (Figma/Linear/Stripe):
 *   Zone 1 — Left (Identity): Logo only
 *   Zone 2 — Center (Primary Nav): Icon+label links, Tools mega-dropdown
 *   Zone 3 — Right (User/System): Icon-only search, settings, avatar
 *
 * Sprint 962 (E2 "Annual Report" look): paper ground on a 1px obsidian rule,
 * a serif 900 wordmark, plain text links, the active item underlined in
 * sage-700. The Tools dropdown panel stays boxed.
 * Mobile: Collapses to hamburger with slide-out drawer.
 */

import { useState, useCallback } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { ProfileDropdown } from '@/components/auth/ProfileDropdown'
import { BrandIcon } from '@/components/shared/BrandIcon'
import { useCommandPalette } from '@/hooks/useCommandPalette'
import { MegaDropdown } from './MegaDropdown'
import { TOOLBAR_NAV, TOOL_COLUMNS, ACCOUNT_NAV, ALL_TOOL_HREFS } from './toolbarConfig'

/** framer-motion variants for mobile drawer */
const drawerContainerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.04, delayChildren: 0.05 },
  },
  exit: { opacity: 0, transition: { duration: 0.15 } },
} as const

const drawerItemVariants = {
  hidden: { opacity: 0, x: -12 },
  visible: { opacity: 1, x: 0, transition: { duration: 0.2 } },
  exit: { opacity: 0, x: -12 },
} as const

export function UnifiedToolbar() {
  const { user, isAuthenticated, isLoading: authLoading, logout } = useAuthSession()
  const { openPalette } = useCommandPalette()
  const pathname = usePathname()
  const [megaOpen, setMegaOpen] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  const closeMobile = useCallback(() => setMobileOpen(false), [])
  const closeMega = useCallback(() => setMegaOpen(false), [])

  const isToolActive = ALL_TOOL_HREFS.some(
    href => pathname === href || pathname.startsWith(href + '/')
  )

  function isActive(href: string) {
    return pathname === href || pathname.startsWith(href + '/')
  }

  /** Shared class builder for Zone 2 nav items — plain text, active item underlined in sage-700 */
  function navItemClass(active: boolean) {
    return `flex items-center gap-1.5 px-3 h-full text-sm font-sans transition-colors underline-offset-[6px] decoration-2 ${
      active
        ? 'text-obsidian-800 font-bold underline decoration-sage-700'
        : 'text-content-secondary no-underline hover:text-obsidian-800'
    }`
  }

  /** Drawer links: the active one is bold with the same sage-700 underline */
  function drawerItemClass(active: boolean, extra: string) {
    return `${extra} rounded-xs text-sm font-sans transition-colors underline-offset-4 decoration-2 ${
      active
        ? 'text-obsidian-800 font-bold underline decoration-sage-700'
        : 'text-content-primary hover:bg-oatmeal-100'
    }`
  }

  const isMac = typeof navigator !== 'undefined' && /Mac/.test(navigator.userAgent)

  return (
    <>
    <nav
      aria-label="Primary navigation"
      className="fixed top-0 w-full bg-paper border-b border-obsidian-800 z-50"
      style={{ height: 'var(--toolbar-height, 56px)' }}
    >
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-[60] focus:px-4 focus:py-2 focus:bg-sage-700 focus:text-oatmeal-50 focus:rounded-xs focus:text-sm focus:font-sans focus:font-medium"
      >
        Skip to main content
      </a>
      <div className="max-w-7xl mx-auto px-6 h-full flex items-center">
        {/* ═══ Zone 1 — Left: Identity ═══ */}
        <div className="w-[80px] sm:w-[120px] flex-shrink-0">
          <Link
            href="/dashboard"
            className="flex items-center font-serif font-black text-[22px] leading-none text-obsidian-800 no-underline"
          >
            Paciolus
          </Link>
        </div>

        {/* ═══ Zone 2 — Center: Primary Nav ═══ */}
        <div className="hidden md:flex flex-1 items-center justify-center h-full gap-1 min-w-0 overflow-hidden">
          {/* Dashboard — first (highest frequency) */}
          <Link
            href="/dashboard"
            aria-current={isActive('/dashboard') ? 'page' : undefined}
            className={navItemClass(isActive('/dashboard'))}
          >
            <span>Dashboard</span>
          </Link>

          {/* Tools mega-dropdown trigger */}
          <div className="relative h-full">
            <button
              onClick={() => setMegaOpen(o => !o)}
              aria-expanded={megaOpen}
              aria-haspopup="menu"
              className={navItemClass(megaOpen || isToolActive)}
            >
              <span>Tools</span>
              <BrandIcon
                name="chevron-down"
                className={`w-3 h-3 transition-transform duration-200 ${megaOpen ? 'rotate-180' : ''}`}
              />
            </button>
            <MegaDropdown isOpen={megaOpen} onClose={closeMega} />
          </div>

          {/* Workspaces, Portfolio, History */}
          {TOOLBAR_NAV.filter(item => item.href !== '/dashboard').map(item => (
            <Link
              key={item.href}
              href={item.href}
              aria-current={isActive(item.href) ? 'page' : undefined}
              className={navItemClass(isActive(item.href))}
            >
              <span>{item.label}</span>
            </Link>
          ))}
        </div>

        {/* ═══ Zone 3 — Right: User/System ═══ */}
        <div className="hidden md:flex items-center gap-1 w-[80px] sm:w-[120px] justify-end flex-shrink-0">
          {/* Search — icon-only */}
          <button
            onClick={() => openPalette('button')}
            title={`Search (${isMac ? '\u2318' : 'Ctrl'}+K)`}
            aria-label="Open command palette"
            className="w-9 h-9 flex items-center justify-center rounded-lg text-content-secondary hover:text-obsidian-800 hover:bg-oatmeal-200/60 transition-colors"
          >
            <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </button>

          {/* Settings — icon-only */}
          <Link
            href="/settings"
            title="Settings"
            aria-label="Settings"
            className="w-9 h-9 flex items-center justify-center rounded-lg text-content-secondary hover:text-obsidian-800 hover:bg-oatmeal-200/60 transition-colors"
          >
            <BrandIcon name="sliders" className="w-[18px] h-[18px]" />
          </Link>

          {/* Profile avatar / Sign In — icon-only */}
          {authLoading ? null : isAuthenticated && user ? (
            <ProfileDropdown user={user} onLogout={logout} />
          ) : (
            <Link
              href="/login"
              title="Sign In"
              aria-label="Sign in"
              className="w-9 h-9 flex items-center justify-center rounded-lg text-content-secondary hover:text-obsidian-800 hover:bg-oatmeal-200/60 transition-colors"
            >
              <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
              </svg>
            </Link>
          )}
        </div>

        {/* Mobile hamburger */}
        <button
          onClick={() => setMobileOpen(o => !o)}
          className="md:hidden ml-auto flex flex-col justify-center items-center w-9 h-9 gap-[5px] rounded-lg hover:bg-oatmeal-200/60 transition-colors"
          aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav-drawer"
        >
          <span
            className={`block w-5 h-[2px] bg-obsidian-700 rounded-full transition-transform duration-200 ${
              mobileOpen ? 'rotate-45 translate-y-[7px]' : ''
            }`}
          />
          <span
            className={`block w-5 h-[2px] bg-obsidian-700 rounded-full transition-all duration-200 ${
              mobileOpen ? 'opacity-0 scale-x-0' : ''
            }`}
          />
          <span
            className={`block w-5 h-[2px] bg-obsidian-700 rounded-full transition-transform duration-200 ${
              mobileOpen ? '-rotate-45 -translate-y-[7px]' : ''
            }`}
          />
        </button>
      </div>
    </nav>

      {/* Mobile drawer — rendered OUTSIDE <nav> (Sprint 919): the nav's
          backdrop-filter makes it the containing block for fixed descendants,
          so inside it the drawer's top/bottom resolved against the 56px bar and
          it opened at 0px tall on every phone. */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.nav
            id="mobile-nav-drawer"
            aria-label="Mobile navigation"
            variants={drawerContainerVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            className="md:hidden fixed inset-x-0 top-[var(--toolbar-height,56px)] bottom-0 bg-paper overflow-y-auto z-40"
          >
            <div className="px-6 py-4 space-y-6">
              {/* Navigation links with icons */}
              <motion.div variants={drawerItemVariants}>
                <h3 className="font-sans text-xs font-bold text-content-secondary uppercase tracking-[0.12em] mb-2 pb-1.5 border-b border-obsidian-800">
                  Navigation
                </h3>
                <div className="space-y-1">
                  {TOOLBAR_NAV.map(item => (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={closeMobile}
                      aria-current={isActive(item.href) ? 'page' : undefined}
                      className={drawerItemClass(isActive(item.href), 'flex items-center gap-3 px-3 py-2.5')}
                    >
                      {item.icon && <BrandIcon name={item.icon} className="w-4 h-4" />}
                      <span>{item.label}</span>
                    </Link>
                  ))}
                </div>
              </motion.div>

              {/* Tool columns — stacked */}
              {TOOL_COLUMNS.map(col => (
                <motion.div key={col.heading} variants={drawerItemVariants}>
                  <h3 className="font-sans text-xs font-bold text-content-secondary uppercase tracking-[0.12em] mb-2 pb-1.5 border-b border-obsidian-800">
                    {col.heading}
                  </h3>
                  <div className="space-y-1">
                    {col.items.map(item => (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={closeMobile}
                        aria-current={isActive(item.href) ? 'page' : undefined}
                        className={drawerItemClass(isActive(item.href), 'flex items-center justify-between px-3 py-2.5')}
                      >
                        <span>{item.label}</span>
                      </Link>
                    ))}
                  </div>
                </motion.div>
              ))}

              {/* Account nav */}
              <motion.div variants={drawerItemVariants}>
                <h3 className="font-sans text-xs font-bold text-content-secondary uppercase tracking-[0.12em] mb-2 pb-1.5 border-b border-obsidian-800">
                  Account
                </h3>
                <div className="space-y-1">
                  {ACCOUNT_NAV.map(item => (
                    <div key={item.href}>
                      {item.dividerAbove && (
                        <div className="border-t border-oatmeal-200/60 my-2" />
                      )}
                      <Link
                        href={item.href}
                        onClick={closeMobile}
                        aria-current={isActive(item.href) ? 'page' : undefined}
                        className={drawerItemClass(isActive(item.href), 'block px-3 py-2.5')}
                      >
                        {item.label}
                      </Link>
                    </div>
                  ))}
                </div>
              </motion.div>

              {/* Auth section */}
              <motion.div variants={drawerItemVariants} className="pt-2 border-t border-oatmeal-200/60">
                {authLoading ? null : isAuthenticated && user ? (
                  <div className="space-y-3">
                    <div className="flex items-center gap-3 px-3">
                      <div className="w-8 h-8 rounded-full bg-oatmeal-200 border border-oatmeal-300 flex items-center justify-center">
                        <span className="text-sm font-sans font-bold text-obsidian-800">
                          {user.email.charAt(0).toUpperCase()}
                        </span>
                      </div>
                      <span className="text-sm text-content-secondary font-sans truncate">
                        {user.email}
                      </span>
                    </div>
                    <button
                      onClick={() => { closeMobile(); logout() }}
                      className="w-full px-3 py-2.5 text-left rounded-lg text-sm font-sans text-clay-600 hover:bg-clay-50 transition-colors"
                    >
                      Sign Out
                    </button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    <Link
                      href="/login"
                      onClick={closeMobile}
                      className="block px-3 py-2.5 text-center rounded-xs text-sm font-sans font-bold text-sage-700 border border-sage-700 hover:bg-sage-50 transition-colors"
                    >
                      Sign In
                    </Link>
                    <Link
                      href="/register"
                      onClick={closeMobile}
                      className="block px-3 py-2.5 text-center rounded-xs text-sm font-sans font-bold text-oatmeal-50 bg-sage-700 hover:bg-obsidian-800 transition-colors"
                    >
                      Start free
                    </Link>
                  </div>
                )}
              </motion.div>
            </div>
          </motion.nav>
        )}
      </AnimatePresence>
    </>
  )
}
