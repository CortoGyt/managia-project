"use client";


import { useState } from "react";
import { ArrowRight, Files, MessageSquare, Clapperboard, Camera, Calendar, Users2, Users, Building2, Sliders, BarChart3, Wallet, MessageCircle, Download } from "lucide-react";

import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/utils";
import { useRouter } from "next/navigation";
import Navbar from "@/components/navbar/navbar";
import withAuth from '@/src/hocs/withauth';
import { useUser } from "@/components/user/UserContext";
import { useAvailableModels } from "@/components/providers/AvailableModelsContext";
import PromptDownloadModal from "@/components/prompt/PromptDownloadModal";
import { DESCRIPTIONS_PAGES, TELECHARGER } from "@/lib/descriptionsPages";
import { peutAcceder } from "@/lib/roles";

interface Tool {
    label: string;
    href: string;
    icon: any;
    color: string;
    bgColor: string;
    requiredModelType?: 'text' | 'image' | 'video';
}

// Toutes les pages proposables, dans l'ordre du menu latéral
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
        label: "Gestion des Sessions",
        href: "/sessions",
        icon: Calendar,
        color: "text-amber-500",
        bgColor: "bg-amber-500/10",
    },
    {
        label: "Gestion des Groupes",
        href: "/groups",
        icon: Users2,
        color: "text-purple-500",
        bgColor: "bg-purple-500/10",
    },
    {
        label: "Gestion des Utilisateurs",
        href: "/users",
        icon: Users,
        color: "text-cyan-500",
        bgColor: "bg-cyan-500/10",
    },
    {
        label: "Gestion des Organismes",
        href: "/organizations",
        icon: Building2,
        color: "text-emerald-500",
        bgColor: "bg-emerald-500/10",
    },
    {
        label: "Gestion des Modèles IA",
        href: "/models",
        icon: Sliders,
        color: "text-indigo-500",
        bgColor: "bg-indigo-500/10",
    },
    {
        label: "Consommation & Coûts",
        href: "/usage",
        icon: BarChart3,
        color: "text-teal-500",
        bgColor: "bg-teal-500/10",
    },
    {
        label: "Budgets et tarifs",
        href: "/budgets",
        icon: Wallet,
        color: "text-lime-500",
        bgColor: "bg-lime-500/10",
    },
    {
        label: "Documentation",
        href: "/documentations",
        icon: Files,
        color: "text-pink-500",
        bgColor: "bg-pink-500/10",
    },
    {
        label: "Commentaires",
        href: "/support",
        icon: MessageCircle,
        color: "text-rose-500",
        bgColor: "bg-rose-500/10",
    },
    {
        label: "Télécharger mes requêtes",
        href: TELECHARGER,
        icon: Download,
        color: "text-green-500",
        bgColor: "bg-green-500/10",
    },
];

// Pages proposées sous le texte, par rôle (rôle le plus élevé de l'utilisateur) ;
// une page non autorisée à ce rôle (voir ROLES_PAR_PAGE) n'est jamais affichée
const RACCOURCIS_PAR_ROLE: Record<string, string[]> = {
    SuperAdmin: ["/organizations", "/users", "/models", "/usage", "/budgets"],
    Admin: ["/sessions", "/groups", "/users", "/models", "/usage"],
    Formateur: ["/sessions", "/groups", "/users", "/conversation", "/usage"],
    "Formé": ["/conversation", "/imagegenerator", "/videogenerator", "/usage", "/documentations", "/support", TELECHARGER],
};

const DESCRIPTION =
    "AI Explorer est une plateforme pédagogique qui met à disposition des modèles d'intelligence artificielle " +
    "(texte, image, vidéo) dans un cadre encadré par les formateurs. " +
    "Les modèles disponibles dépendent des sessions ouvertes pour chaque groupe. " +
    "Le menu à gauche donne accès à toutes vos pages ; les raccourcis ci-dessous sont ceux que vous utiliserez le plus. " +
    "Le « ? » placé à côté de chaque page, dans le menu comme sur les raccourcis, affiche une courte explication.";

// Une phrase par rôle ; tout autre rôle (Formé) reçoit la phrase ci-dessous
const PHRASE_PAR_ROLE: Record<string, string> = {
    SuperAdmin: "Vous gérez l'ensemble de la plateforme : organismes, utilisateurs, modèles, budgets et facturation.",
    Admin: "Vous gérez votre organisme : ses groupes, ses utilisateurs, ses sessions et les modèles d'IA qu'il peut utiliser.",
    Formateur: "Vous créez des sessions pour vos groupes et choisissez les modèles d'IA que vos formés peuvent utiliser.",
};
const PHRASE_FORME =
    "Vous utilisez les modèles d'IA ouverts par votre formateur pendant les sessions de votre groupe.";
