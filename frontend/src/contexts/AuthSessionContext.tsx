'use client'

/**
 * AuthSessionContext — Core authentication session provider.
 *
 * Owns the foundational auth lifecycle: in-memory access token storage,
 * HttpOnly refresh-cookie deduplication, login, register, logout, and
 * user-data refresh.  Every other auth-related context depends on this
 * one for the current token and user object.
 *
 * DATA HANDLING:
 * - JWT access tokens stored in-memory only (React ref — not storage)
 * - Refresh tokens stored as HttpOnly Secure SameSite=Lax server-set cookies
 * - User metadata in-memory only (React state) — rehydrated via /auth/refresh on reload
 * - No financial/trial balance data ever touches storage
 * - Sprint 872 (DH-01): the signed-in account id scopes the API cache
 *   (`utils/sessionScope`); ending a signed-in session empties the private
 *   cache and remounts everything under `SessionBoundary`, so contexts and
 *   hooks holding the previous account's data start empty.
 */

import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useRef,
  useSyncExternalStore,
  Fragment,
  ReactNode,
  ReactElement,
} from 'react'
import { useRouter } from 'next/navigation'
import type {
  User,
  AuthState,
  LoginCredentials,
  RegisterCredentials,
  AuthResponse,
  AuthResult,
} from '@/types/auth'
import { API_URL } from '@/utils/constants'
import {
  beginSession,
  endSession,
  getSessionGeneration,
  subscribeSessionGeneration,
} from '@/utils/sessionScope'
import { apiPost, apiGet, isAuthError, setTokenRefreshCallback, setCsrfToken, getCsrfToken } from '@/utils'
import { clearSessionMarker, markRefreshed, markSignedIn, recordSessionEnded } from '@/lib/sessionEndNotice'

/**
 * Sentinel `state.token` value used in browser cookie-auth mode where the
 * real JWT is delivered via the HttpOnly paciolus_access cookie and is not
 * readable from JS. Hooks and the apiClient 401-retry path only need a
 * truthy token to know the user is authenticated; the actual JWT is sent
 * automatically by the browser via `credentials: 'include'`. The literal
 * value is opaque — never inspect it.
 */
const COOKIE_AUTH_SENTINEL = 'cookie'

/**
 * Sprint 976: how long to wait before the one retry after a 429 from /auth/refresh — the
 * server's Retry-After (seconds) when present, else 2 s; never more than 10 s.
 */
export function refreshRetryDelayMs(response: Pick<Response, 'headers'>): number {
  const seconds = Number(response.headers.get('Retry-After'))
  const ms = Number.isFinite(seconds) && seconds > 0 ? seconds * 1000 : 2000
  return Math.min(ms, 10_000)
}

/**
 * Clear session data on logout, auth failure and account deletion: empties
 * the private API cache and in-flight requests, and moves to a new session
 * generation so `SessionBoundary` remounts data-holding contexts. User PII
 * is never persisted to browser storage, so there is none to clear there.
 */
function clearAuthSessionData(): void {
  endSession()
}

/**
 * Record which account the session now belongs to. A different account than
 * the current one (another tab signed in as someone else, or a login while
 * signed in) ends the old session first — same cleanup as a logout.
 */
function startAuthSession(user: User): void {
  beginSession(user.id)
}

/**
 * Shape of the AuthSession context value — session state + core auth methods.
 */
export interface AuthSessionContextType extends AuthState {
  login: (credentials: LoginCredentials & { rememberMe?: boolean }) => Promise<AuthResult>
  register: (credentials: RegisterCredentials) => Promise<AuthResult>
  logout: () => void | Promise<void>
  refreshUser: () => Promise<void>
}

const AuthSessionContext = createContext<AuthSessionContextType | undefined>(undefined)

