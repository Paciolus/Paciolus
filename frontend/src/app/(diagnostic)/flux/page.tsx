"use client";

import { useState, useRef, useCallback } from 'react';
import { motion } from 'framer-motion';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import { useDiagnostic } from '@/contexts/DiagnosticContext';
import { useOptionalEngagementContext } from '@/contexts/EngagementContext';
import { formatBalance } from '@/components/multiPeriod/constants';
import { GuestCTA } from '@/components/shared';
import { FileReadingNotes } from '@/components/shared/FileReadingNotes';
import { HeadlineFigure, LedgerTable, PageMasthead } from '@/components/ui/ledger';
import { useUploadCapabilities } from '@/hooks/useUploadCapabilities';
import type { FluxItem, FluxSummary, ReconScore, ReconStats } from '@/types/diagnostic';
import { withLinkedEngagement } from '@/utils/linkedEngagement';
import { RISK_LEVEL_CLASSES, type ThresholdRiskLevel } from '@/utils/themeUtils';
import { formatCurrency, downloadBlob, apiDownload, apiPost } from '@/utils';

/** Browser-only expectation state for ISA 520 documentation */
interface ExpectationEntry {
    auditor_expectation: string;
    auditor_explanation: string;
}

/** API response type for flux analysis endpoint */
interface FluxAnalysisResponse {
    flux: {
        items: FluxItem[];
        summary: FluxSummary;
        reading_notes?: string[];
    };
    recon: {
        scores: ReconScore[];
        stats: ReconStats;
    };
}

