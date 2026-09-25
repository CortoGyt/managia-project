"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { useAuthFetch } from "@/hooks/useAuthFetch";

/**
 * Type des modèles disponibles, groupés par type
 * Ex. : { text: [...], image: [...], video: [...] }
 * Clé présente = l'utilisateur a accès à ce type
 * Clé absente = aucun accès à ce type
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

  console.log('[AvailableModelsProvider] Monté, pathname :', pathname);

  const fetchAvailableModels = useCallback(async () => {
    try {
      // Récupère les modèles disponibles pour l'utilisateur courant
      // Le backend les détermine d'après les droits sur les modèles au niveau de la session de l'utilisateur authentifié
      const result = await authFetch<AvailableModels>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/available-models`,
        {
          method: 'GET',
        }
      );

      console.log('[AvailableModelsContext] Résultat de la récupération :', result);

      if (result.success && result.data) {
        console.log('[AvailableModelsContext] availableModels défini à :', result.data);
        setAvailableModels(result.data);
        setHasFetched(true); // Marque la récupération comme réussie
      } else {
        // Réponse en échec : on ne marque pas la récupération comme faite
        // On la traite comme un état de chargement (les routes restent affichées)
        console.log('[AvailableModelsContext] Échec de la récupération ou aucune donnée, remise à vide');
        setAvailableModels({});
        setHasFetched(false);
      }
    } catch (error) {
      // En cas d'erreur, on ne marque pas la récupération comme faite
      // On la traite comme un état de chargement (les routes restent affichées)
      // Cela évite qu'une panne réseau passagère masque définitivement les routes
      console.log('[AvailableModelsContext] Erreur de récupération :', error);
      setAvailableModels({});
      setHasFetched(false);
    } finally {
      setIsLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    // Ne charge rien sur les pages d'authentification (même principe que UserContext)
    // Ces pages n'ont pas besoin des modèles disponibles et provoqueraient des erreurs 401
    const isAuthPage = pathname?.includes('/sign-in') ||
                       pathname?.includes('/sign-up') ||
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');

    console.log('[AvailableModelsContext] useEffect déclenché, pathname :', pathname, 'isAuthPage :', isAuthPage);

    if (!isAuthPage) {
      console.log('[AvailableModelsContext] Appel de fetchAvailableModels()');
      fetchAvailableModels();
    } else {
      // Sur les pages d'authentification, on termine simplement le chargement avec une liste vide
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
    throw new Error('useAvailableModels doit être utilisé dans un AvailableModelsProvider');
  }
  return context;
};
