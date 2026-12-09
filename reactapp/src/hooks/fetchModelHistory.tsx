import { useState, useEffect, useCallback } from 'react';
import { ElementHistorique } from '@/lib/types-api';
import { Message } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

// Charge l'historique des échanges texte de l'utilisateur pour le modèle choisi sur la page de conversation
const useFetchModelHistory = (
  user: { email: string } | null,
  shouldFetch: boolean | null,
  selectedModel: string | null
) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();

  const recupererHistorique = useCallback(async () => {
    if (!user || !selectedModel || !shouldFetch) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    setMessages([]);

    try {
      const response = await authFetch<ElementHistorique[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_page?model_id=${selectedModel}&page=conversation`,
        { method: 'GET' }
      );

      if (!response.success || !Array.isArray(response.data)) {
        throw new Error(`Échec du chargement de l'historique du modèle IA`);
      }

      const transformedMessages = response.data.flatMap((prompt): Message[] => [
        { id: prompt.id, role: 'user', content: prompt.user_prompt, image: prompt.image },
        { role: 'api', content: prompt.generated_response ?? '' }
      ]);
      setMessages(transformedMessages);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('Une erreur inconnue est survenue');
      }
    } finally {
      setLoading(false);
    }
  }, [user, selectedModel, shouldFetch, authFetch]);

  useEffect(() => {
    recupererHistorique();
  }, [recupererHistorique]);

  return { messages, loading, error };
};

export default useFetchModelHistory;
