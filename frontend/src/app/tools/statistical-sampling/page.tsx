'use client'

import { useState, useCallback, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useCanvasAccent } from '@/contexts/CanvasAccentContext'
import { GuestCTA, UnverifiedCTA, UploadHandlingNotice, DisclaimerBox, UpgradeGate, Citation, CitationFooter } from '@/components/shared'
import {
  SamplingDesignPanel,
  SampleSelectionTable,
  SamplingEvaluationPanel,
  SamplingResultCard,
} from '@/components/statisticalSampling'
import { ReadingTheResults, ToolGuidance, ToolMasthead, type ToolFlowStatus } from '@/components/toolGuide'
import { useStatisticalSampling } from '@/hooks/useStatisticalSampling'
import { useTestingExport } from '@/hooks/useTestingExport'
import { registryStandards } from '@/content/tool-ledger'
import type { SamplingDesignResult } from '@/types/statisticalSampling'

/**
 * Statistical Sampling — Tool 12
 *
 * ISA 530 / PCAOB AS 2315: Two-phase sampling workflow.
 * Phase 1 (Design): Upload population + configure parameters -> select sample items
 * Phase 2 (Evaluate): Upload completed sample with audited amounts -> Pass/Fail
 */

type SamplingTab = 'design' | 'evaluate'

/** The rows the design memo prints of the selection (sampling_memo_generator.py). */
const SELECTION_PREVIEW_ROWS = 10

/** The design fields a sampling memo prints, sent with the design memo and with the evaluation memo. */
function designMemoFields(design: SamplingDesignResult) {
  return {
    method: design.method,
    confidence_level: design.confidence_level,
    confidence_factor: design.confidence_factor,
    tolerable_misstatement: design.tolerable_misstatement,
    expected_misstatement: design.expected_misstatement,
    population_size: design.population_size,
    population_value: design.population_value,
    sampling_interval: design.sampling_interval,
    calculated_sample_size: design.calculated_sample_size,
    actual_sample_size: design.actual_sample_size,
    high_value_count: design.high_value_count,
    high_value_total: design.high_value_total,
    remainder_count: design.remainder_count,
    remainder_sample_size: design.remainder_sample_size,
    strata_summary: design.strata_summary,
    stratification_threshold: design.stratification_threshold ?? null,
    // The memo discloses credit balances MUS could not select.
    mus_negative_excluded_count: design.mus_negative_excluded_count ?? 0,
    mus_negative_excluded_value: design.mus_negative_excluded_value ?? 0,
    reading_notes: design.reading_notes ?? [],
    methodology: design.methodology ?? null,
  }
}

