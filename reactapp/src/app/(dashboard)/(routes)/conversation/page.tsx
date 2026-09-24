"use client";

import React, { useState, useEffect, useRef } from 'react';
import { Heading } from '@/components/format/heading';
import { MessageSquare, Columns2 } from 'lucide-react';
import Navbar from '@/components/navbar/navbar';
import PromptForm from '@/components/prompt/PromptForm';
import ComparisonForm from '@/components/prompt/ComparisonForm';
import ComparisonDisplay, { ComparisonEntry } from '@/components/prompt/ComparisonDisplay';
import { Empty } from '@/components/format/empty';
import { useUser } from '@/components/user/UserContext';
import { useAvailableModels } from '@/components/providers/AvailableModelsContext';
import withAuth from '@/src/hocs/withauth';
import { Message } from '@/types';
import FormatedPrompts from "@/components/prompt/FormatedPrompts";
import useFetchModelHistory from '@/src/hooks/fetchModelHistory';
import { Loader } from '@/components/format/loader';
import { useAuthFetch } from '@/hooks/useAuthFetch';

const ConversationPage = () => {
  const { user, fetchUserData } = useUser();
  const authFetch = useAuthFetch();
  const [hasFetched, setHasFetched] = useState(false);
  const [shouldFetch, setShouldFetch] = useState(false);
  const [isComparisonMode, setIsComparisonMode] = useState(false);
  const [comparisonMessages, setComparisonMessages] = useState<ComparisonEntry[]>([]);
  const [comparisonLoading, setComparisonLoading] = useState(false);
  const [hasFetchedComparisons, setHasFetchedComparisons] = useState(false);
  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // 1. Initialisation à null pour voir "Choisir un modèle"
  const [selectedModel, setSelectedModel] = useState<string | null>(null);

  // Le hook est appelé ici - now fetches from all collections based on model type
  const { messages: fetchedMessages, loading, error } = useFetchModelHistory(user, shouldFetch, selectedModel, 'conversation');

  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) fetchUserData();
  }, [user, fetchUserData]);

  // Check if user is Admin or SuperAdmin
  const isAdminOrSuper = user?.roles?.some((r: string) => ['Admin', 'SuperAdmin'].includes(r)) ?? false;

  // Fetch available text models
  const { availableModels: sessionModels, hasFetched: sessionHasFetched } = useAvailableModels();

  useEffect(() => {
    const fetchAvailableModels = async () => {
      setIsLoading(true);
      try {
        let models: any[] = [];

        if (isAdminOrSuper) {
          // Admin/SuperAdmin: fetch all active text models (no session filtering)
          const result = await authFetch<any[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
            method: 'GET',
          });
          if (result.success && Array.isArray(result.data)) {
            models = result.data;
          }
        } else {
          // Regular users: use session-filtered models from context
          if (sessionHasFetched && sessionModels.text) {
            models = sessionModels.text;
          }
        }

        setAvailableModels(models);
      } catch (err) {
      } finally {
        setIsLoading(false);
      }
    };

    fetchAvailableModels();
  }, [authFetch, isAdminOrSuper, sessionModels, sessionHasFetched]);

  useEffect(() => {
    if (!user || !isComparisonMode || hasFetchedComparisons) return;

    const fetchComparisonHistory = async () => {
      setComparisonLoading(true);
      try {
        const result = await authFetch<Array<{
          user_prompt: string;
          responses: Array<{ model_id: string; generated_response: string }>;
        }>>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_comparisons_page?page=conversation`, {
          method: 'GET',
        });

        if (result.success && result.data && Array.isArray(result.data)) {
          setComparisonMessages(result.data.map(item => ({
            userPrompt: item.user_prompt,
            responses: item.responses,
          })));
        }
      } finally {
        setHasFetchedComparisons(true);
        setComparisonLoading(false);
      }
    };

    fetchComparisonHistory();
  }, [user, isComparisonMode, hasFetchedComparisons, authFetch]);

  useEffect(() => {
    // On ne déclenche le fetch que si on a un utilisateur ET un modèle
    if (user && selectedModel && !hasFetched) {
      setShouldFetch(true);
      setHasFetched(true);
    }
  }, [user, selectedModel, hasFetched]);

  useEffect(() => {
    if (fetchedMessages && fetchedMessages.length > 0) {
      setMessages(fetchedMessages);
      setShouldFetch(false);
    }
  }, [fetchedMessages]);

  const handleMessagesReceived = (userMessage: Message, apiResponseMessage: Message) => {
    setMessages((prev) => [...prev, userMessage, apiResponseMessage]);
  };

  const handleComparisonReceived = (userMessage: Message, data: any) => {
    setComparisonMessages((prev) => [...prev, {
      userPrompt: userMessage.content,
      responses: data.responses,
    }]);
  };

  const handleToggleMode = () => {
    setIsComparisonMode((prev) => !prev);
  };

  const handleModelChange = (model: string | null) => {
    setSelectedModel(model);
    setMessages([]);
    setHasFetched(false); // Réinitialise pour forcer un nouveau fetch
    setShouldFetch(true);
  };

  // On ne montre l'erreur que si elle est critique
  if (error) return <div className="p-4 text-red-500">Erreur : {error}</div>;

  return (
    <div className="flex flex-col h-screen">
      <Navbar />
      <div className="flex-grow h-full overflow-auto">
        <div className="flex items-center justify-between pr-8">
          <Heading
            title="Conversation"
            description={
              <>
                {"Assistant conversationnel pour la formation à l'IA !"}
                {availableModels.length === 0 && <span className="ml-2 font-bold text-red-600">❌ Service indisponible - Aucun modèle actif</span>}
              </>
            }
            icon={MessageSquare}
            iconColor="text-violet-500"
            bgColor="bg-violet-500/10"
          />
          {availableModels.length > 0 && (
            <button
              onClick={handleToggleMode}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-colors ${
                isComparisonMode
                  ? 'bg-violet-500 text-white'
                  : 'bg-violet-500/10 text-violet-500 hover:bg-violet-500/20'
              }`}
            >
              <Columns2 className="w-4 h-4" />
              {isComparisonMode ? 'Mode normal' : 'Comparer les modèles'}
            </button>
          )}
        </div>

        {availableModels.length === 0 && (
          <div className="text-center p-4 mb-4 mx-8 bg-violet-100 border border-violet-400 rounded-lg">
            <p className="text-violet-800 font-semibold">⚠️ Text Generation Unavailable</p>
            <p className="text-violet-700 text-sm">No active text models available. This feature is temporarily disabled.</p>
          </div>
        )}

        <div className="pb-20"> {/* Padding pour ne pas cacher les messages derrière le form */}
          {availableModels.length === 0 ? (
            <div className="flex items-center justify-center p-20">
              <div className="text-center py-12">
                <p className="text-gray-500 text-lg font-semibold">🔒 Text Generation Disabled</p>
                <p className="text-gray-400 text-sm mt-2">No active text models available. This service is currently unavailable.</p>
                <p className="text-gray-400 text-xs mt-4">Your previously generated conversations will reappear when models are enabled.</p>
              </div>
            </div>
          ) : isComparisonMode ? (
            comparisonLoading ? (
              <div className="flex items-center justify-center p-20">
                <Loader />
              </div>
            ) : comparisonMessages.length === 0 ? (
              <Empty label="Sélectionnez deux modèles et posez votre question pour comparer" />
            ) : (
              <div>
                {comparisonMessages.map((entry, i) => (
                  <ComparisonDisplay key={i} entry={entry} />
                ))}
              </div>
            )
          ) : (
            loading && selectedModel && messages.length === 0 ? (
              <div className="flex items-center justify-center p-20">
                <Loader />
              </div>
            ) : messages.length === 0 ? (
              <Empty label={selectedModel ? "Aucune conversation" : "Veuillez sélectionner un modèle pour commencer"} />
            ) : (
              <FormatedPrompts messages={messages}/>
            )
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      <div className="p-4 lg:p-8 bg-transparent">
        {availableModels.length === 0 ? null : isComparisonMode ? (
          <ComparisonForm
            onComparisonReceived={handleComparisonReceived}
            pageName="conversation"
          />
        ) : (
          <PromptForm
            onMessageReceived={handleMessagesReceived}
            selectedModel={selectedModel}
            onModelChange={handleModelChange}
            pageName="conversation"
            availableModels={availableModels}
          />
        )}
      </div>
    </div>
  );
};

export default withAuth(ConversationPage);
