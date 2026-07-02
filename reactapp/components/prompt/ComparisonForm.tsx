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
  const [model1, setModel1] = useState<string | null>(null);
  const [model2, setModel2] = useState<string | null>(null);
  const isLoading = form.formState.isSubmitting;
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const authFetch = useAuthFetch();
  const { user: currentUser } = useUser();

  // Load available models - filter by org preferences (EXCEPT SuperAdmin)
  useEffect(() => {
    const loadModels = async () => {
      try {
        const result = await authFetch<any[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/text`, {
          method: 'GET',
        });

        if (result.success && result.data) {
          let models = result.data;

          // ✅ SuperAdmin sees ALL models, others see only their org's allowed models
          if (!currentUser?.roles?.includes('SuperAdmin') && currentUser?.organism_id) {
            try {
              const prefsResult = await authFetch<any>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${currentUser.organism_id}/preferences`,
                { method: 'GET' }
              );
              if (prefsResult.success && prefsResult.data?.allowed_models) {
                models = models.filter((m: any) =>
                  prefsResult.data.allowed_models.includes(m.model_id)
                );
              }
            } catch (err) {
              console.error("Error fetching preferences:", err);
            }
          }

          setAvailableModels(models);
        } else {
          console.error("Erreur chargement modèles:", result.error);
        }
      } catch (err) {
        console.error("Erreur chargement modèles:", err);
      }
    };
    loadModels();
  }, [authFetch, currentUser?.organism_id, currentUser?.roles]);

  const onSubmit: SubmitHandler<FormSchemaType> = async (values) => {
    try {
      if (!model1 || !model2) {
        alert('Veuillez sélectionner deux modèles avant de comparer.');
        return;
      }

      console.log("🔍 [ComparisonForm] onSubmit Debug Info:");
      console.log("  - currentUser.organism_id:", currentUser?.organism_id);
      console.log("  - model1:", model1);
      console.log("  - model2:", model2);

      const userMessage: Message = { role: 'user', content: values.user_prompt };
      const apiUrl = `${process.env.NEXT_PUBLIC_API_BASE_URL}/prompts/compare?model_id_1=${model1}&model_id_2=${model2}&page=${pageName}`;

      console.log("  - API URL:", apiUrl);

      const formData = new FormData();
      formData.append('user_prompt', values.user_prompt);
      if (values.file && values.file.length > 0) {
        formData.append('file', values.file[0]);
      }

      // ✅ Send org_id in X-Organism-ID header for backend validation
      const headers: Record<string, string> = {};
      if (currentUser?.organism_id) {
        headers['X-Organism-ID'] = currentUser.organism_id;
        console.log("  - Sending X-Organism-ID header:", currentUser.organism_id);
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
      console.log('📨 Comparison API Response received:', data);

      if (data && data.responses) {
        onComparisonReceived(userMessage, data);
      } else {
        console.warn('⚠️ No responses in data:', data);
      }

      form.reset();
      setSelectedImage(null);
    } catch (error) {
      console.error('❌ Erreur lors de la requête de comparaison', error);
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
      </form>
    </Form>
  );
};

export default ComparisonForm;
