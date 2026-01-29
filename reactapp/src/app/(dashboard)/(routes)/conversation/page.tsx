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
import useFetchModels from '@/src/hooks/fetchModels';

const ConversationPage = () => {
  const { user, fetchUserData } = useUser();
  const [hasFetched, setHasFetched] = useState(false);
  const [shouldFetch, setShouldFetch] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string | null>("gpt");
  const { messages: fetchedMessages, loading, error } = useFetchModels(user, shouldFetch, selectedModel, 'conversation');
  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) {
      fetchUserData();
    }
  }, [user, fetchUserData]);

  useEffect(() => {
    if (user && !hasFetched) {
      setShouldFetch(true);
      setHasFetched(true);
    }
  }, [user, hasFetched]);

  useEffect(() => {
    if (fetchedMessages.length >= 1) {
      setMessages(fetchedMessages);
      setShouldFetch(false);
    }
  }, [fetchedMessages]);

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "instant" });
    }
  }, [messages]);
  
  useEffect(() => {
    if (shouldFetch && selectedModel && user) {
      // Le hook useFetchModels fera le travail car ses dépendances changent
      // On remet shouldFetch à false après un court délai ou via le hook lui-même
      const timer = setTimeout(() => setShouldFetch(false), 100);
      return () => clearTimeout(timer);
    }
  }, [shouldFetch, selectedModel, user]);

  const handleMessagesReceived = (userMessage: Message, apiResponseMessage: Message) => {
    // On ajoute immédiatement les deux messages à la liste affichée
    setMessages((prev) => [...prev, userMessage, apiResponseMessage]);
  };

  const handleModelChange = (model: string | null) => {
    setSelectedModel(model);
    setMessages([]); // On vide l'écran pour le nouveau modèle
    setShouldFetch(true); // On déclenche le fetch de l'historique spécifique à ce modèle
  };

  if (loading) return null;
  if (error) return <div>Error: {error}</div>;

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
        <div>
          {messages.length === 0 && (
            <Empty label="no conversation started" />
          )}
          <FormatedPrompts messages={messages}/>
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
