'use client'

import { useState, useCallback, useEffect } from 'react'
import Image from 'next/image'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { ProfileDropdown } from '@/components/auth'

/**
 * MarketingNav — Sprint 950 (Product Stage), from the Sprint 338 nav.
 *
 * A quiet sticky bar on the stage: logo, six links, Sign in and a solid sage
 * Start free. Below 860 px the links fold into a drawer behind a menu button;
 * Start free stays visible so the first screen on a phone always has a CTA.
 *
 * - Auth-aware: ProfileDropdown when signed in, Sign in + Start free when not
 * - Skip-to-content link (Sprint 856) targeting each page's #main-content
 * - The drawer animates only with motion allowed (stage.css turns transitions
 *   off under prefers-reduced-motion; framer-motion honours it via the
 *   MotionConfig in providers).
 */

interface NavLink {
  label: string
  href: string
}

const NAV_LINKS: NavLink[] = [
  { label: 'Tools', href: '/#tools' },
  { label: 'Demo', href: '/demo' },
  { label: 'Pricing', href: '/pricing' },
  { label: 'About', href: '/about' },
  { label: 'Trust', href: '/trust' },
  { label: 'Contact', href: '/contact' },
]

const drawerVariants = {
  hidden: { opacity: 0, y: -6 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.18 } },
  exit: { opacity: 0, y: -6, transition: { duration: 0.12 } },
} as const

export function MarketingNav() {
  const { user, isAuthenticated, isLoading: authLoading, logout } = useAuthSession()
  const pathname = usePathname()
  const [mobileOpen, setMobileOpen] = useState(false)
  const closeMobile = useCallback(() => setMobileOpen(false), [])
  const signedIn = !authLoading && isAuthenticated && user

  // Close the drawer with Escape.
  useEffect(() => {
    if (!mobileOpen) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setMobileOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [mobileOpen])

  return (
    <nav aria-label="Marketing navigation" className="ps-nav">
      {/* Sprint 856: every (marketing) page and its error boundary declares
          id="main-content" — keep that invariant when adding a page. */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-[60] focus:px-4 focus:py-2 focus:bg-sage-600 focus:text-oatmeal-50 focus:rounded-lg focus:text-sm focus:font-sans focus:font-medium"
      >
        Skip to main content
      </a>
      <div className="ps-wrap-wide">
        <div className="ps-nav-inner">
          <Link href="/" className="ps-brand">
            <Image src="/PaciolusLogo_DarkBG.png" alt="Paciolus" width={370} height={510} priority className="object-contain" />
            <span className="font-serif" aria-hidden="true">
              Paciolus
            </span>
          </Link>

          <div className="ps-nav-links font-sans">
            {NAV_LINKS.map((link) => (
              <Link key={link.href} href={link.href} aria-current={pathname === link.href ? 'page' : undefined}>
                {link.label}
              </Link>
            ))}
          </div>

          <div className="ps-nav-right font-sans">
            {signedIn ? (
              <ProfileDropdown user={user} onLogout={logout} />
            ) : (
              <>
                <Link href="/login" className="ps-nav-signin">
                  Sign In
                </Link>
                <Link href="/register" className="ps-btn ps-btn-primary ps-btn-sm">
                  Start free
                </Link>
              </>
            )}
            <button
              type="button"
              onClick={() => setMobileOpen((open) => !open)}
              className="ps-menu-btn"
              aria-expanded={mobileOpen}
              aria-controls="ps-nav-drawer"
              aria-label="Toggle navigation menu"
            >
              <svg width="18" height="14" viewBox="0 0 18 14" aria-hidden="true">
                {mobileOpen ? (
                  <path d="M3 1l12 12M15 1L3 13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                ) : (
                  <path d="M1 1h16M1 7h16M1 13h16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                )}
              </svg>
            </button>
          </div>
        </div>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            id="ps-nav-drawer"
            variants={drawerVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            className="ps-drawer font-sans"
          >
            {NAV_LINKS.map((link) => (
              <Link key={link.href} href={link.href} onClick={closeMobile} className="ps-drawer-link">
                {link.label}
              </Link>
            ))}
            {!signedIn && (
              <div className="flex gap-3 pt-5">
                <Link href="/login" onClick={closeMobile} className="ps-btn ps-btn-ghost ps-btn-sm flex-1">
                  Sign In
                </Link>
                <Link href="/register" onClick={closeMobile} className="ps-btn ps-btn-primary ps-btn-sm flex-1">
                  Start free
                </Link>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </nav>
  )
}
