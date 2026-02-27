import { useState, useEffect, useCallback } from 'react';
import { Message } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

const useFetchModels = (
  user: { email: string } | null, 
  shouldFetch: boolean | null, 
  selectedModel: string | null, 
  page: string
) => {
  const [messages, setMessages] = useState<Message[]>([]);
  // On commence à "false" car on ne charge rien tant qu'on n'a pas de modèle
  const [loading, setLoading] = useState(false); 
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();

  const fetchModels = useCallback(async () => {
    // Si on n'a pas les conditions, on s'assure que loading est bien à false
    if (!user || !selectedModel || !shouldFetch) {
      setLoading(false); 
      return;
    }
    
    setLoading(true);
    setError(null); // Reset l'erreur au début d'une nouvelle tentative
    setMessages([]); 

    let apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_model?model_id=${selectedModel}`;
    if (page === 'conversation') {
      apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_page?model_id=${selectedModel}&page=conversation`;
    } else if (page === 'codegenerator') {
      apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_page?model_id=${selectedModel}&page=codegenerator`;
    }
    
    try {
      const response = await authFetch<any[]>(apiurl, { method: 'GET' });
      
      if (!response.success || !response.data) {
        throw new Error('Failed to fetch prompts');
      }

      const transformedMessages = response.data.flatMap((prompt: any) => [
        { role: 'user', content: prompt.user_prompt, image: prompt.image },
        { role: 'api', content: prompt.generated_response },
      ]);

      setMessages(transformedMessages);
    } catch (error: unknown) {
      if (error instanceof Error) {
        setError(error.message);
      } else {
        setError('An unknown error occurred');
      }
    } finally {
      setLoading(false);
    }
  }, [user, selectedModel, shouldFetch, page, authFetch]);

  useEffect(() => {
    fetchModels();
  }, [fetchModels]);

  return { messages, loading, error };
};

export default useFetchModels;