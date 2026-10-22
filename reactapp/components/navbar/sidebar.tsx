"use client";

import Link from "next/link";
import Image from "next/image";
import { Montserrat } from "next/font/google";
import { cn } from "@/lib/utils";
import { Files, LayoutDashboardIcon, MessageSquare, MessageCircle, Clapperboard, Camera, Download, Users, Building2, Users2, Sliders, BarChart3, Calendar, Wallet } from 'lucide-react';
import { usePathname } from "next/navigation";
import { useEffect, useState, type SyntheticEvent } from "react";
import { useUser } from "@/components/user/UserContext";
import { useAvailableModels } from "@/components/providers/AvailableModelsContext";
import PromptDownloadModal from "@/components/prompt/PromptDownloadModal";
import { DESCRIPTIONS_PAGES, TELECHARGER } from "@/lib/descriptionsPages";

const montserrat = Montserrat({ weight: "600", subsets: ["latin"] });

interface Route {
    label: string;
    href: string;
    icon: any;
    color: string;
    allowedRoles?: string[];
    requiredModelType?: 'text' | 'image' | 'video';
}

// Ordre du menu : outils de génération, puis gestion (du quotidien au plus rare), puis suivi, puis aide et compte
const routes: Route[] = [
    {
        label: "Accueil",
        href: "/dashboard",
        icon: LayoutDashboardIcon,
        color: "text-sky-500",
    },
    {
        label: "Conversation",
        href: "/conversation",
        icon: MessageSquare,
        color: "text-violet-500",
        requiredModelType: 'text',
    },
    {
        label: "Générateur d'Images",
        href: "/imagegenerator",
        icon: Camera,
        color: "text-blue-500",
        requiredModelType: 'image',
    },
    {
        label: "Générateur de Vidéos",
        href: "/videogenerator",
        icon: Clapperboard,
        color: "text-orange-500",
        requiredModelType: 'video',
    },
    {
        label: "Gestion des Sessions",
        href: "/sessions",
        icon: Calendar,
        color: "text-amber-500",
        allowedRoles: ["SuperAdmin", "Admin", "Formateur"],
    },
    {
        label: "Gestion des Groupes",
        href: "/groups",
        icon: Users2,
        color: "text-purple-500",
        allowedRoles: ["SuperAdmin", "Admin", "Formateur"],
    },
    {
        label: "Gestion des Utilisateurs",
        href: "/users",
        icon: Users,
        color: "text-cyan-500",
        allowedRoles: ["SuperAdmin", "Admin", "Formateur"],
    },
    {
        label: "Gestion des Organismes",
        href: "/organizations",
        icon: Building2,
        color: "text-emerald-500",
        allowedRoles: ["SuperAdmin"],
    },
    {
        label: "Gestion des Modèles IA",
        href: "/models",
        icon: Sliders,
        color: "text-indigo-500",
        allowedRoles: ["SuperAdmin", "Admin"],
    },
    {
        label: "Consommation & Coûts",
        href: "/usage",
        icon: BarChart3,
        color: "text-teal-500",
    },
    {
        label: "Budgets et tarifs",
        href: "/budgets",
        icon: Wallet,
        color: "text-lime-500",
        allowedRoles: ["SuperAdmin", "Admin"],
    },
    {
        label: "Documentation",
        href: "/documentations",
        icon: Files,
        color: "text-pink-500",
    },
    {
        label: "Commentaires",
        href: "/support",
        icon: MessageCircle,
        color: "text-rose-500",
        allowedRoles: ["Admin", "Formateur", "Formé", "SuperAdmin"],
    },
];

