import type { ReactNode } from 'react'
import { PageMasthead } from '@/components/ui/ledger'
import { ToolGuideLink } from './ToolGuidance'
import { ToolWalkthroughButton } from './ToolWalkthroughButton'

/**
 * ToolMasthead
 *
 * The one header every tool page uses: the references eyebrow, the serif 900
 * title, the description, and on the right the walkthrough play button and the "Reference guide" link
 * (secondary) followed by any page actions (the memo export, primary, once
 * results exist; the settings button).
 */
interface ToolMastheadProps {
  toolKey: string
  eyebrow?: ReactNode
  title: ReactNode
  subtitle?: ReactNode
  /** Rendered before the guide link (e.g. the settings icon button). */
  leadingActions?: ReactNode
  /** Rendered after the guide link (e.g. the primary export). */
  actions?: ReactNode
}

export function ToolMasthead({ toolKey, eyebrow, title, subtitle, leadingActions, actions }: ToolMastheadProps) {
  return (
    <PageMasthead
      compact
      className="mb-6"
      eyebrow={eyebrow}
      title={title}
      actions={
        <>
          {leadingActions}
          <ToolWalkthroughButton toolKey={toolKey} />
          <ToolGuideLink toolKey={toolKey} />
          {actions}
        </>
      }
      data-testid="tool-masthead"
    >
      {subtitle && <p className="m-0 max-w-3xl text-base text-content-secondary">{subtitle}</p>}
    </PageMasthead>
  )
}

export default ToolMasthead