export default function FluxPage() {
  const upload = useUploadCapabilities()
    const { token, isAuthenticated } = useAuthSession();
    // The memo resolves the client's reporting framework from it.
    const engagementId = useOptionalEngagementContext()?.engagementId ?? null;
    const { result, setResult, isLoading, setIsLoading } = useDiagnostic();

    // Local state for files
    const [currentFile, setCurrentFile] = useState<File | null>(null);
    const [priorFile, setPriorFile] = useState<File | null>(null);
    const [threshold, setThreshold] = useState<number>(0);
    const [error, setError] = useState<string | null>(null);
    const [showExpectations, setShowExpectations] = useState(false);
    const [expectations, setExpectations] = useState<Record<string, ExpectationEntry>>({});

    const currentInputRef = useRef<HTMLInputElement>(null);
    const priorInputRef = useRef<HTMLInputElement>(null);

    const updateExpectation = useCallback((account: string, field: keyof ExpectationEntry, value: string) => {
        setExpectations(prev => ({
            ...prev,
            [account]: {
                ...prev[account] ?? { auditor_expectation: '', auditor_explanation: '' },
                [field]: value,
            },
        }));
    }, []);

    const handleRunAnalysis = async () => {
        if (!currentFile || !priorFile) {
            setError("Please select both Current and Prior period files.");
            return;
        }
        setError(null);
        setIsLoading(true);

        const formData = new FormData();
        formData.append("current_file", currentFile);
        formData.append("prior_file", priorFile);
        formData.append("materiality", threshold.toString());

        try {
            // Use apiPost with FormData - uses environment API_URL, not hardcoded localhost
            const response = await apiPost<FluxAnalysisResponse>(
                '/audit/flux',
                token,
                formData
            );

            if (!response.ok || !response.data) {
                throw new Error(response.error || "Failed to run analysis.");
            }

            setResult({
                flux: response.data.flux,
                recon: response.data.recon,
                filename: currentFile.name,
                uploadedAt: new Date().toISOString()
            });

        } catch (err: unknown) {
            const errorMessage = err instanceof Error ? err.message : "Failed to run analysis.";
            setError(errorMessage);
        } finally {
            setIsLoading(false);
        }
    };

    const handleExport = async () => {
        if (!result) return;

        const { blob, error: downloadError, ok } = await apiDownload(
            '/export/leadsheets',
            token,
            {
                method: 'POST',
                body: {
                    flux: result.flux,
                    recon: result.recon,
                    filename: result.filename
                }
            }
        );

        if (!ok || !blob) {
            setError(`Export failed: ${downloadError || 'Unknown error'}`);
            return;
        }

        downloadBlob(blob, `LeadSheets_${result.filename}.xlsx`);
    };

    const handleExportExpectationsMemo = async () => {
        if (!result) return;

        const { blob, error: downloadError, ok } = await apiDownload(
            '/export/flux-expectations-memo',
            token,
            {
                method: 'POST',
                body: withLinkedEngagement({
                    flux: result.flux,
                    expectations,
                    filename: result.filename,
                }, engagementId),
            }
        );

        if (!ok || !blob) {
            setError(`Export failed: ${downloadError || 'Unknown error'}`);
            return;
        }

        downloadBlob(blob, `FluxExpectations_${result.filename}.pdf`);
    };

    const flaggedItems = result?.flux.items.filter(
        item => item.risk_level === 'high' || item.risk_level === 'medium'
    ) ?? [];

    return (
        <div className="min-h-screen bg-surface-page text-content-primary">
            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="page-container"
            >
                {/* E2: shared page masthead */}
                <PageMasthead compact className="mb-8" title="Flux & Variance Analysis">
                    <p className="m-0 max-w-3xl text-base text-content-secondary">Compare period-over-period changes and identify risks.</p>
                </PageMasthead>

                {!isAuthenticated && (
                    <GuestCTA description="Flux & Variance Analysis requires a verified account. Sign in or create an account to continue." />
                )}

                {isAuthenticated && (<>
                {/* Input Section */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-x-8 gap-y-6 mb-8">
                    <div className="ledger-panel pt-4">
                        <h3 className="font-serif font-bold mb-4 text-obsidian-800">1. Current Period</h3>
                        <div
                            className="border border-dashed border-oatmeal-400 rounded-xs p-8 text-center cursor-pointer hover:border-sage-700 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                            onClick={() => currentInputRef.current?.click()}
                            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); currentInputRef.current?.click() } }}
                            role="button"
                            tabIndex={0}
                        >
                            <input
                                type="file"
                                hidden
                                ref={currentInputRef}
                                onChange={(e) => setCurrentFile(e.target.files?.[0] || null)}
                                accept={upload.accept}
                            />
                            <p className="text-sm font-sans text-content-secondary">{currentFile ? currentFile.name : "Select Trial Balance"}</p>
                        </div>
                    </div>

                    <div className="ledger-panel pt-4">
                        <h3 className="font-serif font-bold mb-4 text-obsidian-800">2. Prior Period</h3>
                        <div
                            className="border border-dashed border-oatmeal-400 rounded-xs p-8 text-center cursor-pointer hover:border-sage-700 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                            onClick={() => priorInputRef.current?.click()}
                            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); priorInputRef.current?.click() } }}
                            role="button"
                            tabIndex={0}
                        >
                            <input
                                type="file"
                                hidden
                                ref={priorInputRef}
                                onChange={(e) => setPriorFile(e.target.files?.[0] || null)}
                                accept={upload.accept}
                            />
                            <p className="text-sm font-sans text-content-secondary">{priorFile ? priorFile.name : "Select Prior TB"}</p>
                        </div>
                    </div>

                    <div className="ledger-panel pt-4 flex flex-col justify-between">
                        <div>
                            <h3 className="font-serif font-bold mb-4 text-obsidian-800">3. Parameters</h3>
                            <label htmlFor="flux-materiality-threshold" className="block text-sm mb-2 text-content-secondary font-sans">Materiality Threshold ($)</label>
                            <input
                                id="flux-materiality-threshold"
                                type="number"
                                className="w-full bg-surface-input border border-theme rounded-xs p-3 text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 focus:border-transparent transition-all"
                                value={threshold}
                                onChange={(e) => setThreshold(parseFloat(e.target.value) || 0)}
                            />
                        </div>
                        <button
                            onClick={handleRunAnalysis}
                            disabled={isLoading}
                            className={`w-full py-3 rounded-xs font-sans font-bold mt-6 transition-colors ${isLoading
                                    ? "bg-oatmeal-200 cursor-not-allowed text-content-secondary"
                                    : "btn-primary"
                                }`}
                        >
                            {isLoading ? "Processing..." : "Run Analysis"}
                        </button>
                    </div>
                </div>

                {error && (
                    <div className="bg-clay-50 border border-clay-200 text-clay-700 p-4 rounded-xs mb-8 font-sans text-sm">
                        {error}
                    </div>
                )}

                {/* Results Section */}
                {result && (
                    <div className="space-y-8">
                        <FileReadingNotes notes={result.flux.reading_notes} />
                        {/* Summary Cards */}
                        <div className="ledger-panel grid grid-cols-2 md:grid-cols-4 gap-x-6 gap-y-4 pt-5">
                            <SummaryCard label="Total Items" value={result.flux.summary.total_items} />
                            <SummaryCard label="High Risk Items" value={result.flux.summary.high_risk_count} variant="danger" />
                            <SummaryCard label="New Accounts" value={result.flux.summary.new_accounts} />
                            <SummaryCard label="Recon High Risk" value={result.recon.stats.high} variant="warning" />
                        </div>

                        <div className="flex flex-wrap justify-between items-end gap-3 border-b-4 border-obsidian-800 pb-2.5">
                            <h2 className="m-0 text-xl font-serif font-bold text-obsidian-800">Flux Analysis</h2>
                            <button
                                onClick={handleExport}
                                className="btn-secondary px-4 py-2"
                            >
                                Export Lead Sheets (Excel)
                            </button>
                        </div>

                        <LedgerTable wrapperClassName="-mt-6 max-h-[600px] overflow-y-auto">
                                <thead className="sticky top-0 bg-surface-page">
                                    <tr>
                                        <th>Account</th>
                                        <th className="ledger-num">Prior</th>
                                        <th className="ledger-num">Current</th>
                                        <th className="ledger-num">Change</th>
                                        <th className="ledger-num">%</th>
                                        <th className="text-center">Risk</th>
                                        <th>Reason</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {result.flux.items.map((item) => (
                                        <tr key={`${item.account}-${item.type || 'flux'}`} className="hover:bg-oatmeal-100/70">
                                            <td className="font-medium text-content-primary">{item.account_label || item.account}</td>
                                            <td className="ledger-num text-content-secondary">{balance(item.prior)}</td>
                                            <td className="ledger-num">{balance(item.current)}</td>
                                            <td className="ledger-num text-content-primary">
                                                {formatCurrency(fluxChange(item).amount, true)}
                                            </td>
                                            <td className="ledger-num">{fluxChange(item).percent}</td>
                                            <td className="text-center">
                                                <RiskBadge level={item.risk_level as ThresholdRiskLevel} />
                                            </td>
                                            <td className="text-content-secondary text-xs">
                                                {item.variance_indicators.join(", ")}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                        </LedgerTable>
                        <p className="text-xs font-sans text-content-secondary">
                            Balances show Dr or Cr. Change and % are on the economic basis: for a liability, equity or revenue account, growth in the credit balance is a positive change.
                        </p>
                        {/* ISA 520 Expectation Documentation */}
                        {flaggedItems.length > 0 && (
                            <div className="ledger-panel">
                                <button
                                    onClick={() => setShowExpectations(e => !e)}
                                    className="w-full flex items-center justify-between py-4 hover:bg-oatmeal-100/70 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700"
                                >
                                    <div className="flex items-center gap-3">
                                        <h3 className="font-serif font-bold text-base text-obsidian-800">ISA 520 Expectation Documentation</h3>
                                        <span className="px-2 py-0.5 rounded-xs bg-oatmeal-50 border border-oatmeal-300 text-xs font-mono text-content-secondary">
                                            {flaggedItems.length} flagged items
                                        </span>
                                    </div>
                                    <svg
                                        className={`w-5 h-5 text-content-secondary transform transition-transform ${showExpectations ? 'rotate-180' : ''}`}
                                        fill="none" stroke="currentColor" viewBox="0 0 24 24"
                                    >
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                                    </svg>
                                </button>

                                {showExpectations && (
                                    <div className="border-t border-theme">
                                        {/* Disclaimer */}
                                        <div className="px-4 py-3 bg-oatmeal-50 border-b border-theme">
                                            <p className="text-xs font-sans text-content-secondary">
                                                Practitioner-documented expectations — not generated by Paciolus. When an analytical procedure is used as a substantive procedure, ISA 520 requires the auditor to develop an expectation of the recorded amount.
                                            </p>
                                        </div>

                                        {/* Expectation fields per flagged item */}
                                        <div className="divide-y divide-theme-divider">
                                            {flaggedItems.map((item) => {
                                                const exp = expectations[item.account] ?? { auditor_expectation: '', auditor_explanation: '' };
                                                return (
                                                    <div key={item.account} className="py-4">
                                                        <div className="flex items-center gap-2 mb-2">
                                                            <span className="font-sans text-sm font-medium text-content-primary">{item.account_label || item.account}</span>
                                                            <RiskBadge level={item.risk_level as ThresholdRiskLevel} />
                                                            <span className="font-mono text-xs text-content-secondary">
                                                                {formatCurrency(fluxChange(item).amount, true)} ({fluxChange(item).percent})
                                                            </span>
                                                        </div>
                                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                                                            <div>
                                                                <label htmlFor={`flux-expectation-${item.account}`} className="block text-xs font-sans text-content-secondary mb-1">
                                                                    Practitioner Expectation
                                                                </label>
                                                                <textarea
                                                                    id={`flux-expectation-${item.account}`}
                                                                    rows={2}
                                                                    className="w-full bg-surface-input border border-theme rounded-xs p-2 text-xs font-sans text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-700 focus:border-transparent placeholder:text-content-tertiary"
                                                                    placeholder="What did you expect for this account?"
                                                                    value={exp.auditor_expectation}
                                                                    onChange={(e) => updateExpectation(item.account, 'auditor_expectation', e.target.value)}
                                                                />
                                                            </div>
                                                            <div>
                                                                <label htmlFor={`flux-explanation-${item.account}`} className="block text-xs font-sans text-content-secondary mb-1">
                                                                    Explanation of Variance
                                                                </label>
                                                                <textarea
                                                                    id={`flux-explanation-${item.account}`}
                                                                    rows={2}
                                                                    className="w-full bg-surface-input border border-theme rounded-xs p-2 text-xs font-sans text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-700 focus:border-transparent placeholder:text-content-tertiary"
                                                                    placeholder="Why does the recorded amount differ from expectation?"
                                                                    value={exp.auditor_explanation}
                                                                    onChange={(e) => updateExpectation(item.account, 'auditor_explanation', e.target.value)}
                                                                />
                                                            </div>
                                                        </div>
                                                    </div>
                                                );
                                            })}
                                        </div>

                                        {/* Export button */}
                                        <div className="py-3 border-t border-theme">
                                            <button
                                                onClick={handleExportExpectationsMemo}
                                                className="btn-secondary px-4 py-2 text-xs"
                                            >
                                                Export Expectations Memo (PDF)
                                            </button>
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                )}
                </>)}
            </motion.div>
        </div>
    );
}

const balance = (value: number) => formatBalance(value, (v) => formatCurrency(v, true));

/** The change on the economic basis, as the multi-period page and the memo show it. */
function fluxChange(item: FluxItem): { amount: number; percent: string } {
    if (item.display_change_amount === undefined || item.display_change_amount === null) {
        return { amount: item.delta_amount, percent: item.display_percent };
    }
    const percent = item.display_change_percent;
    return {
        amount: item.display_change_amount,
        percent: percent === undefined || percent === null ? 'N/m' : `${percent.toFixed(1)}%`,
    };
}

function SummaryCard({ label, value, variant = "default" }: { label: string, value: string | number, variant?: "default" | "danger" | "warning" }) {
    // E2: boxed summary cards become headline figures; clay-700 only for the high-risk count.
    const colorClass = variant === "danger" ? "text-clay-700"
        : variant === "warning" ? "text-content-secondary"
        : "text-obsidian-800";

    return <HeadlineFigure value={value} label={label} valueClassName={colorClass} />;
}

function RiskBadge({ level }: { level: ThresholdRiskLevel }) {
    const classes = RISK_BADGE_CLASSES[level] ?? RISK_BADGE_CLASSES.none;
    return (
        <span className={`px-2 py-1 rounded-xs text-xs font-sans font-medium border ${classes}`}>
            {level.toUpperCase()}
        </span>
    );
}

/** E2: the shared risk-badge classes, except "low" is neutral (green is reserved for buttons, links and "no flags"). */
const RISK_BADGE_CLASSES: Record<ThresholdRiskLevel, string> = {
    ...RISK_LEVEL_CLASSES,
    low: RISK_LEVEL_CLASSES.none,
};
