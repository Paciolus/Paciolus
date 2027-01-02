'use client';

import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  ReactNode,
  ReactElement,
} from 'react';
import { useSearchParams, useRouter, usePathname } from 'next/navigation';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import { useEngagement } from '@/hooks/useEngagement';
import type { Engagement, ToolRun, MaterialityCascade } from '@/types/engagement';

/**
 * EngagementContext
 *
 * Manages the "active engagement" state for the engagements page.
 * Reads ?engagement=X from URL on mount, syncs to URL on change.
 *
 * Scoped to the engagements page only (not in global providers.tsx).
 */

interface EngagementContextType {
  activeEngagement: Engagement | null;
  toolRuns: ToolRun[];
  materiality: MaterialityCascade | null;
  isLoading: boolean;
  toastMessage: string | null;
  selectEngagement: (id: number) => Promise<void>;
  clearEngagement: () => void;
  refreshToolRuns: () => Promise<void>;
  triggerLinkToast: (toolName: string) => void;
  dismissToast: () => void;
}

const EngagementContext = createContext<EngagementContextType | undefined>(undefined);

export function EngagementProvider({ children }: { children: ReactNode }): ReactElement {
  const { isAuthenticated, token } = useAuthSession();
  const { getEngagement, getToolRuns, getMateriality } = useEngagement({ autoFetch: false });
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const [activeEngagement, setActiveEngagement] = useState<Engagement | null>(null);
  const [toolRuns, setToolRuns] = useState<ToolRun[]>([]);
  const [materiality, setMateriality] = useState<MaterialityCascade | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // The engagement most recently asked for. An answer about any other one arrives too late to show.
  const wantedIdRef = useRef<number | null>(null);

  const triggerLinkToast = useCallback((toolName: string) => {
    if (!activeEngagement) return;
    setToastMessage(`${toolName} results linked to workspace`);
  }, [activeEngagement]);

  const dismissToast = useCallback(() => setToastMessage(null), []);

  const selectEngagement = useCallback(async (id: number) => {
    wantedIdRef.current = id;
    setIsLoading(true);

    const [engagement, runs, mat] = await Promise.all([
      getEngagement(id),
      getToolRuns(id),
      getMateriality(id),
    ]);
    if (wantedIdRef.current !== id) return;

    if (engagement) {
      setActiveEngagement(engagement);
      setToolRuns(runs);
      setMateriality(mat);

      // Sync to URL
      const params = new URLSearchParams(searchParams.toString());
      params.set('engagement', id.toString());
      router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    } else {
      // The one shown before stays selected.
      wantedIdRef.current = activeEngagement?.id ?? null;
    }

    setIsLoading(false);
  }, [activeEngagement, getEngagement, getToolRuns, getMateriality, searchParams, router, pathname]);

  const clearEngagement = useCallback(() => {
    wantedIdRef.current = null;
    setIsLoading(false);
    setActiveEngagement(null);
    setToolRuns([]);
    setMateriality(null);

    // Remove from URL
    const params = new URLSearchParams(searchParams.toString());
    params.delete('engagement');
    const qs = params.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [searchParams, router, pathname]);

  const refreshToolRuns = useCallback(async () => {
    if (!activeEngagement) return;

    const runs = await getToolRuns(activeEngagement.id);
    if (wantedIdRef.current === activeEngagement.id) setToolRuns(runs);
  }, [activeEngagement, getToolRuns]);

  // Read ?engagement=X from URL on mount.
  //
  // Intentional one-shot pattern: deps are limited to the auth gate so this
  // effect only fires when the user becomes authenticated. The omitted deps
  // (`searchParams`, `selectEngagement`, `activeEngagement`) are read inside
  // but should NOT re-trigger the effect:
  //   • `searchParams` changes on every URL update (including selectEngagement's
  //     own router.replace) — including it would loop.
  //   • `selectEngagement` re-creates whenever searchParams change — same loop.
  //   • `activeEngagement` is the guard that prevents re-execution once a
  //     selection has been made; including it would re-run the effect on every
  //     selection change (defeating the "mount-once" intent).
  // The activeEngagement-guard inside the body is the load-bearing mechanism
  // that prevents over-firing.
  useEffect(() => {
    if (!isAuthenticated || !token) return;

    const engagementId = searchParams.get('engagement');
    if (engagementId && !activeEngagement) {
      const id = parseInt(engagementId, 10);
      if (!isNaN(id)) {
        selectEngagement(id);
      }
    }
  }, [isAuthenticated, token]); // eslint-disable-line react-hooks/exhaustive-deps

  const contextValue = useMemo<EngagementContextType>(
    () => ({
      activeEngagement,
      toolRuns,
      materiality,
      isLoading,
      toastMessage,
      selectEngagement,
      clearEngagement,
      refreshToolRuns,
      triggerLinkToast,
      dismissToast,
    }),
    [
      activeEngagement,
      toolRuns,
      materiality,
      isLoading,
      toastMessage,
      selectEngagement,
      clearEngagement,
      refreshToolRuns,
      triggerLinkToast,
      dismissToast,
    ],
  );

  return (
    <EngagementContext.Provider value={contextValue}>
      {children}
    </EngagementContext.Provider>
  );
}

export function useEngagementContext(): EngagementContextType {
  const context = useContext(EngagementContext);
  if (context === undefined) {
    throw new Error('useEngagementContext must be used within an EngagementProvider');
  }
  return context;
}

/** Flattened engagement context for tool pages */
export type OptionalEngagementContext = EngagementContextType & {
  engagementId: number | null;
};

/**
 * Safe engagement context accessor
 *
 * Returns null when no EngagementProvider is present (instead of throwing).
 * Critical for useAuditUpload backward compatibility — tools work standalone
 * when no engagement context wraps them.
 *
 * Exposes `engagementId` directly to eliminate triple-chain
 * `engagement?.activeEngagement?.id` across consumer files.
 */
export function useOptionalEngagementContext(): OptionalEngagementContext | null {
  const context = useContext(EngagementContext);
  if (!context) return null;
  return {
    ...context,
    engagementId: context.activeEngagement?.id ?? null,
  };
}
