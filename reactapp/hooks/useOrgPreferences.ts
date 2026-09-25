'use client';

import { useMemo } from 'react';
import { useQuery } from 'react-query';
import { useAuthFetch } from './useAuthFetch';

interface OrgPreferencesResponse {
  allowed_models: string[];
}

/**
 * useOrgPreferences - Récupère les modèles autorisés pour un organisme
 *
 * @param orgId - Identifiant de l'organisme (si undefined, la requête est désactivée)
 * @returns { allowedModels, isLoading, error, refetch }
 */
export function useOrgPreferences(orgId: string | undefined) {
  const authFetch = useAuthFetch();

  const { data, isLoading, error, refetch } = useQuery(
    ['org-preferences', orgId],
    async () => {
      if (!orgId) {
        return [];
      }

      const result = await authFetch<OrgPreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}/preferences`,
        { method: 'GET' }
      );

      if (result.success && result.data?.allowed_models) {
        return result.data.allowed_models;
      }

      return [];
    },
    {
      enabled: !!orgId,
      staleTime: 5 * 60 * 1000, // 5 minutes
      retry: 2,
    }
  );

  const memoizedReturn = useMemo(
    () => ({
      allowedModels: data ?? [],
      isLoading,
      error,
      refetch,
    }),
    [data, isLoading, error, refetch]
  );

  return memoizedReturn;
}
