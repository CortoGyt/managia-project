"use client";


import { ArrowRight, Files, MessageSquare, Clapperboard, Camera } from "lucide-react";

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
];

const DESCRIPTION =
    "AI Explorer est une plateforme pédagogique qui met à disposition des modèles d'intelligence artificielle " +
    "(texte, image, vidéo) dans un cadre encadré par les formateurs. " +
    "Le menu à gauche vous permet de naviguer dans l'application.";

// Une phrase par rôle ; tout autre rôle (Formé) reçoit le texte par défaut
const PHRASE_PAR_ROLE: Record<string, string> = {
    SuperAdmin: "Vous gérez l'ensemble de la plateforme : organismes, utilisateurs, modèles et facturation.",
    Admin: "Vous gérez les groupes, les utilisateurs, les sessions et les modèles de votre organisme.",
    Formateur: "Vous créez des sessions pour vos groupes et choisissez les modèles d'IA que vos formés peuvent utiliser.",
};
const PHRASE_FORME =
    "Les outils de génération apparaissent ci-dessous dès qu'une session est en cours pour votre groupe. " +
    "S'ils ne sont pas affichés, aucune session n'est ouverte : rapprochez-vous de votre formateur.";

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

    // Rôle le plus élevé de l'utilisateur ; la phrase n'apparaît qu'une fois l'utilisateur chargé
    const role = ["SuperAdmin", "Admin", "Formateur"].find((r) => user?.roles?.includes(r));
    const phraseRole = role ? PHRASE_PAR_ROLE[role] : PHRASE_FORME;

    return (
        <div className="bg-white dark:bg-[#111827] min-h-screen">
            <Navbar />
            {/* Contenu principal de la page */}
            <div className={"mb-8 space-y-4"}>
                <h2 className={"text-2xl md:text-4xl font-bold text-center"}>Tableau de bord</h2>
                <p className={"text-muted-foreground font-light text-sm md:text-lg text-center"}>Bienvenue sur AI Explorer !</p>
                <div className={"max-w-2xl mx-auto px-4 space-y-2 text-muted-foreground font-light text-sm md:text-base text-center"}>
                    <p>{DESCRIPTION}</p>
                    {user && <p>{phraseRole}</p>}
                </div>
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
