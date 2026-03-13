"use client";

import React, { useState, useEffect, useRef } from 'react';
import { Heading } from '@/components/format/heading';
import { MessageSquare } from 'lucide-react';
import Navbar from '@/components/navbar/navbar';
import PromptForm from '@/components/prompt/PromptForm';
import { Empty } from '@/components/format/empty';
import { useUser } from '@/components/user/UserContext';
import withAuth from 'src/hocs/withauth';
import { Message } from '@/types';
import FormatedPrompts from "@/components/prompt/FormatedPrompts";
import useFetchModelHistory from '@/src/hooks/fetchModelHistory';
import { Loader } from '@/components/format/loader';

const ConversationPage = () => {
  const { user, fetchUserData } = useUser();
  const [hasFetched, setHasFetched] = useState(false);
  const [shouldFetch, setShouldFetch] = useState(false);
  
  // 1. Initialisation à null pour voir "Choisir un modèle"
  const [selectedModel, setSelectedModel] = useState<string | null>(null);

  // Le hook est appelé ici - now fetches from all collections based on model type
  const { messages: fetchedMessages, loading, error } = useFetchModelHistory(user, shouldFetch, selectedModel, 'conversation');
  
  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) fetchUserData();
  }, [user, fetchUserData]);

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
        <Heading
          title="Conversation"
          description="Assistant conversationnel pour la formation à l'IA !"
          icon={MessageSquare}
          iconColor="text-violet-500"
          bgColor="bg-violet-500/10"
        />
        
        <div className="pb-20"> {/* Padding pour ne pas cacher les messages derrière le form */}
          {/* Si on charge et qu'on a un modèle, on montre le loader */}
          {loading && selectedModel && messages.length === 0 ? (
             <div className="flex items-center justify-center p-20">
                <Loader />
             </div>
          ) : messages.length === 0 ? (
            <Empty label={selectedModel ? "Aucune conversation" : "Veuillez sélectionner un modèle pour commencer"} />
          ) : (
            <FormatedPrompts messages={messages}/>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      <div className="p-4 lg:p-8 bg-transparent">
        <PromptForm
          onMessageReceived={handleMessagesReceived}
          selectedModel={selectedModel}
          onModelChange={handleModelChange}
          pageName="conversation"
        />
      </div>
    </div>
  );
};

export default withAuth(ConversationPage);