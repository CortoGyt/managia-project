"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { Message, PromptContextType } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';
import { useUser } from '@/components/user/UserContext';
import { useOrgPreferences } from '@/hooks/useOrgPreferences';

// On étend le type dans ton fichier types.ts ou ici si besoin
// type ModelConfig = { model_id: string; name: string; provider: string };

const PromptContext = createContext<any>(undefined); // Change 'any' par ton interface mise à jour

export const PromptProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // États pour les modèles ---
  const [activeImageModels, setActiveImageModels] = useState<any[]>([]);
  const [activeTextModels, setActiveTextModels] = useState<any[]>([]);
  const [activeVideoModels, setActiveVideoModels] = useState<any[]>([]);
  const authFetch = useAuthFetch();
  const pathname = usePathname();
  const { user: currentUser } = useUser();

  // Extrait orgId sous forme de primitive (chaîne) pour éviter des rendus inutiles
  // lorsque la référence de currentUser change mais que la valeur d'organism_id reste la même
  const orgId = currentUser?.organism_id;

  // Récupère les modèles autorisés pour l'organisme de l'utilisateur via le hook (appelé une seule fois au niveau du composant)
  const { allowedModels } = useOrgPreferences(orgId);

  // Fonction pour charger les modèles dynamiquement ---
  const fetchActiveModels = useCallback(async (type: 'image' | 'text' | 'video') => {
    try {
      // ✅ Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
      const result = await authFetch<any[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/${type}`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        let filteredModels = result.data;

        // Si l'utilisateur a un organisme, ne garde que les modèles autorisés
        if (orgId && allowedModels.length > 0) {
          filteredModels = result.data.filter((model: any) =>
            allowedModels.includes(model.model_id)
          );
        }

        if (type === 'image') setActiveImageModels(filteredModels);
        else if (type === 'text') setActiveTextModels(filteredModels);
        else if (type === 'video') setActiveVideoModels(filteredModels);
      }
    } catch (err) {
    }
  }, [authFetch, orgId, allowedModels]);

  const fetchPrompts = useCallback(async (shouldFetch: boolean) => {
    if (!shouldFetch) return;
    try {
      // ✅ Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
      const result = await authFetch<any[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompt_user`,
        { method: 'GET' }
      );
      if (!result.success || !result.data) throw new Error('Échec du chargement des requêtes');

      const transformedMessages = result.data.flatMap((prompt: any) => [
        { role: 'user', content: prompt.user_prompt, image: prompt.image },
        { role: 'api', content: prompt.generated_response }
      ]);
      setMessages(transformedMessages);
    } catch (error: unknown) {
      setError(error instanceof Error ? error.message : 'Une erreur inconnue est survenue');
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    // Ne charge aucune donnée sur les pages d'authentification (connexion, inscription, réinitialisation du mot de passe, etc.)
    // Ces pages n'ont pas besoin des requêtes de l'utilisateur ni des modèles et provoqueraient des erreurs 401
    const isAuthPage = pathname?.includes('/sign-in') ||
                       pathname?.includes('/sign-up') ||
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');

    if (!isAuthPage && orgId) {
      // On charge tout au démarrage - include video models
      fetchPrompts(true);
      fetchActiveModels('image');
      fetchActiveModels('text');
      fetchActiveModels('video');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchPrompts, fetchActiveModels, orgId]);

  return (
    <PromptContext.Provider value={{
        messages,
        loading,
        error,
        fetchPrompts,
        activeImageModels,
        activeTextModels,
        fetchActiveModels
    }}>
      {children}
    </PromptContext.Provider>
  );
};

export const usePrompts = () => {
  const context = useContext(PromptContext);
  if (!context) throw new Error('usePrompts doit être utilisé dans un PromptProvider');
  return context;
};
