'use client';

import { useQuery } from 'react-query';

export interface Organisme {
  _id: string;
  nom?: string;
  name?: string;
  adresse?: string;
  ville?: string;
  code_postal?: string;
  contact?: string;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';

/**
 * useOrganismes - Fetch list of all organizations
 *
 * @returns { organismes, isLoading, error, refetch }
 */
export function useOrganismes() {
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