const PHRASE_FORME_AVEC_OUTILS = " Vos outils sont disponibles ci-dessous.";
const PHRASE_FORME_SANS_OUTILS =
    " Aucune session n'est en cours pour votre groupe : les outils de génération apparaîtront dès qu'elle sera ouverte. " +
    "Rapprochez-vous de votre formateur.";

const DashboardPage = () => {
    const router = useRouter();
    const [modalOuvert, setModalOuvert] = useState(false);

    const { user } = useUser();
    const { availableModels, hasFetched } = useAvailableModels();

    // Rôle le plus élevé de l'utilisateur ; le rôle, la phrase et les raccourcis n'apparaissent qu'une fois l'utilisateur chargé
    const role = ["SuperAdmin", "Admin", "Formateur"].find((r) => user?.roles?.includes(r));
    const raccourcis = user ? RACCOURCIS_PAR_ROLE[role ?? "Formé"] : [];

    // Même règle que la barre latérale pour les générateurs : SuperAdmin et Admin voient tout ; les autres
    // ne voient un générateur que si un modèle de ce type leur est disponible (rien n'est masqué avant le chargement)
    const voitTout = user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin');
    const visibleTools = tools.filter((tool) => {
        if (!raccourcis.includes(tool.href)) return false;
        if (!peutAcceder(user?.roles, tool.href)) return false;
        if (!tool.requiredModelType || voitTout || !hasFetched) return true;
        return tool.requiredModelType in availableModels;
    });

    // Le Formé est informé de la présence des générateurs une fois les modèles chargés
    const generateurVisible = visibleTools.some((tool) => tool.requiredModelType);
    const phraseForme = PHRASE_FORME +
        (hasFetched ? (generateurVisible ? PHRASE_FORME_AVEC_OUTILS : PHRASE_FORME_SANS_OUTILS) : "");
    const phraseRole = role ? PHRASE_PAR_ROLE[role] : phraseForme;

    return (
        <div className="bg-white dark:bg-[#111827] min-h-screen">
            <Navbar />
            {/* Contenu principal de la page */}
            <div className={"mb-8 space-y-4"}>
                <h2 className={"text-2xl md:text-4xl font-bold text-center"}>Tableau de bord</h2>
                <p className={"text-muted-foreground font-light text-sm md:text-lg text-center"}>Bienvenue sur AI Explorer !</p>
                <div className={"max-w-2xl mx-auto px-4 text-muted-foreground font-light text-sm md:text-base text-center"}>
                    <p>{DESCRIPTION}</p>
                </div>
                {user && (
                    <>
                        <div className={"flex justify-center px-4"}>
                            <p className={"rounded-full border border-black/10 dark:border-white/10 px-4 py-1 text-sm text-center"}>
                                Connecté en tant que <span className={"font-semibold"}>{role ?? "Formé"}</span>
                                {user.organism_name && <> · {user.organism_name}</>}
                            </p>
                        </div>
                        <div className={"max-w-2xl mx-auto px-4 text-muted-foreground font-light text-sm md:text-base text-center"}>
                            <p>{phraseRole}</p>
                        </div>
                    </>
                )}
            </div>
            <div className={"px-4 md:px-20 lg:px-32 space-y-4"}>
                {visibleTools.map((tool) => (
                    <Card
                        onClick={() => tool.href === TELECHARGER ? setModalOuvert(true) : router.push(tool.href)}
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
                        <div className={"flex items-center gap-x-3"}>
                            {/* Aide : s'affiche au survol ou au focus du « ? », sans déclencher l'ouverture de la carte */}
                            <span className={"relative group"}>
                                <button
                                    type="button"
                                    aria-label={`Aide : ${tool.label}`}
                                    onClick={(e) => e.stopPropagation()}
                                    className={"flex h-5 w-5 items-center justify-center rounded-full border border-current text-xs font-semibold text-muted-foreground hover:text-foreground"}>
                                    ?
                                </button>
                                <span
                                    role="tooltip"
                                    className={"hidden group-hover:block group-focus-within:block absolute right-0 top-full mt-2 z-10 w-64 rounded-md border border-black/10 dark:border-white/10 bg-white dark:bg-[#1f2937] p-3 text-left text-sm font-light text-muted-foreground shadow-lg"}>
                                    {DESCRIPTIONS_PAGES[tool.href]}
                                </span>
                            </span>
                            <ArrowRight className={"w-5 h-5"} />
                        </div>
                    </Card>
                ))}
            </div>
            <PromptDownloadModal isOpen={modalOuvert} onRequestClose={() => setModalOuvert(false)} onDownloadOnly={() => setModalOuvert(false)} />
        </div>
    );
}

export default withAuth(DashboardPage);
