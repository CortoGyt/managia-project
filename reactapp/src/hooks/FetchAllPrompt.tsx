import { useState, useEffect, useCallback } from 'react';
import { ElementHistorique } from '@/lib/types-api';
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
            const [promptsRes, comparisonsRes] = await Promise.all([
                authFetch<ElementHistorique[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompt_user`, { method: 'GET' }),
                authFetch<ElementHistorique[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_comparisons_user`, { method: 'GET' }),
            ]);

            const prompts = promptsRes.success && promptsRes.data ? promptsRes.data : [];
            const comparisons = comparisonsRes.success && comparisonsRes.data ? comparisonsRes.data : [];

            const obtenirDate = (item: ElementHistorique) => {
                const date = typeof item.created_at === 'object' ? item.created_at.$date : item.created_at;
                return new Date(date || 0).getTime();
            };

            const allItems = [...prompts, ...comparisons].sort((a, b) => obtenirDate(a) - obtenirDate(b));

            const transformedMessages = allItems.flatMap((item): Message[] => {
                if (item.type === 'comparison') {
                    return [
                        { role: 'user', content: item.user_prompt },
                        ...(item.responses ?? []).map((r) => ({
                            role: 'assistant',
                            content: r.generated_response,
                            modelused: r.model_id,
                        })),
                    ];
                }
                return [
                    { role: 'user', content: item.user_prompt, image: item.image },
                    { role: 'assistant', content: item.generated_response ?? '', modelused: item.modelused },
                ];
            });

            setMessages(transformedMessages);
        } catch (error: unknown) {
            if (error instanceof Error) {
                setError(error.message);
            } else {
                setError('Une erreur inconnue est survenue');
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
