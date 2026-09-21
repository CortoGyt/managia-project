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

interface ComparisonFormProps {
  onComparisonReceived: (userMessage: Message, responses: any) => void;
  pageName: string;
}

const ComparisonForm: React.FC<ComparisonFormProps> = ({ onComparisonReceived, pageName }) => {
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
  const [model1, setModel1] = useState<string | null>(null);
  const [model2, setModel2] = useState<string | null>(null);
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

  // Charge les modèles IA disponibles : filtre selon les préférences de l'organisme (SAUF pour le SuperAdmin)
  useEffect(() => {
    const loadModels = async () => {
      try {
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
        } else {
          // Erreur lors du chargement des modèles
        }
      } catch (err) {
        // Erreur lors du chargement des modèles
      }
    };
    loadModels();
  }, [authFetch, orgId, isSuperAdmin, allowedModels]);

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
      if (values.file && values.file.length > 0) {
        formData.append('file', values.file[0]);
      }

      // ✅ Envoie org_id dans l'en-tête X-Organism-ID pour la validation côté backend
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
      setSelectedImage(null);
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue. Veuillez réessayer.';
      setError(errorMessage);
      console.error("Erreur lors de l'envoi de la comparaison :", error);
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
        className="flex flex-col gap-4 rounded-lg border w-full p-3 px-4 bg-gray-300 focus-within:shadow-sm"
      >
        {/* SÉLECTION DES MODÈLES : CÔTE À CÔTE */}
        <div className="flex gap-4 w-full">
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
                  <SelectItem key={m.model_id} value={String(m.model_id)}>
                    {m.name}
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
                  <SelectItem key={m.model_id} value={String(m.model_id)}>
                    {m.name}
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
                    className="border-0 bg-white text-black outline-none focus-visible:ring-0 focus-visible:ring-offset-0 w-full p-3 rounded"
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
          <FormField
            name="file"
            render={() => (
              <FormItem className="flex items-center">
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
                  className="p-2 bg-white hover:bg-gray-200 text-black transition-colors rounded"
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
            disabled={isLoading || !model1 || !model2}
            className="inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 text-primary-foreground shadow px-4 py-2 bg-primary hover:bg-primary/90 transition-colors duration-200 ease-in-out flex-1"
          >
            {isLoading ? <Loader /> : "Comparer"}
          </button>
        </div>

        {/* APERÇU DE L'IMAGE SÉLECTIONNÉE */}
        {selectedImage && (
          <div className="bg-white p-2 rounded">
            <Image src={selectedImage} alt="Image sélectionnée" width={100} height={100} className="rounded" />
          </div>
        )}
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
