'use client'

import { useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import type {
  SamplingCriterion,
  SamplingPreview,
  SamplingResult,
} from '@/types/jeTesting'
import { SAMPLING_CRITERIA_LABELS } from '@/types/jeTesting'
import { apiPost } from '@/utils/apiClient'

type SamplingStep = 'configure' | 'preview' | 'results'

interface SamplingPanelProps {
  file: File | null
  token: string | null
}

export function SamplingPanel({ file, token }: SamplingPanelProps) {
  const [step, setStep] = useState<SamplingStep>('configure')
  const [criteria, setCriteria] = useState<SamplingCriterion[]>(['account', 'amount_range'])
  const [sampleRate, setSampleRate] = useState(0.10)
  const [fixedPerStratum, setFixedPerStratum] = useState<number | null>(5)
  const [useFixed, setUseFixed] = useState(false)
  const [seed, setSeed] = useState('')
  const seedInvalid = seed.trim() !== '' && !/^[0-9a-f]{32}$/i.test(seed.trim())
  const [preview, setPreview] = useState<SamplingPreview | null>(null)
  const [result, setResult] = useState<SamplingResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const toggleCriterion = useCallback((c: SamplingCriterion) => {
    setCriteria(prev =>
      prev.includes(c) ? prev.filter(x => x !== c) : [...prev, c]
    )
  }, [])

  const handlePreview = useCallback(async () => {
    if (!file || !token || criteria.length === 0) return
    setLoading(true)
    setError('')
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('stratify_by', JSON.stringify(criteria))

      const res = await apiPost<SamplingPreview>('/audit/journal-entries/sample/preview', token, formData)
      if (!res.ok) {
        throw new Error(res.error || 'Preview failed')
      }
      setPreview(res.data as SamplingPreview)
      setStep('preview')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Preview failed')
    } finally {
      setLoading(false)
    }
  }, [file, token, criteria])

  const handleSample = useCallback(async () => {
    if (!file || !token) return
    setLoading(true)
    setError('')
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('stratify_by', JSON.stringify(criteria))
      formData.append('sample_rate', String(sampleRate))
      if (useFixed && fixedPerStratum !== null) {
        formData.append('fixed_per_stratum', String(fixedPerStratum))
      }
      if (seed.trim()) formData.append('sampling_seed', seed.trim())

      const res = await apiPost<SamplingResult>('/audit/journal-entries/sample', token, formData)
      if (!res.ok) {
        throw new Error(res.error || 'Sampling failed')
      }
      setResult(res.data as SamplingResult)
      setStep('results')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Sampling failed')
    } finally {
      setLoading(false)
    }
  }, [file, token, criteria, sampleRate, useFixed, fixedPerStratum, seed])

  const handleReset = useCallback(() => {
    setStep('configure')
    setPreview(null)
    setResult(null)
    setError('')
  }, [])

  if (!file) return null

  const allCriteria: SamplingCriterion[] = ['account', 'amount_range', 'period', 'user']

  return (
 <div className="ledger-panel rounded-xs overflow-hidden">
      {/* Header */}
      <div className="p-5 border-b border-theme-divider">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xs bg-oatmeal-50 flex items-center justify-center">
              <svg className="w-4 h-4 text-sage-700" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 4h13M3 8h9m-9 4h6m4 0l4-4m0 0l4 4m-4-4v12" />
              </svg>
            </div>
            <div>
              <h3 className="font-serif text-sm text-content-primary">Stratified Sampling</h3>
              <p className="font-sans text-xs text-content-tertiary">Selects entries for your follow-up; you set the rate or the number</p>
            </div>
          </div>
          {/* Step indicator */}
          <div className="flex items-center gap-2">
            {(['configure', 'preview', 'results'] as const).map((s, i) => (
              <div
                key={s}
                className={`flex items-center gap-1.5 ${
                  step === s ? 'text-sage-700' : 'text-content-tertiary'
                }`}
              >
                <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-mono ${
                  step === s
                    ? 'bg-oatmeal-50 border border-oatmeal-300'
                    : s === 'results' && result ? 'bg-oatmeal-50 border border-oatmeal-300' :
                      s === 'preview' && (preview || step === 'results') ? 'bg-oatmeal-50 border border-oatmeal-300' :
                      'ledger-panel'
                }`}>
                  {i + 1}
                </div>
                {i < 2 && <div className="w-4 h-px bg-oatmeal-300" />}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="p-5">
        <AnimatePresence mode="wait">
          {/* Step 1: Configure */}
          {step === 'configure' && (
            <motion.div
              key="configure"
              initial={{ opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -12 }}
              className="space-y-4"
            >
              {/* Criteria selection */}
              <div>
                <span className="font-serif text-xs text-content-primary mb-2 block">Stratify by</span>
                <div className="flex flex-wrap gap-2">
                  {allCriteria.map(c => (
                    <button
                      key={c}
                      onClick={() => toggleCriterion(c)}
                      className={`px-3 py-1.5 rounded-xs font-sans text-xs transition-colors ${
                        criteria.includes(c)
                          ? 'bg-sage-700 border border-sage-700 text-oatmeal-50'
                          : 'ledger-panel text-content-tertiary hover:border-theme-hover'
                      }`}
                    >
                      {SAMPLING_CRITERIA_LABELS[c]}
                    </button>
                  ))}
                </div>
              </div>

              {/* Sample rate */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="font-serif text-xs text-content-primary mb-2 block">
                    <input
                      type="radio"
                      checked={!useFixed}
                      onChange={() => setUseFixed(false)}
                      className="mr-2"
                    />
                    Sample Rate
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="range"
                      min={1}
                      max={50}
                      value={sampleRate * 100}
                      onChange={e => setSampleRate(Number(e.target.value) / 100)}
                      disabled={useFixed}
                      className="flex-1 accent-sage-500"
                    />
                    <span className="font-mono text-xs text-content-primary w-10 text-right">
                      {(sampleRate * 100).toFixed(0)}%
                    </span>
                  </div>
                </div>
                <div>
                  <label className="font-serif text-xs text-content-primary mb-2 block">
                    <input
                      type="radio"
                      checked={useFixed}
                      onChange={() => setUseFixed(true)}
                      className="mr-2"
                    />
                    Fixed per Stratum
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={fixedPerStratum ?? 5}
                    onChange={e => setFixedPerStratum(Number(e.target.value))}
                    disabled={!useFixed}
                    className="w-full bg-surface-input border border-theme rounded-xs px-3 py-1.5 font-mono text-xs text-content-primary disabled:opacity-40"
                  />
                </div>
              </div>

              {/* Seed of an earlier run */}
              <div>
                <label htmlFor="sampling-seed" className="font-serif text-xs text-content-primary mb-2 block">
                  Seed (optional)
                </label>
                <input
                  id="sampling-seed"
                  type="text"
                  value={seed}
                  onChange={e => setSeed(e.target.value)}
                  spellCheck={false}
                  autoComplete="off"
                  aria-invalid={seedInvalid}
                  aria-describedby="sampling-seed-note"
                  className="w-full bg-surface-input border border-theme rounded-xs px-3 py-1.5 font-mono text-xs text-content-primary"
                />
                <p id="sampling-seed-note" className={`font-sans text-xs mt-1 ${seedInvalid ? 'text-clay-700' : 'text-content-tertiary'}`}>
                  {seedInvalid
                    ? 'A seed is 32 characters, 0 to 9 and a to f.'
                    : 'Leave empty for a new random selection. Enter an earlier seed, with the same file and settings, to repeat its selection.'}
                </p>
              </div>

              {error && (
                <p className="font-sans text-xs text-clay-700">{error}</p>
              )}

              <button
                onClick={handlePreview}
                disabled={loading || criteria.length === 0 || seedInvalid}
                className="w-full px-4 py-2.5 bg-sage-700 text-oatmeal-50 rounded-xs font-sans text-sm hover:bg-obsidian-800 transition-colors disabled:opacity-50"
              >
                {loading ? 'Loading preview...' : 'Preview Strata'}
              </button>
            </motion.div>
          )}

          {/* Step 2: Preview */}
          {step === 'preview' && preview && (
            <motion.div
              key="preview"
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 12 }}
              className="space-y-4"
            >
              <div className="flex items-center justify-between mb-2">
                <div>
                  <p className="font-sans text-xs text-content-secondary">
                    <span className="font-mono text-content-primary">{preview.strata.length}</span> strata found across{' '}
                    <span className="font-mono text-content-primary">{preview.total_population.toLocaleString()}</span> entries
                  </p>
                </div>
                <button
                  onClick={handleReset}
                  className="font-sans text-xs text-content-tertiary hover:text-content-primary transition-colors"
                >
                  Back
                </button>
              </div>

              {/* Strata table */}
              <div className="max-h-60 overflow-y-auto rounded-xs border border-theme">
                <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-surface-card-secondary sticky top-0">
                    <tr>
                      <th className="text-left px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Stratum</th>
                      <th className="text-right px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Population</th>
                      <th className="text-right px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Est. Sample</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.strata.slice(0, 25).map((s, i) => {
                      const estSample = useFixed && fixedPerStratum
                        ? Math.min(fixedPerStratum, s.population_size)
                        : Math.max(1, Math.round(s.population_size * sampleRate))
                      return (
                        <tr key={i} className="border-t border-theme-divider">
                          <td className="px-3 py-1.5 font-sans text-xs text-content-primary truncate max-w-[200px]">{s.name}</td>
                          <td className="px-3 py-1.5 font-mono text-xs text-content-secondary text-right">{s.population_size}</td>
                          <td className="px-3 py-1.5 font-mono text-xs text-sage-700 text-right">{estSample}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
                </div>
                {preview.strata.length > 25 && (
                  <p className="text-center text-content-tertiary text-xs py-2">
                    + {preview.strata.length - 25} more strata
                  </p>
                )}
              </div>

              {error && (
                <p className="font-sans text-xs text-clay-700">{error}</p>
              )}

              <button
                onClick={handleSample}
                disabled={loading}
                className="w-full px-4 py-2.5 bg-sage-700 text-oatmeal-50 rounded-xs font-sans text-sm hover:bg-obsidian-800 transition-colors disabled:opacity-50"
              >
                {loading ? 'Running sampling...' : 'Execute Sampling'}
              </button>
            </motion.div>
          )}

          {/* Step 3: Results */}
          {step === 'results' && result && (
            <motion.div
              key="results"
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 12 }}
              className="space-y-4"
            >
              {/* Summary stats */}
              <div className="grid grid-cols-3 gap-3">
                <div className="bg-surface-card-secondary rounded-xs p-3 text-center">
                  <p className="font-mono text-lg text-content-primary">{result.total_population.toLocaleString()}</p>
                  <p className="font-sans text-[10px] text-content-tertiary">Population</p>
                </div>
                <div className="bg-surface-card-secondary rounded-xs p-3 text-center">
                  <p className="font-mono text-lg text-sage-700">{result.total_sampled.toLocaleString()}</p>
                  <p className="font-sans text-[10px] text-content-tertiary">Sampled</p>
                </div>
                <div className="bg-surface-card-secondary rounded-xs p-3 text-center">
                  <p className="font-mono text-lg text-content-primary">{result.strata.length}</p>
                  <p className="font-sans text-[10px] text-content-tertiary">Strata</p>
                </div>
              </div>

              {/* Seed for reproducibility */}
              <div className="bg-surface-card-secondary rounded-xs px-3 py-2 flex flex-wrap items-center justify-between gap-x-3">
                <span className="font-sans text-xs text-content-tertiary">Sampling Seed</span>
                <span className="font-mono text-xs text-content-secondary break-all select-all">{result.sampling_seed}</span>
              </div>

              {result.parameters.reading_notes?.map(note => (
                <p key={note} className="font-sans text-xs text-content-secondary">{note}</p>
              ))}

              {/* Strata results */}
              <div className="max-h-60 overflow-y-auto rounded-xs border border-theme">
                <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-surface-card-secondary sticky top-0">
                    <tr>
                      <th className="text-left px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Stratum</th>
                      <th className="text-right px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Pop.</th>
                      <th className="text-right px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Sampled</th>
                      <th className="text-right px-3 py-2 font-sans text-[10px] text-content-tertiary uppercase tracking-wider">Rate</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.strata.map((s, i) => (
                      <tr key={i} className="border-t border-theme-divider">
                        <td className="px-3 py-1.5 font-sans text-xs text-content-primary truncate max-w-[180px]">{s.name}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-content-secondary text-right">{s.population_size}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-sage-700 text-right">{s.sample_size}</td>
                        <td className="px-3 py-1.5 font-mono text-xs text-content-tertiary text-right">
                          {(s.sample_size / s.population_size * 100).toFixed(0)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              </div>

              <div className="flex gap-3">
                <button
                  onClick={handleReset}
                  className="flex-1 px-4 py-2.5 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                >
                  New Sample
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
