'use client'

/**
 * Authenticated Dashboard — "Mission Control"
 *
 * Sprint 579: Redesigned from TB-centric launcher to tool-agnostic mission control.
 * Sprint 751: Decomposed per ADR-017 — composition root over useDashboardStats +
 * useActivityFeed + useUserPreferences. Tool catalog moved to
 * `content/dashboard-tools.ts`; SVG paths moved to `components/dashboard/ToolIcon.tsx`.
 * Sprint 963 (E2 "Annual Report" look): masthead, the counts as serif headline
 * figures between a 4px rule and a 1px rule, Quick Launch as a ruled list and
 * Recent Activity as a ledger table. Labels, links and aria names unchanged.
 */

import { useEffect, useMemo, type ReactNode } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useToast } from '@/contexts/ToastContext'
import { WelcomeModal } from '@/components/shared/WelcomeModal'
import { HeadlineFigure, LedgerTable, PageMasthead, RuledSection } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import { useActivityFeed, useDashboardStats, useUserPreferences } from '@/hooks'
import { DASHBOARD_TOOLS } from '@/content/dashboard-tools'
import { fadeUp, staggerContainerTight } from '@/lib/motion'

/* ─── Helpers ───────────────────────────────────────────────────────── */

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  if (diffMins < 1) return 'Just now'
  if (diffMins < 60) return `${diffMins}m ago`
  const diffHours = Math.floor(diffMins / 60)
  if (diffHours < 24) return `${diffHours}h ago`
  const diffDays = Math.floor(diffHours / 24)
  if (diffDays < 7) return `${diffDays}d ago`
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

/* ─── Stat figure (Sprint 922, restyled Sprint 963) ────────────────── */

interface StatLinkCardProps {
  label: string
  /** Name read out by screen readers, e.g. "Clients". */
  ariaName: string
  href: string
  /** Page the card opens, e.g. "Portfolio". */
  destination: string
  loading: boolean
  value: ReactNode
  valueText: string
  /** `md` for a phrase (last activity), `lg` for a count. */
  size?: 'lg' | 'md'
  skeletonClassName?: string
  /** Hairline on the left (every figure after the first in its row). */
  divided?: boolean
}

/** A headline figure whose whole cell is a link to the page behind the number. */
function StatLinkCard({
  label, ariaName, href, destination, loading, value, valueText, size = 'lg', skeletonClassName = 'w-12', divided = false,
}: StatLinkCardProps) {
  const ariaLabel = loading
    ? `${ariaName} — open ${destination}`
    : `${ariaName}: ${valueText} — open ${destination}`
  return (
    <motion.div variants={fadeUp} className={divided ? 'sm:border-l sm:border-oatmeal-300' : ''}>
      <Link
        href={href}
        aria-label={ariaLabel}
        className={`group block h-full min-h-[44px] px-0 ${divided ? 'sm:px-6' : 'sm:pr-6'} pt-[18px] pb-[22px] no-underline transition-colors hover:bg-oatmeal-100/70 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-sage-700`}
      >
        <HeadlineFigure
          size={size}
          value={loading ? <span className={`inline-block h-[40px] ${skeletonClassName} bg-oatmeal-200 animate-pulse align-middle`} /> : value}
          label={<span className="group-hover:underline underline-offset-4">{label}</span>}
        />
      </Link>
    </motion.div>
  )
}

/* ─── Component ─────────────────────────────────────────────────────── */

