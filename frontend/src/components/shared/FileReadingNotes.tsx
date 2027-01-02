/**
 * How the uploaded file was read (its sheet, its Dr/Cr marks, the order of its dates) and the
 * amounts in it that could not be. Renders nothing when there is nothing to say.
 */
interface FileReadingNotesProps {
  /** From the API: a result saved before this list existed has none. */
  notes: unknown
  className?: string
}

export function FileReadingNotes({ notes, className = '' }: FileReadingNotesProps) {
  const lines = Array.isArray(notes) ? notes.filter((note): note is string => typeof note === 'string') : []
  if (lines.length === 0) return null
  return (
    <section
      aria-label="Notes on the file"
      data-testid="file-reading-notes"
      className={`border-y border-oatmeal-300 px-1 py-3 ${className}`}
    >
      <h3 className="font-serif text-sm font-bold text-content-primary">Notes on the file</h3>
      <ul className="mt-1 space-y-1">
        {lines.map(line => (
          <li key={line} className="font-sans text-sm text-content-secondary">
            {line}
          </li>
        ))}
      </ul>
    </section>
  )
}
