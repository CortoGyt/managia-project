import { useEffect, useMemo, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import type { FilterState, ReponseOptions, ReponseUsage } from "./types";

/**
 * Adresse de la demande de consommation : le filtre le plus précis l'emporte
 * (utilisateur, puis groupe, puis organisme), et le mois s'ajoute s'il est choisi.
 */
export function construireUrlUsage(base: string, filtres: FilterState, mois: string): string {
    let url = `${base}/usage/hierarchy`;
    if (filtres.user) {
        url += `?filter_type=user&filter_id=${encodeURIComponent(filtres.user)}`;
    } else if (filtres.group) {
        url += `?filter_type=group&filter_id=${encodeURIComponent(filtres.group)}`;
    } else if (filtres.organization) {
        url += `?filter_type=organization&filter_id=${encodeURIComponent(filtres.organization)}`;
    }
    if (mois) {
        url += (url.includes("?") ? "&" : "?") + `mois=${mois}`;
    }
    return url;
}

/**
 * Chargement de la consommation et des filtres en cascade.
 *
 * Les options de filtre sont chargées une fois ; la consommation est rechargée
 * à chaque changement de filtre ou de mois (mois en cours par défaut, '' = tout l'historique).
 */
export function useConsommation() {
    const authFetch = useAuthFetch();

    const [usageData, setUsageData] = useState<ReponseUsage | null>(null);
    const [filterOptions, setFilterOptions] = useState<ReponseOptions | null>(null);
    const [loading, setLoading] = useState(true);
    const [erreurOptions, setErreurOptions] = useState(false);
    const [erreurUsage, setErreurUsage] = useState(false);
    const [filterState, setFilterState] = useState<FilterState>({});
    const [mois, setMois] = useState(() => new Date().toISOString().slice(0, 7));

    // Options de filtre disponibles pour l'utilisateur connecté
    useEffect(() => {
        const recupererOptions = async () => {
            try {
                const result = await authFetch<ReponseOptions>(
                    `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-options`,
                    { method: 'GET' }
                );
                if (!result.success || !result.data) {
                    throw new Error(result.error);
                }
                setFilterOptions(result.data);
            } catch {
                setErreurOptions(true);
            }
        };
        recupererOptions();
    }, [authFetch]);

    // Consommation selon les filtres et le mois
    useEffect(() => {
        const recupererUsage = async () => {
            try {
                setLoading(true);
                setErreurUsage(false);
                const url = construireUrlUsage(`${process.env.NEXT_PUBLIC_API_BASE_URL}`, filterState, mois);
                const result = await authFetch<ReponseUsage>(url, { method: 'GET' });
                if (!result.success || !result.data) {
                    throw new Error(result.error);
                }
                setUsageData(result.data);
            } catch {
                setUsageData(null);
                setErreurUsage(true);
            } finally {
                setLoading(false);
            }
        };
        recupererUsage();
    }, [authFetch, filterState, mois]);

    // Organismes proposés (SuperAdmin)
    const organizations = useMemo(() =>
        filterOptions?.available_filters?.filter((f) => f.type === "organization") || [],
        [filterOptions]
    );

    // Groupes, limités à l'organisme choisi
    const groupsFiltered = useMemo(() => {
        if (!filterOptions?.available_filters) return [];
        let groups = filterOptions.available_filters.filter((f) => f.type === "group");
        if (filterState.organization) {
            groups = groups.filter((g) => g.organism_id === filterState.organization);
        }
        return groups;
    }, [filterOptions, filterState.organization]);

    // Utilisateurs, limités à l'organisme puis au groupe choisis
    const usersFiltered = useMemo(() => {
        if (!filterOptions?.available_filters) return [];
        let users = filterOptions.available_filters.filter((f) => f.type === "user");
        if (filterState.organization) {
            users = users.filter((u) => u.organism_id === filterState.organization);
        }
        if (filterState.group) {
            users = users.filter((u) => (u.group_ids || []).includes(filterState.group as string));
        }
        return users;
    }, [filterOptions, filterState.organization, filterState.group]);

    return {
        usageData,
        filterOptions,
        loading,
        erreurOptions,
        erreurUsage,
        filterState,
        setFilterState,
        mois,
        setMois,
        organizations,
        groupsFiltered,
        usersFiltered,
        // Résumé par modèle calculé par le serveur sur toute la période (déjà trié par coût décroissant)
        modelSummary: usageData?.resume_par_modele ?? [],
    };
}
