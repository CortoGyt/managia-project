"use client";

import { useState, useEffect, useRef } from 'react';
import { ModeleActif, ReponseComparaison } from "@/lib/types-api";
import { Heading } from '@/components/format/heading';
import { MessageSquare, Columns2 } from 'lucide-react';
import Navbar from '@/components/navbar/navbar';
import PromptForm from '@/components/prompt/PromptForm';
import ComparisonForm from '@/components/prompt/ComparisonForm';
import ComparisonDisplay, { ComparisonEntry } from '@/components/prompt/ComparisonDisplay';
import { Empty } from '@/components/format/empty';
import { useUser } from '@/components/user/UserContext';
import { useAvailableModels } from '@/components/providers/AvailableModelsContext';
import avecAuthentification from '@/src/hocs/withauth';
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
  const [availableModels, setAvailableModels] = useState<ModeleActif[]>([]);

  // 1. Initialisation à null pour voir "Choisir un modèle"
  const [selectedModel, setSelectedModel] = useState<string | null>(null);

  // Le hook est appelé ici - récupère maintenant depuis toutes les collections selon le type de modèle
  const { messages: fetchedMessages, loading, error } = useFetchModelHistory(user, shouldFetch, selectedModel);

  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) fetchUserData();
  }, [user, fetchUserData]);

  // Vérifie si l'utilisateur est Admin ou SuperAdmin
  const isAdminOrSuper = user?.roles?.some((r: string) => ['Admin', 'SuperAdmin'].includes(r)) ?? false;

  // Récupère les modèles de texte disponibles
  const { availableModels: sessionModels, hasFetched: sessionHasFetched } = useAvailableModels();

  useEffect(() => {
    const recupererModelesDisponibles = async () => {
      try {
        let models: ModeleActif[] = [];

        if (isAdminOrSuper) {
          // Admin/SuperAdmin : récupère tous les modèles de texte actifs (sans filtrage par session)
          const result = await authFetch<ModeleActif[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
            method: 'GET',
          });
          if (result.success && Array.isArray(result.data)) {
            models = result.data;
          }
        } else {
          // Utilisateurs classiques : utilise les modèles filtrés par session depuis le contexte
          if (sessionHasFetched && sessionModels.text) {
            models = sessionModels.text;
          }
        }

        setAvailableModels(models);
      } catch (err) {
        console.error('Échec du chargement des modèles IA :', err);
        alert('Impossible de charger la liste des modèles IA.');
      }
    };

    recupererModelesDisponibles();
  }, [authFetch, isAdminOrSuper, sessionModels, sessionHasFetched]);

  useEffect(() => {
    if (!user || !isComparisonMode || hasFetchedComparisons) return;

    const recupererHistoriqueComparaisons = async () => {
      setComparisonLoading(true);
      try {
        const result = await authFetch<Array<{
          id: string;
          user_prompt: string;
          responses: Array<{ model_id: string; generated_response: string }>;
        }>>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/list_comparisons_page?page=conversation`, {
          method: 'GET',
        });

        if (result.success && result.data && Array.isArray(result.data)) {
          setComparisonMessages(result.data.map(item => ({
            id: item.id,
            userPrompt: item.user_prompt,
            responses: item.responses,
          })));
        }
      } finally {
        setHasFetchedComparisons(true);
        setComparisonLoading(false);
      }
    };

    recupererHistoriqueComparaisons();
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

  const gererMessagesRecus = (userMessage: Message, apiResponseMessage: Message) => {
    setMessages((prev) => [...prev, userMessage, apiResponseMessage]);
  };

  const gererComparaisonRecue = (userMessage: Message, data: ReponseComparaison) => {
    setComparisonMessages((prev) => [...prev, {
      id: data.id,
      userPrompt: userMessage.content,
      responses: data.responses ?? [],
    }]);
  };

  // Supprime un échange (requête ou comparaison) de l'historique, après confirmation
  const supprimerEchange = async (id: string): Promise<boolean> => {
    if (!window.confirm("Supprimer cet échange de votre historique ? Cette action est définitive.")) {
      return false;
    }
    const result = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/delete/${id}`, {
      method: 'DELETE',
    });
    if (!result.success) {
      alert(`Erreur : ${result.error}`);
      return false;
    }
    return true;
  };

  const gererSuppressionRequete = async (id: string) => {
    if (!(await supprimerEchange(id))) {
      return;
    }
    // Retire la question portant cet identifiant et la réponse qui la suit
    setMessages((prev) => {
      const restants: Message[] = [];
      let sauterLaReponse = false;
      for (const message of prev) {
        if (sauterLaReponse) {
          sauterLaReponse = false;
          continue;
        }
        if (message.id === id) {
          sauterLaReponse = true;
          continue;
        }
        restants.push(message);
      }
      return restants;
    });
  };

  const gererSuppressionComparaison = async (id: string) => {
    if (!(await supprimerEchange(id))) {
      return;
    }
    setComparisonMessages((prev) => prev.filter((entry) => entry.id !== id));
  };

  const gererBasculeMode = () => {
    setIsComparisonMode((prev) => !prev);
  };

  const gererChangementModele = (model: string | null) => {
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
        <div className="flex flex-wrap items-center justify-between gap-2 pr-4 sm:pr-8">
          <Heading
            title="Conversation"
            description={
              <>
                {"Assistant conversationnel pour la formation à l'IA !"}
                {availableModels.length === 0 && <span className="ml-2 font-bold text-red-600">Service indisponible - Aucun modèle actif</span>}
              </>
            }
            icon={MessageSquare}
            iconColor="text-violet-500"
          />
          {availableModels.length > 0 && (
            <button
              onClick={gererBasculeMode}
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


        <div className="pb-20"> {/* Padding pour ne pas cacher les messages derrière le form */}
          {availableModels.length === 0 ? (
            <div className="flex items-center justify-center p-20">
              <div className="text-center py-12">
                <p className="text-gray-500 text-lg font-semibold">Génération de texte désactivée</p>
                <p className="text-gray-400 text-sm mt-2">Aucun modèle de texte actif disponible. Ce service est actuellement indisponible.</p>
                <p className="text-gray-400 text-xs mt-4">Vos conversations précédemment générées réapparaîtront lorsque les modèles seront activés.</p>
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
                  <ComparisonDisplay key={entry.id ?? i} entry={entry} onSupprimer={gererSuppressionComparaison} />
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
              <FormatedPrompts messages={messages} onSupprimer={gererSuppressionRequete} />
            )
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      <div className="p-4 lg:p-8 bg-transparent">
        {availableModels.length === 0 ? null : isComparisonMode ? (
          <ComparisonForm
            onComparisonReceived={gererComparaisonRecue}
            pageName="conversation"
          />
        ) : (
          <PromptForm
            onMessageReceived={gererMessagesRecus}
            selectedModel={selectedModel}
            onModelChange={gererChangementModele}
            pageName="conversation"
            availableModels={availableModels}
          />
        )}
      </div>
    </div>
  );
};

export default avecAuthentification(ConversationPage);
