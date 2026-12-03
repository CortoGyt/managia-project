"use client";

import Link from "next/link";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useUser } from "@/components/user/UserContext";
import { useEtatSauvegarde } from "@/hooks/useEtatSauvegarde";

// Cloche de la barre du haut, SuperAdmin seulement : pastille rouge quand la sauvegarde MongoDB est en retard.
export const ClocheSauvegarde = () => {
    const { user } = useUser();
    const estSuperAdmin = user?.roles?.includes("SuperAdmin") ?? false;
    const { etat } = useEtatSauvegarde(estSuperAdmin);

    if (!estSuperAdmin) return null;

    const enAlerte = etat?.en_alerte ?? false;
    const libelle = enAlerte ? "Sauvegarde de la base en retard" : "Sauvegardes de la base";

    return (
        <Link href="/sauvegardes" title={libelle}>
            <Button variant="outline" size="icon" className="relative">
                <Bell className="h-[1.2rem] w-[1.2rem]" />
                {enAlerte && (
                    <span className="absolute -top-1 -right-1 h-3 w-3 rounded-full bg-red-500 ring-2 ring-white dark:ring-[#111827]" />
                )}
                <span className="sr-only">{libelle}</span>
            </Button>
        </Link>
    );
};
