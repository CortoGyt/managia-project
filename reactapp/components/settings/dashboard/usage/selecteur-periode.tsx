"use client";

import { useMemo } from "react";
import {
Select,
SelectContent,
SelectItem,
SelectTrigger,
SelectValue,
} from "@/components/ui/select";

interface Props {
    mois: string;
    onChange: (mois: string) => void;
}

/** Liste des 12 derniers mois, plus « Tout l'historique » ('' côté état). */
export function SelecteurPeriode({ mois, onChange }: Props) {
    const moisProposes = useMemo(() => {
        const maintenant = new Date();
        return Array.from({ length: 12 }, (_, i) => {
            const d = new Date(Date.UTC(maintenant.getUTCFullYear(), maintenant.getUTCMonth() - i, 1));
            return {
                valeur: d.toISOString().slice(0, 7),
                libelle: d.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' }),
            };
        });
    }, []);

    return (
        <div>
            <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                📅 Période
            </label>
            <Select value={mois || "_tout"} onValueChange={(v) => onChange(v === "_tout" ? "" : v)}>
                <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                    <SelectValue />
                </SelectTrigger>
                <SelectContent>
                    <SelectItem value="_tout">Tout l&apos;historique</SelectItem>
                    {moisProposes.map((m) => (
                        <SelectItem key={m.valeur} value={m.valeur}>{m.libelle}</SelectItem>
                    ))}
                </SelectContent>
            </Select>
        </div>
    );
}
