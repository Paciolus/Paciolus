'use client'

import { useState, useCallback } from 'react'
import { FileProblemNotice, PrimaryActionButton, TemplateDownloadLink, UploadHandlingNotice } from '@/components/shared'
import { useFileUpload } from '@/hooks/useFileUpload'
import { useUploadCapabilities } from '@/hooks/useUploadCapabilities'
import { useUploadFileCheck } from '@/hooks/useUploadFileCheck'
import type { UploadStatus } from '@/types/shared'
import type { SamplingDesignResult, SamplingEvaluationConfig, SamplingMethod } from '@/types/statisticalSampling'

interface SamplingEvaluationPanelProps {
  status: UploadStatus
  error: string
  designResult: SamplingDesignResult | null
  onRun: (file: File, config: SamplingEvaluationConfig) => Promise<void>
  isVerified: boolean
}

export function SamplingEvaluationPanel({ status, error, designResult, onRun, isVerified }: SamplingEvaluationPanelProps) {
  const upload = useUploadCapabilities()
  // Pre-fill from design result when available
  const [config, setConfig] = useState<SamplingEvaluationConfig>({
    method: designResult?.method ?? 'mus',
    confidence_level: designResult?.confidence_level ?? 0.95,
    tolerable_misstatement: designResult?.tolerable_misstatement ?? 0,
    expected_misstatement: designResult?.expected_misstatement ?? 0,
    population_value: designResult?.population_value ?? 0,
    sample_size: designResult?.actual_sample_size ?? 0,
    sampling_interval: designResult?.sampling_interval ?? null,
    stratification_threshold: designResult?.stratification_threshold ?? null,
    high_value_total: designResult?.stratification_threshold ? designResult.high_value_total : null,
  })
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [validationError, setValidationError] = useState('')

  const { problem: fileProblem, check: checkFile } = useUploadFileCheck()
  const handleFileUpload = useCallback(async (file: File) => {
    if (!checkFile(file)) return
    setSelectedFile(file)
    setValidationError('')
  }, [checkFile])

  const { isDragging, fileInputRef, handleDrop, handleDragOver, handleDragLeave, handleFileSelect } = useFileUpload(handleFileUpload)

  const handleSubmit = useCallback(async () => {
    if (!selectedFile) {
      setValidationError('Please select the completed sample file.')
      return
    }
    if (config.population_value <= 0) {
      setValidationError('Population value must be positive.')
      return
    }
    if (config.sample_size <= 0) {
      setValidationError('Sample size must be positive.')
      return
    }
    if (config.tolerable_misstatement <= 0) {
      setValidationError('Tolerable misstatement must be positive.')
      return
    }
    if ((config.stratification_threshold === null) !== (config.high_value_total === null)) {
      setValidationError('For a stratified sample, enter both the threshold and the high-value total (0 if no item reaches the threshold).')
      return
    }
    if (config.high_value_total !== null && config.high_value_total > config.population_value) {
      setValidationError('The high-value total cannot be more than the population value.')
      return
    }
    // A population tested in full has no sampled items, so no interval.
    const testedInFull = config.high_value_total !== null && config.high_value_total >= config.population_value
    if (config.method === 'mus' && !config.sampling_interval && !testedInFull) {
      setValidationError('Enter the sampling interval the sample was selected with. It is on the selection file and the design memo.')
      return
    }
    setValidationError('')
    await onRun(selectedFile, config)
  }, [selectedFile, config, onRun])

  const isLoading = status === 'loading'

  return (
    <div className="space-y-6">
      {/* Pre-fill notice */}
      {designResult && (
        <div className="bg-oatmeal-100 border border-oatmeal-300 rounded-xs p-4">
          <p className="font-sans text-sm text-sage-700">
            Parameters pre-filled from your design phase. Upload the completed sample with audited amounts.
          </p>
        </div>
      )}

      {/* Configuration */}
      <div className="ledger-panel rounded-xs p-6">
        <h3 className="font-serif text-lg text-content-primary mb-4">Evaluation Parameters</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label htmlFor="eval-method" className="block font-sans text-sm text-content-secondary mb-1">How the Sample Was Selected</label>
            <select
              id="eval-method"
              value={config.method}
              onChange={e => setConfig(c => ({ ...c, method: e.target.value as SamplingMethod }))}
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-sans text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            >
              <option value="mus">Monetary Unit Sampling (MUS)</option>
              <option value="random">Simple Random Sampling</option>
            </select>
          </div>
          {config.method === 'mus' && (
            <div>
              <label htmlFor="eval-sampling-interval" className="block font-sans text-sm text-content-secondary mb-1">Sampling Interval ($)</label>
              <input
                id="eval-sampling-interval"
                type="number"
                min={0}
                step="any"
                value={config.sampling_interval ?? ''}
                onChange={e => setConfig(c => ({ ...c, sampling_interval: parseFloat(e.target.value) || null }))}
                placeholder="Dollars between selections"
                aria-describedby="eval-interval-note"
                className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
              />
              <p id="eval-interval-note" className="font-sans text-xs text-content-tertiary mt-1">
                The interval the sample was selected with. It is on the selection file and the design memo.
              </p>
            </div>
          )}
          <div>
            <label htmlFor="eval-population-value" className="block font-sans text-sm text-content-secondary mb-1">Population Value ($)</label>
            <input
              id="eval-population-value"
              type="number"
              min={0}
              step={1000}
              value={config.population_value || ''}
              onChange={e => setConfig(c => ({ ...c, population_value: parseFloat(e.target.value) || 0 }))}
              placeholder="Total population value"
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
          <div>
            <label htmlFor="eval-sample-size" className="block font-sans text-sm text-content-secondary mb-1">Sample Size</label>
            <input
              id="eval-sample-size"
              type="number"
              min={1}
              step={1}
              value={config.sample_size || ''}
              onChange={e => setConfig(c => ({ ...c, sample_size: parseInt(e.target.value) || 0 }))}
              placeholder="Number of items tested"
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
          <div>
            <label htmlFor="eval-tolerable-misstatement" className="block font-sans text-sm text-content-secondary mb-1">Tolerable Misstatement ($)</label>
            <input
              id="eval-tolerable-misstatement"
              type="number"
              min={0}
              step={100}
              value={config.tolerable_misstatement || ''}
              onChange={e => setConfig(c => ({ ...c, tolerable_misstatement: parseFloat(e.target.value) || 0 }))}
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
          <div>
            <label htmlFor="eval-confidence-level" className="block font-sans text-sm text-content-secondary mb-1">Confidence Level</label>
            <input
              id="eval-confidence-level"
              type="number"
              min={0.5}
              max={0.99}
              step={0.05}
              value={config.confidence_level}
              onChange={e => setConfig(c => ({ ...c, confidence_level: parseFloat(e.target.value) || 0.95 }))}
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
          <div>
            <label htmlFor="eval-stratification-threshold" className="block font-sans text-sm text-content-secondary mb-1">Stratification Threshold ($, if stratified)</label>
            <input
              id="eval-stratification-threshold"
              type="number"
              min={0}
              step="any"
              value={config.stratification_threshold ?? ''}
              onChange={e => setConfig(c => ({ ...c, stratification_threshold: parseFloat(e.target.value) || null }))}
              placeholder="Leave empty if not stratified"
              aria-describedby="eval-strata-note"
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
          <div>
            <label htmlFor="eval-high-value-total" className="block font-sans text-sm text-content-secondary mb-1">High-Value Total ($, if stratified)</label>
            <input
              id="eval-high-value-total"
              type="number"
              min={0}
              step="any"
              value={config.high_value_total ?? ''}
              onChange={e => {
                const value = parseFloat(e.target.value)
                setConfig(c => ({ ...c, high_value_total: Number.isNaN(value) ? null : value }))
              }}
              placeholder="Population value at or above the threshold"
              aria-describedby="eval-strata-note"
              className="w-full px-3 py-2 rounded-xs bg-surface-input border border-oatmeal-400 text-content-primary font-mono text-sm focus:outline-hidden focus:ring-2 focus:ring-sage-500/50"
            />
          </div>
        </div>
        <p id="eval-strata-note" className="font-sans text-xs text-content-tertiary mt-3">
          If items at or above a threshold were all tested, enter the threshold and the recorded value of those items in the
          whole population. Their misstatements are added as found; only the sampled items are projected.
        </p>
      </div>

      {/* File Upload */}
      <div
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => isVerified && fileInputRef.current?.click()}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (isVerified) fileInputRef.current?.click() } }}
        role="button"
        tabIndex={0}
        className={`border border-dashed border-oatmeal-500 rounded-xs p-8 text-center cursor-pointer transition-all duration-200 ${
          isDragging ? 'border-sage-700 bg-oatmeal-100' : 'hover:border-obsidian-800 hover:bg-oatmeal-50'
        } ${!isVerified ? 'opacity-50 cursor-not-allowed' : ''}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept={upload.accept}
          onChange={handleFileSelect}
          className="hidden"
        />
        {selectedFile ? (
          <div>
            <p className="font-sans text-content-primary text-sm">
              Selected: <span className="font-mono text-theme-success-text">{selectedFile.name}</span>
            </p>
            <p className="font-sans text-content-tertiary text-xs mt-1">Click or drag to replace</p>
          </div>
        ) : (
          <div>
            <svg className="w-10 h-10 mx-auto mb-3 text-content-tertiary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <p className="font-sans text-content-secondary text-sm">
              Drop your completed sample file here
            </p>
            <p className="font-sans text-content-tertiary text-xs mt-1">
              Must include Recorded Amount and Audited Amount columns
            </p>
          </div>
        )}
      </div>
      {/* Outside the drop zone, which is a button (axe nested-interactive) */}
      <TemplateDownloadLink templates={[{ tool: 'sampling_results' }]} className="mt-4" />
      <FileProblemNotice message={fileProblem} className="mt-4" />
      <UploadHandlingNotice className="mt-4" />

      {/* Errors */}
      {(validationError || error) && (
        <div className="bg-clay-500/10 border border-clay-500/30 rounded-xs p-4" role="alert">
          <p className="font-sans text-sm text-theme-error-text">{validationError || error}</p>
        </div>
      )}

      {/* Run Button */}
      <PrimaryActionButton
        onClick={handleSubmit}
        disabled={!isVerified || !selectedFile}
        busy={isLoading}
        hint={!isVerified ? 'Verify your email address to run this tool' : 'Upload the tested sample file to evaluate it'}
        fullWidth
      >
        <span aria-live="polite">
          {isLoading ? (
            <span className="flex items-center justify-center gap-2">
              <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              Evaluating Sample...
            </span>
          ) : (
            'Evaluate Sample'
          )}
        </span>
      </PrimaryActionButton>
    </div>
  )
}
