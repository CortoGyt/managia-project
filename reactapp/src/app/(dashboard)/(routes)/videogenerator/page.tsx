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

    // Extrait des valeurs primitives pour éviter des rendus inutiles.
    // organism_id et isSuperAdmin sont désormais des primitives stables plutôt que des expressions.
    const orgId = currentUser?.organism_id;
    const isSuperAdmin = currentUser?.roles?.includes('SuperAdmin') ?? false;

    // Appelle le hook une seule fois au niveau du composant : passe undefined pour le SuperAdmin afin d'ignorer la récupération des préférences
    const { allowedModels } = useOrgPreferences(!isSuperAdmin ? orgId : undefined);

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
                // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
                const result = await authFetch<any[]>(
                    `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/video`,
                    { method: 'GET' }
                );
                if (result.success && result.data) {
                    let models = result.data;

                    // Le SuperAdmin voit TOUS les modèles, les autres ne voient que ceux autorisés pour leur organisme
                    if (!isSuperAdmin && orgId && allowedModels.length > 0) {
                        models = models.filter((m: any) =>
                            allowedModels.includes(m.model_id)
                        );
                    }

                    setAvailableModels(models);
                    if (models.length > 0) {
                        setSelectedModel(models[0].model_id);
                    }
                } else {
                    throw new Error('Échec du chargement des modèles IA');
                }
            } catch (error) {
            }
        };
        fetchModels();
    }, [authFetch, orgId, isSuperAdmin, allowedModels]);

    const generateVideo = async (prompt: string) => {
        try {
            // Envoie org_id dans l'en-tête X-Organism-ID pour la validation côté backend
            const headers: Record<string, string> = {
                'Content-Type': 'application/json'
            };
            if (currentUser?.organism_id) {
                headers['X-Organism-ID'] = currentUser.organism_id;
            }

            // ✅ Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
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
                throw new Error(result.error || "Échec de la génération de la vidéo");
            }

            const data = result.data;
            return { videoUrl: data.video_url || data.public_id, headers: result.headers };
        } catch (error) {
            const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue lors de la génération de la vidéo.';
            console.error("Erreur de génération de la vidéo :", error);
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

            // NOTE : l'avertissement de budget reflète l'état du budget AU MOMENT DE L'ENVOI, et non le
            // coût final de cette vidéo (qui n'est connu que plus tard, via une interrogation en arrière-plan).
            // La génération vidéo étant asynchrone et interrogée régulièrement, la réponse initiale contient l'usage du budget avant la requête.
            // Si un utilisateur envoie plusieurs vidéos à la suite avant qu'aucune ne soit terminée, chacune
            // affichera le même état d'avertissement d'avant la requête (sans tenir compte des vidéos en attente).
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
                title={"Générateur de Vidéos"}
                description={
                    <>
                        Générez des vidéos à partir de texte via vos modèles IA configurés.
                        {availableModels.length === 0 && <span className="ml-2 font-bold text-red-600">❌ Service indisponible - Aucun modèle IA actif</span>}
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
                            <p className="text-gray-500 text-lg font-semibold">🔒 Génération de vidéos désactivée</p>
                            <p className="text-gray-400 text-sm mt-2">Aucun modèle IA de vidéo actif n&apos;est disponible. Ce service est actuellement indisponible.</p>
                            <p className="text-gray-400 text-xs mt-4">Vos vidéos générées précédemment réapparaîtront lorsque les modèles IA seront réactivés.</p>
                        </div>
                    </Card>
                )}

                {status && <p className="text-sm text-center mb-2 text-orange-500 font-bold">{status}</p>}

                {/* AFFICHAGE DE L'ERREUR */}
                {error && (
                    <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
                        <p className="text-sm font-medium">{error}</p>
                    </div>
                )}

                {/* AFFICHAGE DE L'AVERTISSEMENT DE BUDGET */}
                {budgetWarning && (
                    <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 px-4 py-3 rounded mb-4">
                        <p className="text-sm font-medium">{budgetWarning}</p>
                    </div>
                )}

                {availableModels.length === 0 && (
                    <div className="text-center p-4 mb-4 bg-orange-100 border border-orange-400 rounded-lg">
                        <p className="text-orange-800 font-semibold">⚠️ Génération de vidéos indisponible</p>
                        <p className="text-orange-700 text-sm">Aucun modèle IA de vidéo actif n&apos;est disponible. Cette fonctionnalité est temporairement désactivée.</p>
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
                                        <SelectValue placeholder={availableModels.length === 0 ? "❌ Aucun modèle IA disponible" : "Choisir un modèle IA"} />
                                    </SelectTrigger>
                                    <SelectContent>
                                        {availableModels.length === 0 ? (
                                            <div className="p-2 text-gray-500 text-center">Aucun modèle IA actif</div>
                                        ) : (
                                            availableModels.map((m) => (
                                                <SelectItem key={m.model_id} value={m.model_id}>
                                                    {m.name}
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
                                {isLoading ? "Patientez..." : "Générer"}
                            </Button>
                        </form>
                    </Form>
                </div>
            </div>
        </div>
    );
};

export default withAuth(VideoGeneratorPage);
