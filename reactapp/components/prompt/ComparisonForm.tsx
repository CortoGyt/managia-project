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
import { Message } from '@/types';

const formSchema = z.object({
  user_prompt: z.string().min(1, 'Le prompt ne peut pas être vide'),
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

  // Extract primitives to prevent unnecessary re-renders.
  // organism_id and isSuperAdmin are now stable primitives instead of expressions.
  const orgId = currentUser?.organism_id;
  const isSuperAdmin = currentUser?.roles?.includes('SuperAdmin') ?? false;

  // Load available models - filter by org preferences (EXCEPT SuperAdmin)
  useEffect(() => {
    const loadModels = async () => {
      try {
        const result = await authFetch<any[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
          method: 'GET',
        });

        if (result.success && result.data) {
          let models = result.data;

          // SuperAdmin sees ALL models, others see only their org's allowed models
          if (!isSuperAdmin && orgId) {
            try {
              const prefsResult = await authFetch<any>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}/preferences`,
                { method: 'GET' }
              );
              if (prefsResult.success && prefsResult.data?.allowed_models) {
                models = models.filter((m: any) =>
                  prefsResult.data.allowed_models.includes(m.model_id)
                );
              }
            } catch (err) {
              // Error fetching preferences - continue with all models
            }
          }

          setAvailableModels(models);
        } else {
          // Error loading models
        }
      } catch (err) {
        // Error loading models
      }
    };
    loadModels();
  }, [authFetch, orgId, isSuperAdmin]);

  const onSubmit: SubmitHandler<FormSchemaType> = async (values) => {
    setError(null);
    setBudgetWarning(null);
    try {
      if (!model1 || !model2) {
        alert('Veuillez sélectionner deux modèles avant de comparer.');
        return;
      }

      const userMessage: Message = { role: 'user', content: values.user_prompt };
      const apiUrl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/compare?model_id_1=${model1}&model_id_2=${model2}&page=${pageName}`;

      const formData = new FormData();
      formData.append('user_prompt', values.user_prompt);
      if (values.file && values.file.length > 0) {
        formData.append('file', values.file[0]);
      }

      // ✅ Send org_id in X-Organism-ID header for backend validation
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

      // Check for budget warning from response headers (success path with warning)
      // NOTE: /compare endpoint makes TWO EdenAI API calls (one per model), so its per-request
      // cost is typically higher than /create_prompt. The check_budget dependency's warning
      // logic and thresholds remain identical — users simply hit this warning sooner given
      // /compare's higher cost.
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
      console.error('Comparison submission error:', error);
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
        {/* MODEL SELECTION - SIDE BY SIDE */}
        <div className="flex gap-4 w-full">
          <div className="flex-1">
            <label className="text-sm font-semibold text-black mb-2 block">Modèle 1</label>
            <Select
              onValueChange={setModel1}
              value={model1 || undefined}
              disabled={isLoading}
            >
              <SelectTrigger className="bg-white text-black border-0 w-full">
                <SelectValue placeholder="Sélectionner un modèle" />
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
                <SelectValue placeholder="Sélectionner un modèle" />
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

        {/* PROMPT INPUT */}
        <div>
          <FormField
            name="user_prompt"
            render={({ field }) => (
              <FormItem>
                <FormControl className="m-0 p-0 text-black font-bold">
                  <Input
                    className="border-0 bg-white text-black outline-none focus-visible:ring-0 focus-visible:ring-offset-0 w-full p-3 rounded"
                    disabled={isLoading}
                    placeholder="Posez votre question aux deux modèles..."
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
                    <Image src={selectedImage} alt="Selected" width={24} height={24} className="rounded" />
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

        {/* SELECTED IMAGE PREVIEW */}
        {selectedImage && (
          <div className="bg-white p-2 rounded">
            <Image src={selectedImage} alt="Selected" width={100} height={100} className="rounded" />
          </div>
        )}
        {/* ERROR MESSAGE DISPLAY */}
        {error && (
          <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
            <p className="text-sm font-medium">{error}</p>
          </div>
        )}
        {/* BUDGET WARNING DISPLAY */}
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
