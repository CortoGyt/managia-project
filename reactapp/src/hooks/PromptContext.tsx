"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { Message, PromptContextType } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';
import { useUser } from '@/components/user/UserContext';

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

  // Fetch allowed models for user's organization
  const fetchAllowedModels = useCallback(async (orgId: string) => {
    try {
      const result = await authFetch<any>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}/preferences`,
        { method: 'GET' }
      );
      if (result.success && result.data?.allowed_models) {
        return result.data.allowed_models;
      }
      return [];
    } catch (err) {
      console.error('Error fetching allowed models:', err);
      return [];
    }
  }, [authFetch]);

  // Fonction pour charger les modèles dynamiquement ---
  const fetchActiveModels = useCallback(async (type: 'image' | 'text' | 'video') => {
    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<any[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/${type}`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        // Get user's organization ID
        const orgId = currentUser?.organism_id;
        let filteredModels = result.data;

        // If user has org, filter to only allowed models
        if (orgId) {
          const allowedModels = await fetchAllowedModels(orgId);
          if (allowedModels.length > 0) {
            filteredModels = result.data.filter((model: any) =>
              allowedModels.includes(model.model_id)
            );
          }
        }

        if (type === 'image') setActiveImageModels(filteredModels);
        else if (type === 'text') setActiveTextModels(filteredModels);
        else if (type === 'video') setActiveVideoModels(filteredModels);
      }
    } catch (err) {
      console.error(`Erreur chargement modèles ${type}:`, err);
    }
  }, [authFetch, currentUser, fetchAllowedModels]);

  const fetchPrompts = useCallback(async (shouldFetch: boolean) => {
    if (!shouldFetch) return;
    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<any[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompt_user`,
        { method: 'GET' }
      );
      if (!result.success || !result.data) throw new Error('Failed to fetch prompts');

      const transformedMessages = result.data.flatMap((prompt: any) => [
        { role: 'user', content: prompt.user_prompt, image: prompt.image },
        { role: 'api', content: prompt.generated_response }
      ]);
      setMessages(transformedMessages);
    } catch (error: unknown) {
      setError(error instanceof Error ? error.message : 'An unknown error occurred');
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    // Skip loading data on auth pages (login, signup, password reset, etc.)
    // These pages don't require user prompts or models and would cause 401 errors
    const isAuthPage = pathname?.includes('/sign-in') ||
                       pathname?.includes('/sign-up') ||
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');

    if (!isAuthPage && currentUser?.organism_id) {
      // On charge tout au démarrage - include video models
      fetchPrompts(true);
      fetchActiveModels('image');
      fetchActiveModels('text');
      fetchActiveModels('video');
    }
  }, [fetchPrompts, fetchActiveModels, pathname, currentUser?.organism_id]);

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
  if (!context) throw new Error('usePrompts must be used within a PromptProvider');
  return context;
};
