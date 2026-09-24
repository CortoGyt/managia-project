"use client";

import { Heading } from "@/components/format/heading";
import { Camera } from "lucide-react";
import { useForm } from "react-hook-form";
import { Form, FormControl, FormField, FormItem } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import React, { useState, useEffect } from "react";
import withAuth from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useAvailableModels } from "@/components/providers/AvailableModelsContext";
import { useOrgPreferences } from '@/hooks/useOrgPreferences';
import FetchImages from "@/components/image/fetchimages";
import { Card } from "@/components/ui/Card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const ImageGeneratorPage = () => {
    const [userInput, setUserInput] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [status, setStatus] = useState("");
    const [refreshKey, setRefreshKey] = useState(0);
    const [budgetWarning, setBudgetWarning] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const authFetch = useAuthFetch();
    const { user: currentUser } = useUser();

    // Extract primitives to prevent unnecessary re-renders.
    // organism_id and isSuperAdmin are now stable primitives instead of expressions.
    const orgId = currentUser?.organism_id;
    const isSuperAdmin = currentUser?.roles?.includes('SuperAdmin') ?? false;
    const isAdmin = currentUser?.roles?.includes('Admin') ?? false;
    const isAdminOrSuper = isAdmin || isSuperAdmin;

    // Call hook once at component level - passes undefined for SuperAdmin to skip prefs fetch
    const { allowedModels } = useOrgPreferences(!isSuperAdmin ? orgId : undefined);

    // Get session-filtered models from context
    const { availableModels: sessionModels, hasFetched: sessionHasFetched } = useAvailableModels();

    // États pour la gestion dynamique des modèles
    const [availableModels, setAvailableModels] = useState<any[]>([]);
    const [selectedModel, setSelectedModel] = useState<string>("");

    const form = useForm({
        defaultValues: {
            prompt: ""
        }
    });

    // 1. Charger les modèles de type "image" au montage du composant
    useEffect(() => {
        const loadModels = async () => {
            try {
                let models: any[] = [];

                if (isAdminOrSuper) {
                    // Admin/SuperAdmin: fetch all active image models (no session filtering)
                    const result = await authFetch<any[]>(
                        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/image`,
                        { method: 'GET' }
                    );
                    if (result && result.data) {
                        models = result.data;

                        // SuperAdmin sees ALL models, Admin sees only their org's allowed models
                        if (!isSuperAdmin && orgId && allowedModels.length > 0) {
                            models = models.filter((m: any) =>
                                allowedModels.includes(m.model_id)
                            );
                        }
                    }
                } else {
                    // Regular users: use session-filtered models from context
                    if (sessionHasFetched && sessionModels.image) {
                        models = sessionModels.image;

                        // Still apply org preferences filter if available
                        if (orgId && allowedModels.length > 0) {
                            models = models.filter((m: any) =>
                                allowedModels.includes(m.model_id)
                            );
                        }
                    }
                }

                setAvailableModels(models);
                // On selectionne le premier modele par defaut s'il y en a
                if (models.length > 0) {
                    setSelectedModel(models[0].model_id);
                }
            } catch (error) {
                setStatus("Impossible de charger les modeles");
            }
        };
        loadModels();
    }, [authFetch, orgId, isSuperAdmin, isAdmin, allowedModels, sessionModels, sessionHasFetched]);

    const generateImage = async (prompt: string) => {
        try {
            // Send org_id in X-Organism-ID header for backend validation
            const headers: Record<string, string> = {
                'Content-Type': 'application/json'
            };
            if (currentUser?.organism_id) {
                headers['X-Organism-ID'] = currentUser.organism_id;
            }

            const result = await authFetch<any>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/images/generate-image/`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        prompt,
                        model_id: selectedModel
                    }),
                    headers: headers,
                    timeout: 60000  // 60 secondes pour la génération d'image
                }
            );

            if (result.success && result.data?.image_url) {
                return { imageUrl: result.data.image_url, headers: result.headers };
            } else {
                throw new Error(result.error || `Failed to generate image`);
            }
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue lors de la génération de l\'image.';
            console.error('Image generation error:', error);
            return { imageUrl: null, errorMessage };
        }
    };

    const handleSubmit = async (values: any) => {
        if (!selectedModel) {
            setStatus("Veuillez sélectionner un modèle");
            return;
        }

        setIsLoading(true);
        setStatus("Génération de l'image en cours...");
        setBudgetWarning(null);
        setError(null);

        const result = await generateImage(values.prompt);

        if (result.imageUrl) {
            setStatus("");
            setError(null);
            form.reset({ prompt: "" }); // Vide le champ après succès
            setUserInput("");

            // Check for budget warning from response headers (success path with warning)
            const isBudgetWarning = result.headers?.['x-budget-warning'] === 'true';
            const budgetRemaining = result.headers?.['x-budget-remaining'];
            if (isBudgetWarning && budgetRemaining) {
                setBudgetWarning(`Attention : il vous reste €${budgetRemaining} de budget ce mois-ci.`);
            } else {
                setBudgetWarning(null);
            }

            // Attendre 1 seconde antes de rafraîchir pour que l'image soit bien sauvegardée
            setTimeout(() => {
                setRefreshKey(prevKey => prevKey + 1);
            }, 1000);
        } else {
            setStatus("");
            if (result.errorMessage) {
                setError(result.errorMessage);
            } else {
                setError("Échec de la génération. Vérifiez vos crédits ou votre configuration.");
            }
        }

        setIsLoading(false);
    };

    return (
        <div className="flex flex-col h-screen">
            <Navbar />
            <Heading
                title={"Générateur d'Images"}
                description={
                    <>
                        Créez des visuels uniques avec nos modèles IA.
                        {availableModels.length > 0 && selectedModel && <span className="ml-2 font-bold text-blue-600">Modèle actif: {selectedModel}</span>}
                        {availableModels.length === 0 && <span className="ml-2 font-bold text-red-600">❌ Service indisponible - Aucun modèle actif</span>}
                    </>
                }
                icon={Camera}
                iconColor={"text-blue-500"}
                bgColor={"bg-blue-500/10"}
            />

            <div className="flex flex-col flex-grow p-4 border-0 lg:p-8 ">
                {availableModels.length > 0 ? (
                    <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4">
                        <FetchImages refreshKey={refreshKey} />
                    </Card>
                ) : (
                    <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4 flex items-center justify-center">
                        <div className="text-center py-12">
                            <p className="text-gray-500 text-lg font-semibold">🔒 Image Generation Disabled</p>
                            <p className="text-gray-400 text-sm mt-2">No active image models available. This service is currently unavailable.</p>
                            <p className="text-gray-400 text-xs mt-4">Your previously generated images will reappear when models are enabled.</p>
                        </div>
                    </Card>
                )}

                {status && <p className="text-sm text-center mb-2 font-medium text-blue-500">{status}</p>}

                {/* ERROR DISPLAY */}
                {error && (
                    <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
                        <p className="text-sm font-medium">{error}</p>
                    </div>
                )}

                {/* BUDGET WARNING DISPLAY */}
                {budgetWarning && (
                    <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 px-4 py-3 rounded mb-4">
                        <p className="text-sm font-medium">{budgetWarning}</p>
                    </div>
                )}

                {availableModels.length === 0 && (
                    <div className="text-center p-4 mb-4 bg-red-100 border border-red-400 rounded-lg">
                        <p className="text-red-800 font-semibold">⚠️ Image Generation Unavailable</p>
                        <p className="text-red-700 text-sm">No active image models available. This feature is temporarily disabled.</p>
                    </div>
                )}

                <div className="pt-2 mt-2">
                    <Form {...form}>
                        <form
                            onSubmit={form.handleSubmit(handleSubmit)}
                            className={"rounded-lg w-full p-2 m-2 grid grid-cols-12 gap-2 bg-gray-300 dark:bg-gray-300 shadow-sm"}
                        >
                            {/* Sélecteur de modèle dynamique */}
                            <div className="col-span-12 lg:col-span-3">
                                <Select
                                    value={selectedModel}
                                    onValueChange={setSelectedModel}
                                    disabled={isLoading || availableModels.length === 0}
                                >
                                    <SelectTrigger className="bg-white text-black border-0">
                                        <SelectValue placeholder={availableModels.length === 0 ? "❌ No models available" : "Choisir un modèle"} />
                                    </SelectTrigger>
                                    <SelectContent>
                                        {availableModels.length === 0 ? (
                                            <div className="p-2 text-gray-500 text-center">No active models</div>
                                        ) : (
                                            availableModels.map((m) => (
                                                <SelectItem key={m.model_id} value={m.model_id}>
                                                    {m.display_name || m.name}
                                                </SelectItem>
                                            ))
                                        )}
                                    </SelectContent>
                                </Select>
                            </div>

                            <FormField
                                name={"prompt"}
                                render={({ field }) => (
                                    <FormItem className={"col-span-12 lg:col-span-7"}>
                                        <FormControl className={"m-0 p-0"}>
                                            <Input
                                                className="text-sm text-black p-2 border-0 bg-gray-300 dark:bg-gray-300 font-semibold rounded-lg w-full focus-visible:ring-0 focus-visible:ring-offset-0"
                                                disabled={isLoading}
                                                placeholder={"Décrivez l'image que vous souhaitez générer..."}
                                                {...field}
                                            />
                                        </FormControl>
                                    </FormItem>
                                )}
                            />
                            <Button
                            type="submit"
                            disabled={isLoading || !selectedModel || !form.getValues("prompt")}
                            className="inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 text-primary-foreground shadow px-4 py-2 md:h-10 lg:h-10 md:px-6 lg:px-8 sm:px-4 sm:py-2 w-full h-full md:w-full lg:w-full xl:w-full bg-primary hover:bg-primary/90 transition-colors duration-200 ease-in-out col-span-12 lg:col-span-2"
                            >
                            {isLoading ? "Génération..." : "Generate"}
                            </Button>
                        </form>
                    </Form>
                </div>
            </div>
        </div>
    );
};

export default withAuth(ImageGeneratorPage);
