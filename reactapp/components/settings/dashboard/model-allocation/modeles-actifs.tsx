"use client";

import { CheckCircle2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { libelleTypeModele } from "@/lib/modeles";
import type { Modele, ModelesParType, TypeModele } from "./types";

// Couleurs par type, cohérentes avec l'onglet Consommation
const COULEURS_TYPE: Record<string, string> = {
  text: 'bg-gray-500/15 text-gray-700 border-gray-500/30 dark:bg-gray-700 dark:text-gray-200 dark:border-gray-600',
  image: 'bg-blue-500/15 text-blue-700 border-blue-500/30 dark:bg-blue-950/60 dark:text-blue-200 dark:border-blue-800',
  video: 'bg-purple-500/15 text-purple-700 border-purple-500/30 dark:bg-purple-950/60 dark:text-purple-200 dark:border-purple-800',
};
const COULEUR_PAR_DEFAUT = 'bg-primary/15 text-primary border-primary/30';

interface Props {
  type: TypeModele;
  selection: string[];
  modeles: ModelesParType;
}

/** Résumé des modèles cochés pour l'onglet affiché. */
export function ModelesActifs({ type, selection, modeles }: Props) {
  if (selection.length === 0) return null;

  const tous: Modele[] = [...modeles.text, ...modeles.image, ...modeles.video];

  return (
    <Card className="p-4 border-primary/20 bg-primary/5">
      <div className="space-y-3">
        <h4 className="font-semibold text-base">
          ✓ Modèles {libelleTypeModele(type)} actifs
        </h4>
        <div className="flex flex-wrap gap-3">
          {selection.map((modeleId) => {
            // Cherche d'abord dans l'onglet courant, puis dans tous les modèles
            const modele = modeles[type].find((m) => m.model_id === modeleId)
              ?? tous.find((m) => m.model_id === modeleId);
            const couleur = (modele?.type && COULEURS_TYPE[modele.type]) || COULEUR_PAR_DEFAUT;
            return (
              <div
                key={modeleId}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg border-2 font-semibold ${couleur}`}
              >
                <CheckCircle2 className="h-5 w-5 flex-shrink-0" />
                <span className="text-sm">{modele?.display_name || modeleId}</span>
              </div>
            );
          })}
        </div>
      </div>
    </Card>
  );
}
