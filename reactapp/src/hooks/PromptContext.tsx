"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { Message, PromptContextType } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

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

  // Fonction pour charger les modèles dynamiquement ---
  const fetchActiveModels = useCallback(async (type: 'image' | 'text') => {
    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<any[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/${type}`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        if (type === 'image') setActiveImageModels(result.data);
        else setActiveTextModels(result.data);
      }
    } catch (err) {
      console.error(`Erreur chargement modèles ${type}:`, err);
    }
  }, [authFetch]);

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
    
    if (!isAuthPage) {
      // On charge tout au démarrage
      fetchPrompts(true);
      fetchActiveModels('image');
      fetchActiveModels('text');
    }
  }, [fetchPrompts, fetchActiveModels, pathname]);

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