"use client";

import React from "react";
import { Zap } from "lucide-react";
import { useUser } from "@/components/user/UserContext";
import { useConsommation } from "./usage/use-consommation";
import { FiltresConsommation } from "./usage/filtres-consommation";
import { ResumeParModele } from "./usage/resume-par-modele";
import { HistoriqueRequetes } from "./usage/historique-requetes";

const UsageContent: React.FC = () => {
    const { user } = useUser();
    const {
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
        modelSummary,
    } = useConsommation();

    const isSuperAdmin = !!user?.roles?.includes('SuperAdmin');
    const isAdmin = !!user?.roles?.includes('Admin');
    const isFormateur = !!(user?.roles?.includes('Formateur') || user?.roles?.includes('Formateur-int') || user?.roles?.includes('Formateur-ext'));
    const isFormed = !!user?.roles?.includes('Formé');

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
            <FiltresConsommation
                niveauAcces={usageData?.access_level}
                isSuperAdmin={isSuperAdmin}
                isAdmin={isAdmin}
                isFormateur={isFormateur}
                isFormed={isFormed}
                filterOptions={filterOptions}
                filterState={filterState}
                setFilterState={setFilterState}
                organizations={organizations}
                groupsFiltered={groupsFiltered}
                usersFiltered={usersFiltered}
                mois={mois}
                setMois={setMois}
            />

            {(erreurOptions || erreurUsage) && (
                <div className="p-3 rounded-lg border border-red-300 bg-red-50 text-sm text-red-700 dark:bg-red-900/20 dark:border-red-800 dark:text-red-300">
                    Impossible de charger les données de consommation. Rechargez la page ou changez de période pour réessayer.
                </div>
            )}

            {/* RÉSUMÉ PAR MODÈLE */}
            <ResumeParModele
                loading={loading}
                erreurUsage={erreurUsage}
                totalCost={usageData?.total_cost}
                modelSummary={modelSummary}
            />

            {/* TABLEAU DÉTAILLÉ */}
            <HistoriqueRequetes loading={loading} erreurUsage={erreurUsage} usageData={usageData} />
        </div>
    );
};

export default UsageContent;
