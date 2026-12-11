"use client";

import { MessageSquare, Users, Building2, Users2, BarChart3 } from "lucide-react";
import {
Select,
SelectContent,
SelectItem,
SelectTrigger,
SelectValue,
} from "@/components/ui/select";
import { SelecteurPeriode } from "./selecteur-periode";
import type { FilterState, OptionFiltre, ReponseOptions } from "./types";

// Libellé, icône et couleurs du niveau d'accès renvoyé par le serveur
function obtenirInfosNiveauAcces(level?: string) {
    switch (level) {
        case 'all_users':
            return { label: 'Tous les utilisateurs', icon: Users, color: 'text-red-600', bg: 'bg-red-50 dark:bg-red-900/20', desc: "Affichage de toute la consommation du système" };
        case 'organization':
            return { label: 'Organisme', icon: Building2, color: 'text-blue-600', bg: 'bg-blue-50 dark:bg-blue-900/20', desc: "Affichage de la consommation de l'organisme" };
        case 'group':
            return { label: 'Groupe', icon: Users2, color: 'text-purple-600', bg: 'bg-purple-50 dark:bg-purple-900/20', desc: 'Affichage de la consommation du groupe' };
        case 'personal':
            return { label: 'Personnel', icon: MessageSquare, color: 'text-green-600', bg: 'bg-green-50 dark:bg-green-900/20', desc: 'Consommation personnelle uniquement' };
        default:
            return { label: 'Inconnu', icon: BarChart3, color: 'text-gray-600', bg: 'bg-gray-50', desc: 'Données de consommation' };
    }
}

interface Props {
    niveauAcces?: string;
    isSuperAdmin: boolean;
    isAdmin: boolean;
    isFormateur: boolean;
    isFormed: boolean;
    filterOptions: ReponseOptions | null;
    filterState: FilterState;
    setFilterState: (filtres: FilterState) => void;
    organizations: OptionFiltre[];
    groupsFiltered: OptionFiltre[];
    usersFiltered: OptionFiltre[];
    mois: string;
    setMois: (mois: string) => void;
}

/** Niveau d'accès, filtres en cascade selon le rôle et choix de la période. */
export function FiltresConsommation({
    niveauAcces,
    isSuperAdmin,
    isAdmin,
    isFormateur,
    isFormed,
    filterOptions,
    filterState,
    setFilterState,
    organizations,
    groupsFiltered,
    usersFiltered,
    mois,
    setMois,
}: Props) {
    const accessInfo = obtenirInfosNiveauAcces(niveauAcces);
    const AccessIcon = accessInfo.icon;

    return (
        <div className={`p-4 rounded-lg border-2 border-dashed ${accessInfo.bg}`}>
            <div className="flex flex-col gap-4">
                <div className="flex items-center gap-3">
                    <AccessIcon className={`w-5 h-5 ${accessInfo.color}`} />
                    <div>
                        <span className={`font-bold text-sm ${accessInfo.color}`}>Accès : {accessInfo.label}</span>
                        <p className="text-xs text-muted-foreground">{accessInfo.desc}</p>
                    </div>
                </div>

                {/* FILTRES EN CASCADE : SuperAdmin Organisme → Groupe → Utilisateur ; Admin et Formateur Groupe → Utilisateur */}
                {(isSuperAdmin || isAdmin || isFormateur) && filterOptions?.available_filters && (
                    <div className="space-y-3 pt-3 border-t">
                        <div className={`grid grid-cols-1 gap-3 ${isSuperAdmin ? "sm:grid-cols-4" : "sm:grid-cols-3"}`}>
                            {/* Sélecteur d'organisme (SuperAdmin uniquement) */}
                            {isSuperAdmin && (
                                <div>
                                    <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                        🏢 Organisme
                                    </label>
                                    <Select
                                        value={filterState.organization || "_all"}
                                        onValueChange={(v) => setFilterState({
                                            organization: v === "_all" ? undefined : v,
                                            group: undefined,
                                            user: undefined
                                        })}
                                    >
                                        <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                                            <SelectValue placeholder="Sélectionner un organisme..." />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="_all">Tous les organismes</SelectItem>
                                            {organizations.map((org) => (
                                                <SelectItem key={org.id} value={org.id}>
                                                    {org.name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>
                            )}

                            {/* Sélecteur de groupe */}
                            <div>
                                <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                    {isSuperAdmin || isAdmin ? "👥 Groupe" : "👥 Mon groupe"}
                                </label>
                                <Select
                                    value={filterState.group || "_all"}
                                    onValueChange={(v) => setFilterState({
                                        ...filterState,
                                        group: v === "_all" ? undefined : v,
                                        user: undefined
                                    })}
                                    disabled={groupsFiltered.length === 0}
                                >
                                    <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                                        <SelectValue placeholder="Sélectionner un groupe..." />
                                    </SelectTrigger>
                                    <SelectContent>
                                        <SelectItem value="_all">Tous les groupes</SelectItem>
                                        {groupsFiltered.map((group) => (
                                            <SelectItem key={group.id} value={group.id}>
                                                {group.name}
                                            </SelectItem>
                                        ))}
                                    </SelectContent>
                                </Select>
                            </div>

                            {/* Sélecteur d'utilisateur */}
                            <div>
                                <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                    👤 Utilisateur
                                </label>
                                <Select
                                    value={filterState.user || "_all"}
                                    onValueChange={(v) => setFilterState({
                                        ...filterState,
                                        user: v === "_all" ? undefined : v
                                    })}
                                    disabled={usersFiltered.length === 0}
                                >
                                    <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                                        <SelectValue placeholder="Sélectionner un utilisateur..." />
                                    </SelectTrigger>
                                    <SelectContent>
                                        <SelectItem value="_all">Tous les utilisateurs</SelectItem>
                                        {usersFiltered.map((u) => (
                                            <SelectItem key={u.id} value={u.id}>
                                                {u.name}
                                            </SelectItem>
                                        ))}
                                    </SelectContent>
                                </Select>
                            </div>

                            <SelecteurPeriode mois={mois} onChange={setMois} />
                        </div>

                        {/* Bouton de réinitialisation */}
                        {(filterState.organization || filterState.group || filterState.user) && (
                            <button
                                onClick={() => setFilterState({})}
                                className="mt-2 px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground rounded border border-gray-300 dark:border-gray-600 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                            >
                                Réinitialiser les filtres
                            </button>
                        )}
                    </div>
                )}

                {isFormed && (
                    <div className="pt-3 border-t grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
                        <div className="p-3 bg-green-50 dark:bg-green-900/10 rounded border border-green-200 dark:border-green-800/30">
                            <p className="text-xs text-green-900 dark:text-green-100">
                                <span className="font-semibold">👤 Votre consommation :</span> Affichage de votre consommation personnelle uniquement
                            </p>
                        </div>
                        <SelecteurPeriode mois={mois} onChange={setMois} />
                    </div>
                )}
            </div>
        </div>
    );
}
