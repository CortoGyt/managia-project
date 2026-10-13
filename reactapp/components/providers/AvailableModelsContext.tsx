"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";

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
  fetchAvailableModels: (silent?: boolean) => Promise<void>;
}

const AvailableModelsContext = createContext<AvailableModelsContextType | undefined>(undefined);

export const AvailableModelsProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [availableModels, setAvailableModels] = useState<AvailableModels>({});
  const [isLoading, setIsLoading] = useState(true);
  const [hasFetched, setHasFetched] = useState(false);
  const authFetch = useAuthFetch();
  const pathname = usePathname();
  const { user } = useUser();
  // Identifiant de l'utilisateur connecté : sert à recharger les modèles quand on change de compte
  const userId = user?._id ?? user?.id ?? null;

  // Page d'authentification ? Sert aussi de dépendance à l'effet de chargement : à la connexion,
  // l'utilisateur est défini alors qu'on est encore sur /sign-in, puis on est redirigé vers /dashboard.
  // Sans cette dépendance, la liste n'était jamais rechargée après la redirection (sidebar complète
  // jusqu'à un rechargement forcé de la page).
  const isAuthPage = !!(pathname?.includes('/sign-in') ||
                        pathname?.includes('/sign-up') ||
                        pathname?.includes('/auth/') ||
                        pathname?.includes('/landing'));

  console.log('[AvailableModelsProvider] Monté, pathname :', pathname);

  // silent=true : rechargement en arrière-plan (retour sur l'onglet). En cas d'échec, on garde la
  // dernière liste connue au lieu de la vider, pour ne pas faire disparaître les routes/pages.
  const fetchAvailableModels = useCallback(async (silent: boolean = false) => {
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
        if (!silent) {
          setAvailableModels({});
          setHasFetched(false);
        }
      }
    } catch (error) {
      // En cas d'erreur, on ne marque pas la récupération comme faite
      // On la traite comme un état de chargement (les routes restent affichées)
      // Cela évite qu'une panne réseau passagère masque définitivement les routes
      console.log('[AvailableModelsContext] Erreur de récupération :', error);
      if (!silent) {
        setAvailableModels({});
        setHasFetched(false);
      }
    } finally {
      setIsLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    // Ne charge rien sur les pages d'authentification (même principe que UserContext)
    // Ces pages n'ont pas besoin des modèles disponibles et provoqueraient des erreurs 401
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
    // Dépend de userId et isAuthPage : recharge à la connexion (y compris après la redirection hors de
    // /sign-in), à la déconnexion et au changement de compte.
    // AVANT : chargement une seule fois au montage du layout racine → liste figée (souvent vide si
    // chargée avant la connexion ou avant la création de la session), jusqu'à un rechargement complet.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchAvailableModels, userId, isAuthPage]);

  // Recharge discrètement quand l'onglet reprend le focus (ex. une session vient d'être créée ou
  // modifiée ailleurs). Limité à 1 appel / 30 s car resolve_model_rights relit toutes les sessions.
  useEffect(() => {
    if (!userId) return;
    let lastRefresh = Date.now();

    const refreshIfStale = () => {
      if (document.visibilityState !== 'visible') return;
      if (Date.now() - lastRefresh < 30_000) return;
      lastRefresh = Date.now();
      fetchAvailableModels(true);
    };

    window.addEventListener('focus', refreshIfStale);
    document.addEventListener('visibilitychange', refreshIfStale);
    return () => {
      window.removeEventListener('focus', refreshIfStale);
      document.removeEventListener('visibilitychange', refreshIfStale);
    };
  }, [userId, fetchAvailableModels]);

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
