"use client";

import { BarChart3 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { libelleTypeModele } from "@/lib/modeles";
import {
Table,
TableBody,
TableCell,
TableHead,
TableHeader,
TableRow,
} from "@/components/ui/table";
import type { ResumeModele } from "./types";

interface Props {
    loading: boolean;
    erreurUsage: boolean;
    totalCost?: number;
    modelSummary: ResumeModele[];
}

/** Coût total de la période et tableau de synthèse par modèle. */
export function ResumeParModele({ loading, erreurUsage, totalCost, modelSummary }: Props) {
    return (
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
                            {loading ? "0.0000" : erreurUsage ? "—" : (totalCost || 0).toFixed(4)}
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
                            <TableRow><TableCell colSpan={7} className="text-center py-6 italic text-muted-foreground">{erreurUsage ? "Données indisponibles" : "Aucune donnée d'utilisation"}</TableCell></TableRow>
                        ) : modelSummary.map((m) => (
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
    );
}
