"use client";

import { Heading } from "@/components/format/heading";
import { Camera, Clapperboard } from "lucide-react";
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
import FetchVideos from "@/components/video/fetchvideo";
import { Card } from "@/components/ui/Card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const VideoGeneratorPage = () => {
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

    // États pour les modèles vidéo dynamiques
    const [availableModels, setAvailableModels] = useState<any[]>([]);
    const [selectedModel, setSelectedModel] = useState<string>("");

    const form = useForm({
        defaultValues: {
            prompt: ""
        }
    });

    // 1. Charger les modèles de type "video"
    useEffect(() => {
        const fetchModels = async () => {
            try {
                let models: any[] = [];

                if (isAdminOrSuper) {
                    // Admin/SuperAdmin: fetch all active video models (no session filtering)
                    const result = await authFetch<any[]>(
                        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/video`,
                        { method: 'GET' }
                    );
                    if (result.success && result.data) {
                        models = result.data;

                        // SuperAdmin sees ALL models, Admin sees only their org's allowed models
                        if (!isSuperAdmin && orgId && allowedModels.length > 0) {
                            models = models.filter((m: any) =>
                                allowedModels.includes(m.model_id)
                            );
                        }
                    } else {
                        throw new Error('Failed to fetch models');
                    }
                } else {
                    // Regular users: use session-filtered models from context
                    if (sessionHasFetched && sessionModels.video) {
                        models = sessionModels.video;

                        // Still apply org preferences filter if available
                        if (orgId && allowedModels.length > 0) {
                            models = models.filter((m: any) =>
                                allowedModels.includes(m.model_id)
                            );
                        }
                    }
                }

                setAvailableModels(models);
                if (models.length > 0) {
                    setSelectedModel(models[0].model_id);
                }
            } catch (error) {
            }
        };
        fetchModels();
    }, [authFetch, orgId, isSuperAdmin, isAdmin, allowedModels, sessionModels, sessionHasFetched]);

    const generateVideo = async (prompt: string) => {
        try {
            // Send org_id in X-Organism-ID header for backend validation
            const headers: Record<string, string> = {
                'Content-Type': 'application/json'
            };
            if (currentUser?.organism_id) {
                headers['X-Organism-ID'] = currentUser.organism_id;
            }

            // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
            const result = await authFetch<any>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/videos/generate-video/`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        prompt,
                        model_id: selectedModel
                    }),
                    headers: headers,
                    timeout: 120000  // 120 secondes pour la génération vidéo
                }
            );

            if (!result.success) {
                throw new Error(result.error || "Failed to generate video");
            }

            const data = result.data;
            return { videoUrl: data.video_url || data.public_id, headers: result.headers };
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue lors de la génération de la vidéo.';
            console.error('Video generation error:', error);
            return { videoUrl: null, errorMessage };
        }
    };

    const handleSubmit = async (values: any) => {
        if (!selectedModel) return;

        setIsLoading(true);
        setStatus("Génération de la vidéo en cours...");
        setBudgetWarning(null);
        setError(null);

        const result = await generateVideo(values.prompt);

        if (result.videoUrl) {
            setStatus("Vidéo générée avec succès !");
            setError(null);
            form.reset();

            // NOTE: Budget warning reflects budget status AT SUBMISSION TIME, not the eventual
            // cost of this video (which resolves later via background polling). Since video
            // generation is async/polled, the initial response includes pre-request budget usage.
            // If a user submits multiple videos in quick succession before any resolve, each
            // will show the same pre-request warning state (not accounting for pending videos).
            const isBudgetWarning = result.headers?.['x-budget-warning'] === 'true';
            const budgetRemaining = result.headers?.['x-budget-remaining'];
            if (isBudgetWarning && budgetRemaining) {
                setBudgetWarning(`Attention : il vous reste €${budgetRemaining} de budget ce mois-ci.`);
            } else {
                setBudgetWarning(null);
            }

            // Attendre 1 seconde avant de rafraîchir pour que la vidéo soit bien sauvegardée
            setTimeout(() => {
                setRefreshKey(prevKey => prevKey + 1);
            }, 1000);
        } else {
            setStatus("");
            if (result.errorMessage) {
                setError(result.errorMessage);
            } else {
                setError("Échec de la génération");
            }
        }
        setIsLoading(false);
    };

    return (
        <div className="flex flex-col h-screen">
            <Navbar />
            <Heading
                title={"Video Generator"}
                description={
                    <>
                        Générez des vidéos à partir de texte via vos modèles configurés.
                        {availableModels.length === 0 && <span className="ml-2 font-bold text-red-600">❌ Service indisponible - Aucun modèle actif</span>}
                    </>
                }
                icon={Clapperboard}
                iconColor={"text-orange-500"}
                bgColor={"bg-orange-500/10"}
            />

            <div className="flex flex-col flex-grow p-4 border-0 lg:p-8">
                {availableModels.length > 0 ? (
                    <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4">
                        <FetchVideos refreshKey={refreshKey} />
                    </Card>
                ) : (
                    <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4 flex items-center justify-center">
                        <div className="text-center py-12">
                            <p className="text-gray-500 text-lg font-semibold">🔒 Video Generation Disabled</p>
                            <p className="text-gray-400 text-sm mt-2">No active video models available. This service is currently unavailable.</p>
                            <p className="text-gray-400 text-xs mt-4">Your previously generated videos will reappear when models are enabled.</p>
                        </div>
                    </Card>
                )}

                {status && <p className="text-sm text-center mb-2 text-orange-500 font-bold">{status}</p>}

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
                    <div className="text-center p-4 mb-4 bg-orange-100 border border-orange-400 rounded-lg">
                        <p className="text-orange-800 font-semibold">⚠️ Video Generation Unavailable</p>
                        <p className="text-orange-700 text-sm">No active video models available. This feature is temporarily disabled.</p>
                    </div>
                )}

                <div className="pt-2 mt-2">
                    <Form {...form}>
                        <form
                            onSubmit={form.handleSubmit(handleSubmit)}
                            className={"rounded-lg w-full p-2 m-2 grid grid-cols-12 gap-2 bg-gray-300 dark:bg-gray-300 shadow-md"}
                        >
                            {/* Sélecteur de modèle */}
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
                                                placeholder={"Décrivez votre vidéo..."}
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
                                {isLoading ? "Patientez..." : "Generate"}
                            </Button>
                        </form>
                    </Form>
                </div>
            </div>
        </div>
    );
};

export default withAuth(VideoGeneratorPage);
