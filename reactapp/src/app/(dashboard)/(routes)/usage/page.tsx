"use client";

import React, { useEffect, useState } from "react";
import { Heading } from "@/components/format/heading";
import { Zap, Coins, LayoutList, History } from "lucide-react";
import Navbar from "@/components/navbar/navbar";
import withAuth from "@/src/hocs/withauth";
import { Card } from "@/components/ui/Card";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/components/ui/table";

const BillingPage = () => {
    const [usageData, setUsageData] = useState<any>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const fetchUsage = async () => {
            try {
                const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/my-usage`, {
                    headers: { 
                        'Authorization': `Bearer ${localStorage.getItem('token')}` 
                    }
                });
                const data = await response.json();
                setUsageData(data);
            } catch (error) {
                console.error("Erreur récupération usage:", error);
            } finally {
                setLoading(false);
            }
        };
        fetchUsage();
    }, []);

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
                {/* 1. Résumé statistique */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <Card className="p-6 flex items-center space-x-4 border-black/10 dark:border-white/10">
                        <div className="p-3 bg-green-500/10 rounded-full">
                            <Coins className="w-6 h-6 text-green-600" />
                        </div>
                        <div>
                            <p className="text-sm text-muted-foreground italic font-medium">Coût total cumulé</p>
                            <h3 className="text-2xl font-bold">
                                {loading ? "..." : `${usageData?.total_cost.toFixed(4)} $`}
                            </h3>
                        </div>
                    </Card>

                    <Card className="p-6 flex items-center space-x-4 border-black/10 dark:border-white/10">
                        <div className="p-3 bg-blue-500/10 rounded-full">
                            <LayoutList className="w-6 h-6 text-blue-600" />
                        </div>
                        <div>
                            <p className="text-sm text-muted-foreground italic font-medium">Nombre de requêtes</p>
                            <h3 className="text-2xl font-bold">
                                {loading ? "..." : usageData?.total_requests}
                            </h3>
                        </div>
                    </Card>
                </div>

                {/* 2. Tableau détaillé */}
                <Card className="border-black/10 dark:border-white/10 overflow-hidden">
                    <div className="p-4 bg-gray-50 dark:bg-gray-800/50 border-b flex items-center gap-2">
                        <History className="w-4 h-4" />
                        <span className="font-semibold">Historique détaillé</span>
                    </div>
                    
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader>
                                <TableRow className="bg-transparent hover:bg-transparent">
                                    <TableHead className="w-[120px]">Date</TableHead>
                                    <TableHead>Type</TableHead>
                                    <TableHead>Modèle</TableHead>
                                    <TableHead className="hidden md:table-cell">Prompt</TableHead>
                                    <TableHead className="text-right">Tokens (In/Out)</TableHead>
                                    <TableHead className="text-right">Total Tokens</TableHead>
                                    <TableHead className="text-right">Coût</TableHead>
                                </TableRow>
                            </TableHeader>
                                <TableBody>
                                    {loading ? (
                                        <TableRow><TableCell colSpan={7} className="text-center py-10">Chargement...</TableCell></TableRow>
                                    ) : usageData?.details.map((item: any) => (
                                        <TableRow key={item.id} className="hover:bg-gray-50/50 dark:hover:bg-white/5">
                                            <TableCell className="text-xs text-muted-foreground">
                                                {new Date(item.created_at).toLocaleDateString()}
                                            </TableCell>
                                            
                                            <TableCell className="text-xs font-medium capitalize">
                                                {item.type}
                                            </TableCell>

                                            <TableCell className="text-xs font-semibold">{item.modelused}</TableCell>
                                            
                                            <TableCell className="hidden md:table-cell text-xs italic text-muted-foreground max-w-[200px] truncate">
                                                {item.prompt || "(Chat/System)"}
                                            </TableCell>
                                            
                                            <TableCell className="text-right text-xs font-mono">
                                                {item.tokens_in} / {item.tokens_out}
                                            </TableCell>
                                            
                                            <TableCell className="text-right text-xs font-bold">
                                                {item.total_tokens}
                                            </TableCell>

                                            <TableCell className="text-right text-xs font-bold text-green-600">
                                                {item.cost > 0 ? `${item.cost.toFixed(5)} $` : "Gratuit"}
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