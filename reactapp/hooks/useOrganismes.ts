'use client';

import { useQuery } from 'react-query';

import { appelerApi } from '@/lib/apiFetch';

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
 * useOrganismes - Récupère la liste de tous les organismes
 *
 * @param enabled - Active ou non la requête (par défaut : true). Mettre à false pour ignorer la récupération.
 * @returns { organismes, isLoading, error, refetch }
 */
export function useOrganismes(enabled: boolean = true) {
  const { data, isLoading, error, refetch } = useQuery(
    ['organismes'],
    async () => {
      // appelerApi : cookies, délai d'attente et retour à la connexion sur 401, comme les autres appels
      const response = await appelerApi(`${API_BASE_URL}/organismes/`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error(`Échec du chargement des organismes : HTTP ${response.status}`);
      }

      const organismes: Organisme[] = await response.json();
      return organismes;
    },
    {
      staleTime: 10 * 60 * 1000, // 10 minutes
      retry: 2,
      enabled,  // react-query ignore la requête si enabled vaut false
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
