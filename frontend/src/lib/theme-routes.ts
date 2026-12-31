/**
 * Route → theme resolution for "The Vault" architecture.
 *
 * Dark is the vault exterior: the marketing surfaces and the authentication
 * flow. Light is the vault interior: tools, engagements, settings, diagnostics.
 * The theme is a property of the route, not a user preference, so there is no
 * toggle.
 *
 * Kept out of `ThemeProvider` for two reasons.
 *
 * **No flash.** Resolving the theme in a `useEffect` alone would serve every
 * light route — every tool, engagement and settings page — dark, paint it dark,
 * and flip it to light after hydration. `await headers()` in the root layout
 * forces dynamic rendering for CSP nonces, so no static prerender would soften
 * it. The resolution happens on the server (the proxy puts the pathname in a
 * request header) *and* on the client for subsequent navigations, both through
 * this one function, so the two cannot disagree.
 *
 * **A list that cannot stop matching.** A dark route missing from the set
 * resolves the *light* palette and renders as a light page inside the dark auth
 * shell. `/checkout`, which paints its own `bg-surface-page` /
 * `bg-surface-card`, would show it — on the page where customers pay.
 *
 * A URL does not carry its route group (`(marketing)/about` is served at
 * `/about`), so this cannot be derived from the pathname at runtime and the set
 * below is necessarily data. It is not *merely* hand-maintained:
 * `theme-routes.test.ts` walks `src/app` for every `page.tsx`,
 * derives each route's URL and its route group, and asserts that this set is
 * exactly the pages under `(marketing)` and `(auth)`. Adding a route to either
 * group without adding it here fails the suite.
 */

export type Theme = 'dark' | 'light'

/**
 * Every route served with the dark theme: the `(marketing)` and `(auth)` route
 * groups. All are static paths — neither group contains a dynamic segment —
 * which is why exact matching is sufficient and no prefix rules are needed.
 *
 * Keep alphabetised within each group. `theme-routes.test.ts` is the authority
 * on the contents.
 */
export const DARK_ROUTES: ReadonlySet<string> = new Set([
  // (marketing)
  '/',
  '/about',
  '/approach',
  '/contact',
  '/data-handling',
  '/demo',
  '/pricing',
  '/privacy',
  '/security',
  '/sources',
  '/subprocessors',
  '/terms',
  '/trust',
  // (auth)
  '/cancel-email-change',
  '/checkout',
  '/checkout/success',
  '/forgot-password',
  '/login',
  '/register',
  '/reset-password',
  '/verification-pending',
  '/verify-email',
])

/** The theme applied to any route not in `DARK_ROUTES`. */
export const DEFAULT_THEME: Theme = 'light'

/**
 * Resolve a pathname to its theme.
 *
 * Tolerates a trailing slash and a query string so that a caller reading a raw
 * request header gets the same answer as one passing `usePathname()`.
 */
export function resolveTheme(pathname: string | null | undefined): Theme {
  if (!pathname) return DEFAULT_THEME

  // Strip query/hash, then any trailing slash (but keep the root '/').
  // `?? ''` because `noUncheckedIndexedAccess` types `split()[0]` as possibly
  // undefined even though it never is.
  let path = pathname.split(/[?#]/)[0] ?? ''
  if (path.length > 1 && path.endsWith('/')) {
    path = path.replace(/\/+$/, '')
  }
  if (path === '') path = '/'

  return DARK_ROUTES.has(path) ? 'dark' : DEFAULT_THEME
}
