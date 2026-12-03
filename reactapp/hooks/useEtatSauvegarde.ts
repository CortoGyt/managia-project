"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";

// Réponse de GET /admin/sauvegarde (écrite chaque nuit par mongo-backup.sh)
export interface LigneHistoriqueSauvegarde {
    date: string | null;
    resultat: "reussite" | "echec" | null;
    taille_octets: number | null;
}

export interface EtatSauvegarde {
    surveillee: boolean;
    en_alerte: boolean;
    derniere_reussite: string | null;
    age_heures: number | null;
    dernier_echec: string | null;
    taille_octets: number | null;
    historique: LigneHistoriqueSauvegarde[];
}

/**
 * Lit l'état de la sauvegarde MongoDB. Réservé au SuperAdmin : avec actif = false, rien n'est appelé.
 */
export function useEtatSauvegarde(actif: boolean) {
    const authFetch = useAuthFetch();
    const [etat, setEtat] = useState<EtatSauvegarde | null>(null);
    const [erreur, setErreur] = useState<string | null>(null);

    const recharger = useCallback(async () => {
        if (!actif) return;
        const resultat = await authFetch<EtatSauvegarde>(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/admin/sauvegarde`,
            { method: "GET" }
        );
        if (resultat.success && resultat.data) {
            setEtat(resultat.data);
            setErreur(null);
        } else {
            console.error("Lecture de l'état de la sauvegarde impossible");
            setErreur("Impossible de lire l'état de la sauvegarde.");
        }
    }, [actif, authFetch]);

    useEffect(() => {
        recharger();
    }, [recharger]);

    return { etat, erreur, recharger };
}
