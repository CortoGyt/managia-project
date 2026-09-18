"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { useAuthFetch } from "@/hooks/useAuthFetch";

/**
 * Type for available models grouped by type
 * E.g. { text: [...], image: [...], video: [...] }
 * Keys present = user has access to that type
 * Omitted keys = no access to that type
 */
export interface AvailableModels {
  text?: any[];
  image?: any[];
  video?: any[];
}

export interface AvailableModelsContextType {
  availableModels: AvailableModels;
  isLoading: boolean;
  hasFetched: boolean;
  fetchAvailableModels: () => Promise<void>;
}

const AvailableModelsContext = createContext<AvailableModelsContextType | undefined>(undefined);

export const AvailableModelsProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [availableModels, setAvailableModels] = useState<AvailableModels>({});
  const [isLoading, setIsLoading] = useState(true);
  const [hasFetched, setHasFetched] = useState(false);
  const authFetch = useAuthFetch();
  const pathname = usePathname();

  console.log('[AvailableModelsProvider] Mounted, pathname:', pathname);

  const fetchAvailableModels = useCallback(async () => {
    try {
      // Fetch available models for the current user
      // The backend resolves these based on the authenticated user's session-level model rights
      const result = await authFetch<AvailableModels>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/available-models`,
        {
          method: 'GET',
        }
      );

      console.log('[AvailableModelsContext] Fetch result:', result);

      if (result.success && result.data) {
        console.log('[AvailableModelsContext] Setting availableModels to:', result.data);
        setAvailableModels(result.data);
        setHasFetched(true); // Mark successful fetch
      } else {
        // Failed response - don't mark as fetched
        // Treat as loading state (show routes)
        console.log('[AvailableModelsContext] Fetch failed or no data, resetting to empty');
        setAvailableModels({});
        setHasFetched(false);
      }
    } catch (error) {
      // On error, don't mark as fetched
      // Treat as loading state (show routes)
      // This avoids a transient network failure from permanently hiding routes
      console.log('[AvailableModelsContext] Fetch error:', error);
      setAvailableModels({});
      setHasFetched(false);
    } finally {
      setIsLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    // Skip fetching on auth pages (same pattern as UserContext)
    // These pages don't require available models and would cause 401 errors
    const isAuthPage = pathname?.includes('/sign-in') ||
                       pathname?.includes('/sign-up') ||
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');

    console.log('[AvailableModelsContext] useEffect triggered, pathname:', pathname, 'isAuthPage:', isAuthPage);

    if (!isAuthPage) {
      console.log('[AvailableModelsContext] Calling fetchAvailableModels()');
      fetchAvailableModels();
    } else {
      // On auth pages, just mark as done loading with empty models
      setIsLoading(false);
      setAvailableModels({});
      setHasFetched(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchAvailableModels]);

  return (
    <AvailableModelsContext.Provider value={{ availableModels, isLoading, hasFetched, fetchAvailableModels }}>
      {children}
    </AvailableModelsContext.Provider>
  );
};

export const useAvailableModels = () => {
  const context = useContext(AvailableModelsContext);
  if (context === undefined) {
    throw new Error('useAvailableModels must be used within an AvailableModelsProvider');
  }
  return context;
};
