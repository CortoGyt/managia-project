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
        const fetchModels = async () => {
            try {
                const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/image`, {
                    headers: { 
                        'Authorization': `Bearer ${localStorage.getItem('token')}` 
                    }
                });
                if (!response.ok) throw new Error("Erreur lors de la récupération des modèles");
                
                const data = await response.json();
                setAvailableModels(data);
                
                // On sélectionne le premier modèle par défaut s'il y en a
                if (data.length > 0) {
                    setSelectedModel(data[0].model_id);
                }
            } catch (error) {
                console.error("Erreur chargement modèles image:", error);
                setStatus("Impossible de charger les modèles de génération");
            }
        };
        fetchModels();
    }, []);

    const generateImage = async (prompt: string) => {
        try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/image/generate-image/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                // Envoi dynamique du model_id sélectionné
                body: JSON.stringify({ 
                    prompt, 
                    model_id: selectedModel 
                }),
                credentials: "include"
            });

            if (!response.ok) {
                const errorDetail = await response.json();
                console.error("Détails erreur backend:", errorDetail);
                throw new Error("Failed to generate image");
            }

            const data = await response.json();
            return data.image_url;
        } catch (error) {
            console.error("Error generating image:", error);
            return null;
        }
    };

    const handleSubmit = async (values: any) => {
        if (!selectedModel) {
            setStatus("Veuillez sélectionner un modèle");
            return;
        }

        setIsLoading(true);
        setStatus("Génération de l'image en cours...");

        const generatedImageUrl = await generateImage(values.prompt);

        if (generatedImageUrl) {
            setStatus("");
            form.reset({ prompt: "" }); // Vide le champ après succès
            setUserInput("");
            setRefreshKey(prevKey => prevKey + 1); // Déclenche le rafraîchissement de la liste
        } else {
            setStatus("Échec de la génération. Vérifiez vos crédits ou votre configuration.");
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
                        {selectedModel && <span className="ml-2 font-bold text-blue-600">Modèle actif: {selectedModel}</span>}
                    </>
                }
                icon={Camera}
                iconColor={"text-blue-500"}
                bgColor={"bg-blue-500/10"}
            />

            <div className="flex flex-col flex-grow p-4 border-0 lg:p-8 ">
                <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4">
                    <FetchImages refreshKey={refreshKey} />
                </Card>
                
                {status && <p className="text-sm text-center mb-2 font-medium text-blue-500">{status}</p>}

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
                                        <SelectValue placeholder="Choisir un modèle" />
                                    </SelectTrigger>
                                    <SelectContent>
                                        {availableModels.map((m) => (
                                            <SelectItem key={m.model_id} value={m.model_id}>
                                                {m.name} ({m.provider})
                                            </SelectItem>
                                        ))}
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