export function AuthSessionProvider({ children }: { children: ReactNode }): ReactElement {
  const router = useRouter()

  const [state, setState] = useState<AuthState>({
    user: null,
    token: null,
    isAuthenticated: false,
    isLoading: true,
  })

  // In-memory access token store (survives re-renders, not page reloads)
  const tokenRef = useRef<string | null>(null)

  // Ref to prevent concurrent refresh attempts
  const refreshPromiseRef = useRef<Promise<boolean> | null>(null)

  /**
   * Attempt to refresh the access token using the HttpOnly refresh cookie.
   * Returns true if successful, false if refresh failed (user should re-login).
   * Deduplicates concurrent calls — only one refresh request in-flight at a time.
   */
  const refreshAccessToken = useCallback(async (): Promise<boolean> => {
    // If a refresh is already in progress, wait for it
    if (refreshPromiseRef.current) {
      return refreshPromiseRef.current
    }

    const promise = (async () => {
      try {
        const postRefresh = () => {
          const csrfToken = getCsrfToken()
          return fetch(`${API_URL}/auth/refresh`, {
            method: 'POST',
            credentials: 'include',  // Sends HttpOnly refresh cookie automatically
            headers: {
              'Content-Type': 'application/json',
              'X-Requested-With': 'XMLHttpRequest',
              ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
            },
            // No body — cookie is sent automatically by the browser
          })
        }
        let response = await postRefresh()

        // Sprint 976: a 429 means "too many refreshes for now", not "session over". Wait as the
        // server asks (Retry-After, capped) and try once more before treating it as signed out.
        // Concurrent callers share this one promise, so they wait too instead of retrying.
        if (response.status === 429) {
          await new Promise(resolve => setTimeout(resolve, refreshRetryDelayMs(response)))
          response = await postRefresh()
        }

        // Still rate-limited: the refresh cookie may well be valid, so do not end the session. A
        // signed-in user keeps their state (this one request fails); on a page load the user is not
        // signed in yet, so stop loading without the "session ended" notice or clearing anything.
        // (PR #471 review: Retry-After is not readable cross-origin, and the auth window is a minute.)
        if (response.status === 429) {
          if (tokenRef.current) return false
          setState(prev => ({ ...prev, isLoading: false }))
          return false
        }

        if (!response.ok) {
          // Refresh failed — cookie expired or revoked
          // Sprint 906 (UX-2 / A1): if a session was active, say so once.
          recordSessionEnded()
          clearAuthSessionData()
          tokenRef.current = null
          setState({
            user: null,
            token: null,
            isAuthenticated: false,
            isLoading: false,
          })
          return false
        }

        const data: AuthResponse = await response.json()

        // Browser default: access_token is delivered via HttpOnly cookie.
        // Body access_token is undefined unless the client sent the
        // X-Token-Response: bearer opt-in header. Fall back to the
        // sentinel so hooks and the apiClient 401-retry path see a truthy
        // token; the actual JWT travels via the cookie.
        const resolvedToken = data.access_token ?? COOKIE_AUTH_SENTINEL
        tokenRef.current = resolvedToken

        // Security Sprint: Read user-bound CSRF token from auth response
        if (data.csrf_token) setCsrfToken(data.csrf_token)

        startAuthSession(data.user)
        markRefreshed()
        setState({
          user: data.user,
          token: resolvedToken,
          isAuthenticated: true,
          isLoading: false,
        })

        return true
      } catch {
        // Network error during refresh (offline, proxy, CORS failure). The
        // session cannot be confirmed, so treat it as signed out — otherwise
        // isLoading stays true and every authenticated page spins forever
        // instead of redirecting to /login (found 2026-11-15).
        clearAuthSessionData()
        tokenRef.current = null
        setState({
          user: null,
          token: null,
          isAuthenticated: false,
          isLoading: false,
        })
        return false
      } finally {
        refreshPromiseRef.current = null
      }
    })()

    refreshPromiseRef.current = promise
    return promise
  }, [])

  // Register the token refresh callback for apiClient 401 interception
  useEffect(() => {
    setTokenRefreshCallback(async () => {
      const success = await refreshAccessToken()
      if (success) {
        return tokenRef.current
      }
      return null
    })

    return () => {
      setTokenRefreshCallback(null)
    }
  }, [refreshAccessToken])

  // Initialize auth state — attempt silent refresh via HttpOnly cookie
  useEffect(() => {
    const initAuth = async () => {
      try {
        // Attempt silent refresh — HttpOnly cookie sent automatically by browser.
        // refreshAccessToken sets isLoading: false on both success and failure paths.
        await refreshAccessToken()
      } catch (error) {
        console.error('Error initializing auth:', error instanceof Error ? error.name : 'unknown error')
        clearAuthSessionData()
        setState(prev => ({ ...prev, isLoading: false }))
      }
    }

    initAuth()
  }, [refreshAccessToken])

  // Login function
  const login = useCallback(async (credentials: LoginCredentials & { rememberMe?: boolean }): Promise<AuthResult> => {
    const { data, error, ok } = await apiPost<AuthResponse>(
      '/auth/login',
      null, // No token for login
      { email: credentials.email, password: credentials.password, remember_me: credentials.rememberMe ?? false }
    )

    if (ok && data?.user) {
      // Browser default: access_token comes via HttpOnly cookie, not body.
      // Fall back to the sentinel so token consumers see a truthy value.
      const resolvedToken = data.access_token ?? COOKIE_AUTH_SENTINEL
      tokenRef.current = resolvedToken

      // Security Sprint: Read user-bound CSRF token from login response
      if (data.csrf_token) setCsrfToken(data.csrf_token)

      startAuthSession(data.user)
      markSignedIn()
      setState({
        user: data.user,
        token: resolvedToken,
        isAuthenticated: true,
        isLoading: false,
      })

      return { success: true }
    }

    return { success: false, error: error || 'Login failed' }
  }, [])

  // Register function
  const register = useCallback(async (credentials: RegisterCredentials): Promise<AuthResult> => {
    const { data, error, ok } = await apiPost<AuthResponse>(
      '/auth/register',
      null, // No token for registration
      { email: credentials.email, password: credentials.password }
    )

    if (ok && data?.user) {
      // Browser default: access_token comes via HttpOnly cookie, not body.
      const resolvedToken = data.access_token ?? COOKIE_AUTH_SENTINEL
      tokenRef.current = resolvedToken

      // Security Sprint: Read user-bound CSRF token from register response
      if (data.csrf_token) setCsrfToken(data.csrf_token)

      startAuthSession(data.user)
      markSignedIn()
      setState({
        user: data.user,
        token: resolvedToken,
        isAuthenticated: true,
        isLoading: false,
      })

      return { success: true }
    }

    return { success: false, error: error || 'Registration failed' }
  }, [])

  // Logout function — revokes HttpOnly refresh cookie server-side
  const logout = useCallback(async () => {
    // Best-effort server-side revocation (don't block on failure)
    try {
      const csrfToken = getCsrfToken()
      await fetch(`${API_URL}/auth/logout`, {
        method: 'POST',
        credentials: 'include',  // Sends HttpOnly cookie for server-side revocation
        headers: {
          'Content-Type': 'application/json',
          'X-Requested-With': 'XMLHttpRequest',  // Sprint 653: custom-header CSRF fallback
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
        },
        // No body — cookie is sent automatically
      })
    } catch {
      // Ignore — we're logging out regardless
    }

    // Clear in-memory token + cached user + CSRF token
    tokenRef.current = null
    clearSessionMarker()
    clearAuthSessionData()
    setCsrfToken(null)

    // Reset state
    setState({
      user: null,
      token: null,
      isAuthenticated: false,
      isLoading: false,
    })

    // Redirect to login
    router.push('/login')
  }, [router])

  // Refresh user data from API
  const refreshUser = useCallback(async () => {
    if (!state.token) return

    const { data, status, ok } = await apiGet<User>('/auth/me', state.token)

    if (ok && data) {
      startAuthSession(data)
      setState(prev => ({ ...prev, user: data }))
    } else if (isAuthError(status)) {
      // Try silent refresh before logging out
      const refreshed = await refreshAccessToken()
      if (!refreshed) {
        logout()
      }
    }
  }, [state.token, logout, refreshAccessToken])

  const contextValue: AuthSessionContextType = {
    ...state,
    login,
    register,
    logout,
    refreshUser,
  }

  return (
    <AuthSessionContext.Provider value={contextValue}>
      {children}
    </AuthSessionContext.Provider>
  )
}

/**
 * Remounts its children whenever a signed-in session ends (DH-01), so every
 * context and hook below it — engagement, diagnostic, mapping, workspace,
 * batch upload, page-level fetch state — drops the previous account's data.
 * Signing in from signed-out does not remount.
 */
export function SessionBoundary({ children }: { children: ReactNode }): ReactElement {
  const generation = useSyncExternalStore(
    subscribeSessionGeneration,
    getSessionGeneration,
    getSessionGeneration,
  )
  return <Fragment key={generation}>{children}</Fragment>
}

/**
 * The auth session, or undefined outside an AuthSessionProvider (Sprint 906):
 * for small shared components that must also render without one.
 */
export function useAuthSessionOptional(): AuthSessionContextType | undefined {
  return useContext(AuthSessionContext)
}

/**
 * Hook to consume the core auth session context.
 * Provides: user, token, isAuthenticated, isLoading, login, register, logout, refreshUser.
 */
export function useAuthSession(): AuthSessionContextType {
  const context = useContext(AuthSessionContext)
  if (context === undefined) {
    throw new Error('useAuthSession must be used within an AuthSessionProvider')
  }
  return context
}
