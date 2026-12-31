'use client'

import { useEffect, type ReactElement } from 'react'
import { usePathname } from 'next/navigation'
import { resolveTheme } from '@/lib/theme-routes'

/**
 * Keeps `data-theme` correct across client-side navigations.
 *
 * The server resolves the theme from the pathname (see `app/layout.tsx`), so light routes are not
 * served dark and then flipped after hydration.
 *
 * This effect is needed as well: an App Router client-side navigation does not
 * re-render the root layout, so the `<html>` attribute would keep the theme of
 * whichever route was server-rendered first. Both paths call the same
 * `resolveTheme`, so they cannot disagree — the route→theme map lives in
 * `lib/theme-routes.ts` and is asserted against the filesystem by
 * `theme-routes.test.ts`.
 */
export function ThemeProvider({ children }: { children: React.ReactNode }): ReactElement {
  const pathname = usePathname()

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', resolveTheme(pathname))
  }, [pathname])

  return <>{children}</>
}
