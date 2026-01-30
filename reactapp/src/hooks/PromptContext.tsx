"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { Message, PromptContextType } from '@/types';

// On étend le type dans ton fichier types.ts ou ici si besoin
// type ModelConfig = { model_id: string; name: string; provider: string };

const PromptContext = createContext<any>(undefined); // Change 'any' par ton interface mise à jour

export const PromptProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // États pour les modèles ---
  const [activeImageModels, setActiveImageModels] = useState([]);
  const [activeTextModels, setActiveTextModels] = useState([]);
  const [activeVideoModels, setActiveVideoModels] = useState([]);

  // Fonction pour charger les modèles dynamiquement ---
  const fetchActiveModels = useCallback(async (type: 'image' | 'text') => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/${type}`, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
      });
      if (response.ok) {
        const data = await response.json();
        if (type === 'image') setActiveImageModels(data);
        else setActiveTextModels(data);
      }
    } catch (err) {
      console.error(`Erreur chargement modèles ${type}:`, err);
    }
  }, []);

  const fetchPrompts = useCallback(async (shouldFetch: boolean) => {
    if (!shouldFetch) return;
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompt_user`, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
      });
      if (!response.ok) throw new Error('Failed to fetch prompts');
      const data = await response.json();
      const transformedMessages = data.flatMap((prompt: any) => [
        { role: 'user', content: prompt.user_prompt, image: prompt.image },
        { role: 'api', content: prompt.generated_response }
      ]);
      setMessages(transformedMessages);
    } catch (error: unknown) {
      setError(error instanceof Error ? error.message : 'An unknown error occurred');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // On charge tout au démarrage
    fetchPrompts(true);
    fetchActiveModels('image');
    fetchActiveModels('text');
  }, [fetchPrompts, fetchActiveModels]);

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