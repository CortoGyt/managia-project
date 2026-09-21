"use client";

import React, { useRef, useEffect, useState } from 'react';
import { useForm, SubmitHandler } from 'react-hook-form';
import * as z from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { Form, FormControl, FormField, FormItem } from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Loader } from '@/components/format/loader';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Paperclip } from 'lucide-react';
import Image from 'next/image';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useOrgPreferences } from '@/hooks/useOrgPreferences';
import { Message } from '@/types';

const formSchema = z.object({
  user_prompt: z.string().min(1, 'La requête ne peut pas être vide'),
  file: z.any().optional(),
});

type FormSchemaType = z.infer<typeof formSchema>;

interface PromptFormProps {
  onMessageReceived: (userMessage: Message, apiResponseMessage: Message) => void;
  selectedModel: string | null;
  onModelChange: (model: string | null) => void;
  pageName: string;
}

const PromptForm: React.FC<PromptFormProps> = ({ onMessageReceived, selectedModel, onModelChange, pageName }) => {
  const form = useForm<FormSchemaType>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      user_prompt: '',
      file: undefined,
    },
  });

  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [budgetWarning, setBudgetWarning] = useState<string | null>(null);
  const isLoading = form.formState.isSubmitting;
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const authFetch = useAuthFetch();
  const { user: currentUser } = useUser();

  // Extrait des valeurs primitives pour éviter des rendus inutiles.
  // organism_id et isSuperAdmin sont désormais des primitives stables plutôt que des expressions.
  const orgId = currentUser?.organism_id;
  const isSuperAdmin = currentUser?.roles?.includes('SuperAdmin') ?? false;

  // Appelle le hook une seule fois au niveau du composant : passe undefined pour le SuperAdmin afin d'ignorer la récupération des préférences
  const { allowedModels } = useOrgPreferences(!isSuperAdmin ? orgId : undefined);

  // 1. Chargement des modèles avec filtrage selon les préférences de l'organisme (SAUF pour SuperAdmin)
  useEffect(() => {
    const loadModels = async () => {
      try {
        // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<any[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
          method: 'GET',
        });

        if (result.success && result.data) {
          let models = result.data;

          // Le SuperAdmin voit TOUS les modèles, les autres ne voient que ceux autorisés pour leur organisme
          if (!isSuperAdmin && orgId && allowedModels.length > 0) {
            models = models.filter((m: any) =>
              allowedModels.includes(m.model_id)
            );
          }

          setAvailableModels(models);
          // Note: On ne force plus onModelChange ici pour laisser le placeholder visible
        } else {
          setAvailableModels([]);
        }
      } catch (err) {
        setAvailableModels([]);
      }
    };
    loadModels();
  }, [authFetch, orgId, isSuperAdmin, allowedModels]);

  const onSubmit: SubmitHandler<FormSchemaType> = async (values) => {
    setError(null);
    setBudgetWarning(null);
    try {
      if (!selectedModel) {
        alert('Veuillez sélectionner un modèle IA avant de générer.');
        return;
      }

      const userMessage: Message = { role: 'user', content: values.user_prompt };
      const apiUrl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/create_prompt/${selectedModel}?page=${pageName}`;

      const formData = new FormData();
      formData.append('user_prompt', values.user_prompt);
      if (values.file && values.file.length > 0) {
        formData.append('file', values.file[0]);
      }

      // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
      // Envoie aussi org_id dans l'en-tête X-Organism-ID pour la validation côté backend
      const headers: Record<string, string> = {};
      if (currentUser?.organism_id) {
        headers['X-Organism-ID'] = currentUser.organism_id;
      }

      const result = await authFetch<any>(apiUrl, {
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
      const isBudgetWarning = result.headers?.['x-budget-warning'] === 'true';
      const budgetRemaining = result.headers?.['x-budget-remaining'];
      if (isBudgetWarning && budgetRemaining) {
        setBudgetWarning(`Attention : il vous reste €${budgetRemaining} de budget ce mois-ci.`);
      } else {
        setBudgetWarning(null);
      }

      if (data && data.generated_response) {
        const apiResponseMessage: Message = {
          role: 'assistant',
          content: data.generated_response,
          modelused: data.modelused,
        };
        onMessageReceived(userMessage, apiResponseMessage);
      }

      form.reset();
      setSelectedImage(null);
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue. Veuillez réessayer.';
      setError(errorMessage);
      console.error("Erreur lors de l'envoi de la requête :", error);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedImage(URL.createObjectURL(file));
      form.setValue('file', e.target.files);
    }
  };

  return (
    <Form {...form}>
      <form
        onSubmit={form.handleSubmit(onSubmit)}
        className="rounded-lg border w-full p-3 px-4 bg-gray-300 focus-within:shadow-sm flex flex-row items-center gap-3"
      >
        {/* SÉLECTION DU MODÈLE */}
        <div className="flex-shrink-0">
          <FormItem>
            <Select
              onValueChange={onModelChange}
              // TRÈS IMPORTANT : utiliser undefined si null ou vide pour afficher le placeholder
              value={selectedModel || undefined}
              disabled={isLoading}
            >
              <SelectTrigger className="bg-white text-black border-0 w-[200px]">
                <SelectValue placeholder="Choisir un modèle IA" />
              </SelectTrigger>
              <SelectContent>
                {availableModels.map((m) => (
                  <SelectItem key={m.model_id} value={String(m.model_id)}>
                    {m.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FormItem>
        </div>

        {/* CHAMP DE SAISIE */}
        <div className="flex-grow">
          <FormField
            name="user_prompt"
            render={({ field }) => (
              <FormItem>
                <FormControl className="m-0 p-0 text-black font-bold">
                  <Input
                    className="border-0 bg-transparent outline-none focus-visible:ring-0 focus-visible:ring-offset-0 w-full"
                    disabled={isLoading}
                    placeholder="ex : je voudrais connaître la circonférence du soleil ?"
                    {...field}
                  />
                </FormControl>
              </FormItem>
            )}
          />
        </div>

        {/* ACTIONS (FICHIER + GÉNÉRATION) */}
        <div className="flex items-center gap-2 flex-shrink-0 h-10">
          <FormField
            name="file"
            render={() => (
              <FormItem className="flex items-center h-full">
                <Input
                  type="file"
                  ref={fileInputRef}
                  className="hidden"
                  onChange={handleFileChange}
                />
                <Button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isLoading}
                  className="p-2 bg-transparent hover:bg-gray-400/20 text-black transition-colors"
                >
                  {selectedImage ? (
                    <Image src={selectedImage} alt="Image sélectionnée" width={24} height={24} className="rounded" />
                  ) : (
                    <Paperclip className="w-5 h-5" />
                  )}
                </Button>
              </FormItem>
            )}
          />

          <button
            type="submit"
            disabled={isLoading || !selectedModel}
            className="inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 text-primary-foreground shadow px-4 py-2 md:h-10 lg:h-10 md:px-6 lg:px-8 sm:px-4 sm:py-2 w-full h-full md:w-full lg:w-full xl:w-full bg-primary hover:bg-primary/90 transition-colors duration-200 ease-in-out"
          >
            {isLoading ? <Loader /> : "Générer"}
          </button>
        </div>

        {/* AFFICHAGE DU MESSAGE D'ERREUR */}
        {error && (
          <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mt-3">
            <p className="text-sm font-medium">{error}</p>
          </div>
        )}

        {/* AFFICHAGE DE L'AVERTISSEMENT DE BUDGET */}
        {budgetWarning && (
          <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 px-4 py-3 rounded mt-3">
            <p className="text-sm font-medium">{budgetWarning}</p>
          </div>
        )}
      </form>
    </Form>
  );
};

export default PromptForm;
