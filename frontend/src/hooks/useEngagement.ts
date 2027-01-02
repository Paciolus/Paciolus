/**
 * Paciolus useEngagement Hook
 *
 * CRUD hook for engagement management, following useClients pattern.
 *
 * DATA HANDLING:
 * - Engagement data fetched from API, stored in React state only
 * - No financial data — metadata only
 */

'use client';

import { useState, useCallback, useEffect } from 'react';
import { useAuthSession } from '@/contexts/AuthSessionContext';
import { useToast } from '@/contexts/ToastContext';
import type {
  Engagement,
  EngagementCreateInput,
  EngagementUpdateInput,
  ToolRun,
  ToolRunTrend,
  MaterialityCascade,
  ConvergenceResponse,
} from '@/types/engagement';
import { deliverDownload } from '@/utils/deliverDownload';
import { fetchAllPages } from '@/utils/fetchAllPages';
import { apiGet, apiPost, apiPut, apiDelete, apiDownload, isAuthError } from '@/utils';

interface UseEngagementOptions {
  /** Auto-fetch engagements on mount (default: true) */
  autoFetch?: boolean;
}

export interface UseEngagementReturn {
  /** Every engagement that matches, not one page of them */
  engagements: Engagement[];
  totalCount: number;
  isLoading: boolean;
  error: string | null;
  fetchEngagements: (clientId?: number, status?: string) => Promise<void>;
  createEngagement: (data: EngagementCreateInput) => Promise<Engagement | null>;
  updateEngagement: (id: number, data: EngagementUpdateInput) => Promise<Engagement | null>;
  archiveEngagement: (id: number) => Promise<boolean>;
  /** Make a completed engagement active again. The server records who did it and when. */
  reopenEngagement: (id: number) => Promise<Engagement | null>;
  /** Complete an active engagement, or say why the server refused (what is still open). */
  completeEngagement: (id: number) => Promise<{ engagement: Engagement | null; refusal: string | null }>;
  getEngagement: (id: number) => Promise<Engagement | null>;
  getMateriality: (id: number) => Promise<MaterialityCascade | null>;
  getToolRuns: (id: number) => Promise<ToolRun[]>;
  getConvergence: (id: number) => Promise<ConvergenceResponse | null>;
  getToolRunTrends: (id: number) => Promise<ToolRunTrend[]>;
  downloadConvergenceCsv: (id: number) => Promise<void>;
  refresh: () => Promise<void>;
}

