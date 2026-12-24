'use client'

/**
 * Settings Hub Page - Sprint 48
 *
 * Landing page for settings that directs users to either:
 * - Profile Settings (personal account info)
 * - Practice Settings (business configuration)
 */

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { FeatureGate } from '@/components/shared/FeatureGate'
import { useExportSharing } from '@/hooks/useExportSharing'
import { shareLinkHours } from '@/domain/pricing'
import { fadeUp, staggerContainerTight } from '@/lib/motion'

export default function SettingsHubPage() {
  const router = useRouter()
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  // Sprint 997 (6D): the signed-in plan's share-link lifetime, from the plan file.
  const shareHours = shareLinkHours(user?.tier ?? 'free')
  // Sprint 1041 (pre-launch order 36D): a downgrade doesn't end a link, so a plan
  // without sharing still sees the card while it has a live link to manage.
  const planHasSharing = shareHours > 0
  const { shares, listShares } = useExportSharing()
  const isVerifiedUser = user?.is_verified !== false
  useEffect(() => {
    if (isAuthenticated && isVerifiedUser && !planHasSharing) listShares()
  }, [isAuthenticated, isVerifiedUser, planHasSharing, listShares])
  const showShareCard = planHasSharing || shares.length > 0

  // Redirect if not authenticated
  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login')
    }
  }, [authLoading, isAuthenticated, router])

  if (authLoading) {
    return (
      <div className="min-h-screen bg-surface-page flex items-center justify-center">
        <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
      </div>
    )
  }

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      {/* Main Content */}
      <div className="pt-10 pb-16 px-5 sm:px-10">
        <div className="max-w-[1120px] mx-auto">
          {/* Header */}
          <div className="mb-8">
            <div className="eyebrow flex items-center gap-2 mb-2">
              <Link href="/" className="hover:text-obsidian-800 hover:underline transition-colors">Home</Link>
              <span>/</span>
              <span className="text-content-secondary">Settings</span>
            </div>
            <h1 className="text-[32px] sm:text-[44px] leading-tight tracking-[-0.01em] font-serif font-black text-content-primary mb-2">
              Settings
            </h1>
            <p className="text-content-secondary font-sans">
              Manage your account and practice configuration.
            </p>
          </div>

          {/* Settings Cards */}
          <motion.div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-x-10 gap-y-6" variants={staggerContainerTight} initial="hidden" animate="visible">
            {/* Profile Settings Card */}
            <motion.div
              variants={fadeUp}
              whileHover={{ y: -4 }}
            >
              <Link
                href="/settings/profile"
                className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
              >
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-8 h-8 flex items-center justify-center">
                    <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                    </svg>
                  </div>
                  <div>
                    <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                      Profile Settings
                    </h2>
                    <p className="text-content-secondary text-sm font-sans">
                      Personal account info
                    </p>
                  </div>
                </div>
                <ul className="space-y-2 text-sm text-content-secondary font-sans">
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Display name
                  </li>
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Email address
                  </li>
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Password
                  </li>
                </ul>
              </Link>
            </motion.div>

            {/* Practice Settings Card */}
            <motion.div
              variants={fadeUp}
              whileHover={{ y: -4 }}
            >
              <Link
                href="/settings/practice"
                className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
              >
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-8 h-8 flex items-center justify-center">
                    <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                    </svg>
                  </div>
                  <div>
                    <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                      Practice Settings
                    </h2>
                    <p className="text-content-secondary text-sm font-sans">
                      Business configuration
                    </p>
                  </div>
                </div>
                <ul className="space-y-2 text-sm text-content-secondary font-sans">
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Materiality formulas
                  </li>
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Export preferences
                  </li>
                </ul>
              </Link>
            </motion.div>

            {/* Billing Settings Card */}
            <motion.div
              variants={fadeUp}
              whileHover={{ y: -4 }}
            >
              <Link
                href="/settings/billing"
                className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
              >
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-8 h-8 flex items-center justify-center">
                    <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" />
                    </svg>
                  </div>
                  <div>
                    <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                      Billing & Subscription
                    </h2>
                    <p className="text-content-secondary text-sm font-sans">
                      Plan & payment management
                    </p>
                  </div>
                </div>
                <ul className="space-y-2 text-sm text-content-secondary font-sans">
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Current plan & usage
                  </li>
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Upgrade or downgrade
                  </li>
                  <li className="flex items-center gap-2">
                    <span className="w-1.5 h-px bg-obsidian-800"></span>
                    Payment method
                  </li>
                </ul>
              </Link>
            </motion.div>
            {/* Team Dashboard Card — Professional+ */}
            <FeatureGate feature="admin_dashboard" hidden>
              <motion.div
                variants={fadeUp}
                whileHover={{ y: -4 }}
              >
                <Link
                  href="/settings/admin-dashboard"
                  className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
                >
                  <div className="flex items-center gap-4 mb-4">
                    <div className="w-8 h-8 flex items-center justify-center">
                      <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                      </svg>
                    </div>
                    <div>
                      <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                        Team Dashboard
                      </h2>
                      <p className="text-content-secondary text-sm font-sans">
                        Professional+
                      </p>
                    </div>
                  </div>
                  <ul className="space-y-2 text-sm text-content-secondary font-sans">
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Team usage metrics
                    </li>
                  </ul>
                </Link>
              </motion.div>
            </FeatureGate>

            {/* PDF Branding Card — Enterprise */}
            <FeatureGate feature="custom_branding" hidden>
              <motion.div
                variants={fadeUp}
                whileHover={{ y: -4 }}
              >
                <Link
                  href="/settings/branding"
                  className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
                >
                  <div className="flex items-center gap-4 mb-4">
                    <div className="w-8 h-8 flex items-center justify-center">
                      <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21a4 4 0 01-4-4V5a2 2 0 012-2h4a2 2 0 012 2v12a4 4 0 01-4 4zm0 0h12a2 2 0 002-2v-4a2 2 0 00-2-2h-2.343M11 7.343l1.657-1.657a2 2 0 012.828 0l2.829 2.829a2 2 0 010 2.828l-8.486 8.485M7 17h.01" />
                      </svg>
                    </div>
                    <div>
                      <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                        PDF Branding
                      </h2>
                      <p className="text-content-secondary text-sm font-sans">
                        Enterprise
                      </p>
                    </div>
                  </div>
                  <ul className="space-y-2 text-sm text-content-secondary font-sans">
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Custom header & footer
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Logo upload
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Memo customization
                    </li>
                  </ul>
                </Link>
              </motion.div>
            </FeatureGate>

            {/* Export Sharing Card — plans with sharing, and (Sprint 1041) anyone with a live link */}
            {showShareCard && (
              <motion.div
                variants={fadeUp}
                whileHover={{ y: -4 }}
              >
                <Link
                  href="/settings/shares"
                  className="block border-t-4 border-obsidian-800 pt-4 pb-6 no-underline transition-colors hover:bg-oatmeal-100/60 group"
                >
                  <div className="flex items-center gap-4 mb-4">
                    <div className="w-8 h-8 flex items-center justify-center">
                      <svg aria-hidden="true" className="w-6 h-6 text-obsidian-800" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
                      </svg>
                    </div>
                    <div>
                      <h2 className="text-xl font-serif font-bold text-content-primary group-hover:underline underline-offset-4">
                        Export Sharing
                      </h2>
                      <p className="text-content-secondary text-sm font-sans">
                        Professional+
                      </p>
                    </div>
                  </div>
                  <ul className="space-y-2 text-sm text-content-secondary font-sans">
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Active share links
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      {shareHours > 0 ? `Links expire after ${shareHours} hours` : 'Links expire automatically'}
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="w-1.5 h-px bg-obsidian-800"></span>
                      Revoke access
                    </li>
                  </ul>
                </Link>
              </motion.div>
            )}
          </motion.div>
        </div>
      </div>
    </main>
  )
}
