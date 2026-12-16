import type { ReactNode } from 'react'

/**
 * HeadlineFigure — Sprint 962 (E2 "Annual Report" look).
 *
 * A large serif count with an eyebrow label under it. Large serif is allowed
 * only for the dashboard counts and the risk tier (E2 rules); amounts stay
 * `font-mono` everywhere else.
 */

interface HeadlineFigureProps {
  value: ReactNode
  label: ReactNode
  /** `lg` for counts (52px), `md` for a short phrase such as a time. */
  size?: 'lg' | 'md'
  /** Text colour class for the value; defaults to obsidian. */
  valueClassName?: string
  className?: string
  'data-testid'?: string
}

export function HeadlineFigure({
  value,
  label,
  size = 'lg',
  valueClassName = 'text-obsidian-800',
  className = '',
  'data-testid': testId,
}: HeadlineFigureProps) {
  const valueSize =
    size === 'lg' ? 'text-[40px] sm:text-[52px] leading-none' : 'text-xl sm:text-[22px] leading-tight mt-3'
  return (
    <div className={`headline-figure ${className}`} data-testid={testId}>
      <p className={`m-0 font-serif font-bold ${valueSize} ${valueClassName}`}>{value}</p>
      <p className="eyebrow mt-2.5 mb-0">{label}</p>
    </div>
  )
}

export default HeadlineFigure
