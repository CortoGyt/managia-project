import { useState, useEffect, useCallback } from 'react';
import { Message } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

interface ModelInfo {
  model_id: string;
  type: 'text' | 'image' | 'video';
  display_name: string;
}

// Fallback mapping for model types in case API fails
const MODEL_TYPE_MAPPING: Record<string, 'text' | 'image' | 'video'> = {
  'gpt-4o-mini': 'text',
  'gemini-2.0-flash': 'text',
  'mistral-small': 'text',
  'dall-e-3': 'image',
  'amazon-nova-reel-1-0': 'video'
};

const useFetchModelHistory = (
  user: { email: string } | null,
  shouldFetch: boolean | null,
  selectedModel: string | null,
  page: string
) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);

  // First, fetch available models to get type info
  useEffect(() => {
    const fetchModelInfo = async () => {
      if (!selectedModel) return;

      try {
        const result = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
          { method: 'GET' }
        );

        if (result.success && result.data) {
          const model = result.data.find((m: any) => m.model_id === selectedModel);
          if (model) {
            setModelInfo({
              model_id: model.model_id,
              type: model.type,
              display_name: model.display_name
            });
            return;
          }
        }
      } catch (err) {
        console.error('Failed to fetch model info:', err);
      }

      // Fallback: use hardcoded mapping if API fails
      const fallbackType = MODEL_TYPE_MAPPING[selectedModel as keyof typeof MODEL_TYPE_MAPPING];
      if (fallbackType) {
        setModelInfo({
          model_id: selectedModel,
          type: fallbackType,
          display_name: selectedModel
        });
      }
    };

    fetchModelInfo();
  }, [selectedModel, authFetch]);

  const fetchHistory = useCallback(async () => {
    if (!user || !selectedModel || !shouldFetch || !modelInfo) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    setMessages([]);

    try {
      let response: any;

      // Fetch from appropriate endpoint based on model type
      if (modelInfo.type === 'text') {
        // Fetch from prompts
        let apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_model?model_id=${selectedModel}`;
        if (page === 'conversation') {
          apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_page?model_id=${selectedModel}&page=conversation`;
        } else if (page === 'codegenerator') {
          apiurl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_prompts_page?model_id=${selectedModel}&page=codegenerator`;
        }

        response = await authFetch<any[]>(apiurl, { method: 'GET' });

        if (response.success && response.data) {
          const transformedMessages = response.data.flatMap((prompt: any) => [
            { role: 'user', content: prompt.user_prompt, image: prompt.image },
            { role: 'api', content: prompt.generated_response }
          ]);
          setMessages(transformedMessages);
        }
      } else if (modelInfo.type === 'image') {
        // Fetch from images
        response = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/image/user-images/`,
          { method: 'GET' }
        );

        if (response.success && response.data) {
          const transformedMessages = response.data.flatMap((image: any) => [
            { role: 'user', content: image.prompt },
            { role: 'api', content: `[Image Generated]\n${image.image_url}`, image: image.image_url }
          ]);
          setMessages(transformedMessages);
        }
      } else if (modelInfo.type === 'video') {
        // Fetch from videos
        response = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/video/user-videos/`,
          { method: 'GET' }
        );

        if (response.success && response.data) {
          const transformedMessages = response.data.flatMap((video: any) => [
            { role: 'user', content: video.prompt },
            { role: 'api', content: `[Video Generated]\n${video.video_url || 'Processing...'}` }
          ]);
          setMessages(transformedMessages);
        }
      }

      if (!response.success || !response.data) {
        throw new Error(`Failed to fetch ${modelInfo.type} history`);
      }
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('An unknown error occurred');
      }
    } finally {
      setLoading(false);
    }
  }, [user, selectedModel, shouldFetch, modelInfo, page, authFetch]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  return { messages, loading, error };
};

export default useFetchModelHistory;