const Sidebar = () => {
    const pathname = usePathname();
    const [mounted, setMounted] = useState(false);
    const { user } = useUser();
    const { availableModels, hasFetched } = useAvailableModels();
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [aide, setAide] = useState<{ texte: string; top: number; left: number } | null>(null);

    const handleDownloadClick = () => setIsModalOpen(true);
    const handleCloseModal = () => setIsModalOpen(false);

    useEffect(() => {
        setMounted(true);
    }, []);

    if (!mounted) return null;

    // Affiche la bulle d'aide à droite du « ? » (position fixe : la liste du menu défile et masquerait la bulle)
    const afficherAide = (e: SyntheticEvent<HTMLElement>, texte: string) => {
        const r = e.currentTarget.getBoundingClientRect();
        setAide({ texte, top: r.top + r.height / 2, left: Math.min(r.right + 12, window.innerWidth - 272) });
    };

    // « ? » d'une entrée du menu ; un clic dessus n'ouvre ni la page ni la fenêtre de l'entrée
    const pointAide = (cle: string, classeCouleur: string) => (
        <span
            onMouseEnter={(e) => afficherAide(e, DESCRIPTIONS_PAGES[cle])}
            onMouseLeave={() => setAide(null)}
            onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                afficherAide(e, DESCRIPTIONS_PAGES[cle]);
            }}
            className={cn("ml-auto flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-current text-[10px] font-semibold opacity-70 hover:opacity-100", classeCouleur)}
        >
            ?
        </span>
    );

    // Filtre les routes selon le rôle de l'utilisateur
    const visibleRoutes = routes.filter(route => {
        // Vérification selon le rôle
        if (route.allowedRoles) {
            return user?.roles?.some(role =>
                route.allowedRoles!.includes(role)
            );
        }

        // Vérification selon le type de modèle (nouvelle logique)
        // Ne masque que si la récupération a réussi ET que le type est confirmé indisponible
        if (route.requiredModelType) {
            // Le SuperAdmin voit toujours ces liens, sans contrôle du type de modèle
            if (user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin')) {
                return true;
            }
            // Si la récupération n'a pas encore réussi (chargement ou erreur), affiche la route
            if (!hasFetched) {
                return true;
            }
            // Après une récupération réussie, n'affiche que si ce type de modèle est disponible
            const isAvailable = route.requiredModelType in availableModels;
            return isAvailable;
        }

        return true;
    });

    return (
        <div className="space-y-4 py-4 flex flex-col h-full" style={{ backgroundColor: 'var(--sidebar-background)', color: 'var(--foreground)' }}>
            <div className="sidebar__header flex flex-col h-full">
                <Link href="/dashboard" className="flex items-center justify-center mb-14">
                    <div className="relative p-2">
                        <div className="block dark:hidden">
                            <Image
                                alt="Logo (thème clair)"
                                src="/aiexplorerwhite.png"
                                width={250}
                                height={50}
                                layout="fixed"
                            />
                        </div>
                        <div className="hidden dark:block">
                            <Image
                                alt="Logo (thème sombre)"
                                src="/aiexplorerblack.png"
                                width={250}
                                height={50}
                                layout="fixed"
                            />
                        </div>
                    </div>
                </Link>
                <div className="space-y-1 flex-1 overflow-y-auto min-h-0">
                    {visibleRoutes.map((route) => (
                        <Link
                        href={route.href}
                        key={route.href}
                        className={cn(
                            "group flex items-center p-3 w-full hover:text-black font-medium cursor-pointer hover:bg-gray-200 dark:hover:bg-gray-200 transition",
                            pathname === route.href ? "bg-white dark:bg-[#111827] dark:border-xl-white" : ""
                        )}
                    >
                        <route.icon className={cn("w-5 h-5 mr-2", route.color)} />
                        <span className={pathname === route.href ? "text-black  dark:text-white" : "text-white dark:text-black"}>{route.label}</span>
                        {pointAide(route.href, pathname === route.href ? "text-black dark:text-white" : "text-white dark:text-black")}
                    </Link>
                    ))}
                    <button
                        onClick={handleDownloadClick}
                        className={cn(
                            "group flex items-center p-3 w-full hover:text-black font-medium cursor-pointer hover:bg-gray-200 dark:hover:bg-gray-200 transition"
                        )}
                    >
                        <Download className="w-5 h-5 mr-2 text-green-500" />
                        <span className="text-white dark:text-black">Télécharger mes requêtes</span>
                        {pointAide(TELECHARGER, "text-white dark:text-black")}
                    </button>
                </div>
            </div>
            {aide && (
                <div
                    role="tooltip"
                    style={{ top: aide.top, left: aide.left }}
                    className="fixed z-[60] w-64 -translate-y-1/2 rounded-md border border-black/10 dark:border-white/10 bg-white dark:bg-[#1f2937] p-3 text-sm font-light text-muted-foreground shadow-lg pointer-events-none"
                >
                    {aide.texte}
                </div>
            )}
            <PromptDownloadModal isOpen={isModalOpen} onRequestClose={handleCloseModal} onDownloadOnly={handleCloseModal} />
        </div>
    );
};

export default Sidebar;
