'use client'

import { memo, ReactNode } from 'react'
import { motion } from 'framer-motion'

type AccentColor = 'sage' | 'clay' | 'obsidian' | 'oatmeal'

interface SectionHeaderProps {
  /** Section title displayed in serif font */
  title: string
  /** Optional subtitle displayed below the title */
  subtitle?: string
  /** Icon element - can be SVG, emoji, or any ReactNode */
  icon?: ReactNode
  /** Background color for the icon container */
  accentColor?: AccentColor
  /** Optional badge/status element on the right side */
  badge?: ReactNode
  /** Whether to animate the header entrance */
  animate?: boolean
  /** Additional CSS classes */
  className?: string
}

// Color mappings for icon backgrounds
// Sprint 965 (E2 "Annual Report" look): the icon sits plain, without a tinted
// tile; the accent survives only as clay for a clay header.
const ACCENT_BG_CLASSES: Record<AccentColor, string> = {
  sage: '',
  clay: '',
  obsidian: '',
  oatmeal: '',
}

const ACCENT_TEXT_CLASSES: Record<AccentColor, string> = {
  sage: 'text-obsidian-800',
  clay: 'text-clay-700',
  obsidian: 'text-obsidian-800',
  oatmeal: 'text-obsidian-800',
}

/**
 * SectionHeader - Shared section header component
 *
 * Provides consistent header styling across analytics sections:
 * KeyMetricsSection, TrendSection, IndustryMetricsSection, RollingWindowSection
 *
 * Design: Oat & Obsidian theme compliant
 * - Title uses font-serif (Merriweather)
 * - Subtitle uses font-sans (Lato)
 * - Icon container with accent color background
 *
 * Sprint 41: Performance Quick Wins - Shared Component Extraction
 */
export const SectionHeader = memo(function SectionHeader({
  title,
  subtitle,
  icon,
  accentColor = 'sage',
  badge,
  animate = true,
  className = '',
}: SectionHeaderProps) {
  const content = (
    <div className={`flex items-center justify-between mb-4 pt-3 border-t-4 border-obsidian-800 ${className}`}>
      <div className="flex items-center gap-3">
        {/* Icon Container */}
        {icon && (
          <div
            className={`w-6 h-6 ${ACCENT_BG_CLASSES[accentColor]} flex items-center justify-center`}
          >
            <span className={ACCENT_TEXT_CLASSES[accentColor]}>{icon}</span>
          </div>
        )}

        {/* Title and Subtitle */}
        <div>
          <h3 className="font-serif font-bold text-content-primary text-xl">
            {title}
          </h3>
          {subtitle && (
            <p className="text-content-secondary text-xs font-sans">{subtitle}</p>
          )}
        </div>
      </div>

      {/* Badge/Status Area */}
      {badge && <div className="flex items-center gap-3">{badge}</div>}
    </div>
  )

  if (animate) {
    return (
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {content}
      </motion.div>
    )
  }

  return content
})

SectionHeader.displayName = 'SectionHeader'

export default SectionHeader
