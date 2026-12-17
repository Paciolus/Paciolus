"use client";

import Link from 'next/link';
import { motion } from 'framer-motion';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import { useDiagnostic } from '@/contexts/DiagnosticContext';
import { GuestCTA , DisclaimerBox, CitationFooter } from '@/components/shared';
import { HeadlineFigure, LedgerTable, PageMasthead } from '@/components/ui/ledger';
import { RISK_LEVEL_CLASSES, type ThresholdRiskLevel } from '@/utils/themeUtils';

export default function ReconPage() {
    const { isAuthenticated } = useAuthSession();
    const { result } = useDiagnostic();

    if (!isAuthenticated) {
        return (
            <div className="min-h-screen bg-surface-page text-content-primary p-8 flex flex-col items-center justify-center">
                <h2 className="text-xl font-serif font-bold text-content-secondary mb-4">Reconciliation Scoring</h2>
                <GuestCTA description="Reconciliation Scoring requires a verified account. Sign in or create an account to continue." />
            </div>
        );
    }

    if (!result) {
        return (
            <div className="min-h-screen bg-surface-page text-content-primary p-8 flex flex-col items-center justify-center">
                <h2 className="text-xl font-serif font-bold text-content-secondary mb-4">No Analysis Data Found</h2>
                <p className="mb-6 font-sans text-content-secondary">Please run a Flux Analysis first to generate reconciliation scores.</p>
                <Link href="/flux" className="btn-primary no-underline">
                    Go to Flux Analysis
                </Link>
            </div>
        );
    }

    // Sort scores by risk (High -> Low)
    const scores = [...result.recon.scores].sort((a, b) => b.score - a.score);

    return (
        <div className="min-h-screen bg-surface-page text-content-primary">
            <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="page-container"
            >
                {/* E2: shared page masthead; the back link sits in the actions slot */}
                <PageMasthead
                    compact
                    className="mb-8"
                    title="Reconciliation Scoring"
                    actions={
                        <Link href="/flux" className="ledger-link">
                            ← Back to Flux
                        </Link>
                    }
                >
                    <p className="m-0 max-w-3xl text-base text-content-secondary">Prioritize account reconciliations based on risk factors.</p>
                </PageMasthead>

                {/* Stats — E2: boxed cards become headline figures under a 1px rule */}
                <div className="ledger-panel grid grid-cols-1 md:grid-cols-3 gap-x-6 gap-y-4 pt-5 mb-10">
                    <div>
                        <HeadlineFigure value={result.recon.stats.high} label="High Risk Accounts" valueClassName="text-clay-700" />
                        <p className="text-xs text-content-secondary mt-1 font-sans">Require detailed evidence</p>
                    </div>
                    <div className="md:border-l md:border-oatmeal-300 md:pl-6">
                        <HeadlineFigure value={result.recon.stats.medium} label="Medium Risk Accounts" />
                        <p className="text-xs text-content-secondary mt-1 font-sans">Standard review needed</p>
                    </div>
                    <div className="md:border-l md:border-oatmeal-300 md:pl-6">
                        <HeadlineFigure value={result.recon.stats.low} label="Low Risk Accounts" />
                        <p className="text-xs text-content-secondary mt-1 font-sans">Automated/Batch approval</p>
                    </div>
                </div>

                {/* Grid */}
                <LedgerTable className="mb-8">
                        <thead>
                            <tr>
                                <th>Account</th>
                                <th className="text-center">Score</th>
                                <th className="text-center">Band</th>
                                <th>Risk Factors</th>
                                <th>Suggested Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            {scores.map((item) => (
                                <tr key={item.account} className="hover:bg-oatmeal-100/70">
                                    <td className="font-medium text-content-primary">{item.account}</td>
                                    <td className="text-center font-mono font-bold text-content-primary">{item.score}</td>
                                    <td className="text-center">
                                        <RiskBadge level={item.band as ThresholdRiskLevel} />
                                    </td>
                                    <td>
                                        <div className="flex flex-wrap gap-2">
                                            {item.factors.map((f, i) => (
                                                <span key={`${item.account}-factor-${i}`} className="px-2 py-0.5 bg-oatmeal-100 text-content-secondary text-xs rounded-xs border border-oatmeal-300 font-sans">
                                                    {f}
                                                </span>
                                            ))}
                                        </div>
                                    </td>
                                    <td className="text-content-secondary">
                                        {item.action}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                </LedgerTable>

                <DisclaimerBox sourcesFor="conventions">
                    Reconciliation diagnostic scores are analytical indicators to assist professional auditors in
                    prioritizing account reconciliations. Scores are not audit conclusions and should be
                    interpreted in the context of the specific engagement. They are not a substitute for
                    professional judgment or sufficient audit evidence.
                </DisclaimerBox>
                <CitationFooter standards={['ISA 520', 'ISA 500']} />
            </motion.div>
        </div>
    );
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