export function useEngagement(options: UseEngagementOptions = {}): UseEngagementReturn {
  const { autoFetch = true } = options;
  const { token, isAuthenticated } = useAuthSession();
  const toast = useToast();

  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchEngagements = useCallback(async (
    clientId?: number,
    status?: string,
  ) => {
    if (!isAuthenticated || !token) {
      setEngagements([]);
      setTotalCount(0);
      return;
    }

    setIsLoading(true);
    setError(null);

    const { data, error: apiError, ok, status: httpStatus } = await fetchAllPages<Engagement>(
      '/engagements',
      token,
      { client_id: clientId?.toString(), status },
      { skipCache: true },
    );

    if (!ok) {
      if (isAuthError(httpStatus)) {
        setError('Session expired. Please log in again.');
        setEngagements([]);
      } else {
        setError(apiError || 'Failed to fetch workspaces');
      }
      setIsLoading(false);
      return;
    }

    if (data) {
      setEngagements(data.items);
      setTotalCount(data.totalCount);
    }

    setIsLoading(false);
  }, [isAuthenticated, token]);

  const createEngagement = useCallback(async (
    data: EngagementCreateInput,
  ): Promise<Engagement | null> => {
    if (!isAuthenticated || !token) {
      setError('Not authenticated');
      return null;
    }

    setIsLoading(true);
    setError(null);

    const { data: newEngagement, error: apiError, ok } = await apiPost<Engagement>(
      '/engagements',
      token,
      data,
    );

    if (!ok || !newEngagement) {
      setError(apiError || 'Failed to create workspace');
      setIsLoading(false);
      return null;
    }

    setEngagements(prev => [newEngagement, ...prev]);
    setTotalCount(prev => prev + 1);
    setIsLoading(false);

    return newEngagement;
  }, [isAuthenticated, token]);

  const updateEngagement = useCallback(async (
    id: number,
    data: EngagementUpdateInput,
  ): Promise<Engagement | null> => {
    if (!isAuthenticated || !token) {
      setError('Not authenticated');
      return null;
    }

    setIsLoading(true);
    setError(null);

    const { data: updated, error: apiError, ok } = await apiPut<Engagement>(
      `/engagements/${id}`,
      token,
      data,
    );

    if (!ok || !updated) {
      setError(apiError || 'Failed to update workspace');
      setIsLoading(false);
      return null;
    }

    setEngagements(prev => prev.map(e => e.id === id ? updated : e));
    setIsLoading(false);

    return updated;
  }, [isAuthenticated, token]);

  const archiveEngagement = useCallback(async (id: number): Promise<boolean> => {
    if (!isAuthenticated || !token) {
      setError('Not authenticated');
      return false;
    }

    setIsLoading(true);
    setError(null);

    const { error: apiError, ok } = await apiDelete(`/engagements/${id}`, token);

    if (!ok) {
      setError(apiError || 'Failed to archive workspace');
      setIsLoading(false);
      return false;
    }

    setEngagements(prev => prev.map(e =>
      e.id === id ? { ...e, status: 'archived' as const } : e
    ));
    setIsLoading(false);

    return true;
  }, [isAuthenticated, token]);

  const completeEngagement = useCallback(async (id: number) => {
    const failed = 'The engagement was not completed. Reload the page to see its current status, then try again.';
    if (!isAuthenticated || !token) return { engagement: null, refusal: failed };

    const { data: completed, error: apiError, ok } = await apiPut<Engagement>(
      `/engagements/${id}`, token, { status: 'completed' },
    );
    if (!ok || !completed) return { engagement: null, refusal: apiError || failed };

    setEngagements(prev => prev.map(e => e.id === id ? completed : e));
    return { engagement: completed, refusal: null };
  }, [isAuthenticated, token]);

  const reopenEngagement = useCallback(async (id: number): Promise<Engagement | null> => {
    if (!isAuthenticated || !token) return null;

    const { data: reopened, ok } = await apiPost<Engagement>(`/engagements/${id}/reopen`, token, {});
    if (!ok || !reopened) return null;

    setEngagements(prev => prev.map(e => e.id === id ? reopened : e));
    return reopened;
  }, [isAuthenticated, token]);

  const getEngagement = useCallback(async (id: number): Promise<Engagement | null> => {
    if (!isAuthenticated || !token) {
      setError('Not authenticated');
      return null;
    }

    const { data, ok } = await apiGet<Engagement>(`/engagements/${id}`, token);

    if (!ok || !data) {
      return null;
    }

    return data;
  }, [isAuthenticated, token]);

  const getMateriality = useCallback(async (id: number): Promise<MaterialityCascade | null> => {
    if (!isAuthenticated || !token) {
      return null;
    }

    const { data, ok } = await apiGet<MaterialityCascade>(
      `/engagements/${id}/materiality`,
      token,
    );

    if (!ok || !data) {
      return null;
    }

    return data;
  }, [isAuthenticated, token]);

  const getToolRuns = useCallback(async (id: number): Promise<ToolRun[]> => {
    if (!isAuthenticated || !token) {
      return [];
    }

    const { data, ok } = await apiGet<ToolRun[]>(
      `/engagements/${id}/tool-runs`,
      token,
      { skipCache: true },
    );

    if (!ok || !data) {
      return [];
    }

    return data;
  }, [isAuthenticated, token]);

  const getConvergence = useCallback(async (id: number): Promise<ConvergenceResponse | null> => {
    if (!isAuthenticated || !token) {
      return null;
    }

    const { data, ok } = await apiGet<ConvergenceResponse>(
      `/engagements/${id}/convergence`,
      token,
    );

    if (!ok || !data) {
      return null;
    }

    return data;
  }, [isAuthenticated, token]);

  const getToolRunTrends = useCallback(async (id: number): Promise<ToolRunTrend[]> => {
    if (!isAuthenticated || !token) {
      return [];
    }

    const { data, ok } = await apiGet<ToolRunTrend[]>(
      `/engagements/${id}/tool-run-trends`,
      token,
    );

    if (!ok || !data) {
      return [];
    }

    return data;
  }, [isAuthenticated, token]);

  const downloadConvergenceCsv = useCallback(async (id: number): Promise<void> => {
    if (!isAuthenticated || !token) return;

    const result = await apiDownload(
      `/engagements/${id}/export/convergence-csv`,
      token,
      { method: 'POST' },
    );

    // A failed download says so.
    deliverDownload(result, `convergence_index_${id}.csv`, 'convergence CSV', toast);
  }, [isAuthenticated, token, toast]);

  const refresh = useCallback(async () => {
    await fetchEngagements();
  }, [fetchEngagements]);

  // Auto-fetch on mount and auth changes
  useEffect(() => {
    if (autoFetch && isAuthenticated) {
      fetchEngagements();
    } else if (!isAuthenticated) {
      setEngagements([]);
      setTotalCount(0);
      setError(null);
    }
  }, [autoFetch, isAuthenticated, fetchEngagements]);

  return {
    engagements,
    totalCount,
    isLoading,
    error,
    fetchEngagements,
    createEngagement,
    updateEngagement,
    archiveEngagement,
    reopenEngagement,
    completeEngagement,
    getEngagement,
    getMateriality,
    getToolRuns,
    getConvergence,
    getToolRunTrends,
    downloadConvergenceCsv,
    refresh,
  };
}