export default function StatisticalSamplingPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const {
    designStatus, designResult, designError, runDesign, resetDesign,
    evalStatus, evalResult, evalError, runEvaluation, resetEvaluation,
  } = useStatisticalSampling()
  // One status for the step cards across the design and evaluation stages.
  const samplingStatus: ToolFlowStatus =
    designStatus === 'loading' || evalStatus === 'loading' ? 'loading'
      : designStatus === 'success' || evalStatus === 'success' ? 'success'
        : designStatus === 'error' || evalStatus === 'error' ? 'error'
          : 'idle'

  const { setAccentState } = useCanvasAccent()
  useEffect(() => {
    if (designStatus === 'loading' || evalStatus === 'loading') setAccentState('analyze')
    else if (designStatus === 'success' || evalStatus === 'success') setAccentState('validate')
    else setAccentState('idle')
  }, [designStatus, evalStatus, setAccentState])

  const [activeTab, setActiveTab] = useState<SamplingTab>('design')

  const isVerified = user?.is_verified !== false

  // Export hooks — design memo, evaluation memo, selection CSV
  const {
    exporting: designExporting,
    handleExportMemo: handleDesignMemo,
    handleExportCSV: handleDesignCSV,
  } = useTestingExport(
    '/export/sampling-design-memo',
    '/export/csv/sampling-selection',
    'SamplingDesign_Memo.pdf',
    'SamplingSelection.csv',
  )

  const {
    exporting: evalExporting,
    handleExportMemo: handleEvalMemo,
  } = useTestingExport(
    '/export/sampling-evaluation-memo',
    '/export/csv/sampling-selection', // unused for eval but required by hook
    'SamplingEvaluation_Memo.pdf',
    'SamplingSelection.csv',
  )

  // Build export body for design memo
  const handleExportDesignMemo = useCallback(() => {
    if (!designResult) return
    handleDesignMemo({
      ...designMemoFields(designResult),
      // The memo previews the first items; the CSV carries the whole selection.
      selected_items: designResult.selected_items.slice(0, SELECTION_PREVIEW_ROWS),
      filename: 'sampling_design',
    })
  }, [designResult, handleDesignMemo])

  // Build export body for selection CSV
  const handleExportSelectionCSV = useCallback(() => {
    if (!designResult) return
    handleDesignCSV({
      selected_items: designResult.selected_items,
      method: designResult.method,
      population_size: designResult.population_size,
      population_value: designResult.population_value,
      sampling_interval: designResult.sampling_interval,
      stratification_threshold: designResult.stratification_threshold ?? null,
      high_value_total: designResult.high_value_total,
      reading_notes: designResult.reading_notes ?? [],
      methodology: designResult.methodology ?? null,
      filename: 'sampling_selection',
    })
  }, [designResult, handleDesignCSV])

  // Build export body for evaluation memo
  const handleExportEvalMemo = useCallback(() => {
    if (!evalResult) return
    handleEvalMemo({
      method: evalResult.method,
      confidence_level: evalResult.confidence_level,
      tolerable_misstatement: evalResult.tolerable_misstatement,
      expected_misstatement: evalResult.expected_misstatement,
      population_value: evalResult.population_value,
      sample_size: evalResult.sample_size,
      sample_value: evalResult.sample_value,
      errors_found: evalResult.errors_found,
      total_misstatement: evalResult.total_misstatement,
      projected_misstatement: evalResult.projected_misstatement,
      basic_precision: evalResult.basic_precision,
      incremental_allowance: evalResult.incremental_allowance,
      upper_error_limit: evalResult.upper_error_limit,
      conclusion: evalResult.conclusion,
      conclusion_detail: evalResult.conclusion_detail,
      errors: evalResult.errors,
      taintings_ranked: evalResult.taintings_ranked,
      // The separately-evaluated understatement bound
      understatement_projected_misstatement: evalResult.understatement_projected_misstatement,
      understatement_basic_precision: evalResult.understatement_basic_precision,
      understatement_incremental_allowance: evalResult.understatement_incremental_allowance,
      understatement_upper_error_limit: evalResult.understatement_upper_error_limit,
      understatement_errors_found: evalResult.understatement_errors_found,
      total_overstatement: evalResult.total_overstatement,
      total_understatement: evalResult.total_understatement,
      stratification_threshold: evalResult.stratification_threshold ?? null,
      strata: evalResult.strata ?? [],
      evaluated_count: evalResult.evaluated_count,
      missing_audited_warning: evalResult.missing_audited_warning ?? null,
      design_result: designResult ? {
        ...designMemoFields(designResult),
      } : null,
      reading_notes: evalResult.reading_notes ?? [],
      methodology: evalResult.methodology ?? null,
      filename: 'sampling_evaluation',
    })
  }, [evalResult, designResult, handleEvalMemo])

  // Switch to evaluate tab (auto-navigate after design)
  const handleSwitchToEvaluate = useCallback(() => {
    setActiveTab('evaluate')
  }, [])

  // Reset handlers
  const handleNewDesign = useCallback(() => {
    resetDesign()
  }, [resetDesign])

  const handleNewEvaluation = useCallback(() => {
    resetEvaluation()
  }, [resetEvaluation])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Shared tool masthead */}
        <ToolMasthead
          toolKey="statistical_sampling"
          eyebrow={<>References ISA 530 · AS 2315</>}
          title={<>Statistical Sampling</>}
          subtitle={<>Design statistically valid audit samples and evaluate results &mdash; Monetary Unit Sampling (MUS) and simple random selection with Stringer bound evaluation.</>}
        />

        {/* Step cards + reference guide link */}
        <ToolGuidance toolKey="statistical_sampling" status={samplingStatus} showGuideLink={false} />

        {/* Guest CTA */}
        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Statistical Sampling requires a verified account. Sign in or create an account to design and evaluate audit samples." />
        )}

        {!authLoading && isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {/* Authenticated Content */}
        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="statistical_sampling">
          <>
            {/* Tab Navigation */}
            <div className="flex gap-1 p-1 rounded-xs bg-surface-card-secondary mb-8 max-w-md mx-auto">
              <button
                onClick={() => setActiveTab('design')}
                className={`flex-1 px-4 py-2.5 rounded-xs font-sans text-sm font-medium transition-all duration-200 ${
                  activeTab === 'design'
                    ? 'bg-surface-card text-content-primary shadow-xs'
                    : 'text-content-tertiary hover:text-content-secondary'
                }`}
              >
                1. Design Sample
                {designStatus === 'success' && (
                  <span className="ml-2 inline-block w-2 h-2 bg-sage-700 rounded-full" />
                )}
              </button>
              <button
                onClick={() => setActiveTab('evaluate')}
                className={`flex-1 px-4 py-2.5 rounded-xs font-sans text-sm font-medium transition-all duration-200 ${
                  activeTab === 'evaluate'
                    ? 'bg-surface-card text-content-primary shadow-xs'
                    : 'text-content-tertiary hover:text-content-secondary'
                }`}
              >
                2. Evaluate Results
                {evalStatus === 'success' && (
                  <span className="ml-2 inline-block w-2 h-2 bg-sage-700 rounded-full" />
                )}
              </button>
            </div>

            {/* Tab Content */}
            <AnimatePresence mode="wait">
              {activeTab === 'design' && (
                <motion.div
                  key="design"
                  initial={{ opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -12 }}
                  transition={{ duration: 0.15 }}
                >
                  {/* Design: Idle or Loading → show design panel */}
                  {(designStatus === 'idle' || designStatus === 'loading' || designStatus === 'error') && (
                    <SamplingDesignPanel
                      status={designStatus}
                      error={designError}
                      onRun={runDesign}
                      isVerified={isVerified}
                    />
                  )}

                  {/* Design: Success → show results */}
                  {designStatus === 'success' && designResult && (
                    <div className="space-y-6">
                      <ReadingTheResults toolKey="statistical_sampling" />
                      {/* Action bar */}
                      <div className="flex items-center justify-between flex-wrap gap-3">
                        <p className="font-sans text-sm text-content-secondary">
                          Sample designed: <span className="font-mono text-content-primary">{designResult.actual_sample_size} items</span> selected from population of {designResult.population_size.toLocaleString()}
                        </p>
                        <div className="flex items-center gap-3">
                          <button
                            onClick={handleSwitchToEvaluate}
                            className="px-4 py-2 bg-sage-700 border border-sage-700 rounded-xs text-oatmeal-50 font-sans text-sm hover:bg-obsidian-800 transition-colors"
                          >
                            Proceed to Evaluation
                          </button>
                          <button
                            onClick={handleNewDesign}
                            className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                          >
                            New Design
                          </button>
                        </div>
                      </div>

                      <SampleSelectionTable
                        result={designResult}
                        onExportCSV={handleExportSelectionCSV}
                        onExportMemo={handleExportDesignMemo}
                        exporting={designExporting !== null}
                      />
                    </div>
                  )}
                </motion.div>
              )}

              {activeTab === 'evaluate' && (
                <motion.div
                  key="evaluate"
                  initial={{ opacity: 0, x: 12 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 12 }}
                  transition={{ duration: 0.15 }}
                >
                  {/* Evaluate: Idle or Loading → show evaluation panel */}
                  {(evalStatus === 'idle' || evalStatus === 'loading' || evalStatus === 'error') && (
                    <SamplingEvaluationPanel
                      status={evalStatus}
                      error={evalError}
                      designResult={designResult}
                      onRun={runEvaluation}
                      isVerified={isVerified}
                    />
                  )}

                  {/* Evaluate: Success → show results */}
                  {evalStatus === 'success' && evalResult && (
                    <div className="space-y-6">
                      <ReadingTheResults toolKey="statistical_sampling" />
                      {/* Action bar */}
                      <div className="flex items-center justify-end gap-3">
                        <button
                          onClick={handleNewEvaluation}
                          className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                        >
                          New Evaluation
                        </button>
                      </div>

                      <SamplingResultCard
                        result={evalResult}
                        onExportMemo={handleExportEvalMemo}
                        exporting={evalExporting !== null}
                      />
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Disclaimer */}
            <div className="mt-12">
              <DisclaimerBox sourcesFor="statistical_sampling">
                This statistical sampling tool provides sample design and evaluation
                calculations to assist professional auditors in substantive testing per <Citation code="ISA 530" /> and <Citation code="PCAOB AS 2315" />.
                Monetary Unit Sampling uses Poisson-based confidence factors
                and Stringer bound evaluation. Results should be interpreted in the context of the specific
                engagement and are not a substitute for professional judgment or sufficient audit evidence.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('statistical_sampling')} />
            </div>

            {/* Info cards for idle design state */}
            {designStatus === 'idle' && activeTab === 'design' && isVerified && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-12">
                <div className="ledger-panel p-6">
                  <div className="text-2xl mb-3 font-serif font-bold text-content-primary">MUS</div>
                  <h3 className="font-serif text-content-primary text-sm mb-2">Monetary Unit Sampling</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Probability-proportional-to-size selection. Each dollar is a sampling unit.
                    Optimal for overstatement testing.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <div className="text-2xl mb-3 font-serif font-bold text-content-primary">SRS</div>
                  <h3 className="font-serif text-content-primary text-sm mb-2">Simple Random Sampling</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Equal probability selection using CSPRNG. Optional sample size override
                    for non-statistical sampling plans.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <div className="text-2xl mb-3 font-serif font-bold text-content-primary">Eval</div>
                  <h3 className="font-serif text-content-primary text-sm mb-2">Stringer Bound Evaluation</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Upper Error Limit calculation: basic precision + projected misstatement +
                    incremental allowance vs tolerable misstatement.
                  </p>
                </div>
              </div>
            )}
          </>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
