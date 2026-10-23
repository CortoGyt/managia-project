"use client";

import React, { useEffect, useState, useMemo } from "react";
import { Zap, Coins, LayoutList, History, BarChart3, MessageSquare, Users, Building2, Users2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { libelleTypeModele } from "@/lib/modeles";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/components/ui/table";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";

interface FilterState {
    organization?: string;
    group?: string;
    user?: string;
}

const UsageContent: React.FC = () => {
    const [usageData, setUsageData] = useState<any>(null);
    const [filterOptions, setFilterOptions] = useState<any>(null);
    const [loading, setLoading] = useState(true);
    const [filterState, setFilterState] = useState<FilterState>({});
    // Période affichée : mois en cours par défaut ('' = tout l'historique)
    const [mois, setMois] = useState(() => new Date().toISOString().slice(0, 7));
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

    // Liste de la période, placée à la suite des filtres de chaque rôle
    const selecteurPeriode = (
        <div>
            <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                📅 Période
            </label>
            <Select value={mois || "_tout"} onValueChange={(v) => setMois(v === "_tout" ? "" : v)}>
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
    const authFetch = useAuthFetch();
    const { user } = useUser();

    // Utilitaire : rôle de l'utilisateur courant
    const userRole = user?.roles?.[0] || 'Formé';
    const isSuperAdmin = user?.roles?.includes('SuperAdmin');
    const isAdmin = user?.roles?.includes('Admin');
    const isFormateur = user?.roles?.includes('Formateur') || user?.roles?.includes('Formateur-int') || user?.roles?.includes('Formateur-ext');
    const isFormed = user?.roles?.includes('Formé');

    // Récupère les options de filtre disponibles
    useEffect(() => {
        const fetchOptions = async () => {
            try {
                const result = await authFetch<any>(
                    `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-options`,
                    { method: 'GET' }
                );
                if (result && result.data) {
                    setFilterOptions(result.data);
                }
            } catch (error) {

            }
        };
        fetchOptions();
    }, [authFetch]);

    // Récupère les données de consommation
    useEffect(() => {
        const fetchUsage = async () => {
            try {
                setLoading(true);

                let url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy`;

                // Construit le filtre à partir de l'état en cascade
                if (filterState.user) {
                    url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-filtered?filter_type=user&filter_id=${encodeURIComponent(filterState.user)}`;
                } else if (filterState.group) {
                    url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-filtered?filter_type=group&filter_id=${encodeURIComponent(filterState.group)}`;
                } else if (filterState.organization) {
                    url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-filtered?filter_type=organization&filter_id=${encodeURIComponent(filterState.organization)}`;
                }

                if (mois) {
                    url += (url.includes('?') ? '&' : '?') + `mois=${mois}`;
                }

                const result = await authFetch<any>(url, { method: 'GET' });
                if (result && result.data) {
                    setUsageData(result.data);
                }
            } catch (error) {

            } finally {
                setLoading(false);
            }
        };
        fetchUsage();
    }, [authFetch, filterState, mois]);

    // Utilitaire : organismes filtrés (pour le SuperAdmin)
    const organizations = useMemo(() =>
        filterOptions?.available_filters?.filter((f: any) => f.type === "organization") || [],
        [filterOptions]
    );

    // Utilitaire : groupes filtrés selon l'organisme sélectionné
    const groupsFiltered = useMemo(() => {
        if (!filterOptions?.available_filters) return [];
        let groups = filterOptions.available_filters.filter((f: any) => f.type === "group");

        // Si un organisme est sélectionné, filtre selon cet organisme
        if (filterState.organization) {
            groups = groups.filter((g: any) => g.organism_id === filterState.organization);
        }
        return groups;
    }, [filterOptions, filterState.organization]);

    // Utilitaire : utilisateurs filtrés selon l'organisme et le groupe sélectionnés (en cascade)
    const usersFiltered = useMemo(() => {
        if (!filterOptions?.available_filters) return [];
        let users = filterOptions.available_filters.filter((f: any) => f.type === "user");

        // Premier filtre : par organisme (s'il est sélectionné)
        if (filterState.organization) {
            users = users.filter((u: any) => u.organism_id === filterState.organization);
        }

        // Second filtre : par groupe (s'il est sélectionné)
        // Un utilisateur appartient au groupe si son tableau group_ids contient le groupe sélectionné
        if (filterState.group) {
            users = users.filter((u: any) => {
                const groupIds = u.group_ids || [];
                return groupIds.includes(filterState.group);
            });
        }

        return users;
    }, [filterOptions, filterState.organization, filterState.group]);

    const modelSummary = useMemo(() => {
        if (!usageData?.details) return [];

        const summary = usageData.details.reduce((acc: any, curr: any) => {
            const model = curr.modelused;
            if (!acc[model]) {
                acc[model] = {
                    name: model,
                    type: curr.type || "text",
                    requestCount: 0,
                    tokensIn: 0,
                    tokensOut: 0,
                    totalTokens: 0,
                    cost: 0
                };
            }
            acc[model].requestCount += 1;
            acc[model].tokensIn += (curr.tokens_in || 0);
            acc[model].tokensOut += (curr.tokens_out || 0);
            acc[model].totalTokens += (curr.total_tokens || 0);
            acc[model].cost += (curr.cost || 0);
            return acc;
        }, {});

        return Object.values(summary).sort((a: any, b: any) => b.cost - a.cost);
    }, [usageData]);

    const getAccessLevelInfo = () => {
        const level = usageData?.access_level;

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
    };

    const accessInfo = getAccessLevelInfo();
    const AccessIcon = accessInfo.icon;

    return (
        <div className="space-y-6">
            <div className="flex items-center gap-3 p-4 bg-yellow-500/10 rounded-lg">
                <Zap className="w-6 h-6 text-yellow-500" />
                <div>
                    <h2 className="text-lg font-bold">Consommation &amp; Coûts</h2>
                    <p className="text-sm text-muted-foreground">Suivez en détail l&apos;utilisation de vos tokens et les coûts par modèle.</p>
                </div>
            </div>

            {/* NIVEAU D'ACCÈS ET SÉLECTEUR DE FILTRES */}
            <div className={`p-4 rounded-lg border-2 border-dashed ${accessInfo.bg}`}>
                <div className="flex flex-col gap-4">
                    <div className="flex items-center gap-3">
                        <AccessIcon className={`w-5 h-5 ${accessInfo.color}`} />
                        <div>
                            <span className={`font-bold text-sm ${accessInfo.color}`}>Accès : {accessInfo.label}</span>
                            <p className="text-xs text-muted-foreground">{accessInfo.desc}</p>
                        </div>
                    </div>

                    {/* FILTRES EN CASCADE SELON LE RÔLE */}
                    {isSuperAdmin && filterOptions?.available_filters && (
                        <div className="space-y-3 pt-3 border-t">
                            {/* SuperAdmin : Organisme → Groupe → Utilisateur */}
                            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                                {/* Sélecteur d'organisme */}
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
                                            {organizations.map((org: any) => (
                                                <SelectItem key={org.id} value={org.id}>
                                                    {org.name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>

                                {/* Sélecteur de groupe */}
                                <div>
                                    <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                        👥 Groupe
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
                                            {groupsFiltered.map((group: any) => (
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
                                            {usersFiltered.map((u: any) => (
                                                <SelectItem key={u.id} value={u.id}>
                                                    {u.name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>

                                {selecteurPeriode}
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

                    {isAdmin && filterOptions?.available_filters && (
                        <div className="space-y-3 pt-3 border-t">
                            {/* Admin : Groupe → Utilisateur */}
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                                {/* Sélecteur de groupe */}
                                <div>
                                    <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                        👥 Groupe
                                    </label>
                                    <Select
                                        value={filterState.group || "_all"}
                                        onValueChange={(v) => setFilterState({
                                            ...filterState,
                                            group: v === "_all" ? undefined : v,
                                            user: undefined
                                        })}
                                    >
                                        <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                                            <SelectValue placeholder="Sélectionner un groupe..." />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="_all">Tous les groupes</SelectItem>
                                            {groupsFiltered.map((group: any) => (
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
                                            {usersFiltered.map((u: any) => (
                                                <SelectItem key={u.id} value={u.id}>
                                                    {u.name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>

                                {selecteurPeriode}
                            </div>

                            {/* Bouton de réinitialisation */}
                            {(filterState.group || filterState.user) && (
                                <button
                                    onClick={() => setFilterState({})}
                                    className="mt-2 px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground rounded border border-gray-300 dark:border-gray-600 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                                >
                                    Réinitialiser les filtres
                                </button>
                            )}
                        </div>
                    )}

                    {isFormateur && filterOptions?.available_filters && (
                        <div className="space-y-3 pt-3 border-t">
                            {/* Formateur : Groupe → Utilisateur */}
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                                {/* Sélecteur de groupe (son groupe uniquement) */}
                                <div>
                                    <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                        👥 Mon groupe
                                    </label>
                                    <Select
                                        value={filterState.group || "_all"}
                                        onValueChange={(v) => setFilterState({
                                            ...filterState,
                                            group: v === "_all" ? undefined : v,
                                            user: undefined
                                        })}
                                    >
                                        <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600">
                                            <SelectValue placeholder="Sélectionner un groupe..." />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="_all">Tous les groupes</SelectItem>
                                            {groupsFiltered.map((group: any) => (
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
                                        👤 Sélectionner un utilisateur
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
                                            {usersFiltered.map((u: any) => (
                                                <SelectItem key={u.id} value={u.id}>
                                                    {u.name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>

                                {selecteurPeriode}
                            </div>

                            {/* Bouton de réinitialisation */}
                            {(filterState.group || filterState.user) && (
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
                            {selecteurPeriode}
                        </div>
                    )}
                </div>
            </div>

            {/* RÉSUMÉ PAR MODÈLE */}
            <Card className="border-black/10 dark:border-white/10 overflow-hidden shadow-md">
                <div className="p-0 border-b flex flex-col sm:flex-row divide-y sm:divide-y-0 sm:divide-x border-black/10 dark:border-white/10">
                    <div className="p-6 flex items-center gap-3 bg-gray-50/50 dark:bg-gray-800/30 min-w-[250px]">
                        <div className="p-2 bg-blue-500/10 rounded-lg text-blue-600">
                            <BarChart3 className="w-5 h-5" />
                        </div>
                        <div>
                            <h2 className="text-sm font-bold uppercase tracking-wider text-muted-foreground">Synthèse</h2>
                            <p className="text-lg font-bold">Par modèle</p>
                        </div>
                    </div>

                    <div className="flex-1 p-6 bg-white dark:bg-[#111827] flex flex-col justify-center items-end">
                        <span className="text-[11px] font-black uppercase text-green-600 mb-1 tracking-[0.2em]">
                            Coût total de la période
                        </span>
                        <div className="flex items-baseline gap-2">
                            <span className="text-4xl md:text-5xl font-black text-slate-900 dark:text-white tabular-nums tracking-tighter">
                                {loading ? "0.0000" : (usageData?.total_cost || 0).toFixed(4)}
                            </span>
                            <span className="text-2xl font-bold text-green-500">€</span>
                        </div>
                    </div>
                </div>

                <div className="overflow-x-auto">
                    <Table>
                        <TableHeader>
                            <TableRow className="bg-gray-50/30 dark:bg-white/5 hover:bg-transparent">
                                <TableHead className="font-bold h-12 uppercase text-[10px]">Type</TableHead>
                                <TableHead className="font-bold h-12 uppercase text-[10px]">Modèle</TableHead>
                                <TableHead className="text-center font-bold h-12 uppercase text-[10px]">Requêtes</TableHead>
                                <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Tokens en entrée</TableHead>
                                <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Tokens en sortie</TableHead>
                                <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Total des tokens</TableHead>
                                <TableHead className="text-right font-bold h-12 uppercase text-[10px] text-green-600">Coût (€)</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {loading ? (
                                <TableRow><TableCell colSpan={7} className="text-center py-6 italic text-muted-foreground">Calcul des statistiques...</TableCell></TableRow>
                            ) : modelSummary.length === 0 ? (
                                <TableRow><TableCell colSpan={7} className="text-center py-6 italic text-muted-foreground">Aucune donnée d&apos;utilisation</TableCell></TableRow>
                            ) : modelSummary.map((m: any) => (
                                <TableRow key={m.name} className="hover:bg-gray-50/30 dark:hover:bg-white/5 border-b last:border-0">
                                    <TableCell>
                                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${m.type === 'video' ? 'bg-purple-500/10 text-purple-600 border-purple-500/20' :
                                            m.type === 'image' ? 'bg-blue-500/10 text-blue-600 border-blue-500/20' :
                                                'bg-gray-500/10 text-gray-600 border-gray-500/20'
                                            }`}>
                                            {libelleTypeModele(m.type)}
                                        </span>
                                    </TableCell>
                                    <TableCell className="font-bold text-blue-600 dark:text-blue-400">{m.name}</TableCell>
                                    <TableCell className="text-center">
                                        <span className="bg-slate-100 dark:bg-slate-800 px-2 py-1 rounded text-xs font-mono font-bold">
                                            {m.requestCount}
                                        </span>
                                    </TableCell>
                                    <TableCell className="text-right font-mono text-xs text-muted-foreground">{m.tokensIn.toLocaleString()}</TableCell>
                                    <TableCell className="text-right font-mono text-xs text-muted-foreground">{m.tokensOut.toLocaleString()}</TableCell>
                                    <TableCell className="text-right font-mono text-sm font-semibold">{m.totalTokens.toLocaleString()}</TableCell>
                                    <TableCell className="text-right font-bold text-green-600">{m.cost.toFixed(5)} €</TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </div>
            </Card>

            {/* TABLEAU DÉTAILLÉ */}
            <Card className="border-black/10 dark:border-white/10 overflow-hidden">
                <div className="p-4 bg-gray-50 dark:bg-gray-800/50 border-b flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <History className="w-4 h-4" />
                        <span className="font-semibold text-sm text-muted-foreground">Historique des requêtes</span>
                    </div>
                    {!loading && usageData?.details && (
                        <span className="text-xs text-muted-foreground font-mono">{usageData.details.length} entrées</span>
                    )}
                </div>

                <div className="overflow-x-auto opacity-80">
                    <Table>
                        <TableHeader>
                            <TableRow className="bg-transparent hover:bg-transparent text-[11px]">
                                {usageData?.access_level !== 'personal' && (
                                    <TableHead className="w-[150px]">Utilisateur</TableHead>
                                )}
                                <TableHead className="w-[120px]">Date</TableHead>
                                <TableHead>Modèle</TableHead>
                                <TableHead className="hidden md:table-cell">Détail</TableHead>
                                <TableHead className="text-right">Tokens (entrée/sortie)</TableHead>
                                <TableHead className="text-right">Coût</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {loading ? (
                                <TableRow><TableCell colSpan={6} className="text-center py-10">Chargement...</TableCell></TableRow>
                            ) : !usageData?.details || usageData.details.length === 0 ? (
                                <TableRow><TableCell colSpan={6} className="text-center py-10 text-muted-foreground">Aucun historique disponible</TableCell></TableRow>
                            ) : usageData.details.map((item: any) => (
                                <TableRow key={item.id} className="hover:bg-gray-50/50 dark:hover:bg-white/5">
                                    {usageData.access_level !== 'personal' && (
                                        <TableCell className="text-xs text-blue-600 font-mono">{item.user_email || 'N/A'}</TableCell>
                                    )}
                                    <TableCell className="text-[10px] text-muted-foreground">
                                        {new Date(item.created_at).toLocaleDateString()}
                                    </TableCell>
                                    <TableCell className="text-xs">{item.modelused}</TableCell>
                                    <TableCell className="hidden md:table-cell text-xs italic text-muted-foreground max-w-[200px] truncate">
                                        {item.detail || "-"}
                                    </TableCell>
                                    <TableCell className="text-right text-[10px] font-mono">
                                        {item.tokens_in} / {item.tokens_out}
                                    </TableCell>
                                    <TableCell className="text-right text-xs font-medium">
                                        {item.cost.toFixed(5)} €
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </div>
            </Card>
        </div>
    );
};

export default UsageContent;
