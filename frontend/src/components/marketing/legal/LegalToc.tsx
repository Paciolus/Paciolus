'use client'

import { useEffect, useState } from 'react'

/**
 * LegalToc — Sprint 954. The contents list beside a legal document: a sticky
 * column on desktop, a collapsed <details> on phones (CSS shows one or the
 * other). Marks the section being read with `aria-current`.
 */

export interface LegalTocItem {
  id: string
  label: string
}

function useActiveSection(ids: string[]): string | undefined {
  const [active, setActive] = useState<string | undefined>(ids[0])
  useEffect(() => {
    let frame = 0
    // The active section is the last one whose heading has passed the line just
    // under the sticky nav; above the first heading, the first section.
    const update = () => {
      frame = 0
      let current = ids[0]
      for (const id of ids) {
        const el = document.getElementById(id)
        if (el && el.getBoundingClientRect().top <= 140) current = id
      }
      setActive(current)
    }
    const onScroll = () => { if (!frame) frame = window.requestAnimationFrame(update) }
    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      if (frame) window.cancelAnimationFrame(frame)
    }
  }, [ids])
  return active
}

export function LegalToc({ items }: { items: LegalTocItem[] }) {
  const [ids] = useState(() => items.map(i => i.id))
  const active = useActiveSection(ids)
  const list = (
    <ol className="ps-legal-toc-list">
      {items.map(item => (
        <li key={item.id}>
          <a href={`#${item.id}`} aria-current={active === item.id ? 'location' : undefined}>{item.label}</a>
        </li>
      ))}
    </ol>
  )
  return (
    <>
      <nav aria-label="Contents" className="ps-legal-toc ps-legal-toc-desktop" data-legal-toc>
        <p className="ps-legal-label">CONTENTS</p>
        {list}
      </nav>
      <details className="ps-legal-toc ps-legal-toc-mobile">
        <summary>Contents <span className="ps-legal-toc-count">{items.length}</span></summary>
        <nav aria-label="Contents">{list}</nav>
      </details>
    </>
  )
}
