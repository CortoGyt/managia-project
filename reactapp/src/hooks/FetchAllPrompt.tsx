import { useState, useEffect, useCallback } from 'react';
import { Message } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

const useFetchAll = (user: { email: string } | null, shouldFetch: boolean | null) => {
    const [messages, setMessages] = useState<Message[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const authFetch = useAuthFetch();
    
    const FetchAll = useCallback(async () => {
        if (!user || !shouldFetch) return;
        
        try {
            const response = await authFetch<any[]>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompt_user`,
                { method: 'GET' }
            );
            
            if (!response.success || !response.data) {
                throw new Error('Failed to fetch prompts');
            }

            // 1. On trie les données par date de façon sécurisée (du plus vieux au plus récent)
            const sortedData = [...response.data].sort((a, b) => {
            const dateA = new Date(a.created_at.$date || a.created_at).getTime();
            const dateB = new Date(b.created_at.$date || b.created_at).getTime();
            return dateA - dateB; // Ordre chronologique : le plus vieux en premier
            });

            // 2. On transforme les données triées
            const transformedMessages = sortedData.flatMap((prompt: any) => [
            { 
                role: 'user', 
                content: prompt.user_prompt, 
                image: prompt.image 
            },
            { 
                role: 'assistant', 
                content: prompt.generated_response, 
                modelused: prompt.modelused 
            }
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
    }, [user, shouldFetch, authFetch]);

    useEffect(() => {
        FetchAll().then(r => r);
    }, [FetchAll]);

    // On ajoute FetchAll ici pour qu'il soit accessible de l'extérieur
    return { messages, loading, error, FetchAll };      
    
};

export default useFetchAll;