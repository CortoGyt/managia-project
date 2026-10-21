"use client";


import { ArrowRight, Files, MessageSquare, Settings, Clapperboard, Camera } from "lucide-react";

import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/utils";
import { useRouter } from "next/navigation";
import Navbar from "@/components/navbar/navbar";
import withAuth from '@/src/hocs/withauth';
import { useUser } from "@/components/user/UserContext";
import { useAvailableModels } from "@/components/providers/AvailableModelsContext";

interface Tool {
    label: string;
    href: string;
    icon: any;
    color: string;
    bgColor: string;
    requiredModelType?: 'text' | 'image' | 'video';
}

const tools: Tool[] = [
    {
        label: "Conversation",
        href: "/conversation",
        requiredModelType: "text",
        icon: MessageSquare,
        color: "text-violet-500",
        bgColor: "bg-violet-500/10",
    },
    {
        label: "Générateur d'Images",
        href: "/imagegenerator",
        requiredModelType: "image",
        icon: Camera,
        color: "text-blue-500",
        bgColor: "bg-blue-500/10",
    },
    {
        label: "Générateur de Vidéos",
        href: "/videogenerator",
        requiredModelType: "video",
        icon: Clapperboard,
        color: "text-orange-500",
        bgColor: "bg-orange-500/10",
    },
    {
        label: "Documentation",
        href: "/documentations",
        icon: Files,
        color: "text-pink-500",
        bgColor: "bg-pink-500/10",
    },
    {
        label: "Paramètres",
        href: "/settings",
        icon: Settings,
        color: "text-red-500",
        bgColor: "bg-red-500/10",
    },
];

const DashboardPage = () => {
    const router = useRouter();

    const { user } = useUser();
    const { availableModels, hasFetched } = useAvailableModels();

    // Même règle que la barre latérale : SuperAdmin et Admin voient tout ; les autres ne voient un
    // générateur que si un modèle de ce type leur est disponible (rien n'est masqué avant le chargement)
    const voitTout = user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin');
    const visibleTools = tools.filter((tool) => {
        if (!tool.requiredModelType || voitTout || !hasFetched) return true;
        return tool.requiredModelType in availableModels;
    });

    return (
        <div className="bg-white dark:bg-[#111827] min-h-screen">
            <Navbar />
            {/* Contenu principal de la page */}
            <div className={"mb-8 space-y-4"}>
                <h2 className={"text-2xl md:text-4xl font-bold text-center"}>Tableau de bord</h2>
                <p className={"text-muted-foreground font-light text-sm md:text-lg text-center"}>Bienvenue sur AI Explorer !</p>
            </div>
            <div className={"px-4 md:px-20 lg:px-32 space-y-4"}>
                {visibleTools.map((tool, index) => (
                    <Card
                        onClick={() => router.push(tool.href)}
                        key={tool.href}
                        className={"p-4 border-black/10 dark:border-white/10 flex items-center hover:shadow-accent-foreground justify-between transition cursor-pointer"}>
                        <div className={"flex items-center gap-x-4"}>
                            <div className={cn("p-2 w-fit rounded-md", tool.bgColor)}>
                                <tool.icon className={cn(tool.color)} />
                            </div>
                            <div>
                                <h3 className={"text-lg font-semibold"}>{tool.label}</h3>
                            </div>
                        </div>
                        <ArrowRight className={"w-5 h-5"} />
                    </Card>
                ))}
            </div>
        </div>
    );
}

export default withAuth(DashboardPage);
