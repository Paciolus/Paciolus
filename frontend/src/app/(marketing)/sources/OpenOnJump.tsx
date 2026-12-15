'use client'

import { useEffect } from 'react'

/**
 * Opens a tool's rule table when the jump list (or any link) targets it — Sprint 954.
 * The tables are native `<details>`, so without JavaScript they still open by click.
 */
export function OpenOnJump() {
  useEffect(() => {
    const open = () => {
      const id = decodeURIComponent(window.location.hash.slice(1))
      if (!id) return
      const details = document.getElementById(id)?.querySelector('details')
      if (details && !details.open) details.open = true
    }
    open()
    window.addEventListener('hashchange', open)
    return () => window.removeEventListener('hashchange', open)
  }, [])
  return null
}
