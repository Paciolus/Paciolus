'use client'

/**
 * Admin Dashboard Page — Sprint 545a
 *
 * Team overview metrics and the member usage table.
 * Professional+ tier (gated by FeatureGate).
 *
 * Team activity history (its table, filters, CSV export and the "Active (30d)"
 * and "Top Tool" cards it fed) is parked, not offered at launch: nothing
 * records team activity yet (owner decision, 2026-12-23).
 */

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { FeatureGate } from '@/components/shared/FeatureGate'
import { Reveal } from '@/components/ui/Reveal'
import { useAdminDashboard } from '@/hooks/useAdminDashboard'

export default function AdminDashboardPage() {
  const router = useRouter()
  const { isAuthenticated, isLoading: authLoading } = useAuthSession()
  const {
    overview,
    memberUsage,
    isLoading,
    error,
    fetchOverview,
    fetchUsageByMember,
  } = useAdminDashboard()

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login')
    }
  }, [authLoading, isAuthenticated, router])

  useEffect(() => {
    if (isAuthenticated) {
      fetchOverview()
      fetchUsageByMember()
    }
  }, [isAuthenticated, fetchOverview, fetchUsageByMember])

  if (authLoading) {
    return (
      <div className="min-h-screen bg-surface-page flex items-center justify-center">
        <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
      </div>
    )
  }

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="pt-8 pb-16 px-6">
        <div className="max-w-4xl mx-auto">
          {/* Breadcrumb + Header */}
          <div className="mb-8">
            <div className="flex items-center gap-2 text-content-tertiary text-sm font-sans mb-4">
              <Link href="/" className="hover:text-content-secondary transition-colors">Home</Link>
              <span>/</span>
              <Link href="/settings" className="hover:text-content-secondary transition-colors">Settings</Link>
              <span>/</span>
              <span className="text-content-secondary">Team Dashboard</span>
            </div>
            <h1 className="text-3xl font-serif font-bold text-content-primary mb-2">
              Team Dashboard
            </h1>
            <p className="text-content-secondary font-sans">
              Monitor team usage.
            </p>
          </div>

          <FeatureGate feature="admin_dashboard">
            {/* Error Banner */}
            {error && (
              <div className="bg-clay-50 border border-clay-200 text-clay-700 rounded-lg p-3 mb-6 text-sm font-sans" role="alert">
                {error}
              </div>
            )}

            {/* Overview Cards */}
            <Reveal className="mb-8">
              <div className="grid grid-cols-2 gap-4">
                {[
                  { label: 'Total Members', value: overview?.total_members ?? '—' },
                  { label: 'Uploads (30d)', value: overview?.total_uploads_30d ?? '—' },
                ].map(card => (
                  <div key={card.label} className="bg-surface-card border border-theme rounded-xl p-4">
                    <p className="text-content-tertiary text-xs font-sans mb-1">{card.label}</p>
                    <p className="text-2xl font-mono font-semibold text-content-primary">
                      {card.value}
                    </p>
                  </div>
                ))}
              </div>
            </Reveal>

            {/* Member Usage Table */}
            <Reveal delay={0.06} className="mb-8">
              <h2 className="text-xl font-serif font-semibold text-content-primary mb-4">
                Usage by Member
              </h2>
              <div className="bg-surface-card border border-theme rounded-xl overflow-hidden">
                <div className="overflow-x-auto">
                <table className="w-full text-sm font-sans">
                  <thead>
                    <tr className="border-b border-theme bg-surface-input/50">
                      <th className="text-left px-4 py-3 font-medium text-content-secondary">Member</th>
                      <th className="text-right px-4 py-3 font-medium text-content-secondary">Uploads (30d)</th>
                      <th className="text-left px-4 py-3 font-medium text-content-secondary">Top Tool</th>
                      <th className="text-left px-4 py-3 font-medium text-content-secondary">Last Active</th>
                    </tr>
                  </thead>
                  <tbody>
                    {isLoading && !memberUsage.length ? (
                      <tr><td colSpan={4} className="px-4 py-8 text-center text-content-tertiary">Loading...</td></tr>
                    ) : memberUsage.length === 0 ? (
                      <tr><td colSpan={4} className="px-4 py-8 text-center text-content-tertiary">No usage data yet.</td></tr>
                    ) : (
                      memberUsage.map(m => (
                        <tr key={m.user_id} className="border-b border-theme last:border-0">
                          <td className="px-4 py-3 text-content-primary">{m.user_name}</td>
                          <td className="px-4 py-3 text-right font-mono text-content-primary">{m.uploads_30d}</td>
                          <td className="px-4 py-3 text-content-secondary">{m.top_tool ?? '—'}</td>
                          <td className="px-4 py-3 text-content-tertiary">
                            {m.last_active ? new Date(m.last_active).toLocaleDateString() : '—'}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
                </div>
              </div>
            </Reveal>
          </FeatureGate>
        </div>
      </div>
    </main>
  )
}
