"use client";

import '@/lib/configurerZod';
import { ModeleActif, ReponseComparaison } from "@/lib/types-api";
import React, { useEffect, useState } from 'react';
import { useForm, SubmitHandler } from 'react-hook-form';
import * as z from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { Form, FormControl, FormField, FormItem } from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { Loader } from '@/components/format/loader';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useAvailableModels } from '@/components/providers/AvailableModelsContext';
import { Message } from '@/types';

const formSchema = z.object({
  user_prompt: z.string().min(1, 'La requête ne peut pas être vide'),
});

type FormSchemaType = z.infer<typeof formSchema>;

interface ComparisonFormProps {
  onComparisonReceived: (userMessage: Message, responses: ReponseComparaison) => void;
  pageName: string;
}

const ComparisonForm: React.FC<ComparisonFormProps> = ({ onComparisonReceived, pageName }) => {
  const form = useForm<FormSchemaType>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      user_prompt: '',
    },
  });

  const [error, setError] = useState<string | null>(null);
  const [budgetWarning, setBudgetWarning] = useState<string | null>(null);
  const [model1, setModel1] = useState<string | null>(null);
  const [model2, setModel2] = useState<string | null>(null);
  const isLoading = form.formState.isSubmitting;
  const [availableModels, setAvailableModels] = useState<ModeleActif[]>([]);
  const authFetch = useAuthFetch();
  const { user: currentUser } = useUser();

  // Vérifie si l'utilisateur est Admin ou SuperAdmin (même logique que la page Conversation)
  const isAdminOrSuper = currentUser?.roles?.some((r: string) => ['Admin', 'SuperAdmin'].includes(r)) ?? false;

  // Modèles filtrés par l'allocation de LA SESSION EN COURS (resolve_model_rights côté backend),
  // utilisés pour les rôles non-Admin/SuperAdmin — même source que la page Conversation.
  const { availableModels: sessionModels, hasFetched: sessionHasFetched } = useAvailableModels();

  // Charge les modèles IA disponibles pour le mode Comparaison.
  //
  // AVANT ce fix : cette liste venait de /models/active/text (tous les modèles actifs,
  // sans filtre) puis était filtrée côté client uniquement par les préférences au niveau
  // ORGANISME (useOrgPreferences). Un Formé/Formateur pouvait donc voir et sélectionner,
  // en mode Comparaison, des modèles autorisés pour son organisme mais PAS alloués à sa
  // session en cours — contrairement à la page Conversation normale, qui filtre déjà par
  // allocation de session via useAvailableModels()/sessions/available-models. Résultat :
  // sélection possible dans l'UI, puis 403 de /prompts/compare (validate_model_rights),
  // sans que l'utilisateur comprenne pourquoi. Fix : même source que la page Conversation.
  useEffect(() => {
    const chargerModeles = async () => {
      try {
        if (isAdminOrSuper) {
          // Admin/SuperAdmin : tous les modèles de texte actifs, sans filtrage par session
          // (même bypass que côté backend dans validate_model_rights).
          const result = await authFetch<ModeleActif[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
            method: 'GET',
          });
          if (result.success && Array.isArray(result.data)) {
            setAvailableModels(result.data);
          }
        } else if (sessionHasFetched) {
          // Utilisateurs classiques : modèles filtrés par l'allocation de la session en cours
          setAvailableModels(sessionModels.text || []);
        }
      } catch (err) {
        console.error('Échec du chargement des modèles IA :', err);
        alert('Impossible de charger la liste des modèles IA.');
      }
    };
    chargerModeles();
  }, [authFetch, isAdminOrSuper, sessionModels, sessionHasFetched]);

  const onSubmit: SubmitHandler<FormSchemaType> = async (values) => {
    setError(null);
    setBudgetWarning(null);
    try {
      if (!model1 || !model2) {
        alert('Veuillez sélectionner deux modèles IA avant de comparer.');
        return;
      }

      const userMessage: Message = { role: 'user', content: values.user_prompt };
      const apiUrl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/compare?model_id_1=${model1}&model_id_2=${model2}&page=${pageName}`;

      const formData = new FormData();
      formData.append('user_prompt', values.user_prompt);

      // Envoie org_id dans l'en-tête X-Organism-ID pour la validation côté backend
      const headers: Record<string, string> = {};
      if (currentUser?.organism_id) {
        headers['X-Organism-ID'] = currentUser.organism_id;
      }

      const result = await authFetch<ReponseComparaison>(apiUrl, {
        method: 'POST',
        body: formData,
        headers: headers,
        timeout: 120000,
      });

      if (!result.success || !result.data) {
        throw new Error(result.error || `Erreur HTTP`);
      }

      const data = result.data;

      // Vérifie l'avertissement de budget dans les en-têtes de la réponse (cas de succès avec avertissement)
      // NOTE : l'endpoint /compare effectue DEUX appels à l'API EdenAI (un par modèle), donc son coût
      // par requête est généralement plus élevé que celui de /create_prompt. La logique et les seuils
      // d'avertissement de la dépendance check_budget restent identiques : les utilisateurs atteignent
      // simplement cet avertissement plus vite, vu le coût plus élevé de /compare.
      const isBudgetWarning = result.headers?.['x-budget-warning'] === 'true';
      const budgetRemaining = result.headers?.['x-budget-remaining'];
      if (isBudgetWarning && budgetRemaining) {
        setBudgetWarning(`Attention : il vous reste €${budgetRemaining} de budget ce mois-ci.`);
      } else {
        setBudgetWarning(null);
      }

      if (data && data.responses) {
        onComparisonReceived(userMessage, data);
      }

      form.reset();
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue. Veuillez réessayer.';
      setError(errorMessage);
      console.error("Erreur lors de l'envoi de la comparaison :", error);
    }
  };

  return (
    <Form {...form}>
      <form
        onSubmit={form.handleSubmit(onSubmit)}
        className="flex flex-col gap-4 rounded-lg border w-full p-3 px-4 bg-gray-300 focus-within:shadow-sm"
      >
        {/* SÉLECTION DES MODÈLES : CÔTE À CÔTE */}
        <div className="flex flex-col sm:flex-row gap-4 w-full">
          <div className="flex-1">
            <label className="text-sm font-semibold text-black mb-2 block">Modèle 1</label>
            <Select
              onValueChange={setModel1}
              value={model1 || undefined}
              disabled={isLoading}
            >
              <SelectTrigger className="bg-white text-black border-0 w-full">
                <SelectValue placeholder="Sélectionner un modèle IA" />
              </SelectTrigger>
              <SelectContent>
                {availableModels.map((m) => (
                  <SelectItem key={m.model_id} value={String(m.model_id)} disabled={String(m.model_id) === model2}>
                    {m.display_name || m.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex-1">
            <label className="text-sm font-semibold text-black mb-2 block">Modèle 2</label>
            <Select
              onValueChange={setModel2}
              value={model2 || undefined}
              disabled={isLoading}
            >
              <SelectTrigger className="bg-white text-black border-0 w-full">
                <SelectValue placeholder="Sélectionner un modèle IA" />
              </SelectTrigger>
              <SelectContent>
                {availableModels.map((m) => (
                  <SelectItem key={m.model_id} value={String(m.model_id)} disabled={String(m.model_id) === model1}>
                    {m.display_name || m.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* SAISIE DE LA REQUÊTE */}
        <div>
          <FormField
            name="user_prompt"
            render={({ field }) => (
              <FormItem>
                <FormControl className="m-0 p-0 text-black font-bold">
                  <Input
                    className="border-0 bg-white text-black dark:text-black placeholder:text-gray-600 dark:placeholder:text-gray-600 outline-none focus-visible:ring-0 focus-visible:ring-offset-0 w-full p-3 rounded"
                    disabled={isLoading}
                    placeholder="Posez votre question aux deux modèles IA..."
                    {...field}
                  />
                </FormControl>
              </FormItem>
            )}
          />
        </div>

        {/* ACTIONS */}
        <div className="flex items-center gap-2">
          <button
            type="submit"
            disabled={isLoading || !model1 || !model2}
            className="inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 text-primary-foreground shadow px-4 py-2 bg-primary hover:bg-primary/90 transition-colors duration-200 ease-in-out flex-1"
          >
            {isLoading ? <Loader /> : "Comparer"}
          </button>
        </div>

        {/* AFFICHAGE DU MESSAGE D'ERREUR */}
        {error && (
          <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
            <p className="text-sm font-medium">{error}</p>
          </div>
        )}
        {/* AFFICHAGE DE L'AVERTISSEMENT DE BUDGET */}
        {budgetWarning && (
          <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 px-4 py-3 rounded">
            <p className="text-sm font-medium">{budgetWarning}</p>
          </div>
        )}
      </form>
    </Form>
  );
};

export default ComparisonForm;
