'use client';

import { useQuery } from 'react-query';

export interface Organisme {
  _id: string;
  nom: string;
  adresse?: string;
  ville?: string;
  code_postal?: string;
  contact?: string;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';

/**
 * useOrganismes - Fetch list of all organizations
 *
 * @param enabled - Whether to enable the query (default: true). Set to false to skip the fetch.
 * @returns { organismes, isLoading, error, refetch }
 */
export function useOrganismes(enabled: boolean = true) {
  const { data, isLoading, error, refetch } = useQuery(
    ['organismes'],
    async () => {
      const response = await fetch(`${API_BASE_URL}/organismes/`, {
        method: 'GET',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error(`Failed to fetch organisations: HTTP ${response.status}`);
      }

      const organismes: Organisme[] = await response.json();
      return organismes;
    },
    {
      staleTime: 10 * 60 * 1000, // 10 minutes
      retry: 2,
      enabled,  // react-query will skip the query if enabled is false
    }
  );

  const organismes = data ?? [];

  return {
    organismes,
    isLoading,
    error,
    refetch,
  };
}
