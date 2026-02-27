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
                const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active/video`, {
                    headers: { 
                        'Authorization': `Bearer ${localStorage.getItem('token')}` 
                    }
                });
                const data = await response.json();
                setAvailableModels(data);
                if (data.length > 0) {
                    setSelectedModel(data[0].model_id);
                }
            } catch (error) {
                console.error("Erreur modèles vidéo:", error);
            }
        };
        fetchModels();
    }, []);

    const generateVideo = async (prompt: string) => {
        try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/video/generate-video/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                // On ajoute le model_id ici !
                body: JSON.stringify({ 
                    prompt, 
                    model_id: selectedModel 
                }),
                credentials: "include"
            });

            if (!response.ok) {
                const errorData = await response.json();
                console.error("Erreur 422 détails:", errorData);
                throw new Error("Failed to generate video");
            }

            const data = await response.json();
            return data.video_url || data.image_url; // Adapte selon ce que renvoie ton backend
        } catch (error) {
            console.error("Error generating video:", error);
            setStatus("Erreur lors de la génération");
        }
    };

    const handleSubmit = async (values: any) => {
        if (!selectedModel) return;
        
        setIsLoading(true);
        setStatus("Génération de la vidéo en cours...");

        const result = await generateVideo(values.prompt);

        if (result) {
            setStatus("Vidéo générée avec succès !");
            setRefreshKey(prevKey => prevKey + 1);
            form.reset();
        } else {
            setStatus("Échec de la génération");
        }
        setIsLoading(false);
    };

    return (
        <div className="flex flex-col h-screen">
            <Navbar />
            <Heading
                title={"Video Generator"}
                description={"Générez des vidéos à partir de texte via vos modèles configurés."}
                icon={Clapperboard}
                iconColor={"text-orange-500"}
                bgColor={"bg-orange-500/10"}
            />

            <div className="flex flex-col flex-grow p-4 border-0 lg:p-8">
                <Card className="flex-grow overflow-y-auto dark:border-0 border-white p-2 mb-4">
                    <FetchVideos refreshKey={refreshKey} />
                </Card>
                
                {status && <p className="text-sm text-center mb-2 text-orange-500 font-bold">{status}</p>}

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
                                    disabled={isLoading}
                                >
                                    <SelectTrigger className="bg-white text-black border-0">
                                        <SelectValue placeholder="Choisir un modèle" />
                                    </SelectTrigger>
                                    <SelectContent>
                                        {availableModels.map((m) => (
                                            <SelectItem key={m.model_id} value={m.model_id}>
                                                {m.name}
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