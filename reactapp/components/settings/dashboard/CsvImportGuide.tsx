"use client";

import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { Card } from "@/components/ui/Card";

export const CSV_HEADERS = [
    "Groupe",
    "Formateur_NOM",
    "Formateur_Prénom",
    "Formateur_mail",
    "Eleve_NOM",
    "Eleve_Prenom",
    "Eleve_Mail",
];

// Lignes d'exemple partagées avec le téléchargement du modèle : le visuel et le fichier restent identiques.
export const CSV_EXAMPLE_ROWS: string[][] = [
    ["Promo-IA-A", "MARTIN", "Alice", "alice.martin@ecole.fr", "DUPONT", "Jean", "jean.dupont@eleve.fr"],
    ["Promo-IA-A", "MARTIN", "Alice", "alice.martin@ecole.fr", "LEFEBVRE", "Paul", "paul.lefebvre@eleve.fr"],
    ["Promo-IA-B", "BERNARD", "Karim", "karim.bernard@ecole.fr", "PETIT", "Camille", "camille.petit@eleve.fr"],
    ["Promo-IA-B", "BERNARD", "Karim", "karim.bernard@ecole.fr", "ROUX", "Lucas", "lucas.roux@eleve.fr"],
];

// Colonnes 0 : groupe, 1 à 3 : formateur, 4 à 6 : formé
const teinteColonne = (index: number): string => {
    if (index === 0) return "bg-amber-500/15 text-amber-900 dark:text-amber-100";
    if (index <= 3) return "bg-violet-500/15 text-violet-900 dark:text-violet-100";
    return "bg-blue-500/15 text-blue-900 dark:text-blue-100";
};

const CsvImportGuide = () => {
    const [open, setOpen] = useState(true);

    return (
        <Card className="p-6 space-y-5 border-blue-200 dark:border-blue-900 bg-blue-500/5">
            <button
                type="button"
                onClick={() => setOpen(!open)}
                className="w-full flex items-center justify-between gap-3 text-left"
                aria-expanded={open}
            >
                <span className="flex items-center gap-2 font-bold text-foreground">
                    <Info className="w-5 h-5 text-blue-600" />
                    Comment préparer votre fichier CSV ?
                </span>
                {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {open && (
                <div className="space-y-5">
                    <ol className="list-decimal pl-5 space-y-1 text-sm text-muted-foreground">
                        <li>Téléchargez le <strong>Template CSV</strong> (bouton en haut à droite) ou reprenez le format ci-dessous.</li>
                        <li>Écrivez <strong>une ligne par formé</strong> : le groupe, son formateur, puis le formé.</li>
                        <li>Importez le fichier, vérifiez l&apos;aperçu, puis confirmez.</li>
                    </ol>

                    <div className="space-y-2">
                        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Exemple de fichier</p>
                        <div className="border rounded-xl bg-card overflow-x-auto">
                            <table className="w-full text-xs text-left border-collapse">
                                <thead>
                                    <tr>
                                        {CSV_HEADERS.map((header, index) => (
                                            <th key={header} className={`px-3 py-2 font-mono font-bold whitespace-nowrap ${teinteColonne(index)}`}>
                                                {header}
                                            </th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {CSV_EXAMPLE_ROWS.map((row, rowIndex) => (
                                        <tr key={rowIndex} className="border-t border-border">
                                            {row.map((cell, index) => (
                                                <td key={index} className="px-3 py-2 font-mono whitespace-nowrap text-foreground">
                                                    {cell}
                                                </td>
                                            ))}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                        <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
                            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-sm bg-amber-500/40" /> Groupe</span>
                            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-sm bg-violet-500/40" /> Formateur du groupe</span>
                            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-sm bg-blue-500/40" /> Formé</span>
                        </div>
                    </div>

                    <ul className="list-disc pl-5 space-y-1 text-sm text-muted-foreground">
                        <li>Les <strong>7 colonnes</strong> doivent porter exactement ces noms, dans la première ligne.</li>
                        <li>Le <strong>formateur doit déjà exister</strong> dans votre organisme. Sinon, l&apos;aperçu vous indiquera lesquels créer avant de continuer.</li>
                        <li>Une ligne = un formé. Répétez les informations du formateur sur chaque ligne du groupe (le nom du groupe peut être laissé vide pour reprendre celui de la ligne précédente).</li>
                        <li>Les noms, prénoms et emails sont mis en forme automatiquement (majuscules, minuscules).</li>
                        <li>Un formé déjà existant n&apos;est pas recréé : son compte est réutilisé pour le groupe.</li>
                        <li>Formats acceptés : CSV en UTF-8 ou exporté depuis Excel, séparateur virgule ou point-virgule.</li>
                    </ul>
                </div>
            )}
        </Card>
    );
};

export default CsvImportGuide;
