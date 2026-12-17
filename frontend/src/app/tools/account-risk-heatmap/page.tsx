'use client'

/**
 * Account Risk Heatmap (Sprint 688)
 *
 * Aggregates per-account audit signals (audit anomalies, classification issues,
 * cutoff flags, accrual findings, composite risk profile) into a triage-density
 * view with priority tiers and weighted scores.
 *
 * Signals can be entered directly via the Raw Signal form, or pasted as JSON
 * from upstream diagnostic engines. CSV export downloads the same aggregation.
 */

import { memo, useCallback, useMemo, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { DisclaimerBox, GuestCTA, UnverifiedCTA, CitationFooter, PrimaryActionButton } from '@/components/shared'
import { UpgradeGate } from '@/components/shared/UpgradeGate'
import { HeadlineFigure, LedgerTable, PageMasthead, RuledSection } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import { useAccountRiskHeatmap } from '@/hooks/useAccountRiskHeatmap'
import {
  PRIORITY_TIER_LABELS,
  PRIORITY_TIER_STYLES,
  type HeatmapRequest,
  type PriorityTier,
  type RawSignalInput,
  type HeatmapSeverity,
} from '@/types/accountRiskHeatmap'

const EMPTY_SIGNAL = (): RawSignalInput => ({
  account_number: '',
  account_name: '',
  source: '',
  severity: 'medium',
  issue: '',
  materiality: '0',
  confidence: 1.0,
})

const SEVERITIES: HeatmapSeverity[] = ['high', 'medium', 'low']

export default function AccountRiskHeatmapPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { status, result, error, exporting, generate, downloadCsv, reset } = useAccountRiskHeatmap()

  const [signals, setSignals] = useState<RawSignalInput[]>([EMPTY_SIGNAL()])
  const [upstreamJson, setUpstreamJson] = useState('')
  const [jsonError, setJsonError] = useState<string | null>(null)

  const isVerified = user?.is_verified !== false

  const addSignal = useCallback(() => {
    setSignals(prev => [...prev, EMPTY_SIGNAL()])
  }, [])

  const removeSignal = useCallback((idx: number) => {
    setSignals(prev => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev))
  }, [])

  const updateSignal = useCallback(
    <K extends keyof RawSignalInput>(idx: number, field: K, value: RawSignalInput[K]) => {
      setSignals(prev => {
        const next = [...prev]
        next[idx] = { ...next[idx], [field]: value } as RawSignalInput
        return next
      })
    },
    [],
  )

  const buildPayload = useCallback((): HeatmapRequest | null => {
    const cleanSignals = signals
      .filter(s => s.account_name.trim() && s.source.trim() && s.issue.trim())
      .map(s => ({
        account_number: (s.account_number ?? '').trim(),
        account_name: s.account_name.trim(),
        source: s.source.trim(),
        severity: s.severity ?? 'medium',
        issue: s.issue.trim(),
        materiality: (s.materiality ?? '0').trim() || '0',
        confidence: s.confidence ?? 1.0,
      }))

    let upstream: Partial<HeatmapRequest> = {}
    if (upstreamJson.trim()) {
      try {
        const parsed = JSON.parse(upstreamJson)
        if (typeof parsed !== 'object' || Array.isArray(parsed) || parsed === null) {
          setJsonError('Upstream JSON must be an object with signal keys.')
          return null
        }
        upstream = parsed
        setJsonError(null)
      } catch (e) {
        setJsonError(e instanceof Error ? e.message : 'Invalid JSON')
        return null
      }
    } else {
      setJsonError(null)
    }

    const payload: HeatmapRequest = {
      signals: cleanSignals,
      audit_anomalies: upstream.audit_anomalies ?? [],
      classification_issues: upstream.classification_issues ?? [],
      cutoff_flags: upstream.cutoff_flags ?? [],
      accrual_findings: upstream.accrual_findings ?? [],
      composite_risk_profile: upstream.composite_risk_profile ?? null,
    }
    return payload
  }, [signals, upstreamJson])

  const handleSubmit = useCallback(async () => {
    const payload = buildPayload()
    if (!payload) return
    await generate(payload)
  }, [buildPayload, generate])

  const handleExport = useCallback(async () => {
    const payload = buildPayload()
    if (!payload) return
    await downloadCsv(payload)
  }, [buildPayload, downloadCsv])

  const handleReset = useCallback(() => {
    reset()
    setSignals([EMPTY_SIGNAL()])
    setUpstreamJson('')
    setJsonError(null)
  }, [reset])

  const hasSomeInput = useMemo(
    () =>
      signals.some(s => s.account_name.trim() && s.source.trim() && s.issue.trim()) ||
      upstreamJson.trim().length > 0,
    [signals, upstreamJson],
  )

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        <Reveal>
          {/* E2: shared page masthead (gradient strip + pulsing pill removed) */}
          <PageMasthead compact className="mb-8" eyebrow="Cross-Engine Triage" title="Account Risk Heatmap">
            <p className="m-0 max-w-3xl text-base text-content-secondary">
              Aggregate per-account audit signals across diagnostic engines into a single
              triage-density view. Pre-normalized signals go in the raw signal form;
              upstream engine outputs can be pasted as JSON and translated automatically.
            </p>
          </PageMasthead>
        </Reveal>

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Account Risk Heatmap requires a verified account. Sign in or create an account to aggregate audit signals." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="account_risk_heatmap">
            <Reveal delay={0.1}>
              <RuledSection
                className="mb-8"
                title="Raw Signals"
                action={
                  <button
                    type="button"
                    onClick={addSignal}
                    className="btn-secondary px-3 py-1.5"
                  >
                    + Add Signal
                  </button>
                }
              >
                <LedgerTable wrapperClassName="mt-2">
                    <thead>
                      <tr>
                        <th>Acct #</th>
                        <th>Account Name</th>
                        <th>Source</th>
                        <th>Severity</th>
                        <th>Issue</th>
                        <th>Materiality</th>
                        <th>Confidence</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {signals.map((s, idx) => (
                        <tr key={idx}>
                          <td className="py-2">
                            <input
                              type="text"
                              value={s.account_number ?? ''}
                              onChange={e => updateSignal(idx, 'account_number', e.target.value)}
                              placeholder="4000"
                              className="w-24 px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Account number signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <input
                              type="text"
                              value={s.account_name}
                              onChange={e => updateSignal(idx, 'account_name', e.target.value)}
                              placeholder="Revenue"
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Account name signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <input
                              type="text"
                              value={s.source}
                              onChange={e => updateSignal(idx, 'source', e.target.value)}
                              placeholder="audit_engine"
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Source signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <select
                              value={s.severity as HeatmapSeverity}
                              onChange={e => updateSignal(idx, 'severity', e.target.value as HeatmapSeverity)}
                              className="px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Severity signal ${idx + 1}`}
                            >
                              {SEVERITIES.map(sev => (
                                <option key={sev} value={sev}>
                                  {sev}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-2">
                            <input
                              type="text"
                              value={s.issue}
                              onChange={e => updateSignal(idx, 'issue', e.target.value)}
                              placeholder="Rounding anomaly"
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Issue signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <input
                              type="text"
                              value={s.materiality ?? '0'}
                              onChange={e => updateSignal(idx, 'materiality', e.target.value)}
                              placeholder="0"
                              className="w-28 px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Materiality signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <input
                              type="number"
                              min="0"
                              max="1"
                              step="0.1"
                              value={s.confidence ?? 1.0}
                              onChange={e =>
                                updateSignal(idx, 'confidence', Number(e.target.value))
                              }
                              className="w-20 px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Confidence signal ${idx + 1}`}
                            />
                          </td>
                          <td className="py-2">
                            <button
                              type="button"
                              onClick={() => removeSignal(idx)}
                              disabled={signals.length === 1}
                              className="px-2 py-1 text-xs font-sans text-clay-700 hover:text-obsidian-800 disabled:opacity-30 disabled:cursor-not-allowed"
                              aria-label={`Remove signal ${idx + 1}`}
                            >
                              Remove
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                </LedgerTable>
                <p className="text-xs font-sans text-content-secondary mt-3">
                  Empty rows (no account name / source / issue) are ignored on submit.
                </p>
              </RuledSection>
            </Reveal>

            <Reveal delay={0.15}>
              <RuledSection className="mb-8" title="Upstream Engine JSON (optional)">
                <p className="text-xs font-sans text-content-secondary mt-3 mb-3">
                  Paste a JSON object with any of:{' '}
                  <code className="font-mono text-xs bg-oatmeal-100 px-1 py-0.5 rounded-xs">
                    audit_anomalies
                  </code>
                  ,{' '}
                  <code className="font-mono text-xs bg-oatmeal-100 px-1 py-0.5 rounded-xs">
                    classification_issues
                  </code>
                  ,{' '}
                  <code className="font-mono text-xs bg-oatmeal-100 px-1 py-0.5 rounded-xs">
                    cutoff_flags
                  </code>
                  ,{' '}
                  <code className="font-mono text-xs bg-oatmeal-100 px-1 py-0.5 rounded-xs">
                    accrual_findings
                  </code>
                  ,{' '}
                  <code className="font-mono text-xs bg-oatmeal-100 px-1 py-0.5 rounded-xs">
                    composite_risk_profile
                  </code>
                  . The backend adapter translates each into RiskSignals.
                </p>
                <textarea
                  value={upstreamJson}
                  onChange={e => setUpstreamJson(e.target.value)}
                  rows={6}
                  placeholder='{"audit_anomalies": [...], "classification_issues": [...]}'
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono text-xs focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                />
                {jsonError && (
                  <p className="text-xs font-sans text-clay-700 mt-2" role="alert">
                    {jsonError}
                  </p>
                )}
              </RuledSection>
            </Reveal>

            <Reveal delay={0.2}>
              <div className="flex flex-wrap items-start gap-3 mb-6">
                <PrimaryActionButton
                  onClick={handleSubmit}
                  disabled={!hasSomeInput}
                  busy={status === 'loading'}
                  hint="Complete at least one signal row, or paste tool output, to generate"
                >
                  {status === 'loading' ? 'Aggregating…' : 'Generate Heatmap'}
                </PrimaryActionButton>
                <button
                  type="button"
                  onClick={handleExport}
                  disabled={!hasSomeInput || exporting}
                  className="btn-secondary px-4 py-2 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {exporting ? 'Exporting…' : 'Export CSV'}
                </button>
                <button
                  type="button"
                  onClick={handleReset}
                  className="btn-secondary px-4 py-2"
                >
                  Reset
                </button>
              </div>
            </Reveal>

            {status === 'error' && (
              <div
                role="alert"
                className="p-4 rounded-xs border border-clay-200 bg-clay-50 mb-6"
              >
                <h3 className="font-serif text-sm text-clay-700 mb-1">
                  Heatmap build failed
                </h3>
                <p className="font-sans text-sm text-content-secondary">{error}</p>
              </div>
            )}

            {status === 'success' && result && (
              <Reveal delay={0.1}>
                <HeatmapResults result={result} />
              </Reveal>
            )}
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}

/* ─── Results ──────────────────────────────────────────────────────── */

const HeatmapResults = memo(function HeatmapResults({ result }: { result: import('@/types/accountRiskHeatmap').HeatmapResponse }) {
  return (
    <div className="space-y-8">
      <RuledSection
        title="Heatmap Summary"
        action={
          <div className="flex flex-wrap gap-2 text-xs font-sans text-content-secondary">
            Sources active:{' '}
            {result.sources_active.length > 0
              ? result.sources_active.map(src => (
                  <span
                    key={src}
                    className="font-mono bg-oatmeal-100 border border-oatmeal-300 rounded-xs px-1.5 py-0.5"
                  >
                    {src}
                  </span>
                ))
              : '—'}
          </div>
        }
      >
        <div className="grid grid-cols-2 md:grid-cols-5 gap-x-6 gap-y-4 pt-5">
          <StatBox label="Accounts Flagged" value={result.total_accounts_with_signals} />
          <StatBox label="Total Signals" value={result.total_signals} />
          <StatBox
            label="High Priority"
            value={result.high_priority_count}
            tier="high"
          />
          <StatBox
            label="Moderate"
            value={result.moderate_priority_count}
            tier="moderate"
          />
          <StatBox label="Low" value={result.low_priority_count} tier="low" />
        </div>
      </RuledSection>

      <RuledSection title="Ranked Accounts" as="h3">
        {result.rows.length === 0 ? (
          <p className="font-sans text-sm text-content-secondary italic mt-3">
            No accounts flagged by the supplied signals.
          </p>
        ) : (
          <LedgerTable wrapperClassName="mt-2">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Account</th>
                  <th>Tier</th>
                  <th className="ledger-num">Signals</th>
                  <th>Severities</th>
                  <th>Sources</th>
                  <th className="ledger-num">Materiality</th>
                  <th className="ledger-num">Weighted</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.map(row => (
                  <tr key={`${row.rank}-${row.account_name}`}>
                    <td className="font-mono text-content-secondary">{row.rank}</td>
                    <td>
                      <div className="font-sans text-content-primary">{row.account_name}</div>
                      {row.account_number && (
                        <div className="font-mono text-xs text-content-secondary">
                          {row.account_number}
                        </div>
                      )}
                      <ul className="mt-1 space-y-0.5">
                        {row.issues.slice(0, 3).map((issue, i) => (
                          <li key={i} className="text-xs font-sans text-content-secondary">
                            • {issue}
                          </li>
                        ))}
                        {row.issues.length > 3 && (
                          <li className="text-xs font-sans text-content-secondary italic">
                            … +{row.issues.length - 3} more
                          </li>
                        )}
                      </ul>
                    </td>
                    <td>
                      <TierPill tier={row.priority_tier} />
                    </td>
                    <td className="ledger-num">{row.signal_count}</td>
                    <td className="text-xs font-sans">
                      {Object.entries(row.severities).map(([sev, n]) => (
                        <span
                          key={sev}
                          className="inline-block mr-1 px-1.5 py-0.5 rounded-xs border border-oatmeal-300 bg-oatmeal-100 font-mono"
                        >
                          {sev}: {n}
                        </span>
                      ))}
                    </td>
                    <td className="text-xs font-sans">
                      {row.sources.map(src => (
                        <span
                          key={src}
                          className="inline-block mr-1 px-1.5 py-0.5 rounded-xs border border-oatmeal-300 bg-oatmeal-100 font-mono"
                        >
                          {src}
                        </span>
                      ))}
                    </td>
                    <td className="ledger-num text-content-secondary">
                      {row.total_materiality}
                    </td>
                    <td className="ledger-num text-content-primary">
                      {row.weighted_score.toFixed(3)}
                    </td>
                  </tr>
                ))}
              </tbody>
          </LedgerTable>
        )}
      </RuledSection>

      <DisclaimerBox sourcesFor="conventions">
        The heatmap is an analytical triage aid, not a substitute for professional
        judgment. Priority tiers reflect the distribution of the supplied signals —
        high-priority accounts warrant earlier substantive procedures, but all
        signals should be evaluated on their merits within the engagement context.
      </DisclaimerBox>
      <CitationFooter standards={['ISA 315', 'ISA 520']} />
    </div>
  )
})

function TierPill({ tier }: { tier: PriorityTier }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-xs border text-xs font-sans font-medium ${PRIORITY_TIER_STYLES[tier]}`}
    >
      {PRIORITY_TIER_LABELS[tier]}
    </span>
  )
}

function StatBox({
  label,
  value,
  tier,
}: {
  label: string
  value: number
  tier?: PriorityTier
}) {
  // E2: boxed stat tiles become headline figures; clay-700 only for the
  // high-priority (risk tier) count.
  return (
    <HeadlineFigure
      value={value}
      label={label}
      valueClassName={tier === 'high' ? 'text-clay-700' : 'text-obsidian-800'}
    />
  )
}
