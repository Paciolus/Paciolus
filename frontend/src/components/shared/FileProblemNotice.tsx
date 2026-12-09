/**
 * Sprint 924 (QE-3): the reason a picked file was not uploaded (wrong type, too large).
 * Shown under the drop zone; renders nothing when there is no problem.
 */
interface FileProblemNoticeProps {
  message: string | null
  className?: string
}

export function FileProblemNotice({ message, className = '' }: FileProblemNoticeProps) {
  if (!message) return null
  return (
    <p
      role="alert"
      data-testid="file-problem"
      className={`font-sans text-sm text-theme-error-text bg-theme-error-bg border border-theme-error-border border-l-4 border-l-clay-500 rounded-lg px-4 py-3 ${className}`}
    >
      {message}
    </p>
  )
}
