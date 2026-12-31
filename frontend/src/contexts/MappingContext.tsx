'use client';

/**
 * Paciolus Mapping Context
 * Provides state management for account type mappings
 *
 * data-handling rules:
 * - Mappings live in React state only (no browser storage)
 * - Export to user's local machine as JSON file
 * - Never persisted on server
 *
 * See: logs/dev-log.md for IP documentation
 */

import React, { createContext, useContext, useState, useCallback } from 'react';
import {
  AccountType,
  AccountMapping,
  MappingConfig,
} from '@/types/mapping';
import { localIsoDate } from '@/utils/localDate';

interface MappingContextValue {
  // State
  mappings: Map<string, AccountMapping>;
  manualMappingCount: number;

  // Actions
  setAccountType: (accountName: string, type: AccountType, detectedType?: AccountType | null) => void;
  clearMapping: (accountName: string) => void;
  clearAllMappings: () => void;
  /** Forget every account, its detected type and its manual type: the file is gone. */
  resetMappings: () => void;
  initializeFromAudit: (abnormalBalances: Array<{ account: string; category?: string; confidence?: number }>) => void;

  // Persistence (data-handling: sessionStorage + file export)
  exportConfig: () => MappingConfig;
  /** Add a saved configuration to the manual types; returns every manual type then in force. */
  importConfig: (config: MappingConfig) => Record<string, string>;
  downloadConfig: () => void;
  getOverridesForApi: () => Record<string, string>;
}

const MappingContext = createContext<MappingContextValue | null>(null);

export function useMappings(): MappingContextValue {
  const context = useContext(MappingContext);
  if (!context) {
    throw new Error('useMappings must be used within a MappingProvider');
  }
  return context;
}

/**
 * The mappings when a provider is mounted, else null. The tools layout mounts
 * one, so the Account Type mappings made on the trial balance tool also apply to the
 * multi-period comparison's period uploads (React state only — never stored).
 */
export function useOptionalMappings(): MappingContextValue | null {
  return useContext(MappingContext);
}

interface MappingProviderProps {
  children: React.ReactNode;
}

export function MappingProvider({ children }: MappingProviderProps): React.ReactElement {
  // A provider inside another one (the trial balance page inside the tools
  // layout) shares the outer mappings instead of starting an empty set.
  const parent = useContext(MappingContext);
  if (parent) {
    return <>{children}</>;
  }
  return <MappingStateProvider>{children}</MappingStateProvider>;
}

function MappingStateProvider({ children }: MappingProviderProps): React.ReactElement {
  const [mappings, setMappings] = useState<Map<string, AccountMapping>>(new Map());

  // Count manual mappings
  const manualMappingCount = Array.from(mappings.values()).filter(m => m.isManual).length;

  // Set account type (manual override)
  const setAccountType = useCallback((
    accountName: string,
    type: AccountType,
    detectedType?: AccountType | null
  ) => {
    setMappings(prev => {
      const newMap = new Map(prev);
      const existing = prev.get(accountName);
      newMap.set(accountName, {
        accountName,
        detectedType: detectedType ?? existing?.detectedType ?? null,
        overrideType: type,
        confidence: 1.0,
        isManual: true
      });
      return newMap;
    });
  }, []);

  // Clear a single mapping override
  const clearMapping = useCallback((accountName: string) => {
    setMappings(prev => {
      const newMap = new Map(prev);
      const existing = prev.get(accountName);
      if (existing) {
        // Reset to auto-detected
        newMap.set(accountName, {
          ...existing,
          overrideType: null,
          isManual: false
        });
      }
      return newMap;
    });
  }, []);

  // Clear all manual overrides
  const clearAllMappings = useCallback(() => {
    setMappings(prev => {
      const newMap = new Map();
      // Keep detected types, remove overrides
      prev.forEach((value, key) => {
        newMap.set(key, {
          ...value,
          overrideType: null,
          isManual: false
        });
      });
      return newMap;
    });
  }, []);

  const resetMappings = useCallback(() => setMappings(new Map()), []);

  // Initialize mappings from audit result
  const initializeFromAudit = useCallback((
    abnormalBalances: Array<{ account: string; category?: string; confidence?: number }>
  ) => {
    setMappings(prev => {
      const newMap = new Map(prev);
      abnormalBalances.forEach(ab => {
        const existing = prev.get(ab.account);
        // Only update if not manually overridden
        if (!existing?.isManual) {
          newMap.set(ab.account, {
            accountName: ab.account,
            detectedType: (ab.category as AccountType) ?? null,
            overrideType: existing?.overrideType ?? null,
            confidence: ab.confidence ?? 0,
            isManual: existing?.isManual ?? false
          });
        }
      });
      return newMap;
    });
  }, []);

  // Export configuration to JSON
  const exportConfig = useCallback((): MappingConfig => {
    const overrides: Record<string, AccountType> = {};
    mappings.forEach((value, key) => {
      if (value.isManual && value.overrideType) {
        overrides[key] = value.overrideType;
      }
    });
    return {
      version: '1.0',
      createdAt: new Date().toISOString(),
      mappings: overrides
    };
  }, [mappings]);

  // Import configuration from JSON
  const importConfig = useCallback((config: MappingConfig): Record<string, string> => {
    const inForce: Record<string, string> = {
      ...Object.fromEntries(
        [...mappings].flatMap(([name, m]) => (m.isManual && m.overrideType ? [[name, m.overrideType]] : []))
      ),
      ...config.mappings,
    };
    setMappings(prev => {
      const newMap = new Map(prev);
      Object.entries(config.mappings).forEach(([accountName, type]) => {
        const existing = prev.get(accountName);
        newMap.set(accountName, {
          accountName,
          detectedType: existing?.detectedType ?? null,
          overrideType: type as AccountType,
          confidence: 1.0,
          isManual: true
        });
      });
      return newMap;
    });
    return inForce;
  }, [mappings]);

  // Download config as JSON file (user's local machine)
  const downloadConfig = useCallback(() => {
    const config = exportConfig();
    const blob = new Blob([JSON.stringify(config, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `paciolus-mappings-${localIsoDate()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }, [exportConfig]);

  // Get overrides formatted for API call
  const getOverridesForApi = useCallback((): Record<string, string> => {
    const overrides: Record<string, string> = {};
    mappings.forEach((value, key) => {
      if (value.isManual && value.overrideType) {
        overrides[key] = value.overrideType;
      }
    });
    return overrides;
  }, [mappings]);

  const value: MappingContextValue = {
    mappings,
    manualMappingCount,
    setAccountType,
    clearMapping,
    clearAllMappings,
    resetMappings,
    initializeFromAudit,
    exportConfig,
    importConfig,
    downloadConfig,
    getOverridesForApi
  };

  return (
    <MappingContext.Provider value={value}>
      {children}
    </MappingContext.Provider>
  );
}