export default function DashboardPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { error: toastError } = useToast()

  const { stats, loading: statsLoading, error: statsError, retry: retryStats } =
    useDashboardStats(token, { onError: toastError })
  const { activity, loading: activityLoading, error: activityError, retry: retryActivity } =
    useActivityFeed(token, { onError: toastError })
  const { favorites, toggleFavorite } = useUserPreferences(token, { onError: toastError })

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login')
    }
  }, [authLoading, isAuthenticated, router])

  // Sprint 752 render-perf guards: memoize derivations so unrelated renders
  // (e.g., a stats retry mid-session) don't reallocate these arrays/strings.
  // Hooks must run in the same order on every render \u2014 declared BEFORE the
  // early return below.
  const summaryLine = useMemo(() => {
    const parts: string[] = []
    if (stats && stats.total_clients > 0) parts.push(`${stats.total_clients} client${stats.total_clients === 1 ? '' : 's'}`)
    if (stats && stats.tools_used > 0) parts.push(`${stats.tools_used} tool${stats.tools_used === 1 ? '' : 's'} used`)
    if (stats && stats.active_workspaces > 0) parts.push(`${stats.active_workspaces} active workspace${stats.active_workspaces === 1 ? '' : 's'}`)
    return parts.length > 0 ? parts.join(' \u00B7 ') : 'Get started by launching any diagnostic tool below'
  }, [stats])

  // Sprint 924 (QA-8): "Welcome back" only once the account has been used; a brand-new
  // account (no clients, no tool runs) is greeted with "Welcome".
  const hasUsedBefore = !!stats && (stats.total_clients > 0 || stats.tools_used > 0 || stats.total_assessments > 0 || !!stats.last_assessment_date)

  const displayTools = useMemo(() => {
    const favoritedTools = DASHBOARD_TOOLS.filter(t => favorites.includes(t.key))
    return favoritedTools.length > 0 ? favoritedTools : DASHBOARD_TOOLS.slice(0, 6)
  }, [favorites])

  // Precompute the tool-by-key map so the activity-feed lookup is O(1) per
  // row instead of O(n) on every render.
  const toolByKey = useMemo(
    () => new Map(DASHBOARD_TOOLS.map(t => [t.key, t])),
    [],
  )

  if (authLoading || !isAuthenticated) {
    return (
      <div className="min-h-screen bg-surface-page flex items-center justify-center">
        <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
      </div>
    )
  }

  const todayStr = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  })

  const displayName = user?.name || user?.email?.split('@')[0] || 'there'

  const runsToday = stats?.tool_runs_today ?? stats?.assessments_today ?? 0
  const totalClients = stats?.total_clients ?? 0
  const activeWorkspaces = stats?.active_workspaces ?? 0
  const lastActivity = stats?.last_assessment_date
    ? formatRelativeTime(stats.last_assessment_date)
    : 'No activity yet'

  const linkClass = 'ledger-link text-[13px]'

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="max-w-[1200px] mx-auto px-5 sm:px-10 pt-10 pb-16">
        {/* Masthead */}
        <Reveal>
          <PageMasthead
            eyebrow={todayStr}
            title={<>{hasUsedBefore ? 'Welcome back' : 'Welcome'}, {displayName}</>}
            actions={
              <Link href="/tools" className="btn-primary text-sm px-[22px] py-[13px] no-underline">
                Start a new analysis
              </Link>
            }
          >
            {summaryLine}
          </PageMasthead>
        </Reveal>

        {/* Headline figures — platform-wide stats */}
        {statsError && (
          <div className="mt-6 py-3 flex items-center justify-between border-y border-oatmeal-300">
            <p className="text-sm font-sans text-clay-700">Dashboard stats unavailable</p>
            <button onClick={retryStats} className="ledger-link text-sm">
              Retry
            </button>
          </div>
        )}
        <Reveal delay={0.05}>
          <motion.div
            variants={staggerContainerTight}
            initial="hidden"
            animate="visible"
            className="grid grid-cols-2 sm:grid-cols-4 gap-x-4 sm:gap-x-0 mt-8 border-t-4 border-b border-obsidian-800"
          >
            {/* Sprint 922: each figure opens the page behind its number. */}
            <StatLinkCard
              label="Runs Today"
              ariaName="Tool runs today"
              href="/history"
              destination="History"
              loading={statsLoading}
              valueText={String(runsToday)}
              value={runsToday}
            />
            <StatLinkCard
              label="Clients"
              ariaName="Clients"
              href="/portfolio"
              destination="Portfolio"
              loading={statsLoading}
              valueText={String(totalClients)}
              value={totalClients}
              divided
            />
            <StatLinkCard
              label="Workspaces"
              ariaName="Workspaces"
              href="/portfolio"
              destination="Portfolio"
              loading={statsLoading}
              valueText={String(activeWorkspaces)}
              value={activeWorkspaces}
              divided
            />
            <StatLinkCard
              label="Last Activity"
              ariaName="Last activity"
              href="/history"
              destination="History"
              loading={statsLoading}
              size="md"
              skeletonClassName="w-20"
              valueText={lastActivity}
              value={lastActivity}
              divided
            />
          </motion.div>
        </Reveal>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-x-12 gap-y-10 mt-10">
          {/* Quick Launch — favourite tools as a ruled list */}
          <Reveal delay={0.1}>
            <RuledSection
              title="Quick Launch"
              action={<Link href="/tools" className={linkClass}>Browse All Tools &rarr;</Link>}
            >
              <ul className="m-0 p-0 list-none">
                {displayTools.map(tool => (
                  <li key={tool.key} className="relative group border-b border-oatmeal-300">
                    <Link
                      href={tool.href}
                      className="flex items-start justify-between gap-3 py-3 no-underline text-obsidian-800"
                    >
                      <span className="min-w-0 pr-8">
                        <span className="block font-sans font-bold text-[15px] group-hover:underline underline-offset-4">{tool.label}</span>
                        <span className="block text-xs font-sans text-content-secondary mt-0.5 line-clamp-2">{tool.description}</span>
                      </span>
                      <span aria-hidden="true" className="text-content-secondary pt-0.5">&rarr;</span>
                    </Link>
                    <button
                      onClick={(e) => { e.preventDefault(); toggleFavorite(tool.key) }}
                      className={`absolute top-2.5 right-6 w-6 h-6 flex items-center justify-center rounded-xs transition-opacity hover:bg-oatmeal-100 focus-visible:opacity-100 ${favorites.includes(tool.key) ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`}
                      aria-label={favorites.includes(tool.key) ? 'Remove from favorites' : 'Add to favorites'}
                      title={favorites.includes(tool.key) ? 'Remove from favorites' : 'Add to favorites'}
                    >
                      <svg
                        className={`w-3.5 h-3.5 ${favorites.includes(tool.key) ? 'text-obsidian-800' : 'text-content-secondary'}`}
                        fill={favorites.includes(tool.key) ? 'currentColor' : 'none'}
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M11.48 3.499a.562.562 0 011.04 0l2.125 5.111a.563.563 0 00.475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 00-.182.557l1.285 5.385a.562.562 0 01-.84.61l-4.725-2.885a.563.563 0 00-.586 0L6.982 20.54a.562.562 0 01-.84-.61l1.285-5.386a.562.562 0 00-.182-.557l-4.204-3.602a.563.563 0 01.321-.988l5.518-.442a.563.563 0 00.475-.345L11.48 3.5z" />
                      </svg>
                    </button>
                  </li>
                ))}
                {/* Quick Access: Portfolio (now includes workspaces) */}
                <li className="group border-b border-obsidian-800">
                  <Link href="/portfolio" className="flex items-start justify-between gap-3 py-3 no-underline text-obsidian-800">
                    <span className="min-w-0">
                      <span className="block font-sans font-bold text-[15px] group-hover:underline underline-offset-4">Portfolio &amp; Workspaces</span>
                      <span className="block text-xs font-sans text-content-secondary mt-0.5">Manage your clients and their diagnostic workspaces</span>
                    </span>
                    <span aria-hidden="true" className="text-content-secondary pt-0.5">&rarr;</span>
                  </Link>
                </li>
              </ul>
            </RuledSection>
          </Reveal>

          {/* Recent Activity — multi-tool feed as a ledger table */}
          <Reveal delay={0.15} className="lg:col-span-2">
            <RuledSection
              title="Recent Activity"
              action={<Link href="/history" className={linkClass}>View All History &rarr;</Link>}
            >
              {activityError ? (
                <div className="py-6 border-b border-oatmeal-300">
                  <p className="text-sm font-sans text-clay-700 mb-2">Failed to load activity feed</p>
                  <button onClick={retryActivity} className="ledger-link text-sm">
                    Retry
                  </button>
                </div>
              ) : activityLoading ? (
                <div aria-hidden="true">
                  {[1, 2, 3].map(i => (
                    <div key={i} className="py-3.5 border-b border-oatmeal-300 animate-pulse flex items-center gap-6">
                      <div className="h-4 w-48 bg-oatmeal-200" />
                      <div className="h-3 w-24 bg-oatmeal-200" />
                      <div className="ml-auto h-3 w-16 bg-oatmeal-200" />
                    </div>
                  ))}
                </div>
              ) : activity.length === 0 ? (
                <div className="py-10 text-center border-b border-oatmeal-300">
                  <p className="text-content-primary font-sans font-bold mb-1">No activity yet</p>
                  <p className="text-content-secondary font-sans text-sm mb-5 max-w-xs mx-auto">
                    Your diagnostic history will appear here once you run any tool.
                  </p>
                  <Link href="/tools" className="btn-primary inline-flex items-center gap-2 text-sm px-5 py-2.5 no-underline">
                    Explore Tools
                  </Link>
                </div>
              ) : (
                <>
                  <LedgerTable aria-label="Recent activity">
                    <thead>
                      <tr>
                        <th scope="col">Analysis</th>
                        <th scope="col">Tool</th>
                        <th scope="col" className="ledger-num">Rows</th>
                        <th scope="col" className="text-right">Result</th>
                        <th scope="col" className="text-right">Run</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activity.map(item => {
                        const anomalyCount = typeof item.summary?.anomaly_count === 'number' ? (item.summary.anomaly_count as number) : 0
                        const rowLabel = item.record_count != null ? `${item.record_count.toLocaleString()} rows` : null

                        // Build a unique primary title: filename first, then a generated summary
                        const primaryTitle = item.filename
                          || [rowLabel, anomalyCount > 0 ? `${anomalyCount} anomalies` : null, item.summary?.was_balanced === false ? 'Out of Balance' : item.summary?.was_balanced === true ? 'Balanced' : null].filter(Boolean).join(' · ')
                          || 'Analysis complete'

                        return (
                          <tr key={item.id}>
                            <td className="font-bold min-w-[10rem] max-w-[22rem] [overflow-wrap:anywhere]">{primaryTitle}</td>
                            <td className="text-content-secondary whitespace-nowrap">{item.tool_label}</td>
                            <td className="ledger-num text-[13px] whitespace-nowrap">
                              {item.filename && item.record_count != null ? item.record_count.toLocaleString() : ''}
                            </td>
                            <td className="text-right whitespace-nowrap">
                              {item.summary?.was_balanced === true && (
                                <span className="font-bold text-sage-700">Balanced</span>
                              )}
                              {item.summary?.was_balanced === false && (
                                <span className="font-bold text-clay-700">Out of Balance</span>
                              )}
                              {item.filename && anomalyCount > 0 && (
                                <span className="block font-bold text-clay-700">{anomalyCount} anomalies</span>
                              )}
                            </td>
                            <td className="text-right font-mono text-[13px] text-content-secondary whitespace-nowrap">
                              {formatRelativeTime(item.created_at)}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </LedgerTable>
                  {/* Sprint 924 (QA-8): the rows are summaries, not links to the results. */}
                  <p className="text-xs font-sans text-content-secondary mt-3" data-testid="activity-summary-note">
                    Summary only — re-upload to see detail.
                  </p>
                </>
              )}
            </RuledSection>
          </Reveal>
        </div>
      </div>

      {/* First-run onboarding — Sprint 583 */}
      <WelcomeModal />
    </main>
  )
}
