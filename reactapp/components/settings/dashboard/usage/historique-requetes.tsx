"use client";

import { History } from "lucide-react";
import { Card } from "@/components/ui/Card";
import {
Table,
TableBody,
TableCell,
TableHead,
TableHeader,
TableRow,
} from "@/components/ui/table";
import type { ReponseUsage } from "./types";

interface Props {
    loading: boolean;
    erreurUsage: boolean;
    usageData: ReponseUsage | null;
}

/** Dernières requêtes de la période (le serveur en limite le nombre). */
export function HistoriqueRequetes({ loading, erreurUsage, usageData }: Props) {
    return (
        <Card className="border-black/10 dark:border-white/10 overflow-hidden">
            <div className="p-4 bg-gray-50 dark:bg-gray-800/50 border-b flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <History className="w-4 h-4" />
                    <span className="font-semibold text-sm text-muted-foreground">Historique des requêtes</span>
                </div>
                {!loading && usageData?.details && (
                    <span className="text-xs text-muted-foreground font-mono">
                        {usageData.total_requests > usageData.details.length
                            ? `${usageData.details.length} dernières sur ${usageData.total_requests} entrées`
                            : `${usageData.details.length} entrées`}
                    </span>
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
                            <TableRow><TableCell colSpan={6} className="text-center py-10 text-muted-foreground">{erreurUsage ? "Données indisponibles" : "Aucun historique disponible"}</TableCell></TableRow>
                        ) : usageData.details.map((item) => (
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
                                    {(item.cost ?? 0).toFixed(5)} €
                                </TableCell>
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            </div>
        </Card>
    );
}
