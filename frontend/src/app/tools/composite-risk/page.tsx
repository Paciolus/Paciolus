'use client'

/**
 * Composite Risk Scoring (Sprint 688)
 *
 * ISA 315 (Revised 2019): Auditor-input workflow for inherent/control/fraud
 * risk per account/assertion. Combines auditor inputs via a Paciolus 4×4 convention and
 * optionally integrates automated diagnostic data (TB anomaly score, tool
 * scores, going concern indicators).
 *
 * Form input only — no file upload, no data persisted (data-handling).
 */

import { memo, useCallback, useMemo, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { DisclaimerBox, GuestCTA, UnverifiedCTA, CitationFooter, PrimaryActionButton } from '@/components/shared'
import { UpgradeGate } from '@/components/shared/UpgradeGate'
import { LedgerTable, PageMasthead, RuledSection } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import { useCompositeRisk } from '@/hooks/useCompositeRisk'
import {
  ASSERTIONS,
  ASSERTION_LABELS,
  RISK_BADGE_STYLES,
  RISK_LEVELS,
  RISK_LEVEL_LABELS,
  type AccountRiskAssessmentInput,
  type Assertion,
  type CompositeRiskLevel,
} from '@/types/compositeRisk'

const EMPTY_ROW = (): AccountRiskAssessmentInput => ({
  account_name: '',
  assertion: 'existence',
  inherent_risk: 'moderate',
  control_risk: 'moderate',
  fraud_risk_factor: false,
  auditor_notes: '',
})

export default function CompositeRiskPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { status, result, error, buildProfile, reset } = useCompositeRisk()

  const [rows, setRows] = useState<AccountRiskAssessmentInput[]>([EMPTY_ROW()])
  const [tbScore, setTbScore] = useState('')
  const [tbTier, setTbTier] = useState('')
  const [gcCount, setGcCount] = useState('0')

  const isVerified = user?.is_verified !== false

  const addRow = useCallback(() => {
    setRows(prev => [...prev, EMPTY_ROW()])
  }, [])

  const removeRow = useCallback((idx: number) => {
    setRows(prev => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev))
  }, [])

  const updateRow = useCallback(
    <K extends keyof AccountRiskAssessmentInput>(
      idx: number,
      field: K,
      value: AccountRiskAssessmentInput[K],
    ) => {
      setRows(prev => {
        const next = [...prev]
        next[idx] = { ...next[idx], [field]: value } as AccountRiskAssessmentInput
        return next
      })
    },
    [],
  )

  const canSubmit = useMemo(
    () => rows.every(r => r.account_name.trim().length > 0),
    [rows],
  )

  const handleSubmit = useCallback(async () => {
    const payload = {
      account_assessments: rows.map(r => ({
        ...r,
        account_name: r.account_name.trim(),
        auditor_notes: r.auditor_notes.trim(),
      })),
      tb_diagnostic_score: tbScore ? Number(tbScore) : null,
      tb_diagnostic_tier: tbTier.trim() || null,
      going_concern_indicators_triggered: Number(gcCount) || 0,
    }
    await buildProfile(payload)
  }, [rows, tbScore, tbTier, gcCount, buildProfile])

  const handleReset = useCallback(() => {
    reset()
    setRows([EMPTY_ROW()])
    setTbScore('')
    setTbTier('')
    setGcCount('0')
  }, [reset])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="max-w-6xl mx-auto px-6 pt-8 pb-16">
        <Reveal>
          {/* E2: shared page masthead (not a catalog tool, so no guide link) */}
          <PageMasthead
            compact
            className="mb-8"
            eyebrow="References ISA 315 (Revised 2019)"
            title="Composite Risk Scoring"
          >
            <p className="m-0 max-w-3xl text-base text-content-secondary">
              Record auditor-assessed inherent and control risk per account/assertion pair.
              The composite profile combines your judgments with a Paciolus 4×4 convention (ISA 315 requires separate inherent and control risk assessments but prescribes no matrix) and
              optionally integrates automated diagnostic data. Auditor inputs drive the
              overall risk tier — this tool structures your judgments, it does not replace them.
            </p>
          </PageMasthead>
        </Reveal>

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Composite Risk Scoring requires a verified account. Sign in or create an account to record risk assessments." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="composite_risk">
            <Reveal delay={0.1}>
              <RuledSection
                title="Account / Assertion Risk Assessments"
                className="mb-10"
                action={
                  <button
                    type="button"
                    onClick={addRow}
                    className="btn-secondary px-3 py-1.5 text-sm"
                  >
                    + Add Row
                  </button>
                }
              >
                  <LedgerTable wrapperClassName="mt-2">
                    <thead>
                      <tr>
                        <th>Account</th>
                        <th>Assertion</th>
                        <th>Inherent</th>
                        <th>Control</th>
                        <th>Fraud</th>
                        <th>Notes</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row, idx) => (
                        <tr key={idx}>
                          <td>
                            <input
                              type="text"
                              value={row.account_name}
                              onChange={e => updateRow(idx, 'account_name', e.target.value)}
                              placeholder="e.g. Revenue"
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Account name row ${idx + 1}`}
                            />
                          </td>
                          <td>
                            <select
                              value={row.assertion}
                              onChange={e => updateRow(idx, 'assertion', e.target.value as Assertion)}
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Assertion row ${idx + 1}`}
                            >
                              {ASSERTIONS.map(a => (
                                <option key={a} value={a}>
                                  {ASSERTION_LABELS[a]}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <select
                              value={row.inherent_risk}
                              onChange={e => updateRow(idx, 'inherent_risk', e.target.value as CompositeRiskLevel)}
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Inherent risk row ${idx + 1}`}
                            >
                              {RISK_LEVELS.map(r => (
                                <option key={r} value={r}>
                                  {RISK_LEVEL_LABELS[r]}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <select
                              value={row.control_risk}
                              onChange={e => updateRow(idx, 'control_risk', e.target.value as CompositeRiskLevel)}
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Control risk row ${idx + 1}`}
                            >
                              {RISK_LEVELS.map(r => (
                                <option key={r} value={r}>
                                  {RISK_LEVEL_LABELS[r]}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="text-center">
                            <input
                              type="checkbox"
                              checked={row.fraud_risk_factor}
                              onChange={e => updateRow(idx, 'fraud_risk_factor', e.target.checked)}
                              className="w-4 h-4 accent-sage-700 focus:ring-sage-700 rounded-xs"
                              aria-label={`Fraud risk factor row ${idx + 1}`}
                            />
                          </td>
                          <td>
                            <input
                              type="text"
                              value={row.auditor_notes}
                              onChange={e => updateRow(idx, 'auditor_notes', e.target.value)}
                              placeholder="Optional"
                              className="w-full px-2 py-1.5 rounded-xs bg-surface-input border border-theme text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                              aria-label={`Auditor notes row ${idx + 1}`}
                            />
                          </td>
                          <td>
                            <button
                              type="button"
                              onClick={() => removeRow(idx)}
                              disabled={rows.length === 1}
                              className="px-2 py-1 text-xs font-sans font-bold text-content-secondary underline underline-offset-2 hover:text-obsidian-800 disabled:opacity-50 disabled:no-underline disabled:cursor-not-allowed"
                              aria-label={`Remove row ${idx + 1}`}
                            >
                              Remove
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </LedgerTable>
              </RuledSection>
            </Reveal>

            <Reveal delay={0.15}>
              <RuledSection title="Optional Diagnostic Integration" className="mb-10">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
                  <label className="block">
                    <span className="block text-xs font-sans font-medium text-content-secondary mb-1">
                      TB Anomaly Score (0–100)
                    </span>
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={tbScore}
                      onChange={e => setTbScore(e.target.value)}
                      placeholder="e.g. 42"
                      className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                    />
                  </label>
                  <label className="block">
                    <span className="block text-xs font-sans font-medium text-content-secondary mb-1">
                      TB Diagnostic Tier
                    </span>
                    <input
                      type="text"
                      value={tbTier}
                      onChange={e => setTbTier(e.target.value)}
                      placeholder="e.g. elevated"
                      maxLength={50}
                      className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-sans focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                    />
                  </label>
                  <label className="block">
                    <span className="block text-xs font-sans font-medium text-content-secondary mb-1">
                      Going Concern Indicators
                    </span>
                    <input
                      type="number"
                      min="0"
                      max="20"
                      value={gcCount}
                      onChange={e => setGcCount(e.target.value)}
                      className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700"
                    />
                  </label>
                </div>
              </RuledSection>
            </Reveal>

            <Reveal delay={0.2}>
              <div className="flex flex-wrap items-start gap-3 mb-6">
                <PrimaryActionButton
                  onClick={handleSubmit}
                  disabled={!canSubmit}
                  busy={status === 'loading'}
                  hint="Every row needs an account name."
                >
                  {status === 'loading' ? 'Building Profile…' : 'Build Composite Profile'}
                </PrimaryActionButton>
                <button
                  type="button"
                  onClick={handleReset}
                  className="btn-secondary px-4 py-3"
                >
                  Reset
                </button>
              </div>
            </Reveal>

            {status === 'error' && (
              <div
                role="alert"
                className="rounded-xs border border-clay-200 border-l-4 border-l-clay-700 bg-clay-50 p-6 mb-6"
              >
                <h3 className="font-serif text-sm text-clay-700 mb-1">
                  Profile build failed
                </h3>
                <p className="font-sans text-sm text-content-secondary">{error}</p>
              </div>
            )}

            {status === 'success' && result && (
              <Reveal delay={0.1}>
                <CompositeRiskResults data={result} />
              </Reveal>
            )}
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}

/* ─── Results sub-component ───────────────────────────────────────── */

const CompositeRiskResults = memo(function CompositeRiskResults({ data }: { data: import('@/types/compositeRisk').CompositeRiskProfileResponse }) {
  const overall = data.overall_risk_tier ?? 'low'
  return (
    <div className="space-y-10">
      <RuledSection
        title="Composite Risk Profile"
        action={
          <span
            className={`inline-flex items-center px-3 py-1 rounded-xs border text-xs font-sans font-bold uppercase tracking-wider ${RISK_BADGE_STYLES[overall as CompositeRiskLevel]}`}
          >
            Overall Tier: {RISK_LEVEL_LABELS[overall as CompositeRiskLevel]}
          </span>
        }
      >
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mt-4">
          <Stat label="Total Assessments" value={data.total_assessments} />
          <Stat label="High-Risk Accounts" value={data.high_risk_accounts} tone="clay" />
          <Stat label="Fraud Risk Factors" value={data.fraud_risk_accounts} tone="clay" />
          <Stat label="Going Concern Flags" value={data.going_concern_indicators_triggered} />
        </div>
      </RuledSection>

      <RuledSection as="h3" minor title="Risk Distribution (combined inherent × control)">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mt-4">
          {RISK_LEVELS.map(level => (
            <div key={level}>
              <div className={`font-mono text-2xl font-bold ${RISK_DISTRIBUTION_TEXT[level]}`}>
                {data.risk_distribution[level] ?? 0}
              </div>
              <div className="eyebrow mt-1">
                {RISK_LEVEL_LABELS[level]}
              </div>
            </div>
          ))}
        </div>
      </RuledSection>

      <RuledSection as="h3" minor title="Account / Assertion Matrix">
          <LedgerTable wrapperClassName="mt-2">
            <thead>
              <tr>
                <th>Account</th>
                <th>Assertion</th>
                <th>Inherent</th>
                <th>Control</th>
                <th>Combined (RMM)</th>
                <th>Fraud</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {data.account_assessments.map((a, idx) => (
                <tr key={idx}>
                  <td className="font-sans text-content-primary">{a.account_name}</td>
                  <td className="font-sans text-content-secondary capitalize">
                    {ASSERTION_LABELS[a.assertion]}
                  </td>
                  <td>
                    <RiskPill level={a.inherent_risk} />
                  </td>
                  <td>
                    <RiskPill level={a.control_risk} />
                  </td>
                  <td>
                    <RiskPill level={a.combined_risk} />
                  </td>
                  <td className={`text-center font-mono ${a.fraud_risk_factor ? 'text-clay-700' : ''}`}>
                    {a.fraud_risk_factor ? 'Yes' : '—'}
                  </td>
                  <td className="font-sans text-xs text-content-secondary">
                    {a.auditor_notes || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </LedgerTable>
      </RuledSection>

      <DisclaimerBox sourcesFor="composite_risk">
        {data.disclaimer}
      </DisclaimerBox>
      <CitationFooter standards={['ISA 315', 'ISA 330']} />
    </div>
  )
})

/** E2: clay-700 text only for the elevated and high tiers; no green. */
const RISK_DISTRIBUTION_TEXT: Record<CompositeRiskLevel, string> = {
  low: 'text-content-primary',
  moderate: 'text-content-primary',
  elevated: 'text-clay-700',
  high: 'text-clay-700',
}

function RiskPill({ level }: { level: CompositeRiskLevel }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-xs border text-xs font-sans font-bold ${RISK_BADGE_STYLES[level]}`}
    >
      {RISK_LEVEL_LABELS[level]}
    </span>
  )
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string
  value: number
  tone?: 'clay' | 'sage'
}) {
  const color =
    tone === 'clay'
      ? 'text-clay-700'
      : tone === 'sage'
        ? 'text-sage-700'
        : 'text-content-primary'
  return (
    <div>
      <div className={`font-mono text-2xl font-bold ${color}`}>{value}</div>
      <div className="eyebrow mt-1">
        {label}
      </div>
    </div>
  )
}
