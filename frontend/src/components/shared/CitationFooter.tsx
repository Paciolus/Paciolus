'use client'

import Link from 'next/link'
import { getCitation } from '@/lib/citations'

interface CitationFooterProps {
  standards: readonly string[]
}

/**
 * Footer section listing all standards cited on a page,
 * with official and free links.
 */
export function CitationFooter({ standards }: CitationFooterProps) {
  const citations = standards
    .map((code) => getCitation(code))
    .filter((c): c is NonNullable<typeof c> => c != null)

  if (citations.length === 0) return null

  return (
    <div className="mt-8 pt-4 border-t-4 border-obsidian-800">
      <h3 className="eyebrow mb-3">
        Standards Referenced
      </h3>
      <ul className="space-y-2">
        {citations.map((citation) => (
          <li key={citation.code} className="flex flex-col gap-0.5">
            <div className="flex items-baseline gap-2">
              <span className="font-mono text-xs text-content-primary font-medium">
                {citation.code}
              </span>
              <span className="font-sans text-xs text-content-secondary">
                {citation.fullName}
              </span>
            </div>
            {citation.note && (
              <p className="font-sans text-[11px] text-content-secondary">{citation.note}</p>
            )}
            <div className="flex items-center gap-3 pl-0">
              {citation.officialUrl ? (
                <a
                  href={citation.officialUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-sans text-[11px] text-sage-700 hover:text-obsidian-800 underline underline-offset-2"
                >
                  {citation.officialNote}
                </a>
              ) : (
                <span className="font-sans text-[11px] text-content-secondary">{citation.officialNote}</span>
              )}
              {citation.freeUrl && (
                <a
                  href={citation.freeUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-sans text-[11px] text-sage-700 hover:text-obsidian-800 underline underline-offset-2"
                >
                  {citation.freeNote}
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
      {/* Sprint 835: Paciolus cites authorities; it is not one. */}
      <p className="mt-4 font-sans text-[11px] text-content-secondary">
        Paciolus is not a standard-setter. Standards are cited so you can read the source; thresholds that no standard
        sets are Paciolus conventions.{' '}
        <Link href="/sources" className="text-sage-700 hover:text-obsidian-800 underline underline-offset-2">
          See where each rule comes from
        </Link>
        .
      </p>
    </div>
  )
}
