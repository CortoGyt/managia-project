"use client";

import React, { useEffect, useState, useMemo } from "react";
import { Heading } from "@/components/format/heading";
import { Zap, Coins, LayoutList, History, BarChart3, MessageSquare, Users, Building2, Users2 } from "lucide-react";
import Navbar from "@/components/navbar/navbar";
import withAuth from "@/src/hocs/withauth";
import { Card } from "@/components/ui/Card";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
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

const BillingPage = () => {
    const [usageData, setUsageData] = useState<any>(null);
    const [filterOptions, setFilterOptions] = useState<any>(null);
    const [loading, setLoading] = useState(true);
    const [selectedFilter, setSelectedFilter] = useState<string | null>(null);
    const authFetch = useAuthFetch();
    const { user } = useUser();

    // Fetch available filter options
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
                console.error("Error fetching hierarchy options:", error);
            }
        };
        fetchOptions();
    }, [authFetch]);

    // Fetch usage data
    useEffect(() => {
        const fetchUsage = async () => {
            try {
                setLoading(true);
                
                // Parse selected filter
                let url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy`;
                
                if (selectedFilter) {
                    const [filterType, filterId] = selectedFilter.split(":");
                    url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/hierarchy-filtered?filter_type=${filterType}&filter_id=${encodeURIComponent(filterId)}`;
                }
                
                const result = await authFetch<any>(url, { method: 'GET' });
                if (result && result.data) {
                    setUsageData(result.data);
                }
            } catch (error) {
                console.error("Erreur récupération usage:", error);
            } finally {
                setLoading(false);
            }
        };
        fetchUsage();
    }, [authFetch, selectedFilter]);

    // LOGIQUE : Calcul du résumé par modèle (Inclus maintenant le compte de requêtes)
    const modelSummary = useMemo(() => {
        if (!usageData?.details) return [];
        
        const summary = usageData.details.reduce((acc: any, curr: any) => {
            const model = curr.modelused;
            if (!acc[model]) {
                acc[model] = { 
                    name: model, 
                    type: curr.type || "text",
                    requestCount: 0, // Nouveau compteur
                    tokensIn: 0, 
                    tokensOut: 0, 
                    totalTokens: 0, 
                    cost: 0 
                };
            }
            acc[model].requestCount += 1; // On incrémente à chaque passage
            acc[model].tokensIn += (curr.tokens_in || 0);
            acc[model].tokensOut += (curr.tokens_out || 0);
            acc[model].totalTokens += (curr.total_tokens || 0);
            acc[model].cost += (curr.cost || 0);
            return acc;
        }, {});

        return Object.values(summary).sort((a: any, b: any) => b.cost - a.cost);
    }, [usageData]);

    // Get access level detail
    const getAccessLevelInfo = () => {
        const level = usageData?.access_level;
        
        switch(level) {
            case 'all_users':
                return { label: 'All Users', icon: Users, color: 'text-red-600', bg: 'bg-red-50 dark:bg-red-900/20', desc: 'Viewing all system usage' };
            case 'organization':
                return { label: 'Organization', icon: Building2, color: 'text-blue-600', bg: 'bg-blue-50 dark:bg-blue-900/20', desc: 'Viewing organization usage' };
            case 'group':
                return { label: 'Group', icon: Users2, color: 'text-purple-600', bg: 'bg-purple-50 dark:bg-purple-900/20', desc: 'Viewing group usage' };
            case 'personal':
                return { label: 'Personal', icon: MessageSquare, color: 'text-green-600', bg: 'bg-green-50 dark:bg-green-900/20', desc: 'Personal usage only' };
            default:
                return { label: 'Unknown', icon: BarChart3, color: 'text-gray-600', bg: 'bg-gray-50', desc: 'Usage data' };
        }
    };

    const accessInfo = getAccessLevelInfo();
    const AccessIcon = accessInfo.icon;

    return (
        <div className="flex flex-col h-screen bg-white dark:bg-[#111827]">
            <Navbar />
            <Heading
                title="Consommation & Coûts"
                description="Suivez en détail l'utilisation de vos jetons et les coûts par modèle."
                icon={Zap}
                iconColor="text-yellow-500"
                bgColor="bg-yellow-500/10"
            />

            <div className="p-4 lg:p-8 space-y-6 overflow-y-auto">

                {/* ACCESS LEVEL & FILTER SELECTOR */}
                <div className={`p-4 rounded-lg border-2 border-dashed ${accessInfo.bg}`}>
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                        <div className="flex-1">
                            <div className="flex items-center gap-3 mb-2">
                                <AccessIcon className={`w-5 h-5 ${accessInfo.color}`} />
                                <span className={`font-bold text-sm ${accessInfo.color}`}>{accessInfo.label} Access</span>
                            </div>
                            <p className="text-sm text-muted-foreground">{accessInfo.desc}</p>
                        </div>
                        
                        {/* DEBUG: Show filter options status */}
                        <div className="text-xs text-muted-foreground min-w-[150px] text-right">
                            {!filterOptions ? "⏳ Loading options..." : 
                             filterOptions.available_filters?.length === 0 ? "ℹ️ No filters available" : 
                             `✓ ${filterOptions.available_filters?.length || 0} filters`}
                        </div>
                        
                        {/* Dropdown Filter Selector */}
                        {filterOptions && filterOptions.available_filters && filterOptions.available_filters.length > 0 && (
                            <div className="min-w-[250px] flex gap-2 items-end">
                                <div className="flex-1">
                                    <label className="text-xs font-semibold text-muted-foreground mb-2 block">
                                        View Usage For:
                                    </label>
                                    <Select value={selectedFilter || ""} onValueChange={(v) => setSelectedFilter(v || null)}>
                                        <SelectTrigger className="w-full dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                                            <SelectValue placeholder="Select entity..." />
                                        </SelectTrigger>
                                        <SelectContent>
                                            {/* Organizations */}
                                            {filterOptions.available_filters.some((f: any) => f.type === "organization") && (
                                                <>
                                                    {filterOptions.available_filters
                                                        .filter((f: any) => f.type === "organization")
                                                        .map((org: any) => (
                                                            <SelectItem key={`org-${org.id}`} value={`organization:${org.id}`}>
                                                                🏢 {org.name}
                                                            </SelectItem>
                                                        ))}
                                                </>
                                            )}
                                            
                                            {/* Groups */}
                                            {filterOptions.available_filters.some((f: any) => f.type === "group") && (
                                                <>
                                                    {filterOptions.available_filters
                                                        .filter((f: any) => f.type === "group")
                                                        .map((group: any) => (
                                                            <SelectItem key={`group-${group.id}`} value={`group:${group.id}`}>
                                                                👥 {group.name}
                                                            </SelectItem>
                                                        ))}
                                                </>
                                            )}
                                            
                                            {/* Users */}
                                            {filterOptions.available_filters.some((f: any) => f.type === "user") && (
                                                <>
                                                    {filterOptions.available_filters
                                                        .filter((f: any) => f.type === "user")
                                                        .map((user: any) => (
                                                            <SelectItem key={`user-${user.id}`} value={`user:${user.id}`}>
                                                                👤 {user.name}
                                                            </SelectItem>
                                                        ))}
                                                </>
                                            )}
                                        </SelectContent>
                                    </Select>
                                </div>
                                {selectedFilter && (
                                    <button
                                        onClick={() => setSelectedFilter(null)}
                                        className="px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground rounded border border-gray-300 dark:border-gray-600 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors whitespace-nowrap"
                                    >
                                        Reset
                                    </button>
                                )}
                            </div>
                        )}
                    </div>
                </div>
                
                {/* 1. RÉSUMÉ PAR MODÈLE */}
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
                                Coût Total Cumulé
                            </span>
                            <div className="flex items-baseline gap-2">
                                <span className="text-4xl md:text-5xl font-black text-slate-900 dark:text-white tabular-nums tracking-tighter">
                                    {loading ? "0.0000" : (usageData?.total_cost || 0).toFixed(4)}
                                </span>
                                <span className="text-2xl font-bold text-green-500">$</span>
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
                                    <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Tokens In</TableHead>
                                    <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Tokens Out</TableHead>
                                    <TableHead className="text-right font-bold h-12 uppercase text-[10px]">Total Tokens</TableHead>
                                    <TableHead className="text-right font-bold h-12 uppercase text-[10px] text-green-600">Coût ($)</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {loading ? (
                                    <TableRow><TableCell colSpan={7} className="text-center py-6 italic text-muted-foreground">Calcul des statistiques...</TableCell></TableRow>
                                ) : modelSummary.length === 0 ? (
                                    <TableRow><TableCell colSpan={7} className="text-center py-6 italic text-muted-foreground">Aucune données d&apos;utilisation</TableCell></TableRow>
                                ) : modelSummary.map((m: any) => (
                                    <TableRow key={m.name} className="hover:bg-gray-50/30 dark:hover:bg-white/5 border-b last:border-0">
                                        <TableCell>
                                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${
                                                m.type === 'video' ? 'bg-purple-500/10 text-purple-600 border-purple-500/20' :
                                                m.type === 'image' ? 'bg-blue-500/10 text-blue-600 border-blue-500/20' :
                                                'bg-gray-500/10 text-gray-600 border-gray-500/20'
                                            }`}>
                                                {m.type}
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
                                        <TableCell className="text-right font-bold text-green-600">{m.cost.toFixed(5)} $</TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>
                </Card>

                {/* 2. TABLEAU DÉTAILLÉ */}
                <Card className="border-black/10 dark:border-white/10 overflow-hidden">
                    <div className="p-4 bg-gray-50 dark:bg-gray-800/50 border-b flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <History className="w-4 h-4" />
                            <span className="font-semibold text-sm text-muted-foreground">Historique des prompts</span>
                        </div>
                        {!loading && usageData?.details && (
                            <span className="text-xs text-muted-foreground font-mono">{usageData.details.length} entrées</span>
                        )}
                    </div>
                    
                    <div className="overflow-x-auto opacity-80">
                        <Table>
                            <TableHeader>
                                <TableRow className="bg-transparent hover:bg-transparent text-[11px]">
                                    {/* Show user email column for non-personal access levels */}
                                    {usageData?.access_level !== 'personal' && (
                                        <TableHead className="w-[150px]">Utilisateur</TableHead>
                                    )}
                                    <TableHead className="w-[120px]">Date</TableHead>
                                    <TableHead>Modèle</TableHead>
                                    <TableHead className="hidden md:table-cell">Prompt</TableHead>
                                    <TableHead className="text-right">Tokens (In/Out)</TableHead>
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
                                        {/* Show user email for non-personal access */}
                                        {usageData.access_level !== 'personal' && (
                                            <TableCell className="text-xs text-blue-600 font-mono">{item.user_email || 'N/A'}</TableCell>
                                        )}
                                        <TableCell className="text-[10px] text-muted-foreground">
                                            {new Date(item.created_at).toLocaleDateString()}
                                        </TableCell>
                                        <TableCell className="text-xs">{item.modelused}</TableCell>
                                        <TableCell className="hidden md:table-cell text-xs italic text-muted-foreground max-w-[200px] truncate">
                                            {item.prompt || "(Chat)"}
                                        </TableCell>
                                        <TableCell className="text-right text-[10px] font-mono">
                                            {item.tokens_in} / {item.tokens_out}
                                        </TableCell>
                                        <TableCell className="text-right text-xs font-medium">
                                            {item.cost.toFixed(5)} $
                                        </TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>
                </Card>
            </div>
        </div>
    );
};

export default withAuth(BillingPage